#!/usr/bin/env bash
# author-drift-guard 安装脚本（Git Bash / Linux/macOS 通用）
# 用法:
#   ./install.sh                          # 仅挂载技能到各 agent 技能库
#   ./install.sh -r <repo>                # 挂载技能并把 pre-push dispatcher+payload 装入该仓库
#   ./install.sh -r <repo> --migrate-existing  # 显式同意把既有第三方 pre-push 迁移为 pre-push.d/99-existing
#   ./install.sh -r <repo> --update       # 原子更新该仓库内已安装的 payload 与入口
#   ./install.sh -r <repo> --status       # 报告该仓库安装状态与版本一致性
#   ./install.sh -r <repo> -u             # 从该仓库卸载 hook（恢复迁移的第三方 hook）
#   ./install.sh -u                       # 移除各技能库挂载点（不动任何仓库 hook）
#   ./install.sh -f                       # 冲突/被修改组件先备份再重建（不删除原内容）
set -euo pipefail
project="$(cd "$(dirname "$0")" && pwd)"
home_dir="${USERPROFILE:-$HOME}"
appdata="${APPDATA:-$home_dir/.config}"
skill_libs=(
  "$home_dir/.agents/skills"
  "$appdata/devin/skills"
  "$home_dir/.codex/skills"
  "$home_dir/.claude/skills"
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

python_cmd=()
find_python() {
  if command -v python3 >/dev/null 2>&1 && python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1; then python_cmd=(python3); return 0; fi
  if command -v python >/dev/null 2>&1 && python -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1; then python_cmd=(python); return 0; fi
  if command -v py >/dev/null 2>&1 && py -3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1; then python_cmd=(py -3); return 0; fi
  return 1
}

repo=''; uninstall=0; force=0; migrate_existing=0; do_update=0; do_status=0
while [ $# -gt 0 ]; do
  case "$1" in
    -r|--repo)
      [ $# -ge 2 ] || fail "$1 缺少路径参数"
      repo="$2"; shift
      ;;
    -u|--uninstall) uninstall=1 ;;
    -f|--force) force=1 ;;
    --migrate-existing) migrate_existing=1 ;;
    --update) do_update=1 ;;
    --status) do_status=1 ;;
    -h|--help) sed -n '2,11p' "$0"; exit 0 ;;
    *) fail "未知参数: $1" ;;
  esac
  shift
done

mode_count=$((uninstall + do_update + do_status))
if [ "$mode_count" -gt 1 ]; then
  fail "-u/--update/--status 不能同时使用"
fi
if [ "$migrate_existing" = 1 ] && { [ "$uninstall" = 1 ] || [ "$do_update" = 1 ] || [ "$do_status" = 1 ]; }; then
  fail "--migrate-existing 只能配合安装使用"
fi
if [ -z "$repo" ] && { [ "$do_update" = 1 ] || [ "$do_status" = 1 ] || [ "$migrate_existing" = 1 ]; }; then
  fail "--update/--status/--migrate-existing 需要 -r <repo>"
fi

# 枚举 skill/ 下所有含 SKILL.md 的子目录：本仓除 author-drift-guard 外还携带机器级通用技能，
# 全部经链接挂载生效；新增技能只需放进 skill/<名字>/，无需改动本脚本。
# link_points_to_skill / payload_dir_matches 读取全局 skill_src，逐技能赋值后即对当前技能生效。
skill_names=()
for d in "$project/skill"/*/; do
  [ -f "${d}SKILL.md" ] || continue
  skill_names+=("$(basename "$d")")
done
if [ "${#skill_names[@]}" -eq 0 ]; then
  fail "未找到任何技能（$project/skill 下没有含 SKILL.md 的子目录）"
fi

if [ "$uninstall" = 1 ] && [ -z "$repo" ]; then
  status=0
  for name in "${skill_names[@]}"; do
    skill_src="$project/skill/$name"
    for lib in "${skill_libs[@]}"; do
      t="$lib/$name"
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
  done
  exit "$status"
fi

# 仓库 hook 生命周期操作（status/update/uninstall/install）统一委托 deploy.py,
# 与 install.ps1 共用同一实现,保证核心安全语义跨平台一致（CR-0002 C2-D5）。
run_deploy() {
  [ -d "$repo" ] || fail "仓库路径不存在: $repo"
  git -C "$repo" rev-parse --is-inside-work-tree >/dev/null 2>&1 || fail "不是 git 仓库: $repo"
  find_python || fail "未找到 Python >= 3.8；contract v2 hook 不能安全安装/操作"
  local deploy_args=("$1" "$repo" "--source-root" "$project")
  [ "$force" = 1 ] && deploy_args+=(--force)
  [ "$migrate_existing" = 1 ] && deploy_args+=(--migrate-existing)
  "${python_cmd[@]}" "$project/hooks/deploy.py" "${deploy_args[@]}"
}

if [ -n "$repo" ] && { [ "$uninstall" = 1 ] || [ "$do_update" = 1 ] || [ "$do_status" = 1 ]; }; then
  if [ "$uninstall" = 1 ]; then
    run_deploy uninstall
  elif [ "$do_update" = 1 ]; then
    run_deploy update
  else
    run_deploy status
  fi
  exit $?
fi

status=0
for name in "${skill_names[@]}"; do
  skill_src="$project/skill/$name"
  for lib in "${skill_libs[@]}"; do
    link_dir "$lib/$name" "$skill_src" || status=1
  done
done
[ "$status" = 0 ] || exit "$status"

if [ -n "$repo" ]; then
  run_deploy install || exit $?
fi
echo done.
