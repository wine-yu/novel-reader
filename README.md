# 小说阅读器 (Novel Reader)

纯 Python 实现的跨平台小说阅读器，支持桌面端（tkinter）与移动端（Kivy），无需服务器，数据全部本地存储。

## 特性

- **格式支持**：TXT、EPUB、MOBI/AZW/PRC、PDF（可选）、ZIP（自动提取）、Markdown、HTML
- **智能目录**：自动识别分卷（卷/部/篇/集）和章节（章/回/节），支持英文 Chapter
- **阅读体验**：分页/滚动、点击/按键翻页、字体/字号/行距/主题调节
- **书签笔记**：添加书签、选中文本添加笔记、全文搜索（支持正则）
- **简繁转换**：内置词典 + 外部 JSON 词典 + OpenCC（可选）三级回退
- **TTS 朗读**：Windows PowerShell 语音（桌面端）
- **格式转换**：TXT → EPUB（自动生成章节目录）
- **书架管理**：九宫格/列表切换、文件夹分类、评分、隐藏、重命名、删除
- **数据管理**：统一 JSON 存储，进度自动保存，阅读时长统计
- **备份恢复**：一键打包数据目录为 ZIP
- **隐私安全**：应用密码锁（SHA-256 哈希）
- **离线使用**：完全离线，无网络依赖

## 项目结构

```
novel_reader/
├── core/          # 核心解析层（纯标准库）
│   ├── __init__.py      # 统一入口 load_book()
│   ├── utils.py         # 目录识别、简繁转换、HTML提取
│   ├── txt_parser.py    # TXT 解析
│   ├── epub_parser.py   # EPUB 解析
│   ├── mobi_parser.py   # MOBI 解析（PalmDOC解压）
│   ├── pdf_parser.py    # PDF 解析（可选 PyPDF2）
│   ├── converter.py     # TXT→EPUB 转换
│   └── data_manager.py  # 用户数据读写
├── desktop/
│   └── main.py          # 桌面端（tkinter）
├── mobile/
│   ├── main.py          # 移动端（Kivy）
│   └── novel.kv         # Kivy 布局
├── data/
│   ├── dict_s2t.json    # 简繁词典
│   └── user_data.json   # 用户数据（自动生成）
├── tests/               # 测试套件
├── scripts/             # 构建脚本
├── .github/workflows/   # CI/CD 自动构建
├── config.ini
├── README.md
└── releases.md
```

## 快速开始

### 桌面端

```bash
# 无需额外依赖（PDF 支持需 pip install PyPDF2）
python desktop/main.py
```

### 移动端

```bash
pip install kivy
python mobile/main.py
```

### 作为库使用

```python
from core import load_book
book = load_book("novel.txt")
print(book["title"])
print(book["toc"])
print(book["content"][:500])
```

## 打包

### Windows EXE / MSI

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name NovelReader desktop/main.py
# MSI: 使用 NSIS 或 WiX 打包生成的 exe
```

### Android APK

```bash
pip install buildozer
buildozer android debug
```

## 测试

```bash
python -m pytest tests/ -v
```

## 许可证

MIT
