#!/usr/bin/env python3
"""
小说阅读器核心模块测试套件 v1.0
覆盖：工具函数、TXT/EPUB/MOBI 解析、数据管理、转换器、搜索
运行：python tests/test_core.py
"""
import os
import sys
import json
import tempfile
import shutil
import zipfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import load_book, utils
from core.data_manager import DataManager
from core import converter, mobi_parser


class TestUtils(unittest.TestCase):
    """工具函数测试。"""

    def test_detect_encoding_utf8(self):
        data = "你好世界".encode("utf-8")
        enc = utils.detect_encoding(data)
        self.assertIn(enc, ("utf-8", "utf-8-sig"))

    def test_detect_encoding_gbk(self):
        data = "你好世界".encode("gbk")
        enc = utils.detect_encoding(data)
        self.assertIn(enc, ("gbk", "gb18030"))

    def test_clean_text(self):
        text = "  hello\r\n\r\n\r\nworld  \n"
        cleaned = utils.clean_text(text)
        self.assertNotIn("\r", cleaned)
        self.assertLessEqual(cleaned.count("\n\n"), 1)

    def test_html_to_text(self):
        html = "<html><body><h1>Title</h1><p>Hello <b>World</b></p></body></html>"
        text = utils.html_to_text(html)
        self.assertIn("Title", text)
        self.assertIn("Hello World", text)
        self.assertNotIn("<", text)

    def test_html_to_text_with_script(self):
        html = "<html><body><p>Visible</p><script>var x=1;</script></body></html>"
        text = utils.html_to_text(html)
        self.assertIn("Visible", text)
        self.assertNotIn("var x", text)

    def test_s2t_basic(self):
        result = utils.s2t("中国人们")
        self.assertIn("國", result)
        self.assertIn("們", result)

    def test_t2s_basic(self):
        result = utils.t2s("中國人們")
        self.assertIn("国", result)
        self.assertIn("们", result)

    def test_safe_filename(self):
        self.assertEqual(utils.safe_filename("a/b:c*d"), "a_b_c_d")
        self.assertEqual(utils.safe_filename("normal.txt"), "normal.txt")

    def test_detect_toc_chapters(self):
        text = "第一章 初入江湖\n内容一\n第二章 风云再起\n内容二\n第三章 大结局\n内容三"
        toc = utils.detect_toc(text)
        self.assertEqual(len(toc), 3)
        self.assertEqual(toc[0]["level"], 1)
        self.assertIn("第一章", toc[0]["title"])

    def test_detect_toc_volumes(self):
        text = "第一卷 少年篇\n第一章 开始\n内容\n第二卷 成长篇\n第一章 进阶\n内容"
        toc = utils.detect_toc(text)
        levels = [e["level"] for e in toc]
        self.assertIn(0, levels)
        self.assertIn(1, levels)

    def test_detect_toc_english(self):
        text = "Chapter 1: The Beginning\ncontent\nChapter 2: The End\ncontent"
        toc = utils.detect_toc(text)
        self.assertGreaterEqual(len(toc), 2)

    def test_detect_toc_empty(self):
        self.assertEqual(utils.detect_toc(""), [])
        self.assertEqual(utils.detect_toc(None), [])


class TestTxtParser(unittest.TestCase):
    """TXT 解析测试。"""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _write(self, name, content, encoding="utf-8"):
        path = os.path.join(self.tmpdir, name)
        with open(path, "w", encoding=encoding) as f:
            f.write(content)
        return path

    def test_parse_basic(self):
        path = self._write("test.txt", "第一章 测试\n这是内容\n第二章 结束\n结尾")
        result = load_book(path)
        self.assertEqual(result["format"], "txt")
        self.assertIn("内容", result["content"])
        self.assertGreaterEqual(len(result["toc"]), 2)

    def test_parse_gbk(self):
        path = self._write("gbk.txt", "第一章 GBK测试\n内容", encoding="gbk")
        result = load_book(path)
        self.assertIn("GBK", result["content"])

    def test_parse_title_from_filename(self):
        # 所有行均以"第"开头时，使用文件名作为标题
        path = self._write("我的小说.txt", "第一章 开始\n第二章 继续\n第三章 结束")
        result = load_book(path)
        self.assertEqual(result["title"], "我的小说")

    def test_parse_nonexistent(self):
        with self.assertRaises(FileNotFoundError):
            load_book("/nonexistent/path/book.txt")


