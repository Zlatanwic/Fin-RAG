import json
import re
from pathlib import Path

import pandas as pd
from tqdm import tqdm

from config import settings

try:
    import docx
    import pdfplumber
    from pptx import Presentation
except ImportError as exc:
    print(
        "缺少依赖，请先安装: pip install pdfplumber python-docx python-pptx pandas openpyxl"
    )
    raise SystemExit(1) from exc

DATA_DIR = settings.data_dir
OUTPUT_FILE = settings.chunks_file
CHUNK_SIZE = settings.chunk_size
OVERLAP = settings.chunk_overlap


def clean_text(text: str) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def build_document_key(filepath: Path, base_dir: Path | None = None) -> str:
    root = base_dir or DATA_DIR
    relative = filepath.relative_to(root).with_suffix("").as_posix()
    return relative.replace("/", "__").replace(" ", "_")


def parse_pdf(filepath: Path) -> str:
    text_content: list[str] = []
    try:
        with pdfplumber.open(filepath) as pdf:
            for page_index, page in enumerate(pdf.pages, start=1):
                page_text = page.extract_text()
                if page_text:
                    text_content.append(f"[第{page_index}页]\n{page_text}")

                for table in page.extract_tables():
                    valid_rows = [row for row in table if row and any(row)]
                    if not valid_rows:
                        continue
                    header = valid_rows[0]
                    for row in valid_rows[1:]:
                        row_str = " | ".join(
                            f"{key}: {value}"
                            for key, value in zip(header, row)
                            if key and value
                        )
                        if row_str:
                            text_content.append(f"[表格数据] {row_str}")
    except Exception as exc:
        print(f"PDF 解析失败 {filepath.name}: {exc}")
    return "\n\n".join(text_content)


def parse_docx(filepath: Path) -> str:
    text_content: list[str] = []
    try:
        document = docx.Document(filepath)
        for para in document.paragraphs:
            text = para.text.strip()
            if text:
                text_content.append(text)

        for table in document.tables:
            rows: list[str] = []
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if cells:
                    rows.append(" | ".join(cells))
            if rows:
                text_content.append("\n".join(rows))
    except Exception as exc:
        print(f"Word 解析失败 {filepath.name}: {exc}")
    return "\n\n".join(text_content)


def parse_excel(filepath: Path) -> str:
    text_content: list[str] = []
    try:
        workbook = pd.ExcelFile(filepath)
        for sheet_name in workbook.sheet_names:
            dataframe = pd.read_excel(workbook, sheet_name=sheet_name).fillna("")
            columns = dataframe.columns.tolist()
            text_content.append(f"--- 工作表 {sheet_name} ---")
            for _, row in dataframe.iterrows():
                row_items = [
                    f"{column}: {str(row[column]).strip()}"
                    for column in columns
                    if str(row[column]).strip()
                ]
                if row_items:
                    text_content.append("；".join(row_items))
    except Exception as exc:
        print(f"Excel 解析失败 {filepath.name}: {exc}")
    return "\n".join(text_content)


def parse_ppt(filepath: Path) -> str:
    text_content: list[str] = []
    try:
        presentation = Presentation(filepath)
        for slide_index, slide in enumerate(presentation.slides, start=1):
            slide_texts: list[str] = []
            for shape in slide.shapes:
                if hasattr(shape, "text"):
                    text = clean_text(shape.text)
                    if text:
                        slide_texts.append(text)
            if slide_texts:
                text_content.append(f"[PPT 第{slide_index}页] {' '.join(slide_texts)}")
    except Exception as exc:
        print(f"PPT 解析失败 {filepath.name}: {exc}")
    return "\n\n".join(text_content)


