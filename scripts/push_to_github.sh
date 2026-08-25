#!/bin/bash
# ============================================================
# 小说阅读器 - 一键创建 GitHub 仓库并推送所有版本
# ============================================================
# 使用方法：
#   1. 设置 GitHub Token: export GITHUB_TOKEN="your_token"
#      或在 GitHub 上生成 Personal Access Token (repo 权限)
#   2. 运行: bash scripts/push_to_github.sh
#   3. 脚本会自动创建 public 仓库 novel-reader，
#      推送所有代码和 tag，并为每个 tag 创建 Release
# ============================================================

set -e

REPO_NAME="novel-reader"
REPO_DESC="纯 Python 跨平台小说阅读器 - 支持 TXT/EPUB/MOBI/PDF/ZIP/MD/HTML，桌面端(tkinter)+移动端(Kivy)，完全离线"

# 检查 Token
if [ -z "$GITHUB_TOKEN" ]; then
    echo "错误: 请先设置 GITHUB_TOKEN 环境变量"
    echo "  export GITHUB_TOKEN=\"your_personal_access_token\""
    echo "在 https://github.com/settings/tokens 生成 (勾选 repo 权限)"
    exit 1
fi

echo "=== 小说阅读器 GitHub 推送脚本 ==="
echo ""

# 获取用户名
USERNAME=$(curl -s -H "Authorization: token $GITHUB_TOKEN" https://api.github.com/user | python3 -c "import sys,json; print(json.load(sys.stdin).get('login',''))")
if [ -z "$USERNAME" ]; then
    echo "错误: Token 无效或无法获取用户信息"
    exit 1
fi
echo "GitHub 用户: $USERNAME"
echo ""

# 创建仓库（如果不存在）
echo "[1/5] 检查/创建 GitHub 仓库..."
HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" -H "Authorization: token $GITHUB_TOKEN" "https://api.github.com/repos/$USERNAME/$REPO_NAME")
if [ "$HTTP_CODE" = "404" ]; then
    curl -s -X POST -H "Authorization: token $GITHUB_TOKEN" -H "Accept: application/vnd.github+json" \
        https://api.github.com/user/repos \
        -d "{\"name\":\"$REPO_NAME\",\"description\":\"$REPO_DESC\",\"private\":false,\"auto_init\":false}" > /dev/null
    echo "  已创建公开仓库: $REPO_NAME"
else
    echo "  仓库已存在: $REPO_NAME"
fi

# 添加远程
echo "[2/5] 配置 git 远程..."
REMOTE_URL="https://$GITHUB_TOKEN@github.com/$USERNAME/$REPO_NAME.git"
if git remote get-url origin 2>/dev/null; then
    git remote set-url origin "$REMOTE_URL"
else
    git remote add origin "$REMOTE_URL"
fi

# 推送代码
echo "[3/5] 推送代码到 main 分支..."
git branch -M main
git push -u origin main --force

# 推送所有 tag
echo "[4/5] 推送所有版本标签..."
git push origin --tags --force

# 为每个 tag 创建 Release
echo "[5/5] 创建 GitHub Releases..."
for TAG in $(git tag -l 'v*' | sort -V); do
    echo "  创建 Release: $TAG"
    # 获取该版本的更新日志
    BODY=$(python3 -c "
import re
with open('releases.md', 'r') as f:
    content = f.read()
# 提取对应版本的段落
pattern = r'(## $TAG.*?)(?=\n## |\Z)'
m = re.search(pattern.replace('\$TAG', '$TAG'), content, re.DOTALL)
if m:
    print(m.group(1).strip())
else:
    print('$TAG 版本发布')
")
    # 创建 Release
    curl -s -X POST -H "Authorization: token $GITHUB_TOKEN" -H "Accept: application/vnd.github+json" \
        "https://api.github.com/repos/$USERNAME/$REPO_NAME/releases" \
        -d "{\"tag_name\":\"$TAG\",\"name\":\"$TAG\",\"body\":\"$(echo "$BODY" | python3 -c 'import sys,json; print(json.dumps(sys.stdin.read())[1:-1])')\",\"draft\":false,\"prerelease\":false}" > /dev/null
    echo "    ✓ $TAG Release 已创建"
done

echo ""
echo "=== 推送完成 ==="
echo "仓库地址: https://github.com/$USERNAME/$REPO_NAME"
echo "Releases: https://github.com/$USERNAME/$REPO_NAME/releases"
echo ""
echo "提示: 推送 tag 后，GitHub Actions 会自动构建 EXE/MSI/APK 并上传到对应 Release。"
echo "      构建进度: https://github.com/$USERNAME/$REPO_NAME/actions"
