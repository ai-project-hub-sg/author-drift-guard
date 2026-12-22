#!/usr/bin/env bash
# author-drift-guard 安装脚本（Git Bash / Linux/macOS 通用）
# 用法:
#   ./install.sh                  # 仅挂载技能到各 agent 技能库
#   ./install.sh -r <repo>        # 同时把 pre-push 钩子装入该仓库
#   ./install.sh -u               # 移除挂载点
#   ./install.sh -f               # 冲突路径移动到备份后重建（不删除原内容）
set -euo pipefail
project="$(cd "$(dirname "$0")" && pwd)"
skill_src="$project/skill/author-drift-guard"
name='author-drift-guard'
home_dir="${USERPROFILE:-$HOME}"
appdata="${APPDATA:-$home_dir/.config}"
targets=(
  "$home_dir/.agents/skills/$name"
  "$appdata/devin/skills/$name"
  "$home_dir/.codex/skills/$name"
  "$home_dir/.claude/skills/$name"
)

fail() { echo "error: $*" >&2; exit 1; }

backup_path() {
  local p="$1" stamp
  stamp="$(date +%Y%m%d%H%M%S)"
  printf '%s.author-drift-guard-backup-%s' "$p" "$stamp"
}

move_to_backup() {
  local p="$1" b
  b="$(backup_path "$p")"
  while [ -e "$b" ] || [ -L "$b" ]; do b="${b}-x"; done
  mv -- "$p" "$b"
  echo "backup: $p -> $b"
}

link_points_to_skill() {
  local t="$1" target
  [ -L "$t" ] || return 1
  target="$(readlink "$t" 2>/dev/null)" || return 1
  [ "$target" = "$skill_src" ] && return 0
  if [ -d "$target" ] && [ -d "$skill_src" ]; then
    [ "$(cd "$target" 2>/dev/null && pwd -P)" = "$(cd "$skill_src" 2>/dev/null && pwd -P)" ] && return 0
  fi
  return 1
}

payload_dir_matches() {
  local t="$1"
  [ -d "$t" ] && [ ! -L "$t" ] || return 1
  diff -qr "$skill_src" "$t" >/dev/null 2>&1
}

remove_exact_payload_dir() {
  local t="$1"
  payload_dir_matches "$t" || return 1
  rm -rf -- "$t"
  echo "removed exact legacy payload copy: $t"
}

link_dir() {  # $1=target $2=src —— Windows 用 junction，否则 symlink
  local t="$1" s="$2"
  mkdir -p "$(dirname "$t")"
  if [ -L "$t" ]; then
    if link_points_to_skill "$t"; then
      rm -f "$t"
    elif [ "$force" = 1 ]; then
      move_to_backup "$t"
    else
      echo "error: 已存在指向其他位置的链接，未删除: $t（可用 -f 备份后重建）" >&2
      return 1
    fi
  elif [ -e "$t" ]; then
    if payload_dir_matches "$t"; then
      remove_exact_payload_dir "$t" || return 1
    elif [ "$force" = 1 ]; then
      move_to_backup "$t"
    else
      echo "error: 已存在非链接路径，未删除: $t（可用 -f 备份后重建）" >&2
      return 1
    fi
  fi
  if command -v cmd >/dev/null 2>&1 && command -v cygpath >/dev/null 2>&1; then
    if cmd //c mklink //J "$(cygpath -w "$t")" "$(cygpath -w "$s")" >/dev/null 2>&1; then
      echo "junction: $t -> $s"
      return 0
    fi
  fi
  if MSYS=winsymlinks:nativestrict ln -s "$s" "$t" 2>/dev/null && [ -L "$t" ]; then
    echo "symlink: $t -> $s"
    return 0
  fi
  echo "error: 无法创建技能挂载点: $t" >&2
  return 1
}

find_python() {
  if command -v python3 >/dev/null 2>&1 && python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1; then return 0; fi
  if command -v python >/dev/null 2>&1 && python -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1; then return 0; fi
  if command -v py >/dev/null 2>&1 && py -3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1; then return 0; fi
  return 1
}

