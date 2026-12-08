#!/bin/sh
# author-drift-guard :: 合成测试脚手架
# 用临时仓库 + 本地 bare remote 真实执行 git push，端到端验证 hooks/pre-push 行为。
# 用法: sh tests/run-tests.sh   （仓库根目录或任意目录执行均可）

set -u

here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
repo_root=$(CDPATH='' cd -- "$here/.." && pwd)
hook_src="$repo_root/hooks/pre-push"

pass=0
fail=0
failed_names=''

# ---- 框架 ------------------------------------------------------------------
ok() {
    pass=$((pass + 1))
    printf 'ok   %s\n' "$1"
}
ng() {
    fail=$((fail + 1))
    failed_names="$failed_names $1"
    printf 'FAIL %s\n' "$1"
    [ -n "$2" ] && printf '     %s\n' "$2"
}

# new_sandbox: 建临时目录（bare remote + work clone），hook 已装入 work/.git/hooks
new_sandbox() {
    sb=$(mktemp -d)
    git init -q --bare "$sb/remote.git"
    git init -q "$sb/work"
    (
        cd "$sb/work" || exit 1
        git checkout -q -b main 2>/dev/null || git symbolic-ref HEAD refs/heads/main
        git config user.name 'notebook'
        git config user.email 'nb@local'
        git remote add origin "$sb/remote.git"
    )
    mkdir -p "$sb/work/.git/hooks"
    cp "$hook_src" "$sb/work/.git/hooks/pre-push"
    chmod +x "$sb/work/.git/hooks/pre-push"
    echo "$sb"
}

# commit_as <dir> <name> <email> <msg>: 以指定作者身份提交空提交
commit_as() {
    (
        cd "$1" || exit 1
        git -c user.name="$2" -c user.email="$3" commit -q --allow-empty -m "$4"
    )
}

# try_push <dir> <command...>: 在 dir 中执行给定命令（通常是 git push 或带 env 前缀），
# 输出捕获到全局变量 out / rc
try_push() {
    out=$(cd "$1" && shift && "$@" 2>&1)
    rc=$?
}

cleanup() {
    [ -n "${sandboxes:-}" ] && rm -rf $sandboxes
    sandboxes=''
}
trap cleanup EXIT
sandboxes=''
track() { sandboxes="$sandboxes $1"; }

# ============================================================================
# 修正一：扫描范围 = 本次 push 新引入的提交
# ============================================================================

# T1: 平台 merge commit（他机推送）已在远端 → 从 main 拉新分支推送不得误报
test_platform_merge_not_reflagged() {
    sb=$(new_sandbox); track "$sb"
    w="$sb/work"
    # 本机正常身份提交并推送 main，建立基线
    commit_as "$w" 'notebook' 'nb@local' c1
    (cd "$w" && git push -q origin main) >/dev/null 2>&1
    # 「另一台机器/平台」推送平台身份的 merge commit 到 main
    o="$sb/other"
    git clone -q "$sb/remote.git" "$o" 2>/dev/null
    (cd "$o" && git config user.name 'other' && git config user.email 'o@x')
    commit_as "$o" 'ai-project-hub-sg' 'ai-project-hub@outlook.com' 'platform-merge'
    (cd "$o" && git push -q origin HEAD:main) >/dev/null 2>&1
    # 本机 fetch（ref 视图刷新），从 main 拉新分支，加自己提交，推新分支
    (cd "$w" && git fetch -q origin && git checkout -q -b feature origin/main)
    commit_as "$w" 'notebook' 'nb@local' c2
    try_push "$w" git push origin feature
    if [ "$rc" -eq 0 ]; then
        ok 'T1 平台 merge 经他机已在远端，推新分支不误报'
    else
        ng 'T1 平台 merge 经他机已在远端，推新分支不误报' "push 被拒: $(printf '%s' "$out" | grep -i 'pre-push' | head -1)"
    fi
}