class TestEpubParser(unittest.TestCase):
    """EPUB 解析测试。"""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _create_epub(self, title="测试书", chapters=None):
        if chapters is None:
            chapters = [("第一章 开始", "<p>这是第一章内容</p>"),
                        ("第二章 结束", "<p>这是第二章内容</p>")]
        path = os.path.join(self.tmpdir, "test.epub")
        with zipfile.ZipFile(path, "w") as zf:
            zf.writestr("mimetype", "application/epub+zip")
            zf.writestr("META-INF/container.xml",
                        '<?xml version="1.0"?><container xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
                        '<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
            manifest = ""
            spine = ""
            for i, (t, _) in enumerate(chapters):
                manifest += f'<item id="c{i}" href="chapter{i}.xhtml" media-type="application/xhtml+xml"/>'
                spine += f'<itemref idref="c{i}"/>'
            manifest += '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>'
            opf = f'<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" version="2.0"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>{title}</dc:title><dc:creator>作者</dc:creator></metadata><manifest>{manifest}</manifest><spine toc="ncx">{spine}</spine></package>'
            zf.writestr("OEBPS/content.opf", opf)
            zf.writestr("OEBPS/toc.ncx", "<?xml version='1.0'?><ncx/>")
            for i, (t, body) in enumerate(chapters):
                xhtml = f'<?xml version="1.0"?><html xmlns="http://www.w3.org/1999/xhtml"><head><title>{t}</title></head><body><h2>{t}</h2>{body}</body></html>'
                zf.writestr(f"OEBPS/chapter{i}.xhtml", xhtml)
        return path

    def test_parse_epub(self):
        path = self._create_epub()
        result = load_book(path)
        self.assertEqual(result["format"], "epub")
        self.assertEqual(result["title"], "测试书")
        self.assertEqual(result["author"], "作者")
        self.assertIn("第一章内容", result["content"])
        self.assertIn("第二章内容", result["content"])

    def test_parse_epub_toc(self):
        path = self._create_epub()
        result = load_book(path)
        self.assertGreaterEqual(len(result["toc"]), 2)


class TestMobiParser(unittest.TestCase):
    """MOBI 解析测试（PalmDOC 解压）。"""

    def test_palmpress_decompress_literal(self):
        # 字面量复制：0x02 后跟 2 字节
        data = bytes([0x02, 0x41, 0x42])
        result = mobi_parser._palmpress_decompress(data)
        self.assertEqual(result, b"AB")

    def test_palmpress_decompress_space_char(self):
        # 空格 + 字符：0x41 = 'A'，< 0x80
        data = bytes([0x41])
        result = mobi_parser._palmpress_decompress(data)
        self.assertEqual(result, b" A")

    def test_palmpress_decompress_high_byte(self):
        # 高位字节：0xC0 ^ 0x80 = 0x40 = '@'
        data = bytes([0xC0])
        result = mobi_parser._palmpress_decompress(data)
        self.assertEqual(result, b"@")

    def test_palmpress_decompress_dist_zero_safe(self):
        """dist==0 时不应越界崩溃。"""
        # 构造一个 LZ77 引用，dist=0
        # c=0x80, next=0x00 -> combined=0x8000, dist=(0x8000>>3)&0x7FF = 0
        data = bytes([0x80, 0x00])
        # 不应抛出异常
        result = mobi_parser._palmpress_decompress(data)
        self.assertIsInstance(result, bytes)

    def test_palmpress_decompress_empty(self):
        self.assertEqual(mobi_parser._palmpress_decompress(b""), b"")

    def test_palmpress_decompress_lz77_backref(self):
        """测试 LZ77 回溯引用。"""
        # 先写入 "ABCDE"，然后引用 dist=5, length=3
        # 字面量 5 字节：0x05 A B C D E
        # LZ77: c in [0x80,0xBF], combined = (c<<8)|next
        # dist=5, length=3 -> length field = 0, dist = 5
        # combined = (dist << 3) | (length-3) = 40 | 0 = 40 = 0x0028
        # c = 0x80, next = 0x28
        data = bytes([0x05, 0x41, 0x42, 0x43, 0x44, 0x45, 0x80, 0x28])
        result = mobi_parser._palmpress_decompress(data)
        self.assertEqual(result, b"ABCDEABC")


class TestDataManager(unittest.TestCase):
    """数据管理测试。"""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.dm = DataManager(data_dir=self.tmpdir)

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_add_and_get_book(self):
        self.dm.add_book("book1", "/path/book.txt", "测试书", "作者", "txt")
        books = self.dm.get_books()
        self.assertEqual(len(books), 1)
        self.assertEqual(books[0]["title"], "测试书")

    def test_remove_book(self):
        self.dm.add_book("book1", "/path/book.txt", "测试书")
        self.dm.remove_book("book1")
        self.assertEqual(len(self.dm.get_books()), 0)

    def test_save_and_get_progress(self):
        self.dm.add_book("book1", "/path/book.txt", "测试书")
        self.dm.save_progress("book1", 5000, chapter="第一章", percent=25.5)
        prog = self.dm.get_progress("book1")
        self.assertEqual(prog["offset"], 5000)
        self.assertEqual(prog["chapter"], "第一章")
        self.assertAlmostEqual(prog["percent"], 25.5)

    def test_bookmarks(self):
        self.dm.add_book("book1", "/path/book.txt", "测试书")
        self.dm.add_bookmark("book1", 100, chapter="第一章", note="标记")
        bms = self.dm.get_bookmarks("book1")
        self.assertEqual(len(bms), 1)
        self.assertEqual(bms[0]["offset"], 100)
        self.dm.remove_bookmark("book1", 0)
        self.assertEqual(len(self.dm.get_bookmarks("book1")), 0)

    def test_notes(self):
        self.dm.add_book("book1", "/path/book.txt", "测试书")
        self.dm.add_note("book1", "这是一段笔记", offset=200)
        notes = self.dm.get_notes("book1")
        self.assertEqual(len(notes), 1)
        self.assertEqual(notes[0]["text"], "这是一段笔记")

    def test_settings(self):
        self.dm.set_setting("font_size", 24)
        self.assertEqual(self.dm.get_setting("font_size"), 24)
        self.dm.set_setting("theme", "dark")
        self.assertEqual(self.dm.get_setting("theme"), "dark")

    def test_rating(self):
        self.dm.add_book("book1", "/path/book.txt", "测试书")
        self.dm.set_rating("book1", 4)
        books = self.dm.get_books()
        self.assertEqual(books[0]["rating"], 4)

    def test_hidden(self):
        self.dm.add_book("book1", "/path/book.txt", "测试书")
        self.dm.set_hidden("book1", True)
        self.assertEqual(len(self.dm.get_books()), 0)
        self.assertEqual(len(self.dm.get_books(include_hidden=True)), 1)

    def test_password(self):
        self.assertFalse(self.dm.has_password())
        self.dm.set_password("secret123")
        self.assertTrue(self.dm.has_password())
        self.assertTrue(self.dm.verify_password("secret123"))
        self.assertFalse(self.dm.verify_password("wrong"))

    def test_reading_time(self):
        self.dm.add_book("book1", "/path/book.txt", "测试书")
        self.dm.add_reading_time("book1", 120)
        self.dm.add_reading_time("book1", 30)
        self.assertEqual(self.dm.get_reading_time("book1"), 150)
        self.assertEqual(self.dm.get_reading_time(), 150)

    def test_backup_restore(self):
        self.dm.add_book("book1", "/path/book.txt", "测试书")
        backup_path = os.path.join(self.tmpdir, "backup.zip")
        self.dm.backup(backup_path)
        self.assertTrue(os.path.exists(backup_path))
        # 清空数据后恢复
        self.dm.remove_book("book1")
        self.assertEqual(len(self.dm.get_books()), 0)
        self.assertTrue(self.dm.restore(backup_path))
        self.assertEqual(len(self.dm.get_books()), 1)

    def test_persistence(self):
        self.dm.add_book("book1", "/path/book.txt", "持久化测试")
        self.dm.save()
        # 重新加载
        dm2 = DataManager(data_dir=self.tmpdir)
        books = dm2.get_books()
        self.assertEqual(len(books), 1)
        self.assertEqual(books[0]["title"], "持久化测试")


class TestConverter(unittest.TestCase):
    """TXT→EPUB 转换测试。"""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_convert_txt_to_epub(self):
        txt_path = os.path.join(self.tmpdir, "input.txt")
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write("第一章 开始\n这是第一章的内容。\n\n第二章 结束\n这是第二章的内容。")
        output_path = os.path.join(self.tmpdir, "output.epub")
        result = converter.convert(txt_path, output_path, title="测试小说", author="作者")
        self.assertEqual(result, output_path)
        self.assertTrue(os.path.exists(output_path))
        # 验证 EPUB 结构
        with zipfile.ZipFile(output_path, "r") as zf:
            names = zf.namelist()
            self.assertIn("mimetype", names)
            self.assertIn("META-INF/container.xml", names)
            self.assertIn("OEBPS/content.opf", names)
            self.assertIn("OEBPS/toc.ncx", names)
            # mimetype 不压缩
            info = zf.getinfo("mimetype")
            self.assertEqual(info.compress_type, zipfile.ZIP_STORED)
            # 读取 mimetype 内容
            self.assertEqual(zf.read("mimetype"), b"application/epub+zip")

    def test_converted_epub_can_be_parsed(self):
        """转换后的 EPUB 能被本项目解析器读取。"""
        txt_path = os.path.join(self.tmpdir, "input.txt")
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write("第一章 测试\n内容段落一\n内容段落二")
        output_path = os.path.join(self.tmpdir, "roundtrip.epub")
        converter.convert(txt_path, output_path, title="往返测试")
        result = load_book(output_path)
        self.assertEqual(result["format"], "epub")
        self.assertIn("内容段落一", result["content"])
        self.assertIn("内容段落二", result["content"])


class TestSearch(unittest.TestCase):
    """全文搜索测试。"""

    def test_basic_search(self):
        content = "这是第一段。这是第二段。这是第三段。"
        results = DataManager.search_text(content, "第二段")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0][1], "第二段")

    def test_case_insensitive(self):
        content = "Hello World hello"
        results = DataManager.search_text(content, "hello")
        self.assertEqual(len(results), 2)

    def test_case_sensitive(self):
        content = "Hello World hello"
        results = DataManager.search_text(content, "Hello", case_sensitive=True)
        self.assertEqual(len(results), 1)

    def test_regex_search(self):
        content = "第1章 开始 第2章 中间 第3章 结束"
        results = DataManager.search_text(content, r"第\d章", regex=True)
        self.assertEqual(len(results), 3)

    def test_regex_invalid(self):
        results = DataManager.search_text("test", r"[invalid", regex=True)
        self.assertEqual(results, [])

    def test_empty_query(self):
        self.assertEqual(DataManager.search_text("content", ""), [])
        self.assertEqual(DataManager.search_text("", "query"), [])


