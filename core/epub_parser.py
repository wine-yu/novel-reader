"""EPUB 解析器。使用 zipfile + xml.etree，纯标准库。"""
import os
import zipfile
import xml.etree.ElementTree as ET
from . import utils

_NS = {
    "opf": "http://www.idpf.org/2007/opf",
    "dc": "http://purl.org/dc/elements/1.1/",
    "container": "urn:oasis:names:tc:opendocument:xmlns:container",
    "xhtml": "http://www.w3.org/1999/xhtml",
}


def _read_zip_member(zf, name):
    """读取 zip 内文件，容错大小写。"""
    names = zf.namelist()
    if name in names:
        return zf.read(name)
    lower_map = {n.lower(): n for n in names}
    if name.lower() in lower_map:
        return zf.read(lower_map[name.lower()])
    return None


def parse(file_path):
    """解析 EPUB，返回统一字典。"""
    result = {
        "title": os.path.splitext(os.path.basename(file_path))[0],
        "author": "",
        "content": "",
        "toc": [],
        "format": "epub",
    }
    try:
        with zipfile.ZipFile(file_path, "r") as zf:
            # 1. 读取 container.xml 找到 OPF 路径
            container_xml = _read_zip_member(zf, "META-INF/container.xml")
            opf_path = "content.opf"
            if container_xml:
                try:
                    root = ET.fromstring(container_xml)
                    rf = root.find(".//container:rootfile", _NS)
                    if rf is not None:
                        opf_path = rf.get("full-path", opf_path)
                except Exception:
                    pass

            # 2. 解析 OPF
            opf_data = _read_zip_member(zf, opf_path)
            if not opf_data:
                return result
            opf_dir = os.path.dirname(opf_path)
            try:
                opf_root = ET.fromstring(opf_data)
            except Exception:
                return result

            # 元数据
            title_el = opf_root.find(".//dc:title", _NS)
            if title_el is not None and title_el.text:
                result["title"] = title_el.text.strip()
            author_el = opf_root.find(".//dc:creator", _NS)
            if author_el is not None and author_el.text:
                result["author"] = author_el.text.strip()

            # manifest: id -> href
            manifest = {}
            for item in opf_root.findall(".//opf:manifest/opf:item", _NS):
                mid = item.get("id")
                href = item.get("href", "")
                media_type = item.get("media-type", "")
                if mid:
                    manifest[mid] = {"href": href, "media_type": media_type}

            # spine: 阅读顺序
            spine_ids = []
            for itemref in opf_root.findall(".//opf:spine/opf:itemref", _NS):
                idref = itemref.get("idref")
                if idref:
                    spine_ids.append(idref)

            # 3. 按 spine 顺序读取章节内容
            content_parts = []
            for sid in spine_ids:
                info = manifest.get(sid)
                if not info:
                    continue
                href = info["href"]
                full_href = os.path.join(opf_dir, href) if opf_dir else href
                data = _read_zip_member(zf, full_href)
                if not data:
                    continue
                try:
                    html_text = data.decode("utf-8", errors="replace")
                except Exception:
                    html_text = data.decode("latin-1", errors="replace")
                plain = utils.html_to_text(html_text)
                if plain:
                    content_parts.append(plain)

            result["content"] = "\n\n".join(content_parts)
            result["toc"] = utils.detect_toc(result["content"])
    except Exception:
        pass
    return result
