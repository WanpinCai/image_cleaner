#!/usr/bin/env bash
# 一键创建 GitHub 仓库并推送（需已安装 gh：brew install gh）
set -euo pipefail

REPO_OWNER="WanpinCai"
REPO_NAME="image-cleaner"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

cd "$ROOT"

if ! command -v gh >/dev/null 2>&1; then
  echo "请先安装 GitHub CLI: brew install gh"
  exit 1
fi

if ! gh auth status >/dev/null 2>&1; then
  echo ">>> 即将打开浏览器登录 GitHub（仅需一次）"
  gh auth login -h github.com -p https -w
fi

echo ">>> 创建仓库 ${REPO_OWNER}/${REPO_NAME} 并推送..."
gh repo create "${REPO_OWNER}/${REPO_NAME}" \
  --public \
  --source=. \
  --remote=origin \
  --push \
  --description "Image watermark removal: FastAPI + Vue + OpenCV inpaint"

echo ""
echo "完成: https://github.com/${REPO_OWNER}/${REPO_NAME}"