def chunk_text(text: str, doc_name: str, chunk_prefix: str, start_id: int) -> tuple[list[dict[str, str]], int]:
    chunks: list[dict[str, str]] = []
    if not text:
        return chunks, start_id

    sentences = [segment for segment in re.split(r"(?<=[。！？；])", text) if segment]
    current_chunk = ""

    for sentence in sentences:
        candidate = f"{current_chunk}{sentence}"
        if len(candidate) <= CHUNK_SIZE:
            current_chunk = candidate
            continue

        if current_chunk:
            chunks.append(
                {
                    "chunk_id": f"{chunk_prefix}__{start_id:06d}",
                    "doc_name": doc_name,
                    "text": current_chunk.strip(),
                }
            )
            start_id += 1
            overlap_text = current_chunk[-OVERLAP:] if OVERLAP > 0 else ""
            current_chunk = f"{overlap_text}{sentence}"
        else:
            while len(sentence) > CHUNK_SIZE:
                chunks.append(
                    {
                        "chunk_id": f"{chunk_prefix}__{start_id:06d}",
                        "doc_name": doc_name,
                        "text": sentence[:CHUNK_SIZE].strip(),
                    }
                )
                start_id += 1
                sentence = sentence[max(CHUNK_SIZE - OVERLAP, 1) :]
            current_chunk = sentence

    if current_chunk.strip():
        chunks.append(
            {
                "chunk_id": f"{chunk_prefix}__{start_id:06d}",
                "doc_name": doc_name,
                "text": current_chunk.strip(),
            }
        )
        start_id += 1

    return chunks, start_id


def parse_file(filepath: Path) -> str:
    suffix = filepath.suffix.lower()
    if suffix == ".pdf":
        return parse_pdf(filepath)
    if suffix in {".docx", ".doc"}:
        return parse_docx(filepath)
    if suffix in {".xlsx", ".xls"}:
        return parse_excel(filepath)
    if suffix in {".pptx", ".ppt"}:
        return parse_ppt(filepath)
    if suffix in {".txt", ".md"}:
        for encoding in ("utf-8", "gbk"):
            try:
                return filepath.read_text(encoding=encoding)
            except UnicodeDecodeError:
                continue
        return ""
    return ""


def main() -> None:
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    if OUTPUT_FILE.exists():
        OUTPUT_FILE.unlink()

    files = [path for path in DATA_DIR.rglob("*.*") if path.is_file()]
    print(f"发现 {len(files)} 个文件，开始解析...")

    total_chunks = 0
    file_stats = {"pdf": 0, "docx": 0, "xlsx": 0, "pptx": 0, "txt": 0, "fail": 0}

    with OUTPUT_FILE.open("w", encoding="utf-8") as output:
        for filepath in tqdm(files, desc="Processing"):
            suffix = filepath.suffix.lower()
            try:
                text = parse_file(filepath)
                if suffix == ".pdf":
                    file_stats["pdf"] += 1
                elif suffix in {".docx", ".doc"}:
                    file_stats["docx"] += 1
                elif suffix in {".xlsx", ".xls"}:
                    file_stats["xlsx"] += 1
                elif suffix in {".pptx", ".ppt"}:
                    file_stats["pptx"] += 1
                elif suffix in {".txt", ".md"}:
                    file_stats["txt"] += 1
                else:
                    continue

                clean_content = clean_text(text)
                if len(clean_content) < 10:
                    continue

                chunk_prefix = build_document_key(filepath)
                chunks, _ = chunk_text(clean_content, filepath.name, chunk_prefix, 0)
                doc_path = filepath.relative_to(DATA_DIR).as_posix()
                for chunk in chunks:
                    chunk["doc_path"] = doc_path
                    output.write(json.dumps(chunk, ensure_ascii=False) + "\n")
                    total_chunks += 1
            except Exception as exc:
                print(f"处理文件 {filepath.name} 失败: {exc}")
                file_stats["fail"] += 1

    print("=" * 30)
    print("处理完成")
    print(f"Chunks 总数: {total_chunks}")
    print(f"输出文件: {OUTPUT_FILE.resolve()}")
    print(f"文件统计: {file_stats}")
    print("=" * 30)


if __name__ == "__main__":
    main()