# T2: 本地用错误身份做的新提交必须仍被命中（修正一不得削弱检测）
test_new_bad_identity_still_caught() {
    sb=$(new_sandbox); track "$sb"
    w="$sb/work"
    commit_as "$w" 'notebook' 'nb@local' c1
    (cd "$w" && git push -q origin main) >/dev/null 2>&1
    commit_as "$w" 'intruder' 'evil@x' c2
    try_push "$w" git push origin main
    if [ "$rc" -ne 0 ] && printf '%s' "$out" | grep -q 'intruder <evil@x>'; then
        ok 'T2 本地新提交的错误身份仍被命中'
    else
        ng 'T2 本地新提交的错误身份仍被命中' "rc=$rc 输出未检出 intruder"
    fi
}

# T3: 全新远端首发，全部历史均为新引入 → 历史里的错误身份必须命中
test_first_push_to_new_remote_scans_all() {
    sb=$(mktemp -d); track "$sb"
    git init -q --bare "$sb/r2.git"
    git init -q "$sb/w2"
    w="$sb/w2"
    (cd "$w" && git checkout -q -b main 2>/dev/null; git config user.name 'notebook'; git config user.email 'nb@local')
    mkdir -p "$w/.git/hooks"
    cp "$hook_src" "$w/.git/hooks/pre-push"; chmod +x "$w/.git/hooks/pre-push"
    commit_as "$w" 'notebook' 'nb@local' c1
    commit_as "$w" 'old-identity' 'old@x' c2
    (cd "$w" && git remote add r2 "$sb/r2.git")
    try_push "$w" git push r2 main
    if [ "$rc" -ne 0 ] && printf '%s' "$out" | grep -q 'old-identity <old@x>'; then
        ok 'T3 全新远端首发全历史受检'
    else
        ng 'T3 全新远端首发全历史受检' "rc=$rc"
    fi
}

# T4: 推已存在于远端其他分支的提交（分支指针推进）不视为新引入
test_already_on_remote_other_branch_not_scanned() {
    sb=$(new_sandbox); track "$sb"
    w="$sb/work"
    commit_as "$w" 'notebook' 'nb@local' c1
    (cd "$w" && git push -q origin main) >/dev/null 2>&1
    # dev 分支含错误身份提交，直接推上远端（此时用允许任意策略绕过？不行——直接他机推）
    o="$sb/other"
    git clone -q "$sb/remote.git" "$o" 2>/dev/null
    (cd "$o" && git config user.name 'other' && git config user.email 'o@x')
    commit_as "$o" 'someone' 's@x' c2
    (cd "$o" && git push -q origin HEAD:dev) >/dev/null 2>&1
    # 本机 fetch 后把本地 main 推进到 dev 的提交（fast-forward，无新提交引入）
    (cd "$w" && git fetch -q origin && git reset -q --hard origin/dev)
    try_push "$w" git push origin main
    if [ "$rc" -eq 0 ]; then
        ok 'T4 已在远端其他 ref 上的提交不重复受检'
    else
        ng 'T4 已在远端其他 ref 上的提交不重复受检' "push 被拒: $(printf '%s' "$out" | head -2 | tr '\n' ' ')"
    fi
}

# ============================================================================
# 修正二：本机上次推送身份基准
# ============================================================================

# T5: config 被改成新身份后，新身份提交必须被「上次推送身份」比对命中
#     （层 A 此时静默——author == 当前 config，全靠层 B 检出）
test_config_drift_caught_by_baseline() {
    sb=$(new_sandbox); track "$sb"
    w="$sb/work"
    commit_as "$w" 'notebook' 'nb@local' c1
    (cd "$w" && git push -q origin main) >/dev/null 2>&1
    # config 被（无意或有意）改成新身份
    (cd "$w" && git config user.name 'drifted' && git config user.email 'drift@x')
    commit_as "$w" 'drifted' 'drift@x' c2
    try_push "$w" git push origin main
    if [ "$rc" -ne 0 ] && printf '%s' "$out" | grep -q 'drifted <drift@x>'; then
        ok 'T5 config 漂移被上次推送身份基准命中'
    else
        ng 'T5 config 漂移被上次推送身份基准命中' "rc=$rc 输出: $(printf '%s' "$out" | head -3 | tr '\n' ' ')"
    fi
}

