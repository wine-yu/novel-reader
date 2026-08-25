"""TXT 小说解析器。纯标准库。"""
import os
from . import utils


def parse(file_path):
    """
    解析 TXT 文件，返回统一字典：
    {
        "title": str,
        "author": str,
        "content": str,        # 全文纯文本
        "toc": [{"level","title","offset"}, ...],
        "format": "txt",
    }
    """
    with open(file_path, "rb") as f:
        raw = f.read()
    enc = utils.detect_encoding(raw)
    text = raw.decode(enc, errors="replace")
    text = utils.clean_text(text)

    title = os.path.splitext(os.path.basename(file_path))[0]
    # 尝试从首行提取标题
    first_lines = text.split("\n", 5)
    for line in first_lines:
        line = line.strip()
        if line and len(line) < 50 and not line.startswith("第"):
            title = line
            break

    toc = utils.detect_toc(text)
    return {
        "title": title,
        "author": "",
        "content": text,
        "toc": toc,
        "format": "txt",
    }