resolve_hooks_dir() {
  local repo="$1" hooks_dir
  hooks_dir="$(git -C "$repo" rev-parse --git-path hooks 2>/dev/null)" || return 1
  case "$hooks_dir" in
    /*|[A-Za-z]:/*) ;;
    *) hooks_dir="$repo/$hooks_dir" ;;
  esac
  printf '%s\n' "$hooks_dir"
}

copy_or_link() {
  local src="$1" dst="$2"
  if ln "$src" "$dst" 2>/dev/null; then
    echo "hardlink: $dst"
  else
    cp -- "$src" "$dst"
    echo "copy: $dst"
  fi
}

install_payload_file() {
  local src="$1" dst="$2"
  if [ -e "$dst" ] || [ -L "$dst" ]; then
    if cmp -s "$src" "$dst"; then
      echo "already current: $dst"
      return 0
    fi
    if [ "$force" != 1 ]; then
      echo "error: 已存在不同文件，未覆盖: $dst（可用 -f 备份后重建）" >&2
      return 1
    fi
    move_to_backup "$dst"
  fi
  copy_or_link "$src" "$dst"
}

repo=''; uninstall=0; force=0
while [ $# -gt 0 ]; do
  case "$1" in
    -r|--repo)
      [ $# -ge 2 ] || fail "$1 缺少路径参数"
      repo="$2"; shift
      ;;
    -u|--uninstall) uninstall=1 ;;
    -f|--force) force=1 ;;
    -h|--help) sed -n '1,7p' "$0"; exit 0 ;;
    *) fail "未知参数: $1" ;;
  esac
  shift
done

if [ "$uninstall" = 1 ]; then
  status=0
  for t in "${targets[@]}"; do
    if [ -L "$t" ]; then
      if link_points_to_skill "$t"; then
        rm -f "$t" && echo "removed link: $t" || status=1
      else
        echo "error: 链接目标不是当前技能目录，未删除: $t" >&2
        status=1
      fi
    elif [ -e "$t" ]; then
      if payload_dir_matches "$t"; then
        remove_exact_payload_dir "$t" || status=1
      else
        echo "error: 实际目录/文件无法证明归属，未删除: $t" >&2
        status=1
      fi
    fi
  done
  exit "$status"
fi

status=0
for t in "${targets[@]}"; do
  link_dir "$t" "$skill_src" || status=1
done
[ "$status" = 0 ] || exit "$status"

if [ -n "$repo" ]; then
  [ -d "$repo" ] || fail "仓库路径不存在: $repo"
  git -C "$repo" rev-parse --is-inside-work-tree >/dev/null 2>&1 || fail "不是 git 仓库: $repo"
  find_python || fail "未找到 Python >= 3.8；contract v2 hook 不能安全安装"

  hooks_dir="$(resolve_hooks_dir "$repo")" || fail "无法解析 git hooks 路径: $repo"
  mkdir -p "$hooks_dir"

  payload_names=("pre-push" "author_drift_guard.py" "mechanism.json")
  payload_sources=("$project/hooks/pre-push" "$project/hooks/author_drift_guard.py" "$project/mechanism.json")
  conflicts=0
  for i in "${!payload_names[@]}"; do
    dst="$hooks_dir/${payload_names[$i]}"
    src="${payload_sources[$i]}"
    if [ -e "$dst" ] || [ -L "$dst" ]; then
      if cmp -s "$src" "$dst"; then
        :
      elif [ "$force" = 1 ]; then
        :
      else
        echo "error: hooks 路径已有不同文件，未覆盖: $dst（可用 -f 备份后重建）" >&2
        conflicts=1
      fi
    fi
  done
  [ "$conflicts" = 0 ] || exit 1

  for i in "${!payload_names[@]}"; do
    install_payload_file "${payload_sources[$i]}" "$hooks_dir/${payload_names[$i]}"
  done
  chmod +x "$hooks_dir/pre-push" 2>/dev/null || true
  echo "hook payload installed: $hooks_dir"
fi
echo done.
