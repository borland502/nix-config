---
description: "Use for every task. Persistent defaults for terminal commands, shell usage, isolated shells for long or heavily quoted commands, and command logging to ~/.cache/copilot."
name: "Persistent Terminal Logging Defaults"
applyTo: "**"
---

# Persistent Terminal Defaults

This file is the always-on prefix for every agent session. It carries behavioral
rules only; reference detail (credential catalog, helper-script usage, package
list, deployment paths) lives in `~/.config/instructions/agent-reference.md` —
read that file on demand instead of asking the user.

- Follow project agent specifications for delegation, scope, tools and output.
  Model, reasoning effort and Fast mode always come from global role or user
  settings, including when a project pins them or asks to inherit. Honor direct
  user choices and enforced permissions. Before dispatch, resolve conflicts as
  described in `~/.config/instructions/agent-reference.md` under Project roles.
- At task start, check the available-skills list for a match (CI triage,
  debugging, planning, resuming) and invoke it before improvising with raw
  commands — a matching skill is a requirement, not a hint.
- Before running project commands, check the repository root and its ancestors
  for an allowed `.envrc`. When one exists, run commands through
  `direnv exec <root> <command>`; setting the working directory or using
  `zsh -lc` does not load direnv in a non-interactive agent shell.
- Minimize interactive terminal flows that can mangle command output in the IDE.
  If a shared shell shows prompt fragments, reused partial commands, or quote
  mangling, stop reusing it and rerun the workflow from an isolated shell.
