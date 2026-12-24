# Agent Reference

On-demand companion to `agent-defaults.md` (the always-on prefix). Nothing in
this file loads into the system prompt automatically — agents read it when a
task needs the detail. Deployed by chezmoi to
`~/.config/instructions/agent-reference.md` on every platform; the chezmoi
source path (`chezmoi/dot_config/instructions/`) keeps these locations
discoverable on hosts that have chezmoi but not the full nix config.

## Model Tiers (subagent dispatch)

Skills and plans speak in capability **tiers** — `high`, `mid`, `low` —
never in versioned model IDs. Resolve a tier to your own harness:

| Tier | Claude Code (alias) | Copilot CLI / Codex CLI (family → newest slug) |
| ---- | ------------------- | ---------------------------------------------- |
| high | `opus`              | `sol` → newest `gpt-<version>-sol`             |
| mid  | `sonnet`            | `terra` → newest `gpt-<version>-terra`         |
| low  | `haiku`             | `luna` → newest `gpt-<version>-luna`           |

Nothing here is version-pinned, so tiers never age into legacy models.
Claude's aliases resolve natively to the newest model of each tier; no
`ANTHROPIC_DEFAULT_*_MODEL` pins are set (activation removes any it finds).
Copilot and Codex share one slug set: `home-manager/lib/model-tiers.nix` names
the family per tier plus a floor, and at activation
`scripts/resolve-model-tiers.py` picks the newest listed slug of each family
from Codex's live catalog (`$CODEX_HOME/models_cache.json`), never below the
floor. It writes that into Copilot's session model, Codex's `mid`/`low`
profiles and custom agents, and floats Codex's own `model` forward within its
family. Without a catalog (Linux/WSL) the floor applies; raise it when
activation warns it is behind. To see today's slugs:
`codex debug models` or the resolver's `resolve` command. Do not gate Copilot
slugs on `copilot help config` — its model list lags what the backend accepts.

### Project roles

Select a project role by its responsibilities. Keep its tool restrictions,
delegation rules and output contract. Assign any requested work outside that
scope separately. Use a global role when the project leaves the assignment open.

Model, reasoning effort and Fast mode are global choices for the main session
and every delegate. Use the user's explicit selection, then the applicable
personal role or profile and global defaults for that client. For an unassigned
delegate model, resolve the task's tier with the table below. When global effort
or speed is unset, use the client's normal default for that global model.
A project's pins, inheritance request or prose cannot supply any of the three.

Before dispatch, compare the effective settings with those choices. Use native
overrides where they take precedence. In Codex a role file's model and effort
beat spawn arguments, and the root session supplies the service tier. Check the
root against the user configuration before relying on inheritance. If a named
role would run with a conflicting value, use an authorized invocation that
preserves its instructions, output and effective tool restrictions under the
global settings. If that is impossible, keep permitted work with a correctly
configured parent when the project permits it, or report the blocked dispatch.
A prompt cannot reproduce a tool restriction. Leave project files intact.

In Copilot CLI, Nix personal agents use `nix-config-<role>` as both their ID and
name so a project's ordinary ID remains selectable. These profiles omit the
Claude model alias. Select the resolved Copilot model when invoking the role.

### Which tier for which role

The **session default is the high tier** (`opus` / the newest `sol`) on every
harness — token budget is not the constraint. Subagent dispatch still picks by
role: the table below sends review rounds, routine implementation and
mechanical work to **mid** or **low**, because a cheaper tier is just as good
there and faster. When unsure, start one tier lower and escalate only if the
subagent reports it is stuck for want of reasoning (not context). An omitted
subagent `model:` inherits the session's high tier.
For a lighter interactive session: `/model sonnet` (Claude),
`codex --profile mid|low`, or `/model` in Copilot.

| Role | Tier | Examples |
| ---- | ---- | -------- |
| Planning / architecture / system design | **high** | flow-writing-plans, the `Plan` agent, whole-branch design calls |
| Brainstorming / spec exploration | **high** | flow-brainstorming — a vague idea into a design |
| Deployment / migration planning against live infrastructure | **high** | ops-deploy-probes — environment classification, probe design, rollback |
| Review iteration rounds — every round that may still return findings | **mid** | git-request-review / `/security-review` / SDD per-task reviews on a non-trivial diff |
| Final confirming review, entered only from a clean cheap round | **high** | pre-merge / whole-branch pass on a non-trivial diff |
| Feature implementation with integration concerns | **mid** | javascript-pro, typescript-pro, github-actions-expert; multi-file changes |
| Routine debugging, pattern matching, test writing | **mid** | flow-test-driven-development, flow-systematic-debugging |
| Trivial review (typo, style, single-file diff) | **low** | quick sanity pass; no high-tier pass needed |
| Mechanical, fully-specified edits | **low** | single-file transcription against a complete spec |
| Operational bridges that can mutate shared state | **mid** | ops-agent (Jira transitions/comments, ECS force deploys) |
| Log scans, doc lookups, read-only CLI bridging | **low** | ops-cache-scan, plain Jira reads |

### Review escalation ladder

Reviews get their own rule because they loop, and a loop on the top tier is
the most expensive shape in this config. **Never iterate on the high tier.**

1. Run every review round that could still return findings on **mid** (**low**
   for a trivial diff): review → fix → re-review, all at the same tier.
2. Only when a cheap round comes back clean — no Critical or Important
   findings, nothing changed since — dispatch **one** high-tier confirming
   pass, and only for the final/pre-merge review of a non-trivial diff.
3. If that pass returns findings, fix them and drop back to the cheap tier for
   the re-review. Return to high only from another clean cheap round.
4. Two high-tier passes on one branch is the ceiling. If the second still
   returns Critical findings, stop and bring it to the human — a third pass
   buys judgment you already have and burns the credits this ladder exists to
   save.

Per-task reviews inside a multi-task workflow stay on the cheap tier
throughout; the whole-branch review at the end is the single high-tier gate.

The ladder covers document reviews too — the plan reviewer in
flow-writing-plans loops the same way. flow-brainstorming's builder check is a
single mid-tier read, not a loop. *Authoring* a plan or spec is still a
high-tier job (see the table); *reviewing* one iterates on mid and earns a
single high-tier confirming pass before the document goes downstream.

Escalation is otherwise one-directional and evidence-driven: if a mid/low
subagent reports it is stuck for lack of *reasoning* (not lack of context),
re-dispatch one tier up — never force the same tier to retry unchanged (see
flow-subagent-driven-development). The plugin agents already bake this in:
`sonnet` for the coding/CI specialists and the ops-agent bridge. If a session
was switched down to mid or low, switch back up with `/model` (or hand the
work to a high-tier subagent) for inline reasoning-heavy work such as planning
and brainstorming.

