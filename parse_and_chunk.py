import os
import json
import re
from pathlib import Path
from tqdm import tqdm
import pandas as pd

# 引入专用解析库，比 unstructured 更快更可控
try:
    import pdfplumber
    import docx
    from pptx import Presentation
except ImportError as e:
    print(f"缺少依赖库: {e}。请运行: pip install pdfplumber python-docx python-pptx pandas openpyxl")
    exit(1)

# 配置参数
DATA_DIR = Path("data")
OUTPUT_FILE = Path("chunks.jsonl")
CHUNK_SIZE = 600  # 稍微减小，给重叠留空间
OVERLAP = 150     # 增加重叠，防止关键信息被切断

def clean_text(text):
    """清洗文本：去除多余空白、不可见字符"""
    if not text:
        return ""
    # 将多个空白字符（包括\n, \r, \t）替换为单个空格或换行
    text = re.sub(r'\s+', ' ', text) 
    return text.strip()

def parse_pdf(filepath):
    """使用 pdfplumber 解析 PDF (擅长处理表格和布局)"""
    text_content = []
    try:
        with pdfplumber.open(filepath) as pdf:
            for i, page in enumerate(pdf.pages):
                # 1. 提取纯文本
                page_text = page.extract_text()
                if page_text:
                    text_content.append(f"[第{i+1}页]\n{page_text}")
                
                # 2. 提取表格并转为文本 (简单的表格处理)
                # 金融文档表格很重要，这里做一个简易的序列化
                tables = page.extract_tables()
                for table in tables:
                    # 过滤掉空行和太短的行
                    valid_rows = [row for row in table if row and any(row)]
                    if not valid_rows: continue
                    
                    # 将表格转为 "列名: 值; 列名: 值" 的格式
                    header = valid_rows[0]
                    for row in valid_rows[1:]:
                        row_str = " | ".join([f"{h}: {v}" for h, v in zip(header, row) if h and v])
                        text_content.append(f"[表格数据] {row_str}")
    except Exception as e:
        print(f"PDF解析错误 {filepath.name}: {e}")
    return "\n\n".join(text_content)

def parse_docx(filepath):
    """解析 Word 文档"""
    text_content = []
    try:
        doc = docx.Document(filepath)
        for para in doc.paragraphs:
            if para.text.strip():
                text_content.append(para.text.strip())
        
        # 解析 Word 中的表格
        for table in doc.tables:
            rows = []
            for row in table.rows:
                text = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if text:
                    rows.append(" | ".join(text))
            text_content.append("\n".join(rows))
    except Exception as e:
        print(f"Word解析错误 {filepath.name}: {e}")
    return "\n\n".join(text_content)

def parse_excel(filepath):
    """
    关键优化：解析 Excel 并语义化
    将表格行转换为： "产品名称: 稳得利; 收益率: 3.5%; ..."
    """
    text_content = []
    try:
        # 读取所有 sheet
        xls = pd.ExcelFile(filepath)
        for sheet_name in xls.sheet_names:
            df = pd.read_excel(xls, sheet_name=sheet_name)
            
            # 处理每一行
            # 将 NaN 填充为空字符串
            df = df.fillna("")
            columns = df.columns.tolist()
            
            text_content.append(f"--- 工作表: {sheet_name} ---")
            
            for idx, row in df.iterrows():
                row_items = []
                for col in columns:
                    val = str(row[col]).strip()
                    if val:
                        row_items.append(f"{col}: {val}")
                
                if row_items:
                    # 构造语义化句子
                    row_text = "；".join(row_items)
                    text_content.append(row_text)
                    
    except Exception as e:
        print(f"Excel解析错误 {filepath.name}: {e}")
    return "\n".join(text_content)

def parse_ppt(filepath):
    """解析 PPT"""
    text_content = []
    try:
        prs = Presentation(filepath)
        for i, slide in enumerate(prs.slides):
            slide_texts = []
            for shape in slide.shapes:
                if hasattr(shape, "text"):
                    clean = clean_text(shape.text)
                    if clean:
                        slide_texts.append(clean)
            if slide_texts:
                text_content.append(f"[PPT页码 {i+1}] " + " ".join(slide_texts))
    except Exception as e:
        print(f"PPT解析错误 {filepath.name}: {e}")
    return "\n\n".join(text_content)

