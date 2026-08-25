"""
小说阅读器核心包。
统一入口 load_book(file_path) -> dict
支持格式：TXT, EPUB, MOBI/AZW/PRC, PDF(可选), ZIP(自动提取), Markdown, HTML
"""
import os
from . import utils

__version__ = "1.2.0"
__all__ = ["load_book", "utils"]


def load_book(file_path):
    """
    统一加载入口。根据扩展名自动选择解析器。
    返回字典：{title, author, content, toc, format}
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"文件不存在: {file_path}")

    ext = os.path.splitext(file_path)[1].lower()

    if ext == ".txt":
        from . import txt_parser
        return txt_parser.parse(file_path)
    elif ext == ".epub":
        from . import epub_parser
        return epub_parser.parse(file_path)
    elif ext in (".mobi", ".azw", ".azw3", ".prc"):
        from . import mobi_parser
        return mobi_parser.parse(file_path)
    elif ext == ".pdf":
        from . import pdf_parser
        return pdf_parser.parse(file_path)
    elif ext == ".zip":
        return _parse_zip(file_path)
    elif ext in (".md", ".markdown"):
        return _parse_markdown(file_path)
    elif ext in (".html", ".htm", ".xhtml"):
        return _parse_html(file_path)
    else:
        # 尝试按 TXT 处理
        from . import txt_parser
        return txt_parser.parse(file_path)


def _parse_zip(file_path):
    """ZIP：自动提取内部文本文件（TXT/HTML/MD）。"""
    import zipfile
    result = {
        "title": os.path.splitext(os.path.basename(file_path))[0],
        "author": "",
        "content": "",
        "toc": [],
        "format": "zip",
    }
    try:
        with zipfile.ZipFile(file_path, "r") as zf:
            text_files = [n for n in zf.namelist()
                          if n.lower().endswith((".txt", ".html", ".htm", ".md", ".xhtml"))]
            parts = []
            for name in text_files:
                data = zf.read(name)
                enc = utils.detect_encoding(data[:4096])
                text = data.decode(enc, errors="replace")
                if name.lower().endswith((".html", ".htm", ".xhtml")):
                    text = utils.html_to_text(text)
                parts.append(text)
            result["content"] = utils.clean_text("\n\n".join(parts))
            result["toc"] = utils.detect_toc(result["content"])
    except Exception as e:
        result["content"] = f"[ZIP 解析失败: {e}]"
    return result


def _parse_markdown(file_path):
    """Markdown：提取纯文本，标题作为目录。"""
    with open(file_path, "rb") as f:
        raw = f.read()
    enc = utils.detect_encoding(raw)
    text = raw.decode(enc, errors="replace")
    # 简单去除 Markdown 标记
    import re
    plain = re.sub(r"^#{1,6}\s+", "", text, flags=re.MULTILINE)
    plain = re.sub(r"\*\*(.+?)\*\*", r"\1", plain)
    plain = re.sub(r"\*(.+?)\*", r"\1", plain)
    plain = re.sub(r"`(.+?)`", r"\1", plain)
    plain = utils.clean_text(plain)
    return {
        "title": os.path.splitext(os.path.basename(file_path))[0],
        "author": "",
        "content": plain,
        "toc": utils.detect_toc(plain),
        "format": "markdown",
    }


def _parse_html(file_path):
    """HTML 文件：提取纯文本。"""
    with open(file_path, "rb") as f:
        raw = f.read()
    enc = utils.detect_encoding(raw)
    html_content = raw.decode(enc, errors="replace")
    plain = utils.html_to_text(html_content)
    return {
        "title": os.path.splitext(os.path.basename(file_path))[0],
        "author": "",
        "content": plain,
        "toc": utils.detect_toc(plain),
        "format": "html",
    }
