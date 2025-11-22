import os
import json
import re
import io
import logging
import numpy as np
import pandas as pd
from pathlib import Path
from tqdm import tqdm
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy

# ================= 依赖库检查 =================
try:
    import pdfplumber
    import docx
    from pptx import Presentation
    # OCR 库
    from paddleocr import PaddleOCR
    from PIL import Image
except ImportError as e:
    print(f"❌ 缺少依赖库: {e}")
    print("请运行: pip install pdfplumber python-docx python-pptx pandas openpyxl paddlepaddle paddleocr")
    exit(1)

# ================= 配置参数 =================
DATA_DIR = Path("data")            # 数据文件夹
OUTPUT_FILE = Path("chunks.jsonl") # 输出文件
CHUNK_SIZE = 600                   # 块大小
OVERLAP = 150                      # 重叠大小
MAX_WORKERS = 4                    # 进程数（建议设置为 CPU 核数 - 1）
OCR_ENABLE = True                  # 是否开启 OCR (建议开启)

# 设置日志
logging.getLogger("ppocr").setLevel(logging.ERROR)
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

# ================= 全局 OCR 初始化 =================
# 注意：PaddleOCR 在多进程中需要在进程内部初始化，或者使用全局变量但需小心内存
# 这里我们采用在 worker 初始化时加载的方式
ocr_engine = None

def init_worker():
    """多进程初始化函数"""
    global ocr_engine
    if OCR_ENABLE:
        # use_angle_cls=True 可以处理旋转的图片，但速度稍慢
        try:
            ocr_engine = PaddleOCR(use_angle_cls=True, lang="ch", show_log=False)
        except Exception:
            print("⚠️ PaddleOCR 初始化失败，将跳过 OCR 步骤")
            ocr_engine = None

def ocr_image_bytes(img_bytes):
    """辅助函数：对图片字节流进行 OCR"""
    global ocr_engine
    if ocr_engine is None: return ""
    
    try:
        image = Image.open(io.BytesIO(img_bytes)).convert('RGB')
        img_arr = np.array(image)
        result = ocr_engine.ocr(img_arr, cls=True)
        
        texts = []
        if result and result[0]:
            for line in result[0]:
                # line[1][0] 是识别出的文本，line[1][1] 是置信度
                texts.append(line[1][0])
        return "\n".join(texts)
    except Exception as e:
        return ""

# ================= 文本清洗与处理 =================

def clean_text(text):
    """清洗文本，保留段落结构但去除多余空白"""
    if not text: return ""
    # 将连续的3个以上换行符替换为2个，保留段落感
    text = re.sub(r'\n{3,}', '\n\n', text)
    # 去除每行末尾的空格
    lines = [line.strip() for line in text.split('\n')]
    return "\n".join(lines).strip()

def table_to_markdown(table):
    """将二维列表表格转换为 Markdown 格式"""
    if not table or len(table) < 1: return ""
    
    # 清洗单元格中的换行符
    clean_table = [['' if cell is None else str(cell).replace('\n', ' ') for cell in row] for row in table]
    
    # 过滤空行
    clean_table = [row for row in clean_table if any(c.strip() for c in row)]
    if not clean_table: return ""
    
    headers = clean_table[0]
    rows = clean_table[1:]
    
    # 构造 Markdown
    md = f"\n| {' | '.join(headers)} |\n"
    md += f"| {' | '.join(['---'] * len(headers))} |\n"
    for row in rows:
        md += f"| {' | '.join(row)} |\n"
    return md

# ================= 核心解析函数 =================

def parse_pdf(filepath):
    """深度解析 PDF：支持表格剔除、Markdown化、扫描件OCR"""
    global ocr_engine
    content_parts = []
    
    try:
        with pdfplumber.open(filepath) as pdf:
            for i, page in enumerate(pdf.pages):
                page_num = i + 1
                page_content = []
                
                # 1. 处理表格
                tables = page.find_tables()
                table_bboxes = [t.bbox for t in tables]
                
                # 提取表格并转 Markdown
                extracted_tables_text = ""
                if tables:
                    for table in page.extract_tables():
                        md_table = table_to_markdown(table)
                        if md_table:
                            extracted_tables_text += f"\n[第{page_num}页表格]\n{md_table}\n"
                
                # 2. 提取正文 (剔除表格区域)
                def not_within_tables(obj):
                    # 过滤掉表格范围内的文本，避免重复
                    x0, top, x1, bottom = obj["x0"], obj["top"], obj["x1"], obj["bottom"]
                    for tx0, ttop, tx1, tbottom in table_bboxes:
                        # 稍微放宽一点判定，只要大部分重叠就过滤
                        if x0 >= tx0 and x1 <= tx1 and top >= ttop and bottom <= tbottom:
                            return False
                    return True

                try:
                    text_only = page.filter(not_within_tables).extract_text()
                except:
                    text_only = page.extract_text() # 降级处理

                # 3. 扫描件判断逻辑
                # 如果提取的文字极少 (<50字)，且开启了OCR，则认为是扫描页或纯图页
                if (not text_only or len(text_only.strip()) < 50) and OCR_ENABLE and ocr_engine:
                    # 将页面转为图片进行 OCR
                    # resolution=200 兼顾速度和精度
                    try:
                        img = page.to_image(resolution=200).original
                        img_byte_arr = io.BytesIO()
                        img.save(img_byte_arr, format='PNG')
                        ocr_text = ocr_image_bytes(img_byte_arr.getvalue())
                        if ocr_text:
                            page_content.append(f"[第{page_num}页扫描内容/图片文字]\n{ocr_text}")
                    except Exception as e:
                        pass # OCR 失败则跳过
                else:
                    if text_only:
                        page_content.append(f"[第{page_num}页正文]\n{text_only}")

                # 合并本页内容
                full_page_text = "\n".join(page_content) + "\n" + extracted_tables_text
                if full_page_text.strip():
                    content_parts.append(full_page_text)

    except Exception as e:
        print(f"⚠️ PDF 解析异常 {filepath.name}: {e}")
        return ""
        
    return "\n\n".join(content_parts)

