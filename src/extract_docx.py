"""
作业文档解析器 — 提取 .docx 中的全部文本和嵌入图片。

用法:
    python src/extract_docx.py <input.docx> [-o output.json] [--image-dir temp/]

输出 JSON 结构:
{
    "filename": "作业.docx",
    "text": "完整文本，保留段落和表格结构...",
    "images": [
        {"path": "temp/img_001.png", "description": "图在段落3之后"},
        ...
    ],
    "paragraph_count": 42,
    "table_count": 3
}
"""

import argparse
import json
import os
import sys
import zipfile
from pathlib import Path
from typing import Any

from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from PIL import Image


def extract_text(doc: Document) -> tuple[str, list[str]]:
    """
    遍历所有段落和表格，提取纯文本。
    返回 (完整文本, 段落文本列表) 以便后续定位图片位置。
    """
    texts: list[str] = []

    for para in doc.paragraphs:
        t = para.text.strip()
        if t:
            texts.append(t)

    return "\n".join(texts), texts


def extract_images_from_docx(filepath: str, image_dir: str) -> list[dict[str, Any]]:
    """
    从 .docx ZIP 包中提取所有嵌入图片，保存到 image_dir。

    策略：
    1. 解析 document.xml 找到所有图片引用（r:embed → 关系 ID）
    2. 通过 rels 找到对应图片文件
    3. 从 ZIP 中解压图片到 image_dir

    返回图片信息列表。
    """
    images: list[dict[str, Any]] = []
    os.makedirs(image_dir, exist_ok=True)

    doc = Document(filepath)

    # 获取文档部分的包
    document_part = doc.part
    package = document_part.package

    # 遍历所有段落，寻找图片
    for i, para in enumerate(doc.paragraphs):
        for run in para.runs:
            # 检查 run 中是否有图片
            if run._element.findall('.//{http://schemas.openxmlformats.org/drawingml/2006/picture}pic'):
                # 有图片 — 从 run 的 XML 中提取关系 ID
                blips = run._element.findall('.//{http://schemas.openxmlformats.org/drawingml/2006/main}blip')
                for blip in blips:
                    embed = blip.get(
                        '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed'
                    )
                    if embed:
                        try:
                            image_part = document_part.related_parts[embed]
                            image_bytes = image_part.blob
                            ext = image_part.partname.split('.')[-1]
                            if ext not in ('png', 'jpg', 'jpeg', 'gif', 'bmp', 'tiff', 'tif', 'webp'):
                                ext = 'png'

                            img_name = f"img_{len(images):03d}.{ext}"
                            img_path = os.path.join(image_dir, img_name)

                            with open(img_path, 'wb') as f:
                                f.write(image_bytes)

                            # 尝试获取图片尺寸
                            try:
                                img = Image.open(img_path)
                                w, h = img.size
                            except Exception:
                                w, h = 0, 0

                            images.append({
                                "path": os.path.abspath(img_path),
                                "filename": img_name,
                                "near_paragraph": i,
                                "width": w,
                                "height": h,
                            })
                        except KeyError:
                            continue

    return images


def extract_tables(doc: Document) -> list[list[list[str]]]:
    """
    提取所有表格内容，保留表格结构。
    返回二维字符串数组列表。
    """
    tables: list[list[list[str]]] = []

    for table in doc.tables:
        rows: list[list[str]] = []
        for row in table.rows:
            cells = [cell.text.strip().replace('\n', ' ') for cell in row.cells]
            rows.append(cells)
        tables.append(rows)

    return tables


def format_tables_as_text(tables: list[list[list[str]]]) -> str:
    """将表格转为 Markdown 风格的文本。"""
    parts: list[str] = []

    for ti, table in enumerate(tables):
        parts.append(f"\n[表格 {ti + 1}]")
        for row in table:
            parts.append(" | ".join(row))
        parts.append("")

    return "\n".join(parts)


def extract_docx(
    filepath: str,
    image_dir: str = "temp",
    output_json: str | None = None,
) -> dict[str, Any]:
    """
    主函数：提取 docx 的文本和图片，返回结构化数据。
    """
    filepath = os.path.abspath(filepath)

    if not os.path.exists(filepath):
        raise FileNotFoundError(f"文件不存在: {filepath}")

    doc = Document(filepath)

    # 提取文本
    text, paragraphs = extract_text(doc)

    # 提取表格
    tables = extract_tables(doc)
    table_text = format_tables_as_text(tables)
    if table_text.strip():
        text = text + "\n" + table_text

    # 提取图片
    images = extract_images_from_docx(filepath, image_dir)

    result = {
        "filename": os.path.basename(filepath),
        "text": text,
        "images": images,
        "paragraph_count": len(paragraphs),
        "table_count": len(tables),
    }

    if output_json:
        output_json = os.path.abspath(output_json)
        os.makedirs(os.path.dirname(output_json), exist_ok=True)
        with open(output_json, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print(f"[OK] 已输出: {output_json}", file=sys.stderr)
        if images:
            print(
                f"[OK] 已提取 {len(images)} 张图片到: {image_dir}",
                file=sys.stderr,
            )

    return result


def main() -> None:
    parser = argparse.ArgumentParser(
        description="从 .docx 提取文本和图片，输出 JSON"
    )
    parser.add_argument("input", help="输入 .docx 文件路径")
    parser.add_argument("-o", "--output", help="输出 JSON 路径")
    parser.add_argument(
        "--image-dir",
        default="temp",
        help="图片提取目录 (默认: temp)",
    )

    args = parser.parse_args()

    try:
        result = extract_docx(
            args.input,
            image_dir=args.image_dir,
            output_json=args.output,
        )

        if not args.output:
            # 没有指定输出文件，直接打印文本
            print(result["text"])
            if result["images"]:
                print(
                    f"\n[图片 {len(result['images'])} 张已提取到: {args.image_dir}]",
                    file=sys.stderr,
                )

    except FileNotFoundError as e:
        print(f"错误: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"解析失败: {e}", file=sys.stderr)
        raise


if __name__ == "__main__":
    main()