## Credential & Auth Locations

Lookup order: `~/.cache` first, then `~/.config`. Known locations by service:

- **Jira**: token at `~/.config/ops-agent/jira-token`, base URL at
  `~/.config/ops-agent/jira-base-url` (SOPS-decrypted from
  `secrets/ops-agent.yaml` in the nix-config repo). The token is a Jira
  Data Center PAT — always `Authorization: Bearer`, never cloud-style
  `email:token` Basic auth (401s). **Trap:** despite the
  name, `jira-base-url` already ends with `/rest/api/2` — composing
  `"$BASE/rest/api/2/issue/…"` 404s, and the 404 body kills a piped `jq`.
  Prefer the `jira-get` helper, which owns the composition; if reading the
  file directly, append API-root-relative paths only (`/issue/…`, `/myself`).
- **Confluence**: token at `~/.config/confluence/token`, base URL at
  `~/.config/confluence/base-url` (same SOPS source)
- **AWS**: `~/.aws/config` and `~/.aws/credentials`; Kion session cache at
  `~/.cache/kion-aws-cache/`. `kion-aws-refresh` now maintains **both**: it
  writes the cache and mirrors the same session into `~/.aws/credentials` as
  the `default` and `<account>_<car>` profiles, every two hours against a
  four-hour Kion session. So an SDK, IDE, container or launchd job that cannot
  inherit a sourced shell reads valid credentials from the file directly — that
  is the supported path for non-shell consumers, and it no longer needs `kac`.
  What the file cannot promise is freshness *at the moment you call*: it is
  only as current as the last timer run. For a shell, still source `kac`, which
  validates live and refreshes on demand:

  ```sh
  source ~/.local/bin/kac ensure
  ```

  Use `kac-aws` for a single command, for example
  `kac-aws sts get-caller-identity --query Arn --output text`. On
  `ExpiredTokenException`, re-source `kac` rather than editing
  `~/.aws/credentials`: that file is machine-written and a hand edit is
  overwritten within two hours. Do **not** `cat` the cache files into `export`s
  (no freshness guarantee — the observed stale-creds anti-pattern; `kac ensure`
  reads the same files and validates them). Do not `aws sso login` or
  `find`/`zstdcat` for the cache path; `kac` owns it.

- **GitHub (gh CLI)**: `~/.config/gh/hosts.yml`
- **SOPS age key** (decrypts all nix-managed secrets):
  `~/.config/sops/age/keys.txt`

## Helper Script Catalog (~/.local/bin)

- **`agent-context [PATH] [--json]`** — Read-only discovery of the canonical
  repository/worktree, branch, bounded dirty filenames, applicable ancestor
  instructions, chezmoi source, direnv approval and installed helper paths.
  It never allows direnv, changes branches or refreshes credentials. Missing
  commands are reported as unavailable. Discovery is an inventory of candidate
  instruction paths; each harness decides which files it actually loads.
- **`task check:agent-context-budget`** — Enforce global skill entry budgets,
  local Markdown references and helper-index coverage. The checker exposes
  `--json` and `--report-only` inventory modes. Existing large entries have
  explicit content-hash allowances; edits must fit the current budget.

Utility scripts deployed to `~/.local/bin` (on `$PATH`) by chezmoi. Source
files live in `chezmoi/dot_local/bin/` (and `chezmoi/dot_local/lib/`) within
the nix-config repo.

- **`kac`** — Kion AWS credential cache proxy. Must be **sourced** (not
  executed). Backed by `~/.local/lib/kion-aws-cache`. Commands:
  - `source ~/.local/bin/kac ensure` — **(preferred)** load valid creds into
    the current shell, refreshing automatically via `kion-aws-refresh` if the
    cache is empty or expired.
  - `source ~/.local/bin/kac dump` — write current valid AWS env vars to
    `~/.cache/kion-aws-cache/`
  - `source ~/.local/bin/kac load` — restore vars from cache into current
    shell. Validates but does **not** refresh: expired creds fail instead of
    self-healing — agents/scripts use `ensure` instead
  - `source ~/.local/bin/kac clear` — unset vars and remove cache files
  - `source ~/.local/bin/kac status` — print whether current/cached creds are
    valid
- **`kion-aws-refresh`** — Direct Kion API client used by `kac ensure` and the
  four-hour user scheduler. Reads the App key from `~/.kion.yml` and the
  account/CAR selection from `~/.config/gkion/config.toml` (sops-managed from
  `secrets/gkion.toml`). That file is kept deliberately: the `gkion` CLI it is
  named for is no longer installed, but it remains the target configuration.
  It writes temporary credentials only to `~/.cache/kion-aws-cache/`.
- **`kac-aws [AWS options] SERVICE OPERATION [arguments...]`** — Run one AWS
  command after `kac ensure` succeeds. Credential diagnostics go to stderr.
  The caller receives AWS stdout and exit status with the pager and auto-prompt
  disabled. Pass `--region`, `--query`, and `--output` as usual.
- **`monitor-gh-run RUN [--job NAME] [--repo OWNER/REPO]`** — Observe a run
  or exact job name without changing runs. Uses `gh-wait-job`; only success
  exits 0, failures/missing jobs exit 1, timeout exits 124. `--timeout` defaults
  to 2400 seconds; `--interval` to 20. By default a job failure, timeout or
  cancellation ends the wait early. Use `--wait-for-completion` to fetch only
  workflow status and wait for the final conclusion. Only explicit `--cancel-duplicates`
  cancels older active runs and follows the newest workflow/branch run.
- **`gh-wait-job RUN --job NAME [--repo OWNER/REPO]`** — Passive job waiter;
  succeeds as soon as the named job succeeds, even if other jobs are running.
  It accepts the same options as `monitor-gh-run`. Deps: `gh`, Python standard library.
- **`gh-run-logs <run-id> [--repo owner/name] [--all] [--tail N]`** — Save a
  run's failed-job logs (`--all`: every job) to
  `~/.cache/<agent>/run-<id>-failed.log` and tail the last N lines (default
  40). Use `--tail 0` to emit only the saved path on stdout. The cache path
  survives for follow-up sessions and is indexed by `cache-scan`. Deps: `gh`.