def parse_excel(filepath):
    """Excel 解析：保留 Sheet 名，按行转 JSON 字符串"""
    parts = []
    try:
        xls = pd.ExcelFile(filepath)
        for sheet_name in xls.sheet_names:
            df = pd.read_excel(xls, sheet_name=sheet_name)
            df = df.fillna("")
            
            # 转换为记录列表
            records = df.to_dict(orient='records')
            
            # 将每一行转为语义化字符串
            sheet_text = []
            for row in records:
                # 去除空值
                clean_row = {k: v for k, v in row.items() if str(v).strip() != ""}
                if clean_row:
                    # 使用 JSON 格式，保留 key-value 关系，且节省 Token
                    sheet_text.append(json.dumps(clean_row, ensure_ascii=False))
            
            if sheet_text:
                parts.append(f"--- 工作表: {sheet_name} ---\n" + "\n".join(sheet_text))
    except Exception as e:
        print(f"⚠️ Excel 解析异常 {filepath.name}: {e}")
    return "\n\n".join(parts)

def parse_docx(filepath):
    """Word 解析：合并表格与文本"""
    parts = []
    try:
        doc = docx.Document(filepath)
        
        # 按文档顺序遍历
        # python-docx 的 iter_block_items 比较复杂，这里简单分开处理
        # 实际应用中，文本和表格的顺序可能会乱，但在 RAG 中影响有限
        
        # 1. 提取段落
        text_paras = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        if text_paras:
            parts.append("\n".join(text_paras))
            
        # 2. 提取表格
        for table in doc.tables:
            rows = []
            for row in table.rows:
                cells = [cell.text.strip().replace('\n', ' ') for cell in row.cells]
                rows.append(cells)
            md = table_to_markdown(rows)
            if md:
                parts.append(f"\n[表格]\n{md}")
                
    except Exception as e:
        print(f"⚠️ Word 解析异常 {filepath.name}: {e}")
    return "\n\n".join(parts)

def parse_ppt(filepath):
    """PPT 解析"""
    parts = []
    try:
        prs = Presentation(filepath)
        for i, slide in enumerate(prs.slides):
            page_num = i + 1
            slide_texts = []
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text.strip():
                    slide_texts.append(shape.text.strip())
                
                # 如果 PPT 里有图片，且开启 OCR (PPT里的图片通常是关键图表)
                if hasattr(shape, "image") and OCR_ENABLE:
                    try:
                        image_blob = shape.image.blob
                        ocr_res = ocr_image_bytes(image_blob)
                        if ocr_res:
                            slide_texts.append(f"[图片文字] {ocr_res}")
                    except:
                        pass

            if slide_texts:
                parts.append(f"[PPT 第{page_num}页]\n" + "\n".join(slide_texts))
    except Exception as e:
        print(f"⚠️ PPT 解析异常 {filepath.name}: {e}")
    return "\n\n".join(parts)

def parse_image_file(filepath):
    """直接解析图片文件 (PNG/JPG)"""
    if not OCR_ENABLE: return ""
    try:
        with open(filepath, "rb") as f:
            img_bytes = f.read()
        text = ocr_image_bytes(img_bytes)
        return f"[图片文件内容]\n{text}"
    except Exception as e:
        print(f"⚠️ 图片解析异常 {filepath.name}: {e}")
        return ""

def parse_txt(filepath):
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return f.read()
    except UnicodeDecodeError:
        try:
            with open(filepath, 'r', encoding='gbk') as f:
                return f.read()
        except:
            return ""
    except Exception:
        return ""

# ================= 分块逻辑 (优化版) =================