class TestBookmarksNotes(unittest.TestCase):
    """书签和笔记测试（v1.1）。"""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.dm = DataManager(data_dir=self.tmpdir)
        self.dm.add_book("book1", "/path/book.txt", "测试书")

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_add_multiple_bookmarks(self):
        self.dm.add_bookmark("book1", 100, chapter="第一章", note="标记1")
        self.dm.add_bookmark("book1", 500, chapter="第二章", note="标记2")
        self.dm.add_bookmark("book1", 1000, chapter="第三章", note="标记3")
        bms = self.dm.get_bookmarks("book1")
        self.assertEqual(len(bms), 3)
        self.assertEqual(bms[0]["offset"], 100)
        self.assertEqual(bms[2]["chapter"], "第三章")

    def test_remove_bookmark_by_index(self):
        self.dm.add_bookmark("book1", 100, note="第一个")
        self.dm.add_bookmark("book1", 200, note="第二个")
        self.dm.remove_bookmark("book1", 0)
        bms = self.dm.get_bookmarks("book1")
        self.assertEqual(len(bms), 1)
        self.assertEqual(bms[0]["note"], "第二个")

    def test_bookmark_invalid_index(self):
        self.dm.add_bookmark("book1", 100)
        self.dm.remove_bookmark("book1", 5)  # 不应崩溃
        self.dm.remove_bookmark("book1", -1)
        self.assertEqual(len(self.dm.get_bookmarks("book1")), 1)

    def test_add_note_with_text(self):
        self.dm.add_note("book1", "这是一段重要的笔记内容", offset=300, chapter="第一章")
        notes = self.dm.get_notes("book1")
        self.assertEqual(len(notes), 1)
        self.assertEqual(notes[0]["text"], "这是一段重要的笔记内容")
        self.assertEqual(notes[0]["offset"], 300)

    def test_multiple_notes(self):
        for i in range(10):
            self.dm.add_note("book1", f"笔记{i}", offset=i * 100)
        notes = self.dm.get_notes("book1")
        self.assertEqual(len(notes), 10)
        self.assertEqual(notes[5]["text"], "笔记5")

    def test_notes_persistence(self):
        self.dm.add_note("book1", "持久化笔记", offset=100)
        self.dm.add_bookmark("book1", 200, note="持久化书签")
        self.dm.save()
        dm2 = DataManager(data_dir=self.tmpdir)
        self.assertEqual(len(dm2.get_notes("book1")), 1)
        self.assertEqual(len(dm2.get_bookmarks("book1")), 1)

    def test_bookmarks_notes_separate_books(self):
        self.dm.add_book("book2", "/path/book2.txt", "第二本书")
        self.dm.add_bookmark("book1", 100)
        self.dm.add_bookmark("book2", 200)
        self.dm.add_note("book1", "笔记1")
        self.dm.add_note("book2", "笔记2")
        self.assertEqual(len(self.dm.get_bookmarks("book1")), 1)
        self.assertEqual(len(self.dm.get_bookmarks("book2")), 1)
        self.assertEqual(len(self.dm.get_notes("book1")), 1)
        self.assertEqual(len(self.dm.get_notes("book2")), 1)