- **`gh-graphql <task-tag> <query-file> [--jq <jq-file>] [--no-snapshot] [-F k=v ...]`** —
  File-backed `gh api graphql` runner. Snapshots the query (and optional jq
  filter) to `~/.cache/<agent>/<task-tag>-<timestamp>.{graphql,jq}`, then calls
  `gh api graphql -F query=@<file>` with the snapshotted filter, passing through
  any extra `-F`/`-f`/`--paginate` args. Pass `--no-snapshot` to use durable
  inputs directly, as `gh-pr-threads` does for its packaged queries. See the
  gh-graphql-jq-pipelines skill. Deps: `gh`.
- **`gh-pr-threads PR [--repo OWNER/REPO] [--author LOGIN] [--all] [--json] [--context]`**
  — List unresolved PR review threads using checked-in GraphQL resources and
  `gh-graphql`. All thread pages are read. Author means thread opener.
  Use `--all` for resolved threads and `--json` for the compact array.
  `--context` returns an object with `threads`, `comments`, and `reviews`,
  including paginated replies, IDs, and timestamps. Filters apply to threads;
  PR-wide comments/reviews remain complete. Deps: `gh`, Python standard library.
- **`ephemeral-audit [--mine | --author NAME] [--stage NAME] [--base REF] [--json | --slack]`**
  — Read-only CloudFormation branch inventory sorted by commit author. Shows
  owner evidence, ECS activity, stack and commit dates, PRs and whether the
  current tip reached main. See `ops-ephemeral-audit` for scope and interpretation.
- **`aws-stack-triage STACK [--region REGION] [--summary|--nested|--failures|--resources|--all]`**
  — Read-only CloudFormation status, nested resources, and failure events. It
  sources `kac ensure`; the default is summary + nested + failures, including
  failed events from direct child stacks.
- **`aws-log-fetch LOG_GROUP --start ISO8601 --end ISO8601 --output FILE`** —
  Save a bounded, paginated CloudWatch query as private JSON. Use explicit
  timezone offsets and an existing directory under `~/.cache/<agent>/`.
  Optional `--region` and `--request-id` narrow the query. Sources `kac ensure`
  before AWS; validates JSON and publishes atomically. Existing files require
  `--force`. Prints the artifact path, never event bodies.
- **`aws-lambda-metrics INPUT [--output FILE]`** — Extract request IDs,
  duration/billed/init time, memory, and status from saved text REPORT lines
  or structured `platform.report`/CloudWatch JSON. Missing fields are null.
  Offline, standard library only, no credentials/model calls/credits. Keep
  application-specific metric extraction in the application's tooling.
- **`git-worktree-audit [REPO] [--base REF ...]`** — Read-only worktree
  inventory showing merge, detached/stale, and dirty state. It never prunes or
  removes worktrees.
- **`direnv-allow-worktree [--all] [DIR]`** — Approve a linked worktree's
  `.envrc` for direnv only when it is byte-identical to the main checkout's
  approved `.envrc` and to the copy committed on the default branch
  (`origin/HEAD`, else `main` or `master`). It refuses a symlinked or
  explicitly denied `.envrc` and explains any refusal. The global and
  nix-config `post-checkout` hooks run it after `git worktree add`; `--all`
  covers worktrees that existed before. Exit 1 means at least one `.envrc` stays
  blocked for review and a manual `direnv allow`.
- **`jira-my-tickets`** — Print open Jira tickets assigned to the current user
  (status not Done, ordered by rank). Delegates auth and base-URL
  composition to `jira-get` (Bearer PAT; no email involved).
- **`jira-get <path>`** — GET a Jira REST path with the sops-managed token;
  prints JSON for piping to `jq`. `<path>` is relative to the API root — the
  configured "base URL" already contains `/rest/api/2`, and this helper owns
  that composition (see the Jira trap above). Non-2xx / non-JSON responses
  become a clear stderr error instead of a downstream `jq` parse failure.
  Example: `jira-get 'issue/MDPMDD-828?fields=summary,status'`.
- **`confluence-get <path>`** — The Confluence counterpart, and the base URLs
  are **not** symmetric: `jira-base-url` ends with `/rest/api/2`, while
  `~/.config/confluence/base-url` is the bare host. This helper adds
  `/rest/api` for you, so pass only the path (a leading `rest/api/` is tolerated
  rather than doubled). Same error contract: non-2xx / non-JSON becomes a clear
  stderr error rather than a downstream `jq` parse failure. HTTP errors include
  bounded, sanitized JSON messages when available; raw HTML is omitted. Use it
  instead of hand-rolling a `confluence_curl()`
  function per session. Example:
  `confluence-get 'content/123456?expand=body.storage'`.
- **`confluence-page <subcommand>`** — The write side: `read`, `children`,
  `create`, `update`, `attach`, `attachments`, `embed`. Subcommands encode the
  destructive Confluence traps as safe defaults — `update` re-fetches the live
  page so an omitted body cannot blank it. Replacing content requires
  `--body-file F --expected-version N`, with N taken from the original page read;
  stale versions and whitespace-only bodies are rejected. Reconcile edits after
  a mismatch instead of substituting a newer version. Re-parenting goes through
  `ancestors` (the `/move` endpoint 404s on this DC version). Attachment lookup
  and listings follow pagination; `attach` routes existing names, including
  files just uploaded in the same invocation, to `/child/attachment/{id}/data`.
  Deletion is deliberately absent. `--dry-run` on every write. Full pitfall list
  in the **ops-confluence** skill. Example:
  `confluence-page update 123456 --title 'New' --minor`.
- **`cache-scan`** — Scan the agent log dir for recent activity. **Terse by
  default** (token-lean, since an agent reads it): a one-line-per-session
  overview plus the commands that hit stderr or were interrupted.
  `-v|--verbose` adds the command timeline and heuristic keyword scan;
  `--classify` aggregates failure categories (with example commands) across
  the window for trend triage. `--audit` defaults to 30 days and separates
  actual native tool errors, heuristic signals, and recursive script-artifact
  families. Use `--scripts` for the 30-day script inventory alone. A bare
  `--session ID` searches retained history. Other flags:
  `--days N` (default 2; 21 with `--classify`), `--date YYYY-MM-DD`, `--limit N`.
  De-duplicates the `~/.cache/claude` symlink. Prefer this over hand-rolled
  `rg` sweeps of the log dir.
- **`remote-desktop [host] [rdp|vnc]`** — Open a remote desktop to a host from
  `~/.config/ssh/hosts.toml`, tunnelled over ssh. No desktop port is ever open
  to the LAN, so this forwards one to a free local port, launches remmina at
  it, and closes the tunnel on Ctrl+C. Protocol is **detected**, not read from
  the `desktop` key in `hosts.toml` — that key is there for the GUI profiles
  below, and a host in front of you is the better authority. `--list` shows
  every host with what it serves, distinguishing "serves nothing" from
  "unreachable over ssh" — a changed host key must not read as a dead remoting
  service. Prefers RDP when a host offers both, because KRdp authenticates
  against the system account through PAM while wayvnc on the cloud kiosk has no
  credential at all. Deps: `remmina`, `taplo`, `jq`, `ss`.
- **Remmina GUI profiles** — the same connections as double-clicks, in
  `~/.local/share/remmina/hosts-toml-<host>.remmina`. Generated by
  `chezmoi/run_onchange_generate-remmina-profiles.sh.tmpl` from every
  `hosts.toml` host carrying `desktop = "rdp"|"vnc"`, skipping the local
  machine. They use **Remmina's own** ssh tunnel (`ssh_tunnel_*`), not the
  `remote-desktop` script: Remmina is libssh and does not read `~/.ssh/config`,
  so each profile carries the address, login and `id_remoting` path itself.
  `ssh_tunnel_loopback=1` is load-bearing (the forward must terminate at
  `127.0.0.1` on the far side, not at the LAN address ufw refuses), and
  `ssh_tunnel_stricthostkeycheck=1` restores the host-key check that Remmina
  leaves off by default. RDP profiles pin `colordepth=66` ("GFX AVC420"), which
  in Remmina selects the *graphics pipeline*, not a colour depth — it must be
  pinned because KRdp serves only RDPGFX/H.264. **420 not 444 by measurement:**
  AVC444 encodes a second H.264 stream for full-resolution chroma, doubling
  encode load on the host iGPU and decode load on the client, buying sharper
  coloured text at the cost of responsiveness. Bandwidth is not the constraint
  (aerith measured 313 Mbit/s through the tunnel); 444 was tried on aerith over
  wifi and reported as noticeably less snappy. Regenerating preserves any other
  key in the profile, so display/quality/geometry tweaks made in the GUI
  survive.
  **Blank white screen on an RDP connection that authenticates fine** is
  almost always the server having no H.264 encoder, not a client problem: KRdp
  sends video only as H.264 over RDPGFX. On Ubuntu/neon the default
  `intel-media-va-driver` is the *free* build with hardware encode compiled
  out, so the driver opens, reports no encode entrypoint, and misses KRdp's
  openh264 fallback (which only triggers when no VA driver opens at all). The
  journal shows `VAAPI: entrypoint 6 of profile 6 is not supported`
  (entrypoint 6 is `VAEntrypointEncSlice`). Fix is
  `intel-media-va-driver-non-free`, installed by section 1d of
  run_onchange_provision-linux-host.sh.tmpl on apt + Intel + Plasma hosts.
  **The other cause of a blank RDP screen, and the one that looks identical:**
  the FIRST connection to a KRdp host blocks on a portal consent dialog —
  "KRdp is asking for special privileges" — displayed on the **host's own
  screen**, where nobody is sitting. The session negotiates fully (portal
  session, PAM auth, `Selected encoding mode: "h264"`) and then sends no frames,
  because the screencast never starts. Tells: a pending request under
  `busctl --user tree org.freedesktop.impl.portal.desktop.kde` matching
  `.../request/*/krdp*`, and `MegaAuth: Failed to lookup permissions: "No entry
  for remote-desktop"` in the portal journal. Note an empty `remote-desktop`
  permission table is NOT evidence either way — it is empty on a host that has
  simply never been connected to. Fix is manual and one-time per host: approve
  at the machine with "Allow restoring on future sessions" ticked. It cannot be
  pre-seeded from config — the stored value is a restore token the portal only
  mints on approval. To see what a headless host is actually displaying,
  `spectacle -b -n -f -o /tmp/shot.png` over ssh with `XDG_RUNTIME_DIR`,
  `WAYLAND_DISPLAY` and `DBUS_SESSION_BUS_ADDRESS` set is the fastest answer. Add a host by
  giving it `desktop` in `hosts.toml`; `home-manager/common.nix` strips that
  key before the table reaches `programs.ssh.settings`.
- **`wake <host> [--wait]`** — Send a Wake-on-LAN magic packet to a host from
  `hosts.toml`, using its `mac` key. Unprivileged: `wakeonlan` broadcasts UDP/9
  rather than forging a frame (hence not `etherwake`), so it stays inside the
  local broadcast domain. `--list` shows every host, its MAC and whether it is
  up, and names any `desktop` host that is up but has no `mac` recorded —
  printing the exact line to paste. That nag exists because the address cannot
  be discovered at send time: the target is *off*, so there is nothing to ARP,
  and an address not written down while the host was up is unrecoverable. The
  suggestion is read from the host over ssh, **not** from the ARP cache: ARP
  returns whatever answered the IP, which on a wifi-only host is the wireless
  MAC — a plausible address no magic packet can reach, whose failure then looks
  like a BIOS problem. **aerith is exactly that case** (no wired NIC, only
  `wlp0s20f3`), so it has no `mac`, cannot be woken, and `--list` says so
  outright rather than leaving a blank. `--wait` polls for up to 120s. Deps:
  `wakeonlan`, `taplo`, `jq`, `ssh`.
  Receiving side, kept in step in two places: `modules/networking/wake-on-lan.nix`
  (NixOS) and section 7 of `run_onchange_provision-linux-host.sh.tmpl` (the
  rest). Both write the same NetworkManager **connection default**
  (`[connection-wake-on-lan]`, `match-device=type:ethernet`,
  `ethernet.wake-on-lan=magic`) rather than a per-interface ethtool unit, so no
  interface name is written down and NetworkManager re-arms the NIC at every
  activation. Wired only — WoWLAN is a different feature and a deassociated
  card has nothing to receive on. The provisioning script also runs `ethtool -s
  <dev> wol g` immediately, because reloading config does not touch a live
  connection and bouncing it would sever the ssh session doing the
  provisioning. No ufw rule is needed: while the host is off the NIC consumes
  the packet and the OS never sees it. **Firmware overrides all of it** — "Wake
  on PCIe/LAN" disabled or ErP/Deep Sleep enabled cuts NIC power at S5. A host
  that wakes from suspend but not from power-off has a BIOS problem, not a
  config one.
  **Wifi (aerith only)**, section 8 of the same script, gated by the
  `WIFI_REMOTE_HOSTS` list — deliberately not by "is a laptop", since tifa,
  cloud and aerith all report a battery and that test would put the cloud wall
  panel to sleep. Three settings: `[connection-wake-on-wlan]` /
  `wifi.wake-on-wlan=magic`; PowerDevil's AC `PowerButtonAction=1` (sleep); and
  wifi power-save off. The first two are inseparable — WoWLAN works from
  **suspend only**, so a host that reaches power-off can never use the wake path
  it was just given. Power policy goes through `kwriteconfig6`, **not logind**:
  on a Plasma session PowerDevil holds a *block* inhibitor on
  `handle-power-key`/`handle-lid-switch` (`systemd-inhibit --list`), so logind
  edits are a silent no-op.
- **Wifi power-save is the remote-desktop latency killer**, and it is on by
  default on Ubuntu/neon via
  `/etc/NetworkManager/conf.d/default-wifi-powersave-on.conf`
  (`wifi.powersave = 3`). Measured on aerith over an otherwise excellent link
  (5 GHz, −42 dBm, 1.9 Gb/s negotiated, 313 Mbit/s real through the ssh tunnel):
  idle RTT min 1.9 ms but **avg 53–60 ms with 30–43 ms jitter**. The diagnostic
  that settles it is comparing idle against a saturated link — average latency
  *halved* to 25 ms under load, because bulk traffic keeps the radio awake.
  Load raising latency is normal; load *lowering* it means the radio was
  parking between beacons. Bandwidth is never the problem here. The override
  file must sort **after** the distro's, so `zz-` — a numeric prefix is wrong,
  digits sort before letters and `99-*.conf` would lose to `default-*.conf`.
  NM only applies powersave at connection activation, so the script also sets
  it live with `iw dev <dev> set power_save off` and then verifies via
  `iwconfig`, rather than bouncing the connection and severing its own ssh.
- **`sync-to-gdrive`** — Back up `~/.config` and `~/.local` to Google Drive
  (`gdrive:42245/dotfiles`) with rclone, on a daily scheduled agent
  (`home-manager/modules/gdrive-sync.nix`). Secrets (sops, sops-nix's decrypted
  mirrors, ops-agent, gh, kion, aws, browser token stores) and large
  regenerable state stay out of the dotfile copy. The cleanup pass removes
  those paths from the remote dotfiles tree. Options include `--dry-run`,
  `--verbose`, `--if-stale HOURS` and `--allow-local-delete`. See
  `setup-gdrive-remote` below for configuring the remote.

  A separate additive rclone crypt pass backs up eligible files from
  `~/.cache/{claude,codex,copilot}` and SQLite snapshots of `agent-scan-index`
  with the matching search key. Shared directories are copied once. Session
  logs, raw captures, runtime state, known credential files, symlinks and
  individual artifacts over 1 GiB stay local. The backup encrypts file names
  and contents. Keep a separate recovery copy of the age identity used by
  SOPS. Losing that identity can make the backups unrecoverable.

  Each installation uses its own `encrypted-*` directory under
  `agent-cache/<name>` beside `dotfiles` on Drive. The suffix is the first
  24 hex digits of the SHA-256 digest of
  `~/.local/state/gdrive-sync/agent-cache.sops`. Files missing from a computer
  stay on Drive. Replaced files move to `versions/<time-id>`. Each distinct
  index set gets an immutable `snapshots/<digest>` directory with a checksum
  list published last. There is no automatic pruning. Older cache directories
  under `dotfiles/.cache` are protected from cleanup by this version.

  To recover, set `bucket` to the chosen installation's rclone path. Run
  the following with `part` unset to list available directories. Then set
  `part` to `current`, `versions/<time-id>` or `snapshots/<digest>` and repeat.
  Only the selected directory is copied into a new private location.
  The dotfiles restore flag skips these backups.

  ```sh
  (
    set -eu
    umask 077
    export SOPS_AGE_KEY_FILE="${SOPS_AGE_KEY_FILE:-$HOME/.config/sops/age/keys.txt}"
    dest=$(mktemp -d)
    rclone copyto "${bucket:?}/key.sops" "$dest/key.sops"
    export RCLONE_CRYPT_REMOTE="$bucket/data"
    RCLONE_CRYPT_PASSWORD=$(sops decrypt --input-type binary --output-type binary "$dest/key.sops")
    export RCLONE_CRYPT_PASSWORD
    if [ -z "${part:-}" ]; then
      rclone lsf :crypt: --dirs-only -R --max-depth 2
      exit
    fi
    rclone copy ":crypt:$part" "$dest/restored"
    case "$part" in
      snapshots/*)
        (cd "$dest/restored" && sha256sum -c SHA256SUMS)
        ;;
    esac
    printf 'Recovered files in %s\n' "$dest/restored"
  )
  ```

  Keep each verified snapshot in its own directory (0700, files 0600).
  Use `cache-scan --history search WORD --include-snapshot DIR` to search
  local and restored history together. The index locates original messages.
  Recovery of the index alone cannot reconstruct missing transcripts.
- **`setup-gdrive-remote`** — One-time per-host bootstrap for the `gdrive:`
  rclone remote `sync-to-gdrive` depends on. Reads the OAuth client
  credentials from the sops-encrypted `secrets/rclone-gdrive.json` (never onto
  a command line), creates the remote — or reconnects its token if it already
  exists — then prints the remotes and runs a `sync-to-gdrive --dry-run`.
  Needs a real terminal: rclone opens a browser to authorize.
- **`toggle-browser [chrome]`** — Toggle macOS default browser between Safari
  and Vivaldi, or Safari and Chrome with `chrome` (darwin only).
- **`btrfs-safety-snapshot [description] [task-tag]`** — Best-effort pre-change
  btrfs snapshot of the snapper `root` config: no-op if snapper/the `root`
  config is absent, skips (doesn't fail) when non-interactive with no cached
  sudo, fail-closed (non-zero exit) on a genuine snapshot error. Bypass with
  `SKIP_SNAPSHOT=1`. Backs `_snapshot-pre` (deps of `switch`/`home-switch`/
  `upgrade`); run standalone before any risky manual change outside `task` to
  get the same grub-btrfs boot-into-snapshot safety net.
- **`ensure-nix-zsh-shell [zsh-path]`** — Make the login shell match
  home-manager's zsh (default `~/.nix-profile/bin/zsh`), tolerating
  non-interactive shells with no cached sudo (prints the manual `usermod`
  command instead of failing). Used by `task home-switch` / `task upgrade` on
  plain (non-NixOS) Linux, where `users.defaultUserShell` doesn't apply; safe
  to run standalone after any operation that reinstalls zsh into the profile.
- **`update-agent-clis`** — Install/update the Claude Code (`claude`) and GitHub
  Copilot (`copilot`) CLIs off nixpkgs, each via its vendor's native
  self-updating installer into `~/.local` (binaries → `~/.local/bin`, which the
  login shells prepend to PATH; no npm, no external node): Claude via
  `claude.ai/install.sh` + `claude update`, Copilot via `gh.io/copilot-install`
  (github/copilot-cli release tarballs) + `copilot update`; on macOS only, the
  OpenAI Codex CLI (`codex`) via `chatgpt.com/codex/install.sh`, re-run each
  time to pull latest (fetched with `/usr/bin/curl` — nix's curl fails
  chatgpt.com's TLS chain). Codex state lives in `CODEX_HOME=~/.config/codex`
  with `~/.codex` symlinked to it (ChatGPT.app shares it), and it trusts
  `CODEX_CA_CERTIFICATE=~/.local/share/ca-certificates/keychain-bundle.pem`
  (cert.pem + admin-trusted keychain roots; both set up in `home-darwin.nix`).
  After the bundle first appears, `codex app-server daemon restart` so the
  long-lived daemon picks it up. `home-darwin.nix` also gives Codex the shared
  ai-tools content under `CODEX_HOME`: `AGENTS.md` (rendered from
  agent-defaults.md), `skills/`, `agents/*.toml` (converted from
  `ai-tools/agents/*.agent.md`), a `hooks.json` Bash logger into
  `~/.cache/codex` — trust it once via `/hooks` — and
  `rules/nix-config.rules`, whose allow rules run the read-only network
  helpers (`jira-get`, `ops-agent --tool jira_get_issue|jira_get_transitions|ecs_get_status`,
  `gh-run-logs`; not their `direnv exec` wrapped forms) outside the sandbox
  without a prompt. Activation also seeds `config.toml` with the "Approve for
  me" permissions preset (`approvals_reviewer = "auto_review"`,
  `approval_policy = "on-request"`, `sandbox_mode = "workspace-write"`) unless
  one of those keys or `default_permissions` is already set. These live off
  nixpkgs on purpose: nixos-unstable lags the Copilot CLI by weeks, and a
  read-only nix-store copy cannot self-update, freezing it on a build whose
  hardcoded subagent model allowlist (`OD` in the vendored bundle) rejects
  current models — an explicit Task dispatch with `gpt-5.6-luna` was rejected
  even though `/model` accepted it, because subagent dispatch intersects the
  live catalog with that baked-in allowlist while session/`/model` selection
  uses the live catalog directly. Update-or-bootstrap, so one script covers
  first install and update. Runs on `chezmoi apply` (via
  `run_onchange_install-agent-clis`), on `task agents:update`, and at the tail
  of `task upgrade`.
- **`ops-agent`** — A chezmoi helper in `~/.local/bin` (source
  `chezmoi/dot_local/bin/executable_ops-agent`) that loads `agent_tools` from
  `~/.local/lib`. Two modes:
  `ops-agent --tool <name> '<json>'` runs one Jira/ECS tool deterministically
  (no model, no credits — e.g.
  `ops-agent --tool jira_get_issue '{"ticket_id":"MDPMDD-828"}'`);
  `ops-agent "<prompt>"` runs the agentic loop **through the `claude` CLI**
  (subscription OAuth — no `ANTHROPIC_API_KEY` exists on these hosts), with
  permissions scoped to `Bash(ops-agent --tool:*)`. It always passes
  `--model`: the mid-tier `sonnet` alias, or `OPS_AGENT_MODEL` when set, so the
  loop never inherits the interactive session's model. `ops-agent --test` probes the
  Jira/Confluence credentials. Agents should prefer `--tool` (deterministic,
  cheaper); the prompt mode is mainly for humans.

## Explicit project skill templates

`install-project-skill TEMPLATE --project REPOSITORY_ROOT
--harness claude|codex|copilot` copies a generic template into that project's
`.claude/skills`, `.agents/skills` or `.github/skills` directory. The template
names are `database-investigation` and `api-contract-parity`. Configure the
copied `references/project-baseline.md` before project-specific validation.

Templates live in `ai-tools/project-skills/` and deploy as XDG data assets at
`~/.local/share/agent-tools/project-skills`; they are outside global skill
discovery. These project destinations follow the repository's Claude convention
and the official [Codex local skill locations](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills)
and [Copilot CLI skill locations](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-skills).
Fixture tests validate copying and guards; they do not exercise live harness
discovery. Installation is explicit and never part of activation. The helper
refuses existing destinations, redirected project skill directories and global
harness state, including configured `CODEX_HOME`, `CLAUDE_CONFIG_DIR` and
`COPILOT_HOME` roots and descendants after canonicalization. `--templates PATH`
selects an explicit alternate source; source
trees are rejected if they contain symlinks or special files. Run isolated
installer checks through `task check:agent-tools`. Installing guidance does not
authorize live database or API operations.

## Automation Scripts

Hook/timer automation and MCP launchers are ordinary chezmoi helpers in
`~/.local/bin`, sourced from `chezmoi/dot_local/bin`. Configured hooks, timers
and MCP clients invoke these through absolute paths. Never run the listed
automation by hand against real state. The separately documented
`install-project-skill` command is an explicit manual CLI; its opt-in use does
not permit manual hook execution.

- **`log-bash.sh`** — Bash `PostToolUse` hook logger. Wired for Claude via
  `~/.config/claude/settings.json`, Copilot via
  `~/.config/copilot/hooks/log-bash.json`, and Codex via
  `~/.config/codex/hooks.json`. For every Bash tool call it appends
  a structured record to `~/.cache/<agent>/session_<id>.log`:

  ```text
  ## [YYYY-MM-DD HH:MM:SS] status=ok|stderr|interrupted cwd=<dir>
  CMD: <command>
  STDOUT:   (large output truncated)
  STDERR:   (only when stderr is non-empty)
  ```

  Every cache-scan record uses this `status=` + `CMD:` schema; hook-specific
  records add `event=bash|skill|instructions|thinking`. `status` is a heuristic — the hook payload carries no exit code, so it is
  `interrupted`, else `stderr` when stderr is non-empty, else `ok`. When
  reading logs directly, grep `^##` for a command timeline and
  `status=stderr|interrupted` for likely failures.
- **`log-skill.sh`** — Skill-invocation hook logger. Wired for Claude via the
  `PostToolUse` `Skill` matcher (injected by the `ensureClaudeHook`
  activation) and for Copilot via `~/.config/copilot/hooks/log-skill.json`.
  For every `Skill` tool call — model-initiated invocations as well as skill
  slash-commands — it appends a record to
  the canonical `~/.cache/<agent>/session_<id>.log` stream with `event=skill`:

  It emits `CMD: Skill <name> [args]` and the skill response in `STDOUT:`.

  Built-in commands like `/model` or `/clear` do **not** route through the
  Skill tool and are intentionally not captured. Handles the Claude-shaped
  payload used by Claude/Codex (`tool_input.skill`) and Copilot's (`toolName`)
  payload.
- **`log-instructions.sh`** — Claude `InstructionsLoaded` hook logger (injected
  by `ensureClaudeHook`; Copilot has no equivalent event). For every
  instruction file Claude loads (CLAUDE.md, CLAUDE.local.md,
  `.claude/rules/*.md`) it appends `CMD: InstructionsLoaded reason=… file=…` to
  `~/.cache/claude/session_<id>.log` with `event=instructions`. This is the ground truth
  for "did the federated instructions load?" — transcripts do not record the
  injection.
- **`log-thinking.sh`** — agent-reasoning logger. Wired as a Copilot
  `postToolUse` hook. The Claude hook is disabled because its transcripts can
  contain only encrypted thinking signatures. Appends available
  reasoning to `~/.cache/<agent>/session_<id>.log` with `event=thinking`, deduped by a
  per-source line cursor. **Security**: reasoning can contain secret values;
  known secrets and token-shaped strings are redacted before write, files are
  `0600`, and session logs are excluded from the gdrive sync profile.
  Treat these logs as sensitive regardless.
- **`compress-old-cache`** — Cache maintenance: zstd-compress top-level
  `~/.cache/<agent>/` files older than 1 day (or over 1 MB), then a retention
  pass deletes `.zst` archives and untouched subdirectories older than
  `CACHE_RETENTION_DAYS` (default 548 ≈ 1.5 years).
  `COMPRESS_OLD_CACHE_DRY_RUN=1` lists retention candidates without deleting.
  Agent-aware via `AGENT_NAME` (or explicit `CACHE_DIR`) and self-throttling
  (`COMPRESS_OLD_CACHE_MIN_INTERVAL_SEC`, default 1800s). Invoked by a daily
  systemd/launchd timer. This archives the helper scripts
  and data files a session writes to the cache root too, so a top-level
  `helper.py` becomes `helper.py.zst` — an exact `ls helper.py` / anchored
  `fd 'helper\.py$'` then reports it missing and a fresh session rebuilds a
  script that already exists. Before rewriting a cache helper, run `cache-scan`
  (its **SCRIPTS** section lists these, `.zst` included) or match the `.zst`
  sibling, and recover with `zstdcat helper.py.zst > helper.py`.
- **`agent-cache-capture`** — Passive command-hook capture plus fifteen-minute
  launchd/systemd reconciliation. Stores original event payloads, native
  transcripts, tool results, logs, and session files under
  `~/.cache/copilot/agent-capture/{events,capture,manifests}/`, separated by
  agent even when the cache aliases share storage. Files are private; manifests
  record source paths, hashes, timestamps and copied byte counts. Standard
  library only, no inference or network calls. Honors `XDG_CACHE_HOME`,
  `CACHE_DIR` and `AGENT_CACHE_CAPTURE_ROOT`; configured and legacy agent homes
  are deduplicated. Collection never deletes harness sources. The compatibility
  `sweep-agent-assets` delegates to reconciliation and refuses `--prune`.
  Nested retention follows `CACHE_RETENTION_DAYS` (548 by default).
  Raw capture and runtime directories are excluded from the Drive sync.
  `cache-scan --audit` and `--transcript` consume cached native copies and
  failure events; keep raw payloads private, as they can contain sensitive data.
  Codex requires review/trust of changed definitions in `/hooks`. Sandboxed
  hooks need access to the collector and cache directory; native-file recovery
  by the OS timer is independent. Test with synthetic homes through
  `task check:agent-tools`, not manual invocation of production hooks.
  Copilot ephemeral runtime caches use `COPILOT_CACHE_HOME` under
  `~/.cache/copilot/runtime`; session/config/auth state stays in its native home.
  On Darwin, activation sets a default Codex `log_dir` inside
  `~/.cache/codex/runtime/codex-logs` only if no explicit value exists. This
  enables the plaintext TUI log; the collector also discovers custom log dirs.
  Existing TOML settings and comments are preserved. Legacy Codex-home migration
  must finish before this default is applied.
- **`claude-cache-stats`** — Claude `SessionEnd` hook; appends a one-line
  prompt-cache-hit summary per session to `cache-stats.log`.
- **`aws-mcp-server`** — MCP wrapper for the AWS API MCP server.

## Shared Package Set

The shared package set in `home-manager/common.nix` usually provides these CLI
tools on managed hosts (filtered by host support — verify with `command -v`
when portability matters): git, gh, lazygit, delta, curl, wget, gcc,
go, gopls, govulncheck, delve (`dlv`), go-task (`task`), pkg-config, python3,
pipx, uv, maven, awscli2, awslogs, aws-sam-cli, bun, docker,
docker-buildx, docker-compose, overmind, bat, eza, fzf, fd, ripgrep (`rg`),
sd, jq, yq-go (`yq`), zoxide, direnv, dasel, gron, tmux, age, sops, zstd,
unzip, 7-Zip (`7zz`), alejandra, ncdu, statix, deadnix, nixd,
markdownlint-cli2, ruff, shellcheck, shfmt, yamllint, taplo, unison, chezmoi,
glow, gum, tealdeer, scrcpy, file, which, tree, rsync, btop, lsof, difftastic
(`difft`), hyperfine, duf, miller (`mlr`), viddy,
watchexec, duckdb, mdq, and zizmor.

Agent notes on the newer tools (measured on macOS, 2026-12-08):

- **`mlr`**: use it for CSV/TSV group-by, joins and statistics instead of a
  one-off Python script, for example
  `mlr --icsv --ojson stats1 -a mean,p95,count -f ms -g svc FILE`.
- **`mdq`**: read one section of a long Markdown file with
  `mdq '# "Heading text"' FILE`. It exits 1 when nothing matches.
- **`duckdb`**: use SQL when a question spans several JSON, CSV or Parquet
  files: `duckdb -json -c "SELECT ... FROM 'FILE.csv'"`.
- **`zizmor`**: run `zizmor --offline --no-progress .github/workflows` after
  editing a workflow. It finds security problems `actionlint` does not; a
  nonzero exit such as 14 means findings, not a crash.
- **`hyperfine`**: back a performance claim with
  `hyperfine --style basic --warmup 1 --export-json FILE 'old' 'new'`.
- **`duf`**: use `--json`; the table puts escape codes in captured output.
- **`watchexec`**: runs until stopped, so start it in the background.
- **`difft`**: use it only when reformatting hides the real change. Its output
  is usually longer than `git diff`, is not a patch, and exits 0 on differences
  unless you pass `--exit-code`.
- **`viddy`**: needs a terminal, so it fails in agent shells.

Known gaps and traps (verified on managed darwin hosts):

- **node/npm are nvm-managed, not nix** (`~/.nvm`, active v26.x): `node`
  resolves outside the nix profiles by design. Don't add nixpkgs nodejs to fix
  a "wrong node version" — switch with `nvm use`. `NVM_SYMLINK_CURRENT` is
  deliberately unset, so there is no maintained `~/.nvm/current` link; point
  tools at `nvm which default` instead. The Claude Code and GitHub
  Copilot CLIs do NOT use this node: both are vendor native builds in `~/.local`
  (see `update-agent-clis` below) that bundle their own runtime.

- **`psql` is NOT installed.** For a local database, exec into its container:
  `docker exec -i <db-container> psql -U <user> <db>`. Don't retry bare `psql`.
- **`nc` is BSD** (`/usr/bin/nc`) — GNU netcat flags (`-q`, `-N`) don't exist.
- **GNU coreutils (incl. `timeout`, GNU `stat`) live on the login PATH only.**
  A bare `zsh -c`, `env -i`, or `sudo` gets the system default PATH where they
  are missing or BSD-flavored — use `zsh -lc`, pass `PATH` explicitly, or use
  absolute paths (see the shell-pitfalls skill, "Subshell PATH loss").

### On-demand CLI tools

Use a temporary Nix shell for `gh-dash`, `arp-scan`, `nix-tree`, `dix`, `ouch`, and
`htop`. Each command has the same name as its nixpkgs package. For example,
run `nix shell nixpkgs#htop --command htop` to open the process viewer.

From the nix-config checkout, use the pinned nixpkgs input for a reproducible
version of the tool.

```sh
nix shell --inputs-from . --no-update-lock-file nixpkgs#nix-tree --command nix-tree
nix shell --inputs-from . --no-update-lock-file nixpkgs#trippy --command trip -u -m json -C 3 HOST
nix shell --inputs-from . --no-update-lock-file nixpkgs#ouch --command ouch --help
```

Trippy uses the executable `trip`. Pass `-u` to run without root. A temporary
shell still runs with your user permissions. Use `ouch` only on trusted archives
and extract into a new directory.

## macOS (darwin) Quirks

- **Run activation and app updates in Apple Terminal.app.** Use it for
  `task switch`, `task upgrade`, `task home-switch`, rollback, and equivalent
  app-modifying commands. Terminal supplies its own macOS permission context
  and an interactive sudo prompt. An IDE/agent shell or PTY is not equivalent.
  Preserve the approved direnv environment and repository directory:
  `direnv exec <root> task --dir <root> switch`. When launching a command through
  Terminal, keep any launcher/payload in the agent cache and observe its exit
  status before reporting completion; opening a window alone proves nothing.
- **Homebrew cask upgrades can fail on root-owned / TCC-protected apps**
  (observed: Chrome, Slack). `task switch` treats these as non-fatal. Use
  Terminal.app with its existing permission to modify apps; App Management
  is distinct from Full Disk Access. If macOS still denies the operation,
  inspect the actual error and Terminal's Privacy & Security permissions.
  A separate root-ownership problem needs its own diagnosis. Report a required
  user action instead of repeatedly retrying or changing privacy settings.
  VPN-blocked cask downloads are likewise tolerated and retried on a later
  switch (see hosts/darwin).

## Instruction Deployment & Regeneration

`agent-defaults.md` is the single source of truth for the always-on prefix.
It is rendered by `home-manager/lib/agent-instructions.nix` (substituting
`@@AGENT@@` with the agent name) and deployed as read-only symlinks resolving
through the active home-manager generation:

**Claude** (loaded via `CLAUDE_CONFIG_DIR` or fallback):

- `~/.config/claude/CLAUDE.md` — primary
- `~/.claude/CLAUDE.md` — fallback / memory resolution path

**Copilot:**

- `$COPILOT_HOME/instructions/nix-defaults.instructions.md` — Copilot CLI on Home Manager hosts
- `~/.config/github-copilot/copilot-defaults.instructions.md` — shared Copilot copy
- `~/Library/Application Support/Code/User/prompts/copilot-defaults.instructions.md`
  — VS Code (macOS)
- `~/.config/Code/User/prompts/copilot-defaults.instructions.md` — VS Code
  (Linux/XDG)
- `~/.vscode-server/data/User/prompts/copilot-defaults.instructions.md` —
  VS Code Server

To find the active nix store path for a given agent:

```sh
readlink -f ~/.config/claude/CLAUDE.md          # Claude variant
readlink -f ~/.config/github-copilot/copilot-defaults.instructions.md  # Copilot variant
```

After editing `agent-defaults.md`, regenerate the committed copies
(`chezmoi/dot_config/claude/CLAUDE.md`, the Copilot instruction files, and
`.github/copilot-instructions.md`) and keep them in the same commit:

```sh
task generate:agent-instructions
```

`task check:agent-instructions`, `task check:copilot-instructions`, and
`task check:instruction-size` guard drift and token bloat in pre-commit and
CI.

Cache evidence JSON (`cache-scan --json` or `--evidence`) applies `--limit N`
to each native, hook and heuristic observation array, with total, selected and
omitted record counts. Selected command and output fields are bounded to 2,000
characters with truncation and original-size metadata. `--full-output` lifts
selected-record text caps only; record caps remain. `cache-scan --index-path`
prints the private SQLite index location. The scanner uses source signatures,
event metadata and script digests to narrow the files it needs to read.
The original sources supply command text, outputs and conversation content.
The `cache-scan-index` launchd agent (a systemd timer on Linux) refreshes the
index nightly at 03:47. On darwin, Home Manager also adds the index directory
to Codex's `sandbox_workspace_write.writable_roots`. A scan that cannot open
the index prints `index unavailable; using fresh source evidence` and reads
the sources directly.

## Linux sudo askpass

For graphical sudo authentication in agent commands, use `sudo -A <command>`;
for direct actions use `! sudo -A <command>`. The session must inherit a
Linux graphical display and the Home Manager `SUDO_ASKPASS` default. See
`docs/sudo-askpass.md` in the nix-config repository for setup and validation.
