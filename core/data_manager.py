"""
统一用户数据管理。
JSON 文件存储（user_data.json），集中管理：书架、阅读进度、书签、笔记、评分、设置、阅读时长。
纯标准库。
"""
import os
import json
import time
import hashlib
import zipfile
import shutil

_DEFAULT_DATA = {
    "version": 1,
    "books": {},          # book_id -> {path, title, author, format, added_at, rating, hidden, folder, cover, last_read, progress}
    "progress": {},       # book_id -> {offset, chapter, percent, updated_at}
    "bookmarks": {},      # book_id -> [{"offset", "chapter", "note", "created_at"}]
    "notes": {},          # book_id -> [{"text", "offset", "chapter", "created_at"}]
    "settings": {
        "theme": "light",
        "font_family": "system",
        "font_size": 18,
        "line_spacing": 1.6,
        "brightness": 100,
        "page_mode": "scroll",  # scroll | paged
        "auto_flip_interval": 0,
        "tts_rate": 0,
        "password_hash": "",
        "reading_time": {},  # book_id -> seconds
    },
    "folders": ["默认"],
    "stats": {
        "total_reading_seconds": 0,
        "daily": {},
    },
}


class DataManager:
    """统一数据读写 API。"""

    def __init__(self, data_dir=None):
        if data_dir is None:
            data_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
        self.data_dir = data_dir
        os.makedirs(data_dir, exist_ok=True)
        self.data_file = os.path.join(data_dir, "user_data.json")
        self._data = None
        self.load()

    def load(self):
        """从磁盘加载数据，不存在则初始化。"""
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, "r", encoding="utf-8") as f:
                    self._data = json.load(f)
            except Exception:
                self._data = json.loads(json.dumps(_DEFAULT_DATA))
        else:
            self._data = json.loads(json.dumps(_DEFAULT_DATA))
        # 补全缺失字段
        for key, val in _DEFAULT_DATA.items():
            if key not in self._data:
                self._data[key] = val if not isinstance(val, (dict, list)) else json.loads(json.dumps(val))
        for key, val in _DEFAULT_DATA["settings"].items():
            if key not in self._data["settings"]:
                self._data["settings"][key] = val
        return self._data

    def save(self):
        """持久化到磁盘。"""
        try:
            tmp = self.data_file + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.data_file)
            return True
        except Exception:
            return False

    # ---- 书架 ----
    def add_book(self, book_id, path, title, author="", fmt="txt", cover=""):
        self._data["books"][book_id] = {
            "path": path,
            "title": title,
            "author": author,
            "format": fmt,
            "added_at": time.time(),
            "rating": 0,
            "hidden": False,
            "folder": "默认",
            "cover": cover,
            "last_read": 0,
            "progress": 0,
        }
        self.save()
        return self._data["books"][book_id]

    def remove_book(self, book_id):
        self._data["books"].pop(book_id, None)
        self._data["progress"].pop(book_id, None)
        self._data["bookmarks"].pop(book_id, None)
        self._data["notes"].pop(book_id, None)
        self.save()

    def get_books(self, include_hidden=False):
        if include_hidden:
            return list(self._data["books"].values())
        return [b for b in self._data["books"].values() if not b.get("hidden")]

    def update_book(self, book_id, **kwargs):
        if book_id in self._data["books"]:
            self._data["books"][book_id].update(kwargs)
            self.save()

    def rename_book(self, book_id, new_title):
        self.update_book(book_id, title=new_title)

    def set_rating(self, book_id, rating):
        self.update_book(book_id, rating=max(0, min(5, int(rating))))

    def set_hidden(self, book_id, hidden):
        self.update_book(book_id, hidden=bool(hidden))

    def set_folder(self, book_id, folder):
        self.update_book(book_id, folder=folder)

    # ---- 阅读进度 ----
    def save_progress(self, book_id, offset, chapter="", percent=0):
        self._data["progress"][book_id] = {
            "offset": offset,
            "chapter": chapter,
            "percent": percent,
            "updated_at": time.time(),
        }
        self._data["books"].get(book_id, {}).update({
            "last_read": time.time(),
            "progress": percent,
        })
        self.save()

    def get_progress(self, book_id):
        return self._data["progress"].get(book_id, {"offset": 0, "chapter": "", "percent": 0})

    # ---- 书签 ----
    def add_bookmark(self, book_id, offset, chapter="", note=""):
        if book_id not in self._data["bookmarks"]:
            self._data["bookmarks"][book_id] = []
        self._data["bookmarks"][book_id].append({
            "offset": offset,
            "chapter": chapter,
            "note": note,
            "created_at": time.time(),
        })
        self.save()

    def get_bookmarks(self, book_id):
        return self._data["bookmarks"].get(book_id, [])

    def remove_bookmark(self, book_id, index):
        if book_id in self._data["bookmarks"] and 0 <= index < len(self._data["bookmarks"][book_id]):
            self._data["bookmarks"][book_id].pop(index)
            self.save()

    # ---- 笔记 ----
    def add_note(self, book_id, text, offset=0, chapter=""):
        if book_id not in self._data["notes"]:
            self._data["notes"][book_id] = []
        self._data["notes"][book_id].append({
            "text": text,
            "offset": offset,
            "chapter": chapter,
            "created_at": time.time(),
        })
        self.save()

    def get_notes(self, book_id):
        return self._data["notes"].get(book_id, [])

    # ---- 设置 ----
    def get_setting(self, key, default=None):
        return self._data["settings"].get(key, default)

    def set_setting(self, key, value):
        self._data["settings"][key] = value
        self.save()

    def get_settings(self):
        return dict(self._data["settings"])

    # ---- 密码锁 ----
    def set_password(self, password):
        h = hashlib.sha256(password.encode("utf-8")).hexdigest()
        self.set_setting("password_hash", h)

    def verify_password(self, password):
        stored = self.get_setting("password_hash", "")
        if not stored:
            return True  # 未设置密码
        h = hashlib.sha256(password.encode("utf-8")).hexdigest()
        return h == stored

    def has_password(self):
        return bool(self.get_setting("password_hash", ""))

    # ---- 阅读时长统计 ----
    def add_reading_time(self, book_id, seconds):
        rt = self._data["settings"].get("reading_time", {})
        rt[book_id] = rt.get(book_id, 0) + seconds
        self._data["settings"]["reading_time"] = rt
        self._data["stats"]["total_reading_seconds"] = self._data["stats"].get("total_reading_seconds", 0) + seconds
        today = time.strftime("%Y-%m-%d")
        daily = self._data["stats"].get("daily", {})
        daily[today] = daily.get(today, 0) + seconds
        self._data["stats"]["daily"] = daily
        self.save()

    def get_reading_time(self, book_id=None):
        if book_id:
            return self._data["settings"].get("reading_time", {}).get(book_id, 0)
        return self._data["stats"].get("total_reading_seconds", 0)

    # ---- 备份恢复 ----
    def backup(self, output_path):
        """将 data 目录打包为 ZIP。"""
        with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for root, dirs, files in os.walk(self.data_dir):
                for fn in files:
                    fp = os.path.join(root, fn)
                    arcname = os.path.relpath(fp, os.path.dirname(self.data_dir))
                    zf.write(fp, arcname)
        return output_path

    def restore(self, backup_path):
        """从 ZIP 恢复数据目录。"""
        if not os.path.exists(backup_path):
            return False
        try:
            parent = os.path.dirname(self.data_dir)
            with zipfile.ZipFile(backup_path, "r") as zf:
                zf.extractall(parent)
            self.load()
            return True
        except Exception:
            return False

    # ---- 全文搜索 ----
    def search_in_book(self, book_id, query, regex=False, case_sensitive=False):
        """在指定书籍全文中搜索。需要书籍已加载内容（由调用方传入 content）。"""
        # 此方法仅提供接口，实际搜索由 UI 层传入 content 执行
        pass

    @staticmethod
    def search_text(content, query, regex=False, case_sensitive=False):
        """静态方法：在文本中搜索，返回 [(offset, match_text), ...]。"""
        if not content or not query:
            return []
        flags = 0 if case_sensitive else re.IGNORECASE
        results = []
        if regex:
            try:
                for m in re.finditer(query, content, flags):
                    results.append((m.start(), m.group()))
            except re.error:
                return []
        else:
            if not case_sensitive:
                content_lower = content.lower()
                query_lower = query.lower()
                start = 0
                while True:
                    idx = content_lower.find(query_lower, start)
                    if idx == -1:
                        break
                    results.append((idx, content[idx:idx + len(query)]))
                    start = idx + 1
            else:
                start = 0
                while True:
                    idx = content.find(query, start)
                    if idx == -1:
                        break
                    results.append((idx, content[idx:idx + len(query)]))
                    start = idx + 1
        return results


import re  # noqa: E402  (放在末尾避免循环)
