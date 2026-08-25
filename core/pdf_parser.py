"""PDF 解析器（可选依赖 PyPDF2）。纯标准库回退仅提取可读文本。"""
import os
from . import utils


def parse(file_path):
    """解析 PDF，返回统一字典。优先 PyPDF2，失败返回空内容。"""
    result = {
        "title": os.path.splitext(os.path.basename(file_path))[0],
        "author": "",
        "content": "",
        "toc": [],
        "format": "pdf",
    }
    try:
        import PyPDF2
        with open(file_path, "rb") as f:
            reader = PyPDF2.PdfReader(f)
            if reader.metadata:
                if reader.metadata.title:
                    result["title"] = str(reader.metadata.title)
                if reader.metadata.author:
                    result["author"] = str(reader.metadata.author)
            pages_text = []
            for page in reader.pages:
                try:
                    t = page.extract_text()
                    if t:
                        pages_text.append(t)
                except Exception:
                    continue
            result["content"] = utils.clean_text("\n\n".join(pages_text))
            result["toc"] = utils.detect_toc(result["content"])
    except ImportError:
        result["content"] = "[PDF 支持需要安装 PyPDF2: pip install PyPDF2]"
    except Exception as e:
        result["content"] = f"[PDF 解析失败: {e}]"
    return result