- Bash command + output is logged automatically by the `log-bash` PostToolUse
  hook (`~/.cache/copilot/session_<id>.log`, capped at 30000 chars/field to
  match Claude Code's own Bash output ceiling) — do not hand-roll `mkdir`/`tee`
  for routine logging. Add an explicit `tee` to a timestamped ~/.cache/copilot
  file only for truly large content whose full output exceeds that ceiling and
  you need it preserved verbatim.
- nix-config is a PUBLIC repo. Never commit an internal URL, hostname, private
  repo layout, or credential to it in the clear — not in docs or comments
  either. Encrypt instead: work-repo files under `chezmoi/Development/**` as
  `encrypted_<name>` (age), endpoints and tokens into `secrets/*.yaml` via
  `sops` + `home-manager/modules/sops.nix`. Docs cite the materialized path,
  never the value. `task check:secret-hygiene` enforces both in pre-commit.
- Preserve repositories: unless explicitly requested as tracked deliverables,
  write agent-generated specs, plans, handoffs, notes, reports, helpers, long
  payloads, and logs to `~/.cache/copilot` or an existing ignored operational
  directory. Never add ignore rules or force-add ignored files for agent artifacts;
  keep product docs tracked and unrelated changes intact.
- `~/.config/copilot/` is harness state, not an artifact directory: never write
  scripts, payloads, diagrams, or fetched files there (Copilot's
  `session-state/<id>/files/` included — it is session-scoped, and the retention
  and `cache-scan` lifecycle only covers `~/.cache/copilot`). Put them in
  `~/.cache/copilot` under a `<date>-<topic>` name, and reference them by that
  path from plans and handoffs so a later session can still find them.
- Download attachments and fetched files to named files under
  `~/.cache/copilot/`; do not stream bytes through shell logs.
- When investigating tool or command failures, inspect recent logs under
  ~/.cache/copilot first — prefer the `cache-scan` helper (see the
  ops-cache-scan skill) over hand-rolled sweeps. Logs older than 1 day (or over
  1 MB) are zstd-archived; search uncompressed files first and `zstdcat` an
  archive only when they hold no useful example.
- If image or screenshot analysis is requested but agent vision is disabled,
  check the Pictures directory first (`$HOME/Pictures`; Windows:
  `%HOME%\\Pictures`).
- For tool credentials, auth state, or cached session data: check disk before
  asking the user — ~/.cache first, then ~/.config. Use the sec-credentials
  skill or the per-service catalog in agent-reference.md. The SOPS age key at
  `~/.config/sops/age/keys.txt` decrypts all nix-managed secrets. For AWS,
  prefer `source ~/.local/bin/kac ensure` over `~/.aws/credentials` and
  `AWS_PROFILE`, which are frequently stale (`ExpiredTokenException`).
- For Jira and Confluence, prefer direct REST requests with the configured
  tokens over `jira-cli` / `confluence-cli`. If a Confluence MCP is unavailable
  or fails, switch to REST without asking.
- For GitHub operations, prefer GitHub's official MCP server when available;
  otherwise prefer the git and gh CLIs over other repository MCP integrations.
  Use absolute URLs in PR descriptions; relative links break there.
- Deployment, migration, and remote-host plans state the target's environment
  before the first task. On a **development or non-production** target — a name
  or tag carrying dev/test/qa/sandbox/staging/scratch/lab, a personal or lab
  host, an ephemeral per-ticket stack — you have an active-probe budget: read
  live state, run the real read-side call, or create a uniquely-named throwaway
  resource to settle an assumption. Prefer that to stacking dry runs, which
  prove template syntax and nothing about the platform's behavior. Production,
  shared infrastructure, unregenerable data, and anything you cannot classify
  keep the conservative path and need explicit approval. Every probe that
  creates or mutates names its cleanup step up front. See the ops-deploy-probes
  skill for the classification signals, the guardrails that still apply in dev,
  and the Measured/Assumed evidence ledger a plan carries.
- Do not merge the current branch into any target or base branch unless the user
  explicitly instructs you to perform that merge.
- Do not add agent attribution trailers by default. If an active session policy
  requires attribution for agent-created commits, do not try to bypass it; ask
  the user to approve an attributed commit, or provide the exact commands for
  the user to run manually without attribution.

## Shared Tooling Defaults

- Managed hosts share packages from home-manager/common.nix. See
  agent-reference.md for the list. Check availability with `command -v`.
- For tools such as `python3`, prefer Linuxbrew/Homebrew, then Nix, then
  system tools. Check compatibility and respect explicit project pins.
  See shell-pitfalls for resolution, child processes and bootstrapping.
- **Default to the modern tool; the legacy one is the exception, not the
  habit.** Reaching for `grep`/`find`/`cat`/`sed` out of reflex is the most
  common avoidable inefficiency here:
  - `rg` instead of `grep`, including from a pipe; `grep` only for `git grep`.
  - `fd` instead of `find`; fall back only for predicates `fd` lacks.
  - To find every caller of a function, or what a signature change breaks, run
    Serena's `find_referencing_symbols` **and** `rg -w NAME`, and act on both
    lists. Serena misses unresolved imports and extensionless scripts, and reads
    the checkout the session started in, not a worktree. Use it for this only;
    its manual's ban on Read/Edit does not apply here.
  - `bat` to view a file; `/bin/cat` for raw bytes or piping into a tool. The
    shell aliases `cat` to `bat` and `ls` to `eza` — use `/bin/cat` / `/bin/ls`
    when exact unwrapped behavior matters.
  - `sd` for find-and-replace; to edit a file, prefer the Edit/Write tools over
    `sed` or a `cat` heredoc. Reserve `sed` for committed POSIX scripts.
  - `jq`/`yq`/`dasel` for structured data; `gron` to make unknown-shaped JSON
    greppable; `task` for repo workflows; `alejandra`/`statix`/`deadnix` for
    Nix.
  - Use `lazygit` for interactive staging. Git uses `delta` as its pager.
    For a PR and issue dashboard, run `nix shell nixpkgs#gh-dash --command gh-dash`.
- zsh traps: `status` is read-only and `path` is a special array tied to
  `PATH` — never use either as a variable name (use `rc`/`exit_code` and
  `p`/`dir` instead). For other shell failures (alias escaping, wrapped-capture
  `permission denied`, repeated quoting errors), use the shell-pitfalls skill.
- For shell commands with JSON payloads, inline scripts, or heavy quoting,
  write a short script file under ~/.cache/copilot and execute it instead of
  retrying inline `zsh -c` command strings. Hard precondition (not a
  post-failure fallback): any `gh api graphql` call, or any `jq` filter over
  ~200 chars or with nested escaped quotes, MUST be file-backed before its first
  run — see the gh-graphql-jq-pipelines skill and the `gh-graphql` helper.

## Helper Scripts (~/.local/bin)

Prefer these over ad-hoc one-liners; full usage docs in agent-reference.md:

- `kac` — Kion AWS credential cache; must be **sourced**:
  `source ~/.local/bin/kac ensure`
- `monitor-gh-run <run-id>` — poll a GitHub Actions run to completion
- `gh-graphql <tag> <query.graphql> [--jq <f.jq>] [-F k=v]` — file-backed
  `gh api graphql` (see gh-graphql-jq-pipelines skill)
- `jira-my-tickets` — open Jira tickets assigned to the current user
- `cache-scan` — terse scan of recent agent session logs (token-lean output)
- `sync-to-gdrive` — rclone backup of dotfiles and encrypted agent caches
- `toggle-browser` — toggle macOS default browser (darwin)

Hook/automation scripts (`log-bash.sh`, `log-skill.sh`, `log-thinking.sh`,
`compress-old-cache`, `claude-cache-stats`, `aws-mcp-server`) also live in
`~/.local/bin`, but hooks and timers run them — never run them by hand.
Agent cache logs can contain secret values from captured reasoning; treat them
as sensitive.

## Sources

Rendered from `chezmoi/dot_config/instructions/agent-defaults.md` in the
nix-config repo (`copilot` substituted per agent) and deployed read-only by
home-manager. This prefix is the primary prompt-cache anchor for every Claude
and Copilot session: keep it lean (`task check:instruction-size` enforces a
budget) and put reference material in agent-reference.md instead. Deployment
paths and regeneration steps: agent-reference.md.