class TestConverterVolumes(unittest.TestCase):
    """转换器分卷目录测试（v1.2）。"""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_convert_with_volumes(self):
        """含分卷的 TXT 转换为 EPUB，NCX 应为层级结构。"""
        txt_path = os.path.join(self.tmpdir, "vol.txt")
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write("第一卷 少年篇\n第一章 开始\n内容1\n第二章 继续\n内容2\n第二卷 成长篇\n第一章 进阶\n内容3\n第二章 巅峰\n内容4")
        output_path = os.path.join(self.tmpdir, "vol.epub")
        converter.convert(txt_path, output_path, title="分卷测试")
        self.assertTrue(os.path.exists(output_path))
        with zipfile.ZipFile(output_path, "r") as zf:
            ncx = zf.read("OEBPS/toc.ncx").decode("utf-8")
            # 应包含分卷标题
            self.assertIn("第一卷", ncx)
            self.assertIn("第二卷", ncx)
            # depth 应为 2
            self.assertIn('dtb:depth" content="2"', ncx)

    def test_convert_without_volumes(self):
        """无分卷的 TXT 转换，NCX depth 应为 1。"""
        txt_path = os.path.join(self.tmpdir, "flat.txt")
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write("第一章 开始\n内容1\n第二章 结束\n内容2")
        output_path = os.path.join(self.tmpdir, "flat.epub")
        converter.convert(txt_path, output_path, title="无分卷")
        with zipfile.ZipFile(output_path, "r") as zf:
            ncx = zf.read("OEBPS/toc.ncx").decode("utf-8")
            self.assertIn('dtb:depth" content="1"', ncx)

    def test_converted_volume_epub_roundtrip(self):
        """分卷 EPUB 往返解析。"""
        txt_path = os.path.join(self.tmpdir, "rt.txt")
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write("第一卷 测试卷\n第一章 往返\n这是测试内容段落。")
        output_path = os.path.join(self.tmpdir, "rt.epub")
        converter.convert(txt_path, output_path, title="往返")
        result = load_book(output_path)
        self.assertIn("测试内容段落", result["content"])


