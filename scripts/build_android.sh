#!/bin/bash
# Android APK 打包脚本
# 依赖：pip install buildozer cython
# 需要 Java JDK、Android SDK/NDK（Buildozer 自动下载）

set -e
echo "=== 小说阅读器 Android 打包 ==="
echo ""

echo "[1/2] 安装依赖..."
pip install --quiet buildozer cython 2>/dev/null || true

echo "[2/2] Buildozer 编译 APK..."
buildozer android debug

echo ""
echo "=== 打包完成 ==="
echo "APK: bin/novelreader-1.1.0-arm64-v8a-debug.apk"
