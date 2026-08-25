"""
TXT → EPUB 转换器。
生成符合规范的 mimetype、container.xml、OPF、NCX（支持分卷层级）、章节 HTML。
纯标准库（zipfile）。
"""
import os
import uuid
import zipfile
from . import utils

_CONTAINER_XML = '''<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles>
    <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>
  </rootfiles>
</container>'''


def _split_chapters(text):
    """按目录条目切分章节，支持分卷。返回 [(title, content, level), ...]。"""
    toc = utils.detect_toc(text)
    if not toc:
        return [("正文", text, 1)]
    chapters = []
    for i, entry in enumerate(toc):
        start = entry["offset"]
        end = toc[i + 1]["offset"] if i + 1 < len(toc) else len(text)
        chap_text = text[start:end].strip()
        if chap_text:
            chapters.append((entry["title"], chap_text, entry["level"]))
    if not chapters:
        chapters.append(("正文", text, 1))
    return chapters


def _escape_xml(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def convert(txt_path, output_path=None, title=None, author=""):
    """
    将 TXT 转为 EPUB，支持分卷目录。
    返回生成的 EPUB 路径。
    """
    with open(txt_path, "rb") as f:
        raw = f.read()
    enc = utils.detect_encoding(raw)
    text = raw.decode(enc, errors="replace")
    text = utils.clean_text(text)

    if not title:
        title = os.path.splitext(os.path.basename(txt_path))[0]
    if output_path is None:
        output_path = os.path.splitext(txt_path)[0] + ".epub"

    chapters = _split_chapters(text)
    book_id = str(uuid.uuid4())

    # 构建 OPF
    manifest_items = []
    spine_items = []
    for i, (chap_title, _, _) in enumerate(chapters):
        cid = f"chap{i}"
        href = f"chapter{i}.xhtml"
        manifest_items.append(
            f'    <item id="{cid}" href="{href}" media-type="application/xhtml+xml"/>'
        )
        spine_items.append(f'    <itemref idref="{cid}"/>')
    manifest_items.append(
        '    <item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>'
    )

    opf = f'''<?xml version="1.0" encoding="UTF-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="2.0" unique-identifier="BookId">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:opf="http://www.idpf.org/2007/opf">
    <dc:title>{_escape_xml(title)}</dc:title>
    <dc:creator opf:role="aut">{_escape_xml(author)}</dc:creator>
    <dc:identifier id="BookId" opf:scheme="UUID">urn:uuid:{book_id}</dc:identifier>
    <dc:language>zh</dc:language>
  </metadata>
  <manifest>
{chr(10).join(manifest_items)}
  </manifest>
  <spine toc="ncx">
{chr(10).join(spine_items)}
  </spine>
</package>'''

    # 构建 NCX（支持分卷层级：卷为父 navPoint，章为子 navPoint）
    nav_points = []
    play_order = 1
    current_volume = None
    volume_children = []
    for i, (chap_title, _, level) in enumerate(chapters):
        if level == 0:
            # 新卷：先关闭上一个卷
            if current_volume is not None:
                nav_points.append(current_volume + "\n" + "\n".join(volume_children) + "\n    </navPoint>")
            current_volume = (
                f'    <navPoint id="navPoint-{i}" playOrder="{play_order}">\n'
                f'      <navLabel><text>{_escape_xml(chap_title)}</text></navLabel>\n'
                f'      <content src="chapter{i}.xhtml"/>'
            )
            volume_children = []
            play_order += 1
        else:
            child = (
                f'      <navPoint id="navPoint-{i}" playOrder="{play_order}">\n'
                f'        <navLabel><text>{_escape_xml(chap_title)}</text></navLabel>\n'
                f'        <content src="chapter{i}.xhtml"/>\n'
                f'      </navPoint>'
            )
            play_order += 1
            if current_volume is not None:
                volume_children.append(child)
            else:
                nav_points.append(child)
    # 关闭最后一个卷
    if current_volume is not None:
        nav_points.append(current_volume + "\n" + "\n".join(volume_children) + "\n    </navPoint>")

    has_volumes = any(lvl == 0 for _, _, lvl in chapters)
    ncx = f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE ncx PUBLIC "-//NISO//DTD ncx 2005-1//EN"
  "http://www.daisy.org/z3986/2005/ncx-2005-1.dtd">
<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">
  <head>
    <meta name="dtb:uid" content="urn:uuid:{book_id}"/>
    <meta name="dtb:depth" content="{2 if has_volumes else 1}"/>
    <meta name="dtb:totalPageCount" content="0"/>
    <meta name="dtb:maxPageNumber" content="0"/>
  </head>
  <docTitle><text>{_escape_xml(title)}</text></docTitle>
  <navMap>
{chr(10).join(nav_points)}
  </navMap>
</ncx>'''

    # 写入 EPUB（mimetype 必须第一个且不压缩）
    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        zf.writestr("META-INF/container.xml", _CONTAINER_XML)
        zf.writestr("OEBPS/content.opf", opf)
        zf.writestr("OEBPS/toc.ncx", ncx)
        for i, (chap_title, chap_text, _) in enumerate(chapters):
            paragraphs = chap_text.split("\n")
            body = "\n".join(
                f'      <p>{_escape_xml(p.strip())}</p>' for p in paragraphs if p.strip()
            )
            xhtml = f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.1//EN"
  "http://www.w3.org/TR/xhtml11/DTD/xhtml11.dtd">
<html xmlns="http://www.w3.org/1999/xhtml">
<head><title>{_escape_xml(chap_title)}</title></head>
<body>
    <h2>{_escape_xml(chap_title)}</h2>
{body}
</body>
</html>'''
            zf.writestr(f"OEBPS/chapter{i}.xhtml", xhtml)

    return output_path
