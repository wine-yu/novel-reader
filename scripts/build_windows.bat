@echo off
REM Windows 打包脚本：生成 exe 和 msi
REM 依赖：pip install pyinstaller nsis (或 WiX)

echo === 小说阅读器 Windows 打包 ===
echo.

echo [1/3] 清理旧构建...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist

echo [2/3] PyInstaller 打包 exe...
pyinstaller --onefile --windowed --name NovelReader --add-data "data;data" --add-data "config.ini;." desktop/main.py

if errorlevel 1 (
    echo PyInstaller 打包失败！
    exit /b 1
)

echo [3/3] 生成 MSI 安装包...
if exist "C:\Program Files (x86)\NSIS\makensis.exe" (
    "C:\Program Files (x86)\NSIS\makensis.exe" scripts\installer.nsi
) else (
    echo NSIS 未安装，跳过 MSI 生成。exe 位于 dist\NovelReader.exe
)

echo.
echo === 打包完成 ===
echo EXE: dist\NovelReader.exe
echo MSI: dist\NovelReader.msi (如已安装 NSIS)