# T6: 命中信息须呈现上次推送身份，供人比对
test_drift_report_shows_baseline() {
    sb=$(new_sandbox); track "$sb"
    w="$sb/work"
    commit_as "$w" 'notebook' 'nb@local' c1
    (cd "$w" && git push -q origin main) >/dev/null 2>&1
    (cd "$w" && git config user.name 'drifted' && git config user.email 'drift@x')
    commit_as "$w" 'drifted' 'drift@x' c2
    try_push "$w" git push origin main
    if printf '%s' "$out" | grep -q 'notebook <nb@local>'; then
        ok 'T6 拦截报告呈现上次推送身份'
    else
        ng 'T6 拦截报告呈现上次推送身份' "$(printf '%s' "$out" | head -6 | tr '\n' ' ')"
    fi
}

# T7: 首次推送（无 reflog 基线）不拦截——即使作者与 config 一致，直接放行
test_first_push_no_baseline_passes() {
    sb=$(new_sandbox); track "$sb"
    w="$sb/work"
    commit_as "$w" 'notebook' 'nb@local' c1
    try_push "$w" git push origin main
    if [ "$rc" -eq 0 ]; then
        ok 'T7 首次推送无基线不拦截'
    else
        ng 'T7 首次推送无基线不拦截' "rc=$rc $(printf '%s' "$out" | head -2 | tr '\n' ' ')"
    fi
}

# T8: 身份不变的正常推送不拦截（层 B 无误报）
test_same_identity_passes() {
    sb=$(new_sandbox); track "$sb"
    w="$sb/work"
    commit_as "$w" 'notebook' 'nb@local' c1
    (cd "$w" && git push -q origin main) >/dev/null 2>&1
    commit_as "$w" 'notebook' 'nb@local' c2
    try_push "$w" git push origin main
    if [ "$rc" -eq 0 ]; then
        ok 'T8 同身份连续推送无层 B 误报'
    else
        ng 'T8 同身份连续推送无层 B 误报' "rc=$rc"
    fi
}

# T9: 有意变更经确认放行后，基线自愈——下一次同身份推送不再拦
test_baseline_self_heals_after_confirm() {
    sb=$(new_sandbox); track "$sb"
    w="$sb/work"
    commit_as "$w" 'notebook' 'nb@local' c1
    (cd "$w" && git push -q origin main) >/dev/null 2>&1
    (cd "$w" && git config user.name 'newme' && git config user.email 'new@x')
    commit_as "$w" 'newme' 'new@x' c2
    # 第一次：非交互被拒；用确认应答放行（模拟有意变更）
    try_push "$w" env AUTHOR_DRIFT_GUARD_ANSWER=yes git push origin main
    rc1=$rc
    commit_as "$w" 'newme' 'new@x' c3
    try_push "$w" git push origin main
    if [ "$rc1" -eq 0 ] && [ "$rc" -eq 0 ]; then
        ok 'T9 有意变更确认后基线自愈'
    else
        ng 'T9 有意变更确认后基线自愈' "rc1=$rc1 rc=$rc"
    fi
}

# T10: 允许身份名单中的身份不受层 B 影响（书面 attest 优先于基线）
test_allowlist_exempts_baseline_check() {
    sb=$(new_sandbox); track "$sb"
    w="$sb/work"
    commit_as "$w" 'notebook' 'nb@local' c1
    (cd "$w" && git push -q origin main) >/dev/null 2>&1
    cat > "$w/AGENTS.md" <<'EOF'
> ⚠️ **贡献者身份约定**（Author Identity Policy）
> 约定：每次单独询问
> 允许身份：teammate <t@x>
EOF
    commit_as "$w" 'teammate' 't@x' c2
    try_push "$w" git push origin main
    if [ "$rc" -eq 0 ]; then
        ok 'T10 允许身份名单内身份免层 B 检查'
    else
        ng 'T10 允许身份名单内身份免层 B 检查' "rc=$rc $(printf '%s' "$out" | head -2 | tr '\n' ' ')"
    fi
}

# ============================================================================
# 回归：既有行为
# ============================================================================

# T11: 约定「允许任意贡献者推送」直接放行
test_policy_allow_any_passes() {
    sb=$(new_sandbox); track "$sb"
    w="$sb/work"
    cat > "$w/AGENTS.md" <<'EOF'
> ⚠️ **贡献者身份约定**（Author Identity Policy）
> 约定：允许任意贡献者推送
EOF
    commit_as "$w" 'anyone' 'a@x' c1
    try_push "$w" git push origin main
    if [ "$rc" -eq 0 ]; then
        ok 'T11 允许任意贡献者约定放行'
    else
        ng 'T11 允许任意贡献者约定放行' "rc=$rc"
    fi
}

