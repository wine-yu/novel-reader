#!/usr/bin/env python3
"""
小说阅读器 - 桌面端（tkinter）
v1.0：基础解析与书架
功能：书架管理、书籍导入、阅读（分页/滚动）、目录跳转、简繁转换、基础设置
"""
import os
import sys
import hashlib
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

# 确保 core 包可导入
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import load_book, utils
from core.data_manager import DataManager

APP_NAME = "小说阅读器"
APP_VERSION = "1.3.0"

# 主题配色
THEMES = {
    "light": {"bg": "#FFFFFF", "fg": "#1A1A1A", "accent": "#2563EB", "panel": "#F3F4F6"},
    "dark": {"bg": "#1E1E1E", "fg": "#E0E0E0", "accent": "#60A5FA", "panel": "#2D2D2D"},
    "sepia": {"bg": "#F4ECD8", "fg": "#5B4636", "accent": "#8B6914", "panel": "#E8DCC8"},
    "green": {"bg": "#C7EDCC", "fg": "#1A1A1A", "accent": "#2E7D32", "panel": "#B5E0BA"},
}


class NovelReaderApp:
    def __init__(self, root):
        self.root = root
        self.root.title(f"{APP_NAME} v{APP_VERSION}")
        self.root.geometry("960x680")
        self.root.minsize(640, 480)

        self.dm = DataManager()
        self.current_book = None
        self.current_book_id = None
        self.current_offset = 0
        self.page_size = 1500  # 字符数
        self.view_mode = "bookshelf"  # bookshelf | reader
        self._tts_active = False
        self._tts_job = None
        self._auto_flip_active = False
        self._auto_flip_job = None

        self._build_menu()
        self._build_ui()
        self._apply_theme()
        self.refresh_bookshelf()
        # 启动密码验证
        if not self._show_login():
            self.root.quit()
        # 阅读时长追踪
        self._reading_start_time = None
        self._schedule_reading_timer()

    def _schedule_reading_timer(self):
        """每 30 秒记录一次阅读时长。"""
        import time
        if self.view_mode == "reader" and self.current_book_id:
            if self._reading_start_time is None:
                self._reading_start_time = time.time()
            else:
                elapsed = int(time.time() - self._reading_start_time)
                if elapsed >= 30:
                    self.dm.add_reading_time(self.current_book_id, elapsed)
                    self._reading_start_time = time.time()
        else:
            self._reading_start_time = None
        self.root.after(30000, self._schedule_reading_timer)

    # ---- UI 构建 ----
    def _build_menu(self):
        menubar = tk.Menu(self.root)
        # 文件
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="导入书籍...", command=self.import_book, accelerator="Ctrl+O")
        file_menu.add_command(label="导入文件夹...", command=self.import_folder)
        file_menu.add_separator()
        file_menu.add_command(label="退出", command=self.root.quit)
        menubar.add_cascade(label="文件", menu=file_menu)
        # 视图
        view_menu = tk.Menu(menubar, tearoff=0)
        view_menu.add_command(label="增大字号", command=lambda: self._change_font_size(2), accelerator="Ctrl++")
        view_menu.add_command(label="减小字号", command=lambda: self._change_font_size(-2), accelerator="Ctrl+-")
        view_menu.add_separator()
        theme_menu = tk.Menu(view_menu, tearoff=0)
        for name in THEMES:
            theme_menu.add_command(label=name, command=lambda n=name: self._set_theme(n))
        view_menu.add_cascade(label="主题", menu=theme_menu)
        view_menu.add_separator()
        view_menu.add_command(label="全屏", command=self.toggle_fullscreen, accelerator="F11")
        view_menu.add_separator()
        view_menu.add_command(label="简→繁", command=lambda: self._convert_text("s2t"))
        view_menu.add_command(label="繁→简", command=lambda: self._convert_text("t2s"))
        menubar.add_cascade(label="视图", menu=view_menu)
        # 设置
        set_menu = tk.Menu(menubar, tearoff=0)
        set_menu.add_command(label="设置密码锁", command=self.set_password)
        set_menu.add_command(label="清除密码锁", command=self.clear_password)
        set_menu.add_separator()
        set_menu.add_command(label="备份数据", command=self.backup_data)
        set_menu.add_command(label="恢复数据", command=self.restore_data)
        set_menu.add_separator()
        set_menu.add_command(label="阅读统计", command=self.show_stats)
        menubar.add_cascade(label="设置", menu=set_menu)
        # 工具
        tool_menu = tk.Menu(menubar, tearoff=0)
        tool_menu.add_command(label="添加书签", command=self.add_bookmark, accelerator="Ctrl+B")
        tool_menu.add_command(label="书签列表", command=self.show_bookmarks, accelerator="Ctrl+L")
        tool_menu.add_separator()
        tool_menu.add_command(label="添加笔记", command=self.add_note)
        tool_menu.add_command(label="笔记列表", command=self.show_notes)
        tool_menu.add_separator()
        tool_menu.add_command(label="TTS 朗读", command=self.toggle_tts, accelerator="Ctrl+R")
        tool_menu.add_command(label="自动翻页", command=self.toggle_auto_flip, accelerator="Ctrl+A")
        tool_menu.add_separator()
        tool_menu.add_command(label="全文搜索", command=self.show_search, accelerator="Ctrl+F")
        tool_menu.add_command(label="目录", command=self.show_toc, accelerator="Ctrl+T")
        menubar.add_cascade(label="工具", menu=tool_menu)
        # 转换
        conv_menu = tk.Menu(menubar, tearoff=0)
        conv_menu.add_command(label="TXT → EPUB", command=self.convert_txt_to_epub)
        menubar.add_cascade(label="转换", menu=conv_menu)
        # 帮助
        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="关于", command=self._show_about)
        menubar.add_cascade(label="帮助", menu=help_menu)
        self.root.config(menu=menubar)

        # 快捷键
        self.root.bind("<Control-b>", lambda e: self.add_bookmark())
        self.root.bind("<Control-l>", lambda e: self.show_bookmarks())
        self.root.bind("<Control-r>", lambda e: self.toggle_tts())
        self.root.bind("<Control-a>", lambda e: self.toggle_auto_flip())
        self.root.bind("<Control-o>", lambda e: self.import_book())
        self.root.bind("<Control-f>", lambda e: self.show_search())
        self.root.bind("<Control-t>", lambda e: self.show_toc())
        self.root.bind("<Control-plus>", lambda e: self._change_font_size(2))
        self.root.bind("<Control-equal>", lambda e: self._change_font_size(2))
        self.root.bind("<Control-minus>", lambda e: self._change_font_size(-2))
        self.root.bind("<Left>", lambda e: self._prev_page())
        self.root.bind("<Right>", lambda e: self._next_page())
        self.root.bind("<Prior>", lambda e: self._prev_page())
        self.root.bind("<Next>", lambda e: self._next_page())
        self.root.bind("<Escape>", lambda e: self._back_to_bookshelf())
        self.root.bind("<F11>", lambda e: self.toggle_fullscreen())

    def _build_ui(self):
        self.main_frame = tk.Frame(self.root)
        self.main_frame.pack(fill=tk.BOTH, expand=True)

        # 书架视图
        self.bookshelf_frame = tk.Frame(self.main_frame)
        self._build_bookshelf()

        # 阅读视图
        self.reader_frame = tk.Frame(self.main_frame)
        self._build_reader()

        self._show_bookshelf()

    def _build_bookshelf(self):
        # 工具栏
        toolbar = tk.Frame(self.bookshelf_frame)
        toolbar.pack(fill=tk.X, padx=10, pady=8)
        tk.Button(toolbar, text="＋ 导入书籍", command=self.import_book).pack(side=tk.LEFT, padx=2)
        tk.Button(toolbar, text="导入文件夹", command=self.import_folder).pack(side=tk.LEFT, padx=2)
        tk.Button(toolbar, text="刷新", command=self.refresh_bookshelf).pack(side=tk.LEFT, padx=2)
        self.view_toggle = tk.Button(toolbar, text="切换视图", command=self._toggle_bookshelf_view)
        self.view_toggle.pack(side=tk.LEFT, padx=2)

        # 书架内容区（Canvas + Scrollbar）
        self.bs_canvas = tk.Canvas(self.bookshelf_frame, highlightthickness=0)
        bs_scroll = ttk.Scrollbar(self.bookshelf_frame, orient=tk.VERTICAL, command=self.bs_canvas.yview)
        self.bs_canvas.configure(yscrollcommand=bs_scroll.set)
        bs_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.bs_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.bs_inner = tk.Frame(self.bs_canvas)
        self.bs_canvas.create_window((0, 0), window=self.bs_inner, anchor="nw")
        self.bs_inner.bind("<Configure>", lambda e: self.bs_canvas.configure(scrollregion=self.bs_canvas.bbox("all")))
        self.bs_canvas.bind("<Configure>", self._on_bs_resize)
        self._bookshelf_view_mode = "grid"  # grid | list

    def _build_reader(self):
        # 顶部工具栏
        self.reader_top = tk.Frame(self.reader_frame)
        self.reader_top.pack(fill=tk.X, padx=8, pady=4)
        tk.Button(self.reader_top, text="← 返回书架", command=self._back_to_bookshelf).pack(side=tk.LEFT)
        self.reader_title = tk.Label(self.reader_top, text="", font=("Arial", 12, "bold"))
        self.reader_title.pack(side=tk.LEFT, padx=10)
        self.reader_progress = tk.Label(self.reader_top, text="0%")
        self.reader_progress.pack(side=tk.RIGHT)

        # 文本区
        text_frame = tk.Frame(self.reader_frame)
        text_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        self.reader_text = tk.Text(
            text_frame, wrap=tk.WORD, padx=30, pady=20,
            font=("Arial", self.dm.get_setting("font_size", 18)),
            spacing1=4, spacing3=4,
            bd=0, highlightthickness=0,
        )
        reader_scroll = ttk.Scrollbar(text_frame, orient=tk.VERTICAL, command=self.reader_text.yview)
        self.reader_text.configure(yscrollcommand=reader_scroll.set)
        reader_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.reader_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.reader_text.config(state=tk.DISABLED)

        # 底部翻页栏
        self.reader_bottom = tk.Frame(self.reader_frame)
        self.reader_bottom.pack(fill=tk.X, padx=10, pady=4)
        tk.Button(self.reader_bottom, text="◀ 上一页", command=self._prev_page).pack(side=tk.LEFT)
        self.page_info = tk.Label(self.reader_bottom, text="第 1 页")
        self.page_info.pack(side=tk.LEFT, padx=10)
        tk.Button(self.reader_bottom, text="下一页 ▶", command=self._next_page).pack(side=tk.LEFT)

    # ---- 主题 ----
    def _apply_theme(self):
        theme_name = self.dm.get_setting("theme", "light")
        theme = THEMES.get(theme_name, THEMES["light"])
        self.root.configure(bg=theme["bg"])
        for frame in (self.main_frame, self.bookshelf_frame, self.reader_frame,
                      self.reader_top, self.reader_bottom):
            frame.configure(bg=theme["bg"])
        self.reader_text.configure(bg=theme["bg"], fg=theme["fg"],
                                    insertbackground=theme["fg"],
                                    font=("Arial", self.dm.get_setting("font_size", 18)))
        self.reader_title.configure(bg=theme["bg"], fg=theme["fg"])
        self.reader_progress.configure(bg=theme["bg"], fg=theme["fg"])
        self.page_info.configure(bg=theme["bg"], fg=theme["fg"])
        self.bs_canvas.configure(bg=theme["bg"])
        self.bs_inner.configure(bg=theme["bg"])

    def _set_theme(self, name):
        self.dm.set_setting("theme", name)
        self._apply_theme()
        self.refresh_bookshelf()

    def _change_font_size(self, delta):
        cur = self.dm.get_setting("font_size", 18)
        new = max(10, min(48, cur + delta))
        self.dm.set_setting("font_size", new)
        self.reader_text.configure(font=("Arial", new))

    # ---- 书架 ----
    def _show_bookshelf(self):
        self.reader_frame.pack_forget()
        self.bookshelf_frame.pack(fill=tk.BOTH, expand=True)
        self.view_mode = "bookshelf"

    def _show_reader(self):
        self.bookshelf_frame.pack_forget()
        self.reader_frame.pack(fill=tk.BOTH, expand=True)
        self.view_mode = "reader"

    def _on_bs_resize(self, event):
        self.bs_canvas.itemconfig(1, width=event.width)

    def _toggle_bookshelf_view(self):
        self._bookshelf_view_mode = "list" if self._bookshelf_view_mode == "grid" else "grid"
        self.refresh_bookshelf()

    def refresh_bookshelf(self):
        for widget in self.bs_inner.winfo_children():
            widget.destroy()
        books = self.dm.get_books()
        theme = THEMES.get(self.dm.get_setting("theme", "light"), THEMES["light"])
        if not books:
            tk.Label(self.bs_inner, text="书架空空如也\n点击「导入书籍」开始阅读",
                     font=("Arial", 16), fg=theme["fg"], bg=theme["bg"],
                     pady=60).pack(fill=tk.X)
            return

        if self._bookshelf_view_mode == "grid":
            cols = max(1, (self.bs_canvas.winfo_width() or 900) // 160)
            for idx, book in enumerate(books):
                row, col = divmod(idx, cols)
                card = tk.Frame(self.bs_inner, bg=theme["panel"], bd=0,
                                highlightbackground=theme["accent"], highlightthickness=1)
                card.grid(row=row, column=col, padx=10, pady=10, sticky="nsew")
                title = book["title"][:20] + ("..." if len(book["title"]) > 20 else "")
                tk.Label(card, text=title, bg=theme["panel"], fg=theme["fg"],
                         font=("Arial", 11, "bold"), wraplength=120, justify=tk.CENTER,
                         width=14, height=4).pack(padx=8, pady=8)
                tk.Label(card, text=f"{book.get('format','').upper()} | {book.get('progress',0):.0f}%",
                         bg=theme["panel"], fg=theme["accent"], font=("Arial", 9)).pack(pady=2)
                btn_frame = tk.Frame(card, bg=theme["panel"])
                btn_frame.pack(fill=tk.X, pady=4)
                tk.Button(btn_frame, text="阅读", command=lambda b=book: self.open_book(b),
                          width=6).pack(side=tk.LEFT, padx=4)
                tk.Button(btn_frame, text="删除", command=lambda b=book: self._delete_book(b),
                          width=6).pack(side=tk.RIGHT, padx=4)
                card.bind("<Double-Button-1>", lambda e, b=book: self.open_book(b))
                card.bind("<Button-3>", lambda e, b=book: self._show_book_context_menu(e, b))
        else:
            for book in books:
                row = tk.Frame(self.bs_inner, bg=theme["panel"], bd=0)
                row.pack(fill=tk.X, padx=10, pady=3)
                tk.Label(row, text=book["title"][:40], bg=theme["panel"], fg=theme["fg"],
                         font=("Arial", 11), anchor=tk.W, width=40).pack(side=tk.LEFT, padx=8, pady=6)
                tk.Label(row, text=f"{book.get('format','').upper()}", bg=theme["panel"],
                         fg=theme["accent"], width=8).pack(side=tk.LEFT)
                tk.Label(row, text=f"{book.get('progress',0):.0f}%", bg=theme["panel"],
                         fg=theme["fg"], width=6).pack(side=tk.LEFT)
                tk.Button(row, text="阅读", command=lambda b=book: self.open_book(b),
                          width=6).pack(side=tk.RIGHT, padx=4)
                tk.Button(row, text="删除", command=lambda b=book: self._delete_book(b),
                          width=6).pack(side=tk.RIGHT, padx=4)

    def _delete_book(self, book):
        if messagebox.askyesno("确认", f"确定从书架删除《{book['title']}》？"):
            bid = self._book_id(book)
            self.dm.remove_book(bid)
            self.refresh_bookshelf()

    def _show_book_context_menu(self, event, book):
        """书架项右键菜单。"""
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="阅读", command=lambda: self.open_book(book))
        menu.add_separator()
        menu.add_command(label="重命名", command=lambda: self.rename_book(book))
        menu.add_command(label="移动到文件夹", command=lambda: self.move_book_to_folder(book))
        menu.add_command(label="评分", command=lambda: self._rate_book(book))
        menu.add_command(label="隐藏" if not book.get("hidden") else "显示",
                         command=lambda: self._toggle_hide(book))
        menu.add_separator()
        menu.add_command(label="删除", command=lambda: self._delete_book(book))
        menu.tk_popup(event.x_root, event.y_root)

    def _rate_book(self, book):
        rating = simpledialog.askinteger("评分", "评分 (0-5):", initialvalue=book.get("rating", 0), minvalue=0, maxvalue=5)
        if rating is not None:
            bid = self._book_id(book)
            self.dm.set_rating(bid, rating)
            self.refresh_bookshelf()

    def _toggle_hide(self, book):
        bid = self._book_id(book)
        self.dm.set_hidden(bid, not book.get("hidden", False))
        self.refresh_bookshelf()

    def _book_id(self, book):
        return hashlib.md5(book["path"].encode("utf-8")).hexdigest()

    # ---- 导入 ----
    def import_book(self):
        paths = filedialog.askopenfilenames(
            title="选择小说文件",
            filetypes=[
                ("所有支持格式", "*.txt *.epub *.mobi *.azw *.azw3 *.prc *.pdf *.zip *.md *.markdown *.html *.htm"),
                ("文本文件", "*.txt"),
                ("EPUB", "*.epub"),
                ("MOBI", "*.mobi *.azw *.azw3 *.prc"),
                ("PDF", "*.pdf"),
                ("所有文件", "*.*"),
            ]
        )
        for p in paths:
            self._add_to_shelf(p)
        self.refresh_bookshelf()

    def import_folder(self):
        folder = filedialog.askdirectory(title="选择小说文件夹")
        if not folder:
            return
        exts = (".txt", ".epub", ".mobi", ".azw", ".azw3", ".prc", ".pdf", ".zip", ".md", ".markdown", ".html", ".htm")
        count = 0
        for root, dirs, files in os.walk(folder):
            for fn in files:
                if fn.lower().endswith(exts):
                    self._add_to_shelf(os.path.join(root, fn))
                    count += 1
        messagebox.showinfo("导入完成", f"共导入 {count} 本书")
        self.refresh_bookshelf()

    def _add_to_shelf(self, path):
        try:
            book_data = load_book(path)
            bid = hashlib.md5(path.encode("utf-8")).hexdigest()
            self.dm.add_book(bid, path, book_data["title"], book_data.get("author", ""),
                              book_data.get("format", "txt"))
        except Exception as e:
            messagebox.showerror("导入失败", f"{os.path.basename(path)}: {e}")

    # ---- 阅读 ----
    def open_book(self, book):
        path = book["path"]
        if not os.path.exists(path):
            messagebox.showerror("错误", f"文件不存在: {path}")
            return
        try:
            self.current_book = load_book(path)
        except Exception as e:
            messagebox.showerror("打开失败", str(e))
            return
        self.current_book_id = self._book_id(book)
        prog = self.dm.get_progress(self.current_book_id)
        self.current_offset = prog.get("offset", 0)
        self.reader_title.config(text=self.current_book["title"])
        self._show_reader()
        self._render_page()

    def _render_page(self):
        if not self.current_book:
            return
        content = self.current_book["content"]
        total = len(content)
        if self.current_offset < 0:
            self.current_offset = 0
        if self.current_offset >= total:
            self.current_offset = max(0, total - self.page_size)
        page_text = content[self.current_offset:self.current_offset + self.page_size]
        self.reader_text.config(state=tk.NORMAL)
        self.reader_text.delete("1.0", tk.END)
        self.reader_text.insert("1.0", page_text)
        self.reader_text.config(state=tk.DISABLED)
        # 分页信息
        page_num = self.current_offset // self.page_size + 1
        total_pages = max(1, (total + self.page_size - 1) // self.page_size)
        self.page_info.config(text=f"第 {page_num} / {total_pages} 页")
        percent = (self.current_offset / total * 100) if total > 0 else 0
        self.reader_progress.config(text=f"{percent:.1f}%")
        # 保存进度
        self.dm.save_progress(self.current_book_id, self.current_offset, percent=percent)

    def _next_page(self):
        if self.view_mode != "reader" or not self.current_book:
            return
        self.current_offset += self.page_size
        if self.current_offset >= len(self.current_book["content"]):
            self.current_offset = len(self.current_book["content"]) - self.page_size
        self._render_page()

    def _prev_page(self):
        if self.view_mode != "reader" or not self.current_book:
            return
        self.current_offset = max(0, self.current_offset - self.page_size)
        self._render_page()

    def _back_to_bookshelf(self):
        if self.view_mode == "reader":
            self._stop_tts()
            self._auto_flip_active = False
            if self._auto_flip_job:
                self.root.after_cancel(self._auto_flip_job)
                self._auto_flip_job = None
            self._show_bookshelf()
            self.refresh_bookshelf()

    # ---- 目录 ----
    def show_toc(self):
        if not self.current_book or not self.current_book.get("toc"):
            messagebox.showinfo("目录", "未检测到目录")
            return
        win = tk.Toplevel(self.root)
        win.title("目录")
        win.geometry("400x500")
        listbox = tk.Listbox(win, font=("Arial", 11))
        scroll = ttk.Scrollbar(win, orient=tk.VERTICAL, command=listbox.yview)
        listbox.configure(yscrollcommand=scroll.set)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        listbox.pack(fill=tk.BOTH, expand=True)
        toc = self.current_book["toc"]
        for entry in toc:
            prefix = "  " if entry["level"] == 1 else ""
            listbox.insert(tk.END, f"{prefix}{entry['title']}")

        def on_jump(event=None):
            sel = listbox.curselection()
            if sel:
                idx = sel[0]
                self.current_offset = toc[idx]["offset"]
                self._render_page()
                win.destroy()

        listbox.bind("<Double-Button-1>", on_jump)
        tk.Button(win, text="跳转", command=on_jump).pack(pady=5)

    # ---- 搜索 ----
    def show_search(self):
        if not self.current_book:
            messagebox.showinfo("搜索", "请先打开一本书")
            return
        # 搜索对话框（支持正则）
        dlg = tk.Toplevel(self.root)
        dlg.title("全文搜索")
        dlg.geometry("450x130")
        dlg.transient(self.root)
        dlg.grab_set()
        tk.Label(dlg, text="关键词:").pack(anchor="w", padx=10, pady=(10, 2))
        entry = tk.Entry(dlg, font=("Arial", 12))
        entry.pack(fill=tk.X, padx=10)
        entry.focus_set()
        regex_var = tk.BooleanVar(value=False)
        case_var = tk.BooleanVar(value=False)
        opts = tk.Frame(dlg)
        opts.pack(fill=tk.X, padx=10, pady=5)
        tk.Checkbutton(opts, text="正则表达式", variable=regex_var).pack(side=tk.LEFT)
        tk.Checkbutton(opts, text="区分大小写", variable=case_var).pack(side=tk.LEFT, padx=10)
        result = {"query": None, "regex": False, "case": False}

        def do_search():
            q = entry.get()
            if q:
                result["query"] = q
                result["regex"] = regex_var.get()
                result["case"] = case_var.get()
            dlg.destroy()

        tk.Button(dlg, text="搜索", command=do_search, width=10).pack(pady=5)
        entry.bind("<Return>", lambda e: do_search())
        self.root.wait_window(dlg)

        if not result["query"]:
            return
        results = DataManager.search_text(
            self.current_book["content"], result["query"],
            regex=result["regex"], case_sensitive=result["case"]
        )
        if not results:
            messagebox.showinfo("搜索结果", "未找到匹配内容")
            return
        win = tk.Toplevel(self.root)
        win.title(f"搜索结果 ({len(results)})")
        win.geometry("500x400")
        listbox = tk.Listbox(win, font=("Arial", 10))
        scroll = ttk.Scrollbar(win, orient=tk.VERTICAL, command=listbox.yview)
        listbox.configure(yscrollcommand=scroll.set)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        listbox.pack(fill=tk.BOTH, expand=True)
        for offset, match in results[:200]:
            context = self.current_book["content"][max(0, offset - 20):offset + len(match) + 30]
            context = context.replace("\n", " ")
            listbox.insert(tk.END, f"@{offset}: ...{context}...")

        def on_jump(event=None):
            sel = listbox.curselection()
            if sel:
                self.current_offset = results[sel[0]][0]
                self._render_page()
                win.destroy()

        listbox.bind("<Double-Button-1>", on_jump)

    # ---- 简繁转换 ----
    def _convert_text(self, mode):
        if not self.current_book:
            return
        ext_dict = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "dict_s2t.json")
        external = utils.load_external_dict(ext_dict)
        if mode == "s2t":
            self.current_book["content"] = utils.s2t(self.current_book["content"], external)
        else:
            self.current_book["content"] = utils.t2s(self.current_book["content"], external)
        self.current_book["toc"] = utils.detect_toc(self.current_book["content"])
        self.current_offset = 0
        self._render_page()

    # ---- 书签 ----
    def add_bookmark(self):
        if not self.current_book:
            messagebox.showinfo("书签", "请先打开一本书")
            return
        note = simpledialog.askstring("添加书签", "书签备注（可选）:")
        self.dm.add_bookmark(self.current_book_id, self.current_offset,
                              chapter=self._current_chapter(), note=note or "")
        messagebox.showinfo("书签", "书签已添加")

    def show_bookmarks(self):
        if not self.current_book:
            messagebox.showinfo("书签", "请先打开一本书")
            return
        bookmarks = self.dm.get_bookmarks(self.current_book_id)
        if not bookmarks:
            messagebox.showinfo("书签", "暂无书签")
            return
        win = tk.Toplevel(self.root)
        win.title(f"书签 ({len(bookmarks)})")
        win.geometry("500x400")
        listbox = tk.Listbox(win, font=("Arial", 11))
        scroll = ttk.Scrollbar(win, orient=tk.VERTICAL, command=listbox.yview)
        listbox.configure(yscrollcommand=scroll.set)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        listbox.pack(fill=tk.BOTH, expand=True)
        for i, bm in enumerate(bookmarks):
            note_str = f" - {bm['note']}" if bm.get("note") else ""
            listbox.insert(tk.END, f"[{i+1}] 偏移 {bm['offset']}{note_str}")

        def on_jump(event=None):
            sel = listbox.curselection()
            if sel:
                self.current_offset = bookmarks[sel[0]]["offset"]
                self._render_page()
                win.destroy()

        def on_delete():
            sel = listbox.curselection()
            if sel:
                self.dm.remove_bookmark(self.current_book_id, sel[0])
                win.destroy()
                self.show_bookmarks()

        listbox.bind("<Double-Button-1>", on_jump)
        btn_frame = tk.Frame(win)
        btn_frame.pack(fill=tk.X, pady=5)
        tk.Button(btn_frame, text="跳转", command=on_jump).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="删除", command=on_delete).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="关闭", command=win.destroy).pack(side=tk.RIGHT, padx=5)

    # ---- 笔记 ----
    def add_note(self):
        if not self.current_book:
            messagebox.showinfo("笔记", "请先打开一本书")
            return
        # 获取选中文本
        try:
            selected = self.reader_text.get(tk.SEL_FIRST, tk.SEL_LAST)
        except tk.TclError:
            selected = ""
        note_text = simpledialog.askstring("添加笔记", "笔记内容:", initialvalue=selected)
        if note_text:
            self.dm.add_note(self.current_book_id, note_text,
                              offset=self.current_offset, chapter=self._current_chapter())
            messagebox.showinfo("笔记", "笔记已保存")

    def show_notes(self):
        if not self.current_book:
            messagebox.showinfo("笔记", "请先打开一本书")
            return
        notes = self.dm.get_notes(self.current_book_id)
        if not notes:
            messagebox.showinfo("笔记", "暂无笔记")
            return
        win = tk.Toplevel(self.root)
        win.title(f"笔记 ({len(notes)})")
        win.geometry("550x450")
        text = tk.Text(win, font=("Arial", 11), wrap=tk.WORD)
        scroll = ttk.Scrollbar(win, orient=tk.VERTICAL, command=text.yview)
        text.configure(yscrollcommand=scroll.set)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        text.pack(fill=tk.BOTH, expand=True)
        for i, note in enumerate(notes):
            text.insert(tk.END, f"--- 笔记 {i+1} (偏移 {note['offset']}) ---\n")
            text.insert(tk.END, f"{note['text']}\n\n")
        text.config(state=tk.DISABLED)
        tk.Button(win, text="关闭", command=win.destroy).pack(pady=5)

    def _current_chapter(self):
        """获取当前位置所属章节标题。"""
        if not self.current_book or not self.current_book.get("toc"):
            return ""
        toc = self.current_book["toc"]
        current = ""
        for entry in toc:
            if entry["offset"] <= self.current_offset:
                current = entry["title"]
            else:
                break
        return current

    # ---- TTS 朗读（Windows PowerShell） ----
    def toggle_tts(self):
        if not self.current_book:
            messagebox.showinfo("TTS", "请先打开一本书")
            return
        if self._tts_active:
            self._stop_tts()
        else:
            self._start_tts()

    def _start_tts(self):
        self._tts_active = True
        messagebox.showinfo("TTS", "TTS 朗读已启动（仅 Windows）\n按 Ctrl+R 停止")
        self._tts_speak_page()

    def _tts_speak_page(self):
        if not self._tts_active or not self.current_book:
            return
        content = self.current_book["content"]
        page_text = content[self.current_offset:self.current_offset + self.page_size]
        # 使用 Windows PowerShell 语音合成（仅在 Windows 上有效）
        if sys.platform == "win32":
            try:
                import subprocess
                ps_text = page_text.replace("'", "''").replace("\n", " ")
                cmd = f"powershell -Command \"Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.Rate = {self.dm.get_setting('tts_rate', 0)}; $s.Speak('{ps_text[:500]}')\""
                subprocess.Popen(cmd, shell=True)
            except Exception:
                pass
        # 朗读完后自动翻页
        self._tts_job = self.root.after(8000, self._tts_next_page)

    def _tts_next_page(self):
        if not self._tts_active:
            return
        self._next_page()
        self._tts_speak_page()

    def _stop_tts(self):
        self._tts_active = False
        if self._tts_job:
            self.root.after_cancel(self._tts_job)
            self._tts_job = None
        if sys.platform == "win32":
            try:
                import subprocess
                subprocess.Popen("powershell -Command \"Get-Process -Name powershell -ErrorAction SilentlyContinue | Stop-Process\"", shell=True)
            except Exception:
                pass

    # ---- 自动翻页 ----
    def toggle_auto_flip(self):
        if not self.current_book:
            messagebox.showinfo("自动翻页", "请先打开一本书")
            return
        if self._auto_flip_active:
            self._auto_flip_active = False
            if self._auto_flip_job:
                self.root.after_cancel(self._auto_flip_job)
                self._auto_flip_job = None
            messagebox.showinfo("自动翻页", "自动翻页已停止")
        else:
            interval = self.dm.get_setting("auto_flip_interval", 5000)
            if interval <= 0:
                interval = simpledialog.askinteger("自动翻页", "翻页间隔（毫秒）:", initialvalue=5000, minvalue=1000, maxvalue=60000)
                if not interval:
                    return
                self.dm.set_setting("auto_flip_interval", interval)
            self._auto_flip_active = True
            messagebox.showinfo("自动翻页", f"自动翻页已启动（间隔 {interval}ms）\n按 Ctrl+A 停止")
            self._auto_flip_tick()

    def _auto_flip_tick(self):
        if not self._auto_flip_active:
            return
        self._next_page()
        interval = self.dm.get_setting("auto_flip_interval", 5000)
        self._auto_flip_job = self.root.after(interval, self._auto_flip_tick)

    # ---- 格式转换 ----
    def convert_txt_to_epub(self):
        path = filedialog.askopenfilename(
            title="选择 TXT 文件",
            filetypes=[("文本文件", "*.txt"), ("所有文件", "*.*")]
        )
        if not path:
            return
        output = filedialog.asksaveasfilename(
            title="保存 EPUB",
            defaultextension=".epub",
            filetypes=[("EPUB", "*.epub")]
        )
        if not output:
            return
        try:
            from core import converter
            result = converter.convert(path, output)
            messagebox.showinfo("转换完成", f"EPUB 已生成:\n{result}")
        except Exception as e:
            messagebox.showerror("转换失败", str(e))

    # ---- 重命名 / 文件夹 ----
    def rename_book(self, book):
        new_title = simpledialog.askstring("重命名", "新书名:", initialvalue=book["title"])
        if new_title:
            bid = self._book_id(book)
            self.dm.rename_book(bid, new_title)
            self.refresh_bookshelf()

    def move_book_to_folder(self, book):
        folders = self.dm.get_setting("folders", ["默认"])
        if isinstance(folders, str):
            folders = ["默认"]
        folder = simpledialog.askstring("移动到文件夹", "文件夹名称:", initialvalue=book.get("folder", "默认"))
        if folder:
            bid = self._book_id(book)
            self.dm.set_folder(bid, folder)
            self.refresh_bookshelf()

    # ---- 全屏 ----
    def toggle_fullscreen(self):
        is_full = self.root.attributes("-fullscreen")
        self.root.attributes("-fullscreen", not is_full)

    # ---- 密码锁 ----
    def set_password(self):
        pwd = simpledialog.askstring("设置密码锁", "请输入密码:", show="*")
        if pwd:
            confirm = simpledialog.askstring("确认密码", "请再次输入密码:", show="*")
            if pwd == confirm:
                self.dm.set_password(pwd)
                messagebox.showinfo("密码锁", "密码锁已设置")
            else:
                messagebox.showerror("错误", "两次密码不一致")

    def clear_password(self):
        if not self.dm.has_password():
            messagebox.showinfo("密码锁", "未设置密码锁")
            return
        pwd = simpledialog.askstring("清除密码锁", "请输入当前密码:", show="*")
        if pwd and self.dm.verify_password(pwd):
            self.dm.set_setting("password_hash", "")
            messagebox.showinfo("密码锁", "密码锁已清除")
        else:
            messagebox.showerror("错误", "密码错误")

    def _show_login(self):
        """启动时密码验证。"""
        if not self.dm.has_password():
            return True
        win = tk.Toplevel(self.root)
        win.title("应用密码锁")
        win.geometry("320x160")
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()
        tk.Label(win, text="请输入应用密码", font=("Arial", 12)).pack(pady=10)
        entry = tk.Entry(win, show="*", font=("Arial", 14), justify="center")
        entry.pack(pady=5, padx=20, fill=tk.X)
        entry.focus_set()
        result = {"ok": False}

        def verify():
            if self.dm.verify_password(entry.get()):
                result["ok"] = True
                win.destroy()
            else:
                messagebox.showerror("错误", "密码错误", parent=win)
                entry.delete(0, tk.END)

        tk.Button(win, text="解锁", command=verify, width=10).pack(pady=10)
        entry.bind("<Return>", lambda e: verify())
        win.protocol("WM_DELETE_WINDOW", lambda: (win.destroy(), self.root.quit()))
        self.root.wait_window(win)
        return result["ok"]

    # ---- 备份恢复 ----
    def backup_data(self):
        path = filedialog.asksaveasfilename(
            title="备份数据",
            defaultextension=".zip",
            initialfile="novel_reader_backup.zip",
            filetypes=[("ZIP", "*.zip")]
        )
        if path:
            try:
                self.dm.backup(path)
                messagebox.showinfo("备份", f"数据已备份到:\n{path}")
            except Exception as e:
                messagebox.showerror("备份失败", str(e))

    def restore_data(self):
        path = filedialog.askopenfilename(
            title="恢复数据",
            filetypes=[("ZIP", "*.zip"), ("所有文件", "*.*")]
        )
        if path:
            if messagebox.askyesno("确认", "恢复数据将覆盖当前数据，确定继续？"):
                if self.dm.restore(path):
                    messagebox.showinfo("恢复", "数据已恢复，正在刷新...")
                    self.refresh_bookshelf()
                else:
                    messagebox.showerror("恢复失败", "备份文件无效或损坏")

    # ---- 阅读统计 ----
    def show_stats(self):
        total = self.dm.get_reading_time()
        books = self.dm.get_books(include_hidden=True)
        daily = self.dm._data.get("stats", {}).get("daily", {})
        win = tk.Toplevel(self.root)
        win.title("阅读统计")
        win.geometry("400x500")
        text = tk.Text(win, font=("Arial", 11), wrap=tk.WORD)
        scroll = ttk.Scrollbar(win, orient=tk.VERTICAL, command=text.yview)
        text.configure(yscrollcommand=scroll.set)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        text.pack(fill=tk.BOTH, expand=True)
        text.insert(tk.END, f"总阅读时长: {total // 3600}小时 {(total % 3600) // 60}分钟\n")
        text.insert(tk.END, f"书架书籍: {len(books)} 本\n")
        text.insert(tk.END, f"已设置密码锁: {'是' if self.dm.has_password() else '否'}\n")
        text.insert(tk.END, "\n--- 各书阅读时长 ---\n")
        for book in books:
            bid = self._book_id(book)
            t = self.dm.get_reading_time(bid)
            if t > 0:
                text.insert(tk.END, f"  《{book['title']}》: {t // 60}分钟\n")
        if daily:
            text.insert(tk.END, "\n--- 每日阅读 ---\n")
            for date, seconds in sorted(daily.items(), reverse=True)[:30]:
                text.insert(tk.END, f"  {date}: {seconds // 60}分钟\n")
        text.config(state=tk.DISABLED)
        tk.Button(win, text="关闭", command=win.destroy).pack(pady=5)

    # ---- 关于 ----
    def _show_about(self):
        messagebox.showinfo("关于", f"{APP_NAME} v{APP_VERSION}\n\n纯 Python 跨平台小说阅读器\n支持 TXT/EPUB/MOBI/PDF/ZIP/MD/HTML\n完全离线，本地存储")


def main():
    root = tk.Tk()
    app = NovelReaderApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
