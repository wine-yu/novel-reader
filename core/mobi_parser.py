"""
MOBI / AZW / PRC 解析器。
实现 PalmDOC 解压算法，纯标准库（struct + zlib）。
修复 dist==0 越界问题，检测 HV 压缩并提示。
"""
import os
import struct
import zlib
from . import utils

# PalmDOC 压缩类型
PDB_NO_COMPRESSION = 1
PDB_PALMDOC = 2
PDB_HUFF = 17480  # "HUFF" / Mobipocket HuffDic


def _read_pdb_header(data):
    """读取 PDB 头，返回记录偏移列表。"""
    if len(data) < 78:
        return [], b""
    name = data[0:32].split(b"\x00")[0].decode("latin-1", errors="replace")
    num_records = struct.unpack(">H", data[76:78])[0]
    offsets = []
    pos = 78
    for i in range(num_records):
        if pos + 8 > len(data):
            break
        offset = struct.unpack(">I", data[pos:pos + 4])[0]
        offsets.append(offset)
        pos += 8
    return offsets, name


def _palmpress_decompress(data):
    """
    PalmDOC / PalmPress 解压算法。
    修复 dist==0 越界：当 dist==0 时跳过复制，避免索引错误。
    """
    if not data:
        return b""
    out = bytearray()
    i = 0
    n = len(data)
    while i < n:
        c = data[i]
        if c >= 0x01 and c <= 0x08:
            # 字面量：接下来 c 个字节直接复制
            for j in range(c):
                if i + 1 + j < n:
                    out.append(data[i + 1 + j])
            i += 1 + c
        elif c < 0x80:
            # 空格 + 字符
            out.append(0x20)
            out.append(c)
            i += 1
        elif c >= 0x80 and c <= 0xBF:
            # LZ77 回溯引用
            if i + 1 >= n:
                i += 1
                continue
            combined = (c << 8) | data[i + 1]
            length = (combined & 0x0007) + 3
            dist = (combined >> 3) & 0x07FF
            # 修复 dist==0 越界：dist 为 0 时无有效回溯，跳过
            if dist == 0 or dist > len(out):
                i += 2
                continue
            start = len(out) - dist
            for j in range(length):
                if start + j < len(out):
                    out.append(out[start + j])
            i += 2
        elif c >= 0xC0 and c <= 0xFF:
            # 高位字节：0x80 XOR c
            out.append(0x80 ^ c)
            i += 1
        else:
            out.append(c)
            i += 1
    return bytes(out)


def _extract_text_from_record(record_data, compression):
    """根据压缩类型解压单条记录。"""
    if compression == PDB_NO_COMPRESSION:
        return record_data
    if compression == PDB_PALMDOC:
        return _palmpress_decompress(record_data)
    if compression == PDB_HUFF:
        # HuffDic 压缩（HV 压缩），复杂且罕见，返回提示
        return "[HV/HuffDic 压缩格式，暂不支持解压，请转换为 EPUB 后阅读]".encode("utf-8")
    # 默认尝试 PalmDOC
    try:
        return _palmpress_decompress(record_data)
    except Exception:
        return record_data


def parse(file_path):
    """解析 MOBI/AZW/PRC，返回统一字典。"""
    result = {
        "title": os.path.splitext(os.path.basename(file_path))[0],
        "author": "",
        "content": "",
        "toc": [],
        "format": "mobi",
    }
    try:
        with open(file_path, "rb") as f:
            data = f.read()
        offsets, pdb_name = _read_pdb_header(data)
        if not offsets:
            return result
        if pdb_name:
            result["title"] = pdb_name

        # 第一条记录是 PalmDOC 头
        first_off = offsets[0]
        next_off = offsets[1] if len(offsets) > 1 else len(data)
        palmdoc_header = data[first_off:next_off]
        compression = PDB_PALMDOC
        if len(palmdoc_header) >= 2:
            compression = struct.unpack(">H", palmdoc_header[0:2])[0]

        # 读取正文记录（从第 2 条开始，直到遇到资源记录）
        text_parts = []
        for idx in range(1, len(offsets)):
            start = offsets[idx]
            end = offsets[idx + 1] if idx + 1 < len(offsets) else len(data)
            record = data[start:end]
            # MOBI 正文记录通常以 0x00 或可解压数据开头；
            # 遇到图像/资源记录（以 FLIS/FDST/BOUNDARY 等标识）时停止
            if record[:4] in (b"FLIS", b"FDST", b"BOUN", b"AUDI", b"VIDE"):
                break
            decompressed = _extract_text_from_record(record, compression)
            if decompressed:
                text_parts.append(decompressed)

        raw_text = b"".join(text_parts)
        # MOBI 文本可能含 HTML 标签和 \n 换行
        enc = utils.detect_encoding(raw_text[:4096])
        try:
            text = raw_text.decode(enc, errors="replace")
        except Exception:
            text = raw_text.decode("latin-1", errors="replace")
        # 去除 MOBI 特有标签
        text = text.replace("<mbp:pagebreak/>", "\n").replace("<mbp:pagebreak />", "\n")
        plain = utils.html_to_text(text)
        result["content"] = utils.clean_text(plain)
        result["toc"] = utils.detect_toc(result["content"])
    except Exception as e:
        result["content"] = f"[解析失败: {e}]"
    return result