# T12: 约定「push 前必须统一作者」硬拦截（无 tty 也拦）
test_policy_unify_hard_blocks() {
    sb=$(new_sandbox); track "$sb"
    w="$sb/work"
    cat > "$w/AGENTS.md" <<'EOF'
> ⚠️ **贡献者身份约定**（Author Identity Policy）
> 约定：push 前必须统一作者
EOF
    commit_as "$w" 'notebook' 'nb@local' c1
    commit_as "$w" 'intruder' 'evil@x' c2
    try_push "$w" env AUTHOR_DRIFT_GUARD_ANSWER=yes git push origin main
    if [ "$rc" -ne 0 ]; then
        ok 'T12 统一约定硬拦截（确认应答无效）'
    else
        ng 'T12 统一约定硬拦截（确认应答无效）' "rc=$rc 竟被放行"
    fi
}

# ============================================================================
# 边界：多 ref 同推、tag 推送
# ============================================================================

# T13: 单次 push 多个 ref，任一引入坏作者即命中（顶点并集语义）
test_multi_ref_single_push_union() {
    sb=$(new_sandbox); track "$sb"
    w="$sb/work"
    commit_as "$w" 'notebook' 'nb@local' c1
    (cd "$w" && git push -q origin main) >/dev/null 2>&1
    (cd "$w" && git checkout -q -b feature)
    commit_as "$w" 'intruder' 'evil@x' c2
    (cd "$w" && git checkout -q main)
    try_push "$w" git push origin main feature
    if [ "$rc" -ne 0 ] && printf '%s' "$out" | grep -q 'intruder <evil@x>'; then
        ok 'T13 多 ref 同推并集扫描'
    else
        ng 'T13 多 ref 同推并集扫描' "rc=$rc"
    fi
}

# T14: 轻量 tag 指向已在远端的提交 → 无新引入，放行且不崩溃
test_lightweight_tag_nothing_new_passes() {
    sb=$(new_sandbox); track "$sb"
    w="$sb/work"
    commit_as "$w" 'notebook' 'nb@local' c1
    (cd "$w" && git push -q origin main) >/dev/null 2>&1
    (cd "$w" && git tag v1)
    try_push "$w" git push origin v1
    if [ "$rc" -eq 0 ]; then
        ok 'T14 轻量 tag 无新引入放行'
    else
        ng 'T14 轻量 tag 无新引入放行' "rc=$rc $(printf '%s' "$out" | head -2 | tr '\n' ' ')"
    fi
}

# T15: annotated tag 指向未推送的坏作者提交 → 命中（tag 对象须正确剥离）
test_annotated_tag_bad_author_caught() {
    sb=$(new_sandbox); track "$sb"
    w="$sb/work"
    commit_as "$w" 'notebook' 'nb@local' c1
    (cd "$w" && git push -q origin main) >/dev/null 2>&1
    commit_as "$w" 'intruder' 'evil@x' c2
    (cd "$w" && git tag -a v2 -m v2)
    try_push "$w" git push origin v2
    if [ "$rc" -ne 0 ] && printf '%s' "$out" | grep -q 'intruder <evil@x>'; then
        ok 'T15 annotated tag 新提交受检'
    else
        ng 'T15 annotated tag 新提交受检' "rc=$rc"
    fi
}

test_platform_merge_not_reflagged
test_new_bad_identity_still_caught
test_first_push_to_new_remote_scans_all
test_already_on_remote_other_branch_not_scanned
test_config_drift_caught_by_baseline
test_drift_report_shows_baseline
test_first_push_no_baseline_passes
test_same_identity_passes
test_baseline_self_heals_after_confirm
test_allowlist_exempts_baseline_check
test_policy_allow_any_passes
test_policy_unify_hard_blocks
test_multi_ref_single_push_union
test_lightweight_tag_nothing_new_passes
test_annotated_tag_bad_author_caught

echo
echo "通过 $pass / $((pass + fail))"
if [ "$fail" -gt 0 ]; then
    printf '失败:%s\n' "$failed_names"
    exit 1
fi
