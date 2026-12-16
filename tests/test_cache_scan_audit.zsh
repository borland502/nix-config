#!/usr/bin/env -S zsh -f
# cache-scan --audit and --session against a fixture HOME.
emulate -R zsh
setopt err_exit no_unset pipe_fail

repo_root=${0:A:h:h}
source $repo_root/tests/helpers/testlib.zsh
tmp=$(mktemp -d)
trap 'rm -rf -- $tmp' EXIT
# Keep configured native roots inside the fixture, including under direnv.
export HOME=$tmp/home
export XDG_CONFIG_HOME=$HOME/.config
export XDG_CACHE_HOME=$HOME/.cache
unset CODEX_HOME COPILOT_HOME CLAUDE_CONFIG_DIR CACHE_DIR AGENT_CACHE_CAPTURE_ROOT
mkdir -p $tmp/home/.cache/copilot/2026-09-01-pr-review/node_modules \
	$tmp/home/.config/copilot/session-state/recent \
	$tmp/home/.config/copilot/session-state/retained-session

cat >$tmp/home/.cache/copilot/session_recent.log <<'LOG'
## [2026-09-30 10:00:00] status=stdout
CMD: gh api graphql -F query=@/tmp/a.graphql
STDOUT:
jq: parse error: Invalid numeric literal
---
LOG
cat >$tmp/home/.cache/copilot/2026-09-01-pr-review/threads.graphql <<'EOF'
query { viewer { login } }
EOF
cat >$tmp/home/.cache/copilot/2026-09-01-pr-review/threads.jq <<'EOF'
.data.viewer.login
EOF
printf 'query { ignored }\n' >$tmp/home/.cache/copilot/2026-09-01-pr-review/node_modules/ignored.graphql
cat >$tmp/home/.config/copilot/session-state/recent/events.jsonl <<'JSONL'
{"type":"tool.execution_start","data":{"toolCallId":"one","toolName":"fixture-tool","arguments":"first"}}
{"type":"tool.execution_complete","data":{"toolCallId":"one","success":false,"error":"first failure"}}
{"type":"tool.execution_start","data":{"toolCallId":"two","toolName":"fixture-tool","arguments":"second"}}
{"type":"tool.execution_complete","data":{"toolCallId":"two","success":false,"error":"second failure"}}
JSONL
cat >$tmp/home/.cache/copilot/session_retained-session.log <<'LOG'
## [2026-08-01 10:00:00] status=stdout
CMD: echo retained-marker
STDOUT:
retained-marker
---
LOG
touch -t 202608011000 $tmp/home/.cache/copilot/session_retained-session.log

helper=$repo_root/chezmoi/dot_local/bin/executable_cache-scan
scripts=$($helper --scripts --days 30 --limit 1)
assert_contains "$scripts" 'github-review'
assert_contains "$scripts" '2026-09-01-pr-review/threads.graphql'
assert_not_contains "$scripts" 'TOOL ERRORS'
[[ ! -e $XDG_CACHE_HOME/agent-scan-index ]] || fail 'script inventory touched the transcript index'

audit=$($helper --audit --days 30 --limit 1)
assert_contains "$audit" 'ACTUAL TOOL ERRORS'
assert_contains "$audit" 'HEURISTIC FAILURE SIGNALS'
assert_contains "$audit" 'SCRIPT ARTIFACT FAMILIES'
assert_contains "$audit" 'github-review'
assert_contains "$audit" 'second failure'
assert_not_contains "$audit" 'first failure'
assert_not_contains "$audit" 'graphql      2'

retained=$($helper --session retained-session)
assert_contains "$retained" 'retained-marker'

# An agent shell whose PATH lacks the nix profiles resolves python3 to macOS's
# /usr/bin/python3 (3.9), which cannot import the scanner's 3.10+ annotations.
# Shadow python3 with one that fails the version probe and every real call:
# the helper must skip it rather than run with it.
mkdir -p "$tmp/old-python"
cat >"$tmp/old-python/python3" <<'SH'
#!/bin/sh
echo "fake pre-3.10 python3 invoked: $*" >&2
exit 1
SH
chmod +x "$tmp/old-python/python3"
old_first="$(HOME="$tmp/home" PATH="$tmp/old-python:$PATH" "$helper" --session retained-session 2>&1)"
assert_contains "$old_first" 'retained-marker'
assert_not_contains "$old_first" 'fake pre-3.10 python3 invoked'
print -r -- 'cache-scan-audit: ok'