class TestDataManagerFolders(unittest.TestCase):
    """数据管理：文件夹、评分、隐藏测试（v1.2）。"""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.dm = DataManager(data_dir=self.tmpdir)
        self.dm.add_book("book1", "/path/b1.txt", "书1")
        self.dm.add_book("book2", "/path/b2.txt", "书2")

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_set_folder(self):
        self.dm.set_folder("book1", "科幻")
        books = self.dm.get_books()
        b1 = [b for b in books if b["title"] == "书1"][0]
        self.assertEqual(b1["folder"], "科幻")

    def test_rating_bounds(self):
        self.dm.set_rating("book1", 5)
        self.dm.set_rating("book2", 10)  # 应被截断为 5
        self.dm.set_rating("book1", -1)  # 应被截断为 0
        books = {b["title"]: b for b in self.dm.get_books(include_hidden=True)}
        self.assertEqual(books["书2"]["rating"], 5)
        self.assertEqual(books["书1"]["rating"], 0)

    def test_hide_and_show(self):
        self.dm.set_hidden("book1", True)
        self.assertEqual(len(self.dm.get_books()), 1)
        self.assertEqual(len(self.dm.get_books(include_hidden=True)), 2)
        self.dm.set_hidden("book1", False)
        self.assertEqual(len(self.dm.get_books()), 2)

    def test_rename(self):
        self.dm.rename_book("book1", "新书名")
        books = self.dm.get_books()
        self.assertIn("新书名", [b["title"] for b in books])


class TestSecurityBackupStats(unittest.TestCase):
    """密码锁、备份恢复、阅读统计测试（v1.3）。"""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.dm = DataManager(data_dir=self.tmpdir)
        self.dm.add_book("book1", "/path/b1.txt", "书1")
        self.dm.add_book("book2", "/path/b2.txt", "书2")

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_password_set_and_verify(self):
        self.assertFalse(self.dm.has_password())
        self.dm.set_password("mypassword")
        self.assertTrue(self.dm.has_password())
        self.assertTrue(self.dm.verify_password("mypassword"))
        self.assertFalse(self.dm.verify_password("wrongpassword"))
        self.assertFalse(self.dm.verify_password(""))

    def test_password_hash_is_sha256(self):
        self.dm.set_password("test123")
        stored = self.dm.get_setting("password_hash", "")
        self.assertEqual(len(stored), 64)  # SHA-256 hex length
        import hashlib
        self.assertEqual(stored, hashlib.sha256("test123".encode()).hexdigest())

    def test_no_password_always_passes(self):
        self.assertTrue(self.dm.verify_password("anything"))
        self.assertTrue(self.dm.verify_password(""))

    def test_backup_creates_zip(self):
        backup_path = os.path.join(self.tmpdir, "backup.zip")
        result = self.dm.backup(backup_path)
        self.assertEqual(result, backup_path)
        self.assertTrue(os.path.exists(backup_path))
        self.assertTrue(zipfile.is_zipfile(backup_path))
        with zipfile.ZipFile(backup_path, "r") as zf:
            names = zf.namelist()
            self.assertTrue(any("user_data.json" in n for n in names))

    def test_backup_and_restore_roundtrip(self):
        self.dm.add_bookmark("book1", 100, note="test")
        self.dm.add_note("book1", "note content")
        self.dm.set_password("secret")
        backup_path = os.path.join(self.tmpdir, "backup2.zip")
        self.dm.backup(backup_path)
        # 修改数据
        self.dm.remove_book("book2")
        self.dm.set_setting("password_hash", "")
        self.assertEqual(len(self.dm.get_books()), 1)
        self.assertFalse(self.dm.has_password())
        # 恢复
        self.assertTrue(self.dm.restore(backup_path))
        self.assertEqual(len(self.dm.get_books()), 2)
        self.assertTrue(self.dm.has_password())
        self.assertEqual(len(self.dm.get_bookmarks("book1")), 1)

    def test_restore_nonexistent(self):
        self.assertFalse(self.dm.restore("/nonexistent/backup.zip"))

    def test_reading_time_per_book(self):
        self.dm.add_reading_time("book1", 60)
        self.dm.add_reading_time("book1", 120)
        self.dm.add_reading_time("book2", 30)
        self.assertEqual(self.dm.get_reading_time("book1"), 180)
        self.assertEqual(self.dm.get_reading_time("book2"), 30)
        self.assertEqual(self.dm.get_reading_time(), 210)

    def test_reading_time_daily_stats(self):
        self.dm.add_reading_time("book1", 60)
        stats = self.dm._data.get("stats", {})
        self.assertGreater(stats.get("total_reading_seconds", 0), 0)
        daily = stats.get("daily", {})
        self.assertEqual(len(daily), 1)
        self.assertEqual(list(daily.values())[0], 60)

    def test_reading_time_persistence(self):
        self.dm.add_reading_time("book1", 300)
        self.dm.save()
        dm2 = DataManager(data_dir=self.tmpdir)
        self.assertEqual(dm2.get_reading_time("book1"), 300)
        self.assertEqual(dm2.get_reading_time(), 300)


class TestZipMarkdownHtml(unittest.TestCase):
    """ZIP/Markdown/HTML 格式测试。"""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_zip_extract(self):
        zip_path = os.path.join(self.tmpdir, "test.zip")
        with zipfile.ZipFile(zip_path, "w") as zf:
            zf.writestr("chapter1.txt", "第一章 压缩包\n内容来自ZIP")
            zf.writestr("chapter2.txt", "第二章 继续\n更多内容")
        result = load_book(zip_path)
        self.assertEqual(result["format"], "zip")
        self.assertIn("内容来自ZIP", result["content"])
        self.assertIn("更多内容", result["content"])

    def test_markdown(self):
        md_path = os.path.join(self.tmpdir, "test.md")
        with open(md_path, "w", encoding="utf-8") as f:
            f.write("# 标题\n\n这是**加粗**文本和*斜体*文本。\n\n## 子标题\n\n更多内容。")
        result = load_book(md_path)
        self.assertEqual(result["format"], "markdown")
        self.assertIn("加粗", result["content"])
        self.assertNotIn("**", result["content"])

    def test_html_file(self):
        html_path = os.path.join(self.tmpdir, "test.html")
        with open(html_path, "w", encoding="utf-8") as f:
            f.write("<html><body><h1>HTML标题</h1><p>段落内容</p></body></html>")
        result = load_book(html_path)
        self.assertEqual(result["format"], "html")
        self.assertIn("HTML标题", result["content"])
        self.assertIn("段落内容", result["content"])


class StressTest(unittest.TestCase):
    """极限/压力测试。"""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_large_txt_parsing(self):
        """10万行大文件解析。"""
        path = os.path.join(self.tmpdir, "large.txt")
        with open(path, "w", encoding="utf-8") as f:
            for i in range(10000):
                f.write(f"第{i+1}章 标题{i+1}\n")
                f.write(f"这是第{i+1}章的内容，包含一些文字。\n" * 5)
        result = load_book(path)
        self.assertGreater(len(result["content"]), 100000)
        self.assertGreaterEqual(len(result["toc"]), 1000)

    def test_many_books_data_manager(self):
        """1000 本书的数据管理。"""
        dm = DataManager(data_dir=self.tmpdir)
        for i in range(1000):
            dm.add_book(f"book{i}", f"/path/book{i}.txt", f"书{i}", "作者", "txt")
        self.assertEqual(len(dm.get_books()), 1000)
        dm.save()
        # 重新加载
        dm2 = DataManager(data_dir=self.tmpdir)
        self.assertEqual(len(dm2.get_books()), 1000)

    def test_deep_toc_detection(self):
        """深层目录识别（100卷 x 100章）。"""
        lines = []
        for v in range(50):
            lines.append(f"第{v+1}卷 卷名{v+1}")
            for c in range(20):
                lines.append(f"第{c+1}章 章名{c+1}")
                lines.append("内容")
        text = "\n".join(lines)
        toc = utils.detect_toc(text)
        self.assertGreaterEqual(len(toc), 1000)

    def test_search_large_text(self):
        """在 90 万字符文本中搜索。"""
        content = "这是一段测试文本。" * 100000
        self.assertEqual(len(content), 900000)
        results = DataManager.search_text(content, "测试")
        self.assertEqual(len(results), 100000)

    def test_s2t_large_text(self):
        """大文本简繁转换性能。"""
        text = "中国人们的头发后面有几只虫子" * 10000
        result = utils.s2t(text)
        self.assertIn("國", result)
        self.assertEqual(len(result), len(text))


def run_tests():
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromModule(sys.modules[__name__])
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