def chunk_text_optimized(text, doc_name, start_id):
    """
    优化后的滑动窗口分块：
    1. 基于标点符号分句，保证句子完整性。
    2. 滑动窗口重叠。
    """
    chunks = []
    if not text: return chunks, start_id

    # 1. 分句 (保留标点)
    sentences = re.split(r'(。|！|？|\n\n)', text)
    new_sentences = []
    temp = ""
    for s in sentences:
        temp += s
        if s in ['。', '！', '？', '\n\n']:
            new_sentences.append(temp)
            temp = ""
    if temp: new_sentences.append(temp)
    
    # 去除空句子
    new_sentences = [s for s in new_sentences if s.strip()]

    # 2. 滑动窗口
    current_chunk = []
    current_len = 0
    
    i = 0
    while i < len(new_sentences):
        sent = new_sentences[i]
        sent_len = len(sent)
        
        if current_len + sent_len <= CHUNK_SIZE:
            current_chunk.append(sent)
            current_len += sent_len
            i += 1
        else:
            # 当前块满了
            chunk_text = "".join(current_chunk)
            if chunk_text:
                # 添加元数据到文本头部，增强检索效果
                final_text = f"【来源：{doc_name}】\n{chunk_text}"
                chunks.append({
                    "chunk_id": f"{doc_name}_{start_id:06d}",
                    "doc_name": doc_name,
                    "text": final_text
                })
                start_id += 1
            
            # 处理重叠 (回退逻辑)
            # 往回找，凑够 OVERLAP 长度的句子作为下一块的开头
            overlap_buffer = []
            overlap_len = 0
            back_idx = i - 1
            while back_idx >= 0:
                b_sent = new_sentences[back_idx]
                if overlap_len + len(b_sent) > OVERLAP:
                    break
                overlap_buffer.insert(0, b_sent)
                overlap_len += len(b_sent)
                back_idx -= 1
            
            current_chunk = overlap_buffer
            current_len = overlap_len
            
            # 如果单句就超级长（超过 CHUNK_SIZE），强制切分
            if len(sent) > CHUNK_SIZE:
                # 这里的简单切分，实际可以更细
                sent_parts = [sent[j:j+CHUNK_SIZE] for j in range(0, len(sent), CHUNK_SIZE)]
                for part in sent_parts:
                    final_text = f"【来源：{doc_name}】\n{part}"
                    chunks.append({
                        "chunk_id": f"{doc_name}_{start_id:06d}",
                        "doc_name": doc_name,
                        "text": final_text
                    })
                    start_id += 1
                current_chunk = []
                current_len = 0
                i += 1
    
    # 处理最后剩余的
    if current_chunk:
        chunk_text = "".join(current_chunk)
        final_text = f"【来源：{doc_name}】\n{chunk_text}"
        chunks.append({
            "chunk_id": f"{doc_name}_{start_id:06d}",
            "doc_name": doc_name,
            "text": final_text
        })
        start_id += 1
        
    return chunks, start_id

# ================= 主任务调度 =================

def process_file(filepath):
    """单个文件处理入口"""
    suffix = filepath.suffix.lower()
    text = ""
    
    try:
        if suffix == ".pdf":
            text = parse_pdf(filepath)
        elif suffix in [".docx", ".doc"]:
            text = parse_docx(filepath)
        elif suffix in [".xlsx", ".xls"]:
            text = parse_excel(filepath)
        elif suffix in [".pptx", ".ppt"]:
            text = parse_ppt(filepath)
        elif suffix in [".png", ".jpg", ".jpeg"]:
            text = parse_image_file(filepath)
        elif suffix in [".txt", ".md"]:
            text = parse_txt(filepath)
        else:
            return []

        cleaned_text = clean_text(text)
        if not cleaned_text: return []
        
        chunks, _ = chunk_text_optimized(cleaned_text, filepath.name, 0)
        return chunks

    except Exception as e:
        print(f"❌ 文件处理失败 {filepath}: {e}")
        return []

def main():
    if OUTPUT_FILE.exists():
        OUTPUT_FILE.unlink()
        
    files = list(DATA_DIR.rglob("*.*"))
    print(f"📂 扫描到 {len(files)} 个文件，启动 {MAX_WORKERS} 个进程进行解析...")
    print(f"🔄 OCR 状态: {'开启 (PaddleOCR)' if OCR_ENABLE else '关闭'}")

    all_chunks = []
    
    # 使用多进程加速
    with ProcessPoolExecutor(max_workers=MAX_WORKERS, initializer=init_worker) as executor:
        # 使用 tqdm 显示进度
        results = list(tqdm(executor.map(process_file, files), total=len(files), unit="file"))
        
        for res in results:
            if res:
                all_chunks.extend(res)

    # 写入结果
    print(f"💾 正在写入 {len(all_chunks)} 个数据块到 {OUTPUT_FILE} ...")
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        for chunk in all_chunks:
            f.write(json.dumps(chunk, ensure_ascii=False) + "\n")
            
    print("✅ 解析任务完成！")

if __name__ == "__main__":
    main()