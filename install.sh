#!/usr/bin/env bash
# htipmp-worklog 一键安装脚本（macOS / Linux / WSL）
#
# 用法：
#   ./install.sh
#   DEST="$HOME/my-skills" ./install.sh
#   curl -fsSL https://raw.githubusercontent.com/YOUR_GITHUB_USER/htipmp-worklog/main/install.sh | bash
#
set -euo pipefail

SKILL_NAME="htipmp-worklog"
REPO="${REPO:-YOUR_GITHUB_USER/htipmp-worklog}"
BRANCH="${BRANCH:-main}"
DEST="${DEST:-${OPENCODE_SKILLS:-$HOME/.config/opencode/skills}}"
TARGET="$DEST/$SKILL_NAME"

step() { printf '\033[36m==> %s\033[0m\n' "$1"; }
ok()   { printf '\033[32mOK  %s\033[0m\n' "$1"; }
warn() { printf '\033[33m!!  %s\033[0m\n' "$1"; }

PYTHON=""
for candidate in python3 python; do
    if command -v "$candidate" >/dev/null 2>&1; then
        PYTHON="$candidate"
        break
    fi
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" >/dev/null 2>&1 && pwd)"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

# ---------- 1. 准备来源 ----------
if [ -f "$SCRIPT_DIR/SKILL.md" ]; then
    step "从本地仓库安装：$SCRIPT_DIR"
    SOURCE_DIR="$SCRIPT_DIR"
else
    if [ "$REPO" = "YOUR_GITHUB_USER/htipmp-worklog" ]; then
        echo "请先把脚本里的 REPO 改成实际仓库，例如：REPO=yourname/htipmp-worklog ./install.sh" >&2
        exit 1
    fi
    if command -v git >/dev/null 2>&1; then
        step "git clone https://github.com/$REPO.git ($BRANCH)"
        git clone --depth 1 --branch "$BRANCH" "https://github.com/$REPO.git" "$TMP_DIR/$SKILL_NAME" >/dev/null 2>&1 || {
            echo "git clone 失败，请确认仓库地址和分支。" >&2
            exit 1
        }
        SOURCE_DIR="$TMP_DIR/$SKILL_NAME"
    else
        step "下载 https://github.com/$REPO/archive/refs/heads/$BRANCH.tar.gz"
        curl -fsSL "https://github.com/$REPO/archive/refs/heads/$BRANCH.tar.gz" \
            | tar -xz -C "$TMP_DIR"
        SOURCE_DIR="$TMP_DIR/$SKILL_NAME-$BRANCH"
        if [ ! -d "$SOURCE_DIR" ]; then
            SOURCE_DIR="$(find "$TMP_DIR" -maxdepth 1 -type d -name "$SKILL_NAME-*" | head -n 1)"
        fi
        if [ -z "${SOURCE_DIR:-}" ] || [ ! -d "$SOURCE_DIR" ]; then
            echo "下载完成但找不到解压后的仓库目录。" >&2
            exit 1
        fi
    fi
fi

# ---------- 2. 安装文件 ----------
step "安装到 $TARGET"
mkdir -p "$TARGET"
cp "$SOURCE_DIR/SKILL.md" "$TARGET/SKILL.md"
for folder in scripts references; do
    if [ -d "$SOURCE_DIR/$folder" ]; then
        rm -rf "$TARGET/$folder"
        cp -R "$SOURCE_DIR/$folder" "$TARGET/$folder"
    fi
done
find "$TARGET" -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true
find "$TARGET" -name '*.pyc' -delete 2>/dev/null || true
ok "技能文件已安装"

# ---------- 3. 依赖检查 ----------
if [ -z "$PYTHON" ]; then
    warn "没有找到 Python，请先安装 Python 3.9+"
else
    if ! "$PYTHON" -c "import requests" >/dev/null 2>&1; then
        step "安装依赖 requests"
        "$PYTHON" -m pip install --user requests >/dev/null 2>&1 \
            || "$PYTHON" -m pip install requests >/dev/null 2>&1 \
            || warn "自动安装失败，请手动执行: $PYTHON -m pip install requests"
    else
        ok "requests 已安装"
    fi

    step "验证安装"
    "$PYTHON" "$TARGET/scripts/htipmp.py" --version
fi

# ---------- 4. 后续步骤 ----------
PY="$PYTHON"
[ -z "$PY" ] && PY="python3"
echo
echo "安装完成，下一步："
echo "  1) 打开 OpenCode，说一句：帮我写今天的日志"
echo "  2) 首次配置账号："
echo "     $PY \"$TARGET/scripts/htipmp.py\" setup --username <用户名>"
echo "  3) 检查登录状态："
echo "     $PY \"$TARGET/scripts/htipmp.py\" doctor"
echo
echo "卸载：删除目录 $TARGET 即可（账号配置在 ~/.config/opencode/htipmp.json，可单独删除）。"