def chunk_text(text, doc_name, start_id):
    """
    优化的分块逻辑：
    1. 优先在句号、感叹号、问号、换行符处切分
    2. 保证块长度在 CHUNK_SIZE 附近
    """
    chunks = []
    if not text:
        return chunks, start_id

    # 简单的句子切分 (可以根据需要引入更复杂的 nltk 或 LTP，但这里保持轻量)
    # 使用正则表达式在标点符号后切分，保留标点
    sentences = re.split(r'(。|！|？|\n\n)', text)
    
    current_chunk = ""
    
    # 重新组合句子
    processed_sentences = []
    temp_sent = ""
    for s in sentences:
        temp_sent += s
        if s in ['。', '！', '？', '\n\n']:
            processed_sentences.append(temp_sent)
            temp_sent = ""
    if temp_sent:
        processed_sentences.append(temp_sent)

    for sentence in processed_sentences:
        if len(current_chunk) + len(sentence) <= CHUNK_SIZE:
            current_chunk += sentence
        else:
            if current_chunk:
                chunks.append({
                    "chunk_id": f"{doc_name}_{start_id:06d}",
                    "doc_name": doc_name,
                    "text": current_chunk.strip()
                })
                start_id += 1
                # 处理重叠：取当前块的后 OVERLAP 个字符作为下一个块的开始
                # 但为了保持句子完整性，这里简单处理，直接把当前句子作为新块的开始
                current_chunk = sentence
            else:
                # 单个句子过长（超过CHUNK_SIZE），强制切分
                # 这里可以做更细粒度的切分，目前简单截断
                while len(sentence) > CHUNK_SIZE:
                    chunks.append({
                        "chunk_id": f"{doc_name}_{start_id:06d}",
                        "doc_name": doc_name,
                        "text": sentence[:CHUNK_SIZE]
                    })
                    start_id += 1
                    sentence = sentence[CHUNK_SIZE:]
                current_chunk = sentence
    
    # 处理最后一个块
    if current_chunk:
        chunks.append({
            "chunk_id": f"{doc_name}_{start_id:06d}",
            "doc_name": doc_name,
            "text": current_chunk.strip()
        })
        start_id += 1
        
    return chunks, start_id

def main():
    if OUTPUT_FILE.exists():
        OUTPUT_FILE.unlink()

    files = list(DATA_DIR.rglob("*.*"))
    print(f"发现 {len(files)} 个文件，开始解析...")

    total_chunks = 0
    
    # 用于统计不同类型文件的数量
    file_stats = {"pdf": 0, "docx": 0, "xlsx": 0, "pptx": 0, "txt": 0, "fail": 0}

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f_out:
        for fp in tqdm(files, desc="Processing"):
            suffix = fp.suffix.lower()
            text = ""
            
            try:
                if suffix == ".pdf":
                    text = parse_pdf(fp)
                    file_stats["pdf"] += 1
                elif suffix in [".docx", ".doc"]:
                    text = parse_docx(fp)
                    file_stats["docx"] += 1
                elif suffix in [".xlsx", ".xls"]:
                    text = parse_excel(fp) # 这里的解析非常关键
                    file_stats["xlsx"] += 1
                elif suffix in [".pptx", ".ppt"]:
                    text = parse_ppt(fp)
                    file_stats["pptx"] += 1
                elif suffix in [".txt", ".md"]:
                    try:
                        with open(fp, 'r', encoding='utf-8') as f:
                            text = f.read()
                    except UnicodeDecodeError:
                        try:
                            with open(fp, 'r', encoding='gbk') as f:
                                text = f.read()
                        except:
                            pass
                    file_stats["txt"] += 1
                else:
                    continue # 跳过图片和其他文件
                
                # 执行分块
                clean_content = clean_text(text)
                if len(clean_content) < 10: # 跳过几乎没内容的文档
                    continue
                    
                chunks, _ = chunk_text(clean_content, fp.name, 0)
                
                # 写入文件
                for chunk in chunks:
                    f_out.write(json.dumps(chunk, ensure_ascii=False) + "\n")
                    total_chunks += 1
                    
            except Exception as e:
                print(f"\n处理文件 {fp.name} 失败: {str(e)}")
                file_stats["fail"] += 1

    print("\n" + "="*30)
    print(f"处理完成！")
    print(f"生成的 Chunks 总数: {total_chunks}")
    print(f"输出文件: {OUTPUT_FILE.absolute()}")
    print(f"文件统计: {file_stats}")
    print("="*30)

if __name__ == "__main__":
    main()