#!/usr/bin/env python3
"""
小说阅读器 - 移动端（Kivy）
v1.1：书架 + 阅读器，支持分页、目录、书签、搜索、主题
"""
import os
import sys
import hashlib

from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import ScreenManager, Screen
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.properties import StringProperty, NumericProperty, ListProperty

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import load_book, utils
from core.data_manager import DataManager

APP_VERSION = "1.1.0"

# 主题配色
THEMES = {
    "light": {"bg": (1, 1, 1, 1), "fg": (0.1, 0.1, 0.1, 1), "accent": (0.15, 0.39, 0.92, 1), "panel": (0.95, 0.96, 0.96, 1)},
    "dark": {"bg": (0.12, 0.12, 0.12, 1), "fg": (0.88, 0.88, 0.88, 1), "accent": (0.38, 0.65, 0.98, 1), "panel": (0.18, 0.18, 0.18, 1)},
    "sepia": {"bg": (0.96, 0.93, 0.85, 1), "fg": (0.36, 0.27, 0.21, 1), "accent": (0.55, 0.41, 0.08, 1), "panel": (0.91, 0.86, 0.78, 1)},
    "green": {"bg": (0.78, 0.93, 0.80, 1), "fg": (0.1, 0.1, 0.1, 1), "accent": (0.18, 0.49, 0.20, 1), "panel": (0.71, 0.88, 0.73, 1)},
}


class BookshelfScreen(Screen):
    """书架界面。"""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.app = App.get_running_app()
        self._build()

    def _build(self):
        root = BoxLayout(orientation="vertical")
        # 顶部栏
        topbar = BoxLayout(size_hint_y=None, height=dp(56))
        title = Label(text=f"小说阅读器 v{APP_VERSION}", font_size=dp(18), bold=True)
        topbar.add_widget(title)
        import_btn = Button(text="导入", size_hint_x=None, width=dp(80))
        import_btn.bind(on_press=lambda x: self._import_book())
        topbar.add_widget(import_btn)
        root.add_widget(topbar)

        # 书架列表
        self.scroll = ScrollView()
        self.grid = GridLayout(cols=3, spacing=dp(10), padding=dp(10), size_hint_y=None)
        self.grid.bind(minimum_height=self.grid.setter("height"))
        self.scroll.add_widget(self.grid)
        root.add_widget(self.scroll)
        self.add_widget(root)
        self.refresh()

    def refresh(self):
        self.grid.clear_widgets()
        books = self.app.dm.get_books()
        if not books:
            empty = Label(text="书架空空\n点击导入添加书籍", font_size=dp(16))
            self.grid.add_widget(empty)
            return
        for book in books:
            card = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(160))
            title = Label(text=book["title"][:15], font_size=dp(13), bold=True, size_hint_y=0.6)
            info = Label(text=f"{book.get('format','').upper()}", font_size=dp(11), size_hint_y=0.2)
            read_btn = Button(text="阅读", size_hint_y=0.2)
            read_btn.bind(on_press=lambda x, b=book: self._open_book(b))
            card.add_widget(title)
            card.add_widget(info)
            card.add_widget(read_btn)
            self.grid.add_widget(card)

    def _import_book(self):
        # 移动端使用文件选择（简化：从固定目录扫描）
        from kivy.uix.filechooser import FileChooserListView
        content = BoxLayout(orientation="vertical")
        chooser = FileChooserListView(filters=["*.txt", "*.epub", "*.mobi", "*.pdf", "*.zip", "*.md", "*.html"])
        content.add_widget(chooser)
        btn_box = BoxLayout(size_hint_y=None, height=dp(48))
        cancel = Button(text="取消")
        ok = Button(text="导入")
        btn_box.add_widget(cancel)
        btn_box.add_widget(ok)
        content.add_widget(btn_box)
        popup = Popup(title="选择书籍", content=content, size_hint=(0.9, 0.9))
        cancel.bind(on_press=popup.dismiss)
        def do_import(x):
            if chooser.selection:
                for path in chooser.selection:
                    try:
                        book_data = load_book(path)
                        bid = hashlib.md5(path.encode()).hexdigest()
                        self.app.dm.add_book(bid, path, book_data["title"], book_data.get("author", ""), book_data.get("format", "txt"))
                    except Exception as e:
                        pass
                self.refresh()
            popup.dismiss()
        ok.bind(on_press=do_import)
        popup.open()

    def _open_book(self, book):
        self.app.current_book_path = book["path"]
        self.app.current_book_id = hashlib.md5(book["path"].encode()).hexdigest()
        self.manager.current = "reader"
        self.manager.get_screen("reader").load_book(book["path"])


class ReaderScreen(Screen):
    """阅读界面。"""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.app = App.get_running_app()
        self.book_data = None
        self.current_offset = 0
        self.page_size = 800
        self._build()

    def _build(self):
        root = BoxLayout(orientation="vertical")
        # 顶部栏
        topbar = BoxLayout(size_hint_y=None, height=dp(48))
        back_btn = Button(text="←", size_hint_x=None, width=dp(60))
        back_btn.bind(on_press=lambda x: self._back())
        self.title_label = Label(text="", font_size=dp(15), bold=True)
        toc_btn = Button(text="目录", size_hint_x=None, width=dp(60))
        toc_btn.bind(on_press=lambda x: self._show_toc())
        topbar.add_widget(back_btn)
        topbar.add_widget(self.title_label)
        topbar.add_widget(toc_btn)
        root.add_widget(topbar)

        # 阅读区
        self.scroll = ScrollView()
        self.text_label = Label(text="", font_size=dp(16), halign="left", valign="top",
                                 text_size=(Window.width - dp(40), None), size_hint_y=None)
        self.text_label.bind(texture_size=lambda instance, value: setattr(instance, "height", value[1]))
        self.scroll.add_widget(self.text_label)
        root.add_widget(self.scroll)

        # 底部栏
        bottombar = BoxLayout(size_hint_y=None, height=dp(56))
        prev_btn = Button(text="◀")
        self.page_label = Label(text="1/1", font_size=dp(12))
        next_btn = Button(text="▶")
        bm_btn = Button(text="书签", size_hint_x=None, width=dp(70))
        bm_btn.bind(on_press=lambda x: self._add_bookmark())
        search_btn = Button(text="搜索", size_hint_x=None, width=dp(70))
        search_btn.bind(on_press=lambda x: self._show_search())
        bottombar.add_widget(prev_btn)
        bottombar.add_widget(self.page_label)
        bottombar.add_widget(next_btn)
        bottombar.add_widget(bm_btn)
        bottombar.add_widget(search_btn)
        prev_btn.bind(on_press=lambda x: self._prev_page())
        next_btn.bind(on_press=lambda x: self._next_page())
        root.add_widget(bottombar)
        self.add_widget(root)

    def load_book(self, path):
        try:
            self.book_data = load_book(path)
        except Exception as e:
            self.text_label.text = f"打开失败: {e}"
            return
        self.title_label.text = self.book_data["title"][:20]
        prog = self.app.dm.get_progress(self.app.current_book_id)
        self.current_offset = prog.get("offset", 0)
        self._render_page()

    def _render_page(self):
        if not self.book_data:
            return
        content = self.book_data["content"]
        total = len(content)
        if self.current_offset < 0:
            self.current_offset = 0
        if self.current_offset >= total:
            self.current_offset = max(0, total - self.page_size)
        page_text = content[self.current_offset:self.current_offset + self.page_size]
        self.text_label.text = page_text
        page_num = self.current_offset // self.page_size + 1
        total_pages = max(1, (total + self.page_size - 1) // self.page_size)
        self.page_label.text = f"{page_num}/{total_pages}"
        self.scroll.scroll_y = 1
        percent = (self.current_offset / total * 100) if total > 0 else 0
        self.app.dm.save_progress(self.app.current_book_id, self.current_offset, percent=percent)

    def _prev_page(self):
        self.current_offset = max(0, self.current_offset - self.page_size)
        self._render_page()

    def _next_page(self):
        if self.book_data and self.current_offset + self.page_size < len(self.book_data["content"]):
            self.current_offset += self.page_size
            self._render_page()

    def _back(self):
        self.manager.current = "bookshelf"
        self.manager.get_screen("bookshelf").refresh()

    def _show_toc(self):
        if not self.book_data or not self.book_data.get("toc"):
            return
        content = BoxLayout(orientation="vertical")
        scroll = ScrollView()
        grid = GridLayout(cols=1, spacing=dp(2), size_hint_y=None)
        grid.bind(minimum_height=grid.setter("height"))
        for entry in self.book_data["toc"]:
            prefix = "  " if entry["level"] == 1 else ""
            btn = Button(text=f"{prefix}{entry['title']}", size_hint_y=None, height=dp(44), halign="left")
            btn.bind(on_press=lambda x, e=entry: self._jump_to(e["offset"]))
            grid.add_widget(btn)
        scroll.add_widget(grid)
        content.add_widget(scroll)
        close_btn = Button(text="关闭", size_hint_y=None, height=dp(48))
        content.add_widget(close_btn)
        popup = Popup(title="目录", content=content, size_hint=(0.9, 0.9))
        close_btn.bind(on_press=popup.dismiss)
        popup.open()

    def _jump_to(self, offset):
        self.current_offset = offset
        self._render_page()
        for child in self.walk():
            if isinstance(child, Popup):
                child.dismiss()

    def _add_bookmark(self):
        if not self.book_data:
            return
        self.app.dm.add_bookmark(self.app.current_book_id, self.current_offset, note="移动端书签")
        popup = Popup(title="书签", content=Label(text="书签已添加"), size_hint=(0.5, 0.3))
        popup.open()

    def _show_search(self):
        if not self.book_data:
            return
        content = BoxLayout(orientation="vertical")
        search_input = TextInput(hint_text="输入搜索关键词", multiline=False, size_hint_y=None, height=dp(48))
        content.add_widget(search_input)
        scroll = ScrollView()
        result_grid = GridLayout(cols=1, spacing=dp(2), size_hint_y=None)
        result_grid.bind(minimum_height=result_grid.setter("height"))
        scroll.add_widget(result_grid)
        content.add_widget(scroll)
        btn_box = BoxLayout(size_hint_y=None, height=dp(48))
        search_btn = Button(text="搜索")
        close_btn = Button(text="关闭")
        btn_box.add_widget(search_btn)
        btn_box.add_widget(close_btn)
        content.add_widget(btn_box)
        popup = Popup(title="全文搜索", content=content, size_hint=(0.9, 0.9))
        close_btn.bind(on_press=popup.dismiss)
        def do_search(x):
            result_grid.clear_widgets()
            query = search_input.text
            if not query:
                return
            results = DataManager.search_text(self.book_data["content"], query)
            for offset, match in results[:100]:
                context = self.book_data["content"][max(0, offset-15):offset+len(match)+25].replace("\n", " ")
                btn = Button(text=f"...{context}...", size_hint_y=None, height=dp(50), halign="left")
                btn.bind(on_press=lambda x, o=offset: self._jump_to(o))
                result_grid.add_widget(btn)
        search_btn.bind(on_press=do_search)
        popup.open()


class NovelReaderApp(App):
    """小说阅读器主应用。"""

    def build(self):
        self.dm = DataManager()
        self.current_book_path = None
        self.current_book_id = None
        self.icon = ""
        sm = ScreenManager()
        sm.add_widget(BookshelfScreen(name="bookshelf"))
        sm.add_widget(ReaderScreen(name="reader"))
        return sm

    def on_start(self):
        theme = self.dm.get_setting("theme", "light")
        self._apply_theme(theme)

    def _apply_theme(self, theme_name):
        theme = THEMES.get(theme_name, THEMES["light"])
        Window.clearcolor = theme["bg"]


def main():
    NovelReaderApp().run()


if __name__ == "__main__":
    main()
