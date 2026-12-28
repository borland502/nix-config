# Nix configuration

This repository manages personal configurations for NixOS, macOS, Windows
Subsystem for Linux (WSL), and native Windows. Nix and Home Manager manage
packages and services. Chezmoi deploys dotfiles, encrypted project overlays,
and agent tooling.

This is a personal configuration with host-specific choices. Use it as a
reference, and adapt the host definitions, user configuration, and secrets
before applying it to another machine.

Start with [Quick start](#quick-start) and [Everyday commands](#everyday-commands).
For changes, see [Repository layout](#repository-layout),
[Chezmoi workflow](#chezmoi-workflow), [Secrets](#secrets), and
[Formatting and validation](#formatting-and-validation). The
[AI tooling](#ai-tooling) and [Editor and report tools](#editor-and-report-tools)
sections describe the managed development tools.

## Highlights

- Flake-based NixOS, nix-darwin, and standalone Home Manager configurations
- One `task` interface for builds, activation, updates, formatting, and checks
- Shared shell, Git, editor, terminal, desktop, and development-tool defaults
- SOPS/age secrets and age-encrypted chezmoi files
- Claude, Codex, and GitHub Copilot instructions generated from one source
- Reusable skills, capability-based model tiers, operational helpers, and cache diagnostics
- Claude hooks for shell guidance, Nix formatting, and Markdown lint feedback
- Windows bootstrap through Scoop and chezmoi when Nix is unavailable

## Quick start

On Linux or macOS, install Nix with flakes enabled, Git, and direnv, then clone
the repository:

```bash
git clone https://github.com/borland502/nix-config.git ~/.config/nix
cd ~/.config/nix
```

If baseline tools or go-task are missing, install them from the repository:

```bash
bash ./install.sh --tools-only
```

This installs missing git and curl through apt when available. It also installs
go-task to `~/.local/bin` if needed, without running the full bootstrap.

Allow the repository environment after reviewing `.envrc`:

```bash
direnv allow
```

The `.envrc` loads the flake development environment when Nix is available.
For non-interactive commands, use `direnv exec <repository-root> <command>`
after allowing the environment; changing directory alone doesn't load it.
The examples below assume the current directory is the repository root.

### Choose a platform

| Platform | Configuration | Build without activation | Activation entry point |
| --- | --- | --- | --- |
| NixOS Linux (x86-64) | System with integrated Home Manager | `task build HOST=linux` | `task switch HOST=linux` |
| NixOS-WSL (x86-64) | WSL system with integrated Home Manager | `task build HOST=wsl` | `task switch HOST=wsl` |
| Standalone x86-64 Linux, including Debian or Ubuntu on WSL | Home Manager user configuration | `task home-build` | `task home-switch` |
| macOS on Apple silicon | nix-darwin with integrated Home Manager | `task build HOST=darwin` | `task switch HOST=darwin` |
| Native Windows | Scoop and chezmoi | Not applicable | `task chezmoi-apply` after bootstrap |

Host detection chooses the configuration for the current machine. `HOST` selects
an existing output, but it does not change the operating system or architecture
on which a task runs. The configurations contain personal user and host settings
that must be adapted for a different machine.

### Linux and WSL

On a NixOS desktop, run `task build HOST=linux`. When ready to activate that
build, run `task switch HOST=linux`. For NixOS-WSL, use `HOST=wsl` for both
commands. Selecting the output explicitly also works on a desktop named
`nixos`, which the automatic detection treats as WSL.

For a NixOS-WSL installation, the Windows bootstrap task installs Windows-side
tools and fonts. Run it from WSL if you want those tools:

```bash
task wsl-bootstrap-windows
```

### macOS

The macOS configuration expects Determinate Nix to manage its Nix daemon.
nix-darwin manages system configuration and Home Manager manages user settings.
The tasks below invoke `darwin-rebuild`. On a fresh Mac, follow the
[nix-darwin installation guide](https://github.com/nix-darwin/nix-darwin#readme)
to bootstrap nix-darwin first. Use the 26.11 release and retain
`nix.enable = false` with Determinate Nix.
Run activation commands in **Apple Terminal.app**:

```bash
task build              # build without activation
task switch             # auto-detects darwin
```

Use Terminal.app for every activation or application change, including
`task upgrade`, `task home-switch`, and rollback. This keeps sudo interactive
and uses Terminal's existing macOS app-management permissions.

Terminal must have the required Privacy & Security permission. An embedded
agent terminal or allocated pseudoterminal (PTY) doesn't provide the same
application context.

### VS Code file defaults on macOS and Linux

Home Manager sets Visual Studio Code as the default for Markdown
(`.md`, `.markdown`), Python (`.py`), JavaScript (`.js`, `.mjs`, `.cjs`, `.jsx`),
TypeScript (`.ts`, `.tsx`, `.cts`, `.mts`), Java (`.java`), Go (`.go`) and
shell scripts (`.sh`, `.zsh`, `.bash`, `.ksh`, `.csh`, `.tcsh` and `.fish`).
On macOS, Terminal still handles double-clickable `.command` launchers.

Structured documents also open in VS Code. These include property lists
(`.plist`), XML (`.xml`), JSON (`.json`) and common variants (`.jsonc`,
`.json5`, `.jsonl`, `.jsonlines`, `.ndjson`, `.jsonld`, `.geojson`,
`.topojson`, `.jsonseq` and `.json-seq`).

Linux desktop profiles register `code.desktop` for these types and `.m2ts`
in `chezmoi/dot_config/mimeapps/defaults.toml`. Filename rules in
`home-manager/lib/editor-mime-types.xml` resolve ambiguous TypeScript
extensions and fill gaps in the shared MIME database. The plain-text,
browser and general video defaults stay unchanged.

Finder can classify TypeScript files as MPEG transport streams. The
association deliberately covers these types too. This opens `.m2ts` files
in VS Code because macOS groups them with `.mts`. If macOS requests
confirmation, approve the association. This leaves ordinary text files
and VS Code's preview settings alone. For a file that still opens
elsewhere, inspect
[Get Info → Open with](https://support.apple.com/guide/mac-help/mh35597/mac)
in Finder for a file-specific override.

### Native Windows

Use PowerShell with Git, go-task, and a checkout of this repository available.
The Windows bootstrap installs Scoop if necessary, then installs configured tools
and fonts. It uses network access and can change the current user's PowerShell
execution policy. Chezmoi must be available on `PATH` before its tasks run.
Nix and direnv are not required for this path.

```powershell
task windows-bootstrap
task chezmoi-init
task chezmoi-apply
```

### Secrets bootstrap

Install the age identity at `~/.config/sops/age/keys.txt` before activating a
host that consumes encrypted secrets. Never commit the identity. See
`.sops.yaml` for encrypted-file policy.

## Everyday commands

```bash
task build              # build without activation
task switch             # build and activate the detected host
task home-switch        # activate the host's home configuration (see below)
task check              # flake evaluation and checks

task fmt                # Nix formatting
task fmt:all            # all configured formatters
task lint               # all linters and policy checks

task update             # update flake inputs and lock file, without activation
task upgrade            # update inputs, activate, and refresh agent CLIs if installed
task agents:update      # refresh only off-nixpkgs agent CLIs
task gc                 # remove old generations
task optimize           # deduplicate the Nix store
```

Use `HOST=<target>` to select an existing host output on the detected platform.
For example, `task switch HOST=linux` selects the Linux system on a NixOS
machine. Short aliases include `task linux`, `task darwin`, and `task wsl`.

`task switch` takes a safety snapshot when supported and records this repository
as the chezmoi source. It then formats files, generates agent instructions, and
applies chezmoi before building and activating the detected host.

`task home-switch` also applies chezmoi before activation. It skips formatting
and instruction generation. On standalone Linux it switches Home Manager; on
NixOS and macOS it uses the host system activation, which includes Home Manager.
On macOS, `task switch` also updates Homebrew metadata before activation; the
declarative Homebrew bundle runs after Home Manager. The configured bundle can
install or remove applications, so review it before switching.

`task update` changes the lock file but does not build or activate. `task upgrade`
performs the switch preparation, updates the lock file, activates the selected
configuration, and then runs the agent CLI updater if deployed. If the updater
reports a failure after activation, retry it with `task agents:update`.
Updating lock-file revisions does not itself change the release branches named
in `flake.nix`.

`task test` runs a NixOS test activation, which changes the running system
without setting the next boot generation. It is only for Linux outside a
devcontainer. It is not a read-only test or a substitute for a build.

## Repository layout

| Path | Purpose |
| --- | --- |
| `flake.nix` | Inputs and host outputs |
| `hosts/` | NixOS, WSL, and nix-darwin host definitions |
| `modules/` | Shared system modules |
| `home-manager/` | Shared profiles, modules, packages, and editor settings |
| `chezmoi/` | Dotfile source tree and encrypted project overlays |
| `secrets/` | SOPS-encrypted structured secrets |
| `ai-tools/` | Shared skills, agents, and hook manifests |
| `pkgs/` | Repository-owned packages and tools |
| `taskfiles/` | Quality and deployment task groups |
| `tests/` | Fixture-based helper tests |
| `docs/` | Helper-library, authentication, and agent-configuration guides |

## Chezmoi workflow

The source directory is `chezmoi/`. Home Manager records its path in the
chezmoi state file, and switch tasks apply it automatically.

```bash
task chezmoi-init
task chezmoi-status
task chezmoi-diff
task chezmoi-add FILE=~/.somerc
task chezmoi-edit FILE=~/.somerc
task chezmoi-apply
```

Use normal chezmoi templates for platform-specific files. Sensitive or
organization-specific project material belongs under `chezmoi/Development/**`
as `encrypted_*` age ciphertext. Public documentation may name the materialized
path but must not repeat private endpoints, repository layouts, or values.

## Secrets

Structured secrets live in `secrets/*.yaml`. The Home Manager SOPS module
decrypts them during activation. Dotfiles that contain secrets use chezmoi age
encryption.

```bash
sops secrets/your-file.yaml  # replace with the encrypted file to edit
task check:secret-hygiene
task lint:secrets
```

The secret-hygiene check rejects plaintext internal endpoints, credentials,
and unencrypted work-repository files before commit.

### Age warnings during activation

An [age post-quantum warning](https://age-encryption.org/pq-warning) means
that an operation uses a legacy identity. A successful switch can finish
with this warning. Investigate any separate decryption or activation error.
Fresh installs can provision either native key type with
`zsh -f scripts/provision-secrets.sh`. The script preserves existing keys.

1. Keep an offline copy of the old identity for historical backups. Verify
   that age, SOPS, sops-nix, chezmoi and backup tooling on every host can
   use the new key type before changing recipients.
2. With age 1.4 or later, generate a separate identity using
   `age-keygen -o ~/.config/sops/age/keys-pq.txt`. Back it up securely.
   Verify the public recipient begins with `age1pq1`. Never commit a
   private key or append a second key to the active identity file.
3. Stage the new identity on each host. Update the public recipients in
   `.sops.yaml` and follow the [SOPS key management guide](https://getsops.io/docs/usage/key-management/)
   to update recipients and rotate data keys for every encrypted document.
   Re-encrypt the age-managed chezmoi files for the new recipient, keeping
   plaintext out of Git and logs.
4. Verify decryption with the new identity alone before switching the active
   `keys.txt` on each host. Check the generated chezmoi recipient, run
   `task check:secret-hygiene`, then verify activation and a backup restore.
   Keep the old identity offline for older generations.
5. Rotate long-lived credentials present in previously published ciphertext.
   Changing the current files cannot protect copies in Git history.

## Operational helpers

Chezmoi deploys helpers to `~/.local/bin`. Detailed usage lives in
`~/.config/instructions/agent-reference.md`.

| Helper | Purpose |
| --- | --- |
| `agent-context` | Discover repository/worktree context, instructions, and direnv approval |
| `cache-scan` | Summarize sessions and compare cached scripts across date ranges |
| `gh-pr-threads` | List unresolved or filtered PR review threads |
| `gh-graphql` | Run file-backed GraphQL and jq pipelines |
| `gh-run-logs` | Persist Actions logs, with an API fallback when the normal log fetch fails |
| `gh-wait-job` | Wait for one named Actions job or a whole run |
| `monitor-gh-run` | Watch a run or all checks for a pull request |
| `aws-stack-triage` | Read-only stack summary, nesting, and failed events |
| `git-worktree-audit` | Read-only merged, unmerged, detached, stale, and dirty inventory |
| `kac` | Source and refresh temporary AWS credentials |
| `jira-get` / `confluence-get` | Authenticated reads with response validation |
| `confluence-page` | Guarded Confluence page and attachment operations |

Chezmoi deploys project-only helpers and skills from encrypted sources. Those
helpers can use the public tools without exposing private project structure
in this repository.

Python helpers share `agent_tools` modules, and shell hooks share source-only
libraries under `~/.local/lib`. See [Shared helper libraries](docs/helper-libraries.md)
for loading rules and offline fixture checks.

Linux desktop sessions receive a default `SUDO_ASKPASS` dispatcher. Agents can
use `sudo -A` to request a graphical password dialog when a display and helper
are available. The configuration preserves an existing `SUDO_ASKPASS`. See
[Graphical sudo authentication](docs/sudo-askpass.md) for setup and limitations.

### Pull request checks

Run `monitor-gh-run --pr 123 --repo OWNER/REPO` to follow all checks on
the current PR commit. A push starts a fresh check. The command reports
outstanding jobs and merge blockers without changing the PR. In this
repository, a cancelled macOS job requires matching evidence of a hosted
runner shortage. The monitor reports when that build did not run.

### Cache audits

Agent hooks write a canonical per-session stream under `~/.cache/<agent>`.
Routine reads are intentionally compact:

```bash
cache-scan                         # recent sessions, failures, and artifacts
cache-scan --session <id>          # search all retained history for one id
cache-scan --transcript --limit 5  # native tool failures and decisions
cache-scan --classify --days 30    # heuristic failure families
cache-scan --audit                 # 30-day remediation view
cache-scan --scripts --compare 2026-01-01 2026-01-31 2026-02-01 2026-02-28
```

`--audit` keeps three evidence classes separate: actual native tool errors,
heuristic failure signals, and recursively discovered script-artifact families.
The audit excludes dependency and build trees, making repeated one-off
automation visible without counting vendored code.

The comparison uses inclusive modification dates and groups identical
script contents. Review the number of distinct scripts, active days and
the share from one directory before extracting a helper. File timestamps
alone cannot establish when a script ran.

Claude's SessionEnd cache statistics require a readable transcript and skip
missing paths. Older statistics may label aggregate totals as individual
sessions. See [Agent token-cost levers](docs/agent-token-cost-levers.md).

## AI tooling

`chezmoi/dot_config/instructions/agent-defaults.md` is the concise source for
always-on behavior. `agent-reference.md` holds details loaded only on demand.
Edit that source and regenerate the Claude and Copilot instruction files.
Never edit the generated files by hand.

```bash
task generate:agent-instructions
task check:agent-instructions
task check:copilot-instructions
task check:instruction-size
task check:agent-context-budget
task check:model-agnostic
```

Shared skills live under `ai-tools/skills/`. Claude loads them through the local
`nix-config-tools` plugin. Copilot receives linked skills and agent definitions.
On macOS, Codex receives individual skill links rather than a linked parent
directory so its discovery boundary remains explicit. Keep project-specific
skills in the project's discovery directory instead of the global set.

Run `task agents:update` from the checkout to refresh the vendor-managed clients
without running a system switch. It updates
Claude Code and GitHub Copilot CLI on Linux and macOS, and Codex CLI on macOS.
The updater tries each applicable client and prints its installed version.
It exits with an error if an update fails or a client falls below the
reviewed stable version. Newer stable releases are accepted.

| Client | Minimum reviewed version | What it enables here |
| --- | --- | --- |
| Claude Code | 2.1.339 | Local code reviews can use the repository's review guide. |
| GitHub Copilot CLI | 1.0.129 | Discovers trusted project skills and MCP servers alongside personal configuration. |
| Codex CLI | 0.179.0 | Reads managed capture hooks once per event and preserves explicit permissions. |

Chezmoi also runs the updater when its managed script changes. It reports
errors and continues activation. Use `task agents:update` to retry separately.

### Command-line guides

Choose the guide for the question at hand. Each guide links to the tool
maintainer's skill or documentation. The examples run locally without
installing another skill collection.

| Task | Guides |
| --- | --- |
| Locate paths, search text, or match syntax | [fd](ai-tools/skills/cli-fd/SKILL.md), [ripgrep](ai-tools/skills/cli-rg/SKILL.md), [ast-grep](ai-tools/skills/cli-ast-grep/SKILL.md), [rga](ai-tools/skills/cli-rga/SKILL.md) |
| Select fields or summarize data | [jq, yq, and gron](ai-tools/skills/cli-jless/references/fields.md), [Miller](ai-tools/skills/cli-miller/SKILL.md), [DuckDB](ai-tools/skills/cli-duckdb/SKILL.md) |
| Review pull requests or inspect services | [GitHub CLI](ai-tools/skills/github-ops/references/reviews-and-ci.md), [Docker Compose](ai-tools/skills/cli-docker/SKILL.md) |
| Inspect a page or check prose | [Playwright CLI](ai-tools/skills/web-playwright-cli/references/cli-reference.md), [Defuddle](ai-tools/skills/defuddle/SKILL.md), [Vale](ai-tools/skills/document-editorial/references/profiles.md#review-vale-alerts) |
| Present a result | [Gum tables](ai-tools/skills/cli-gum-tables/SKILL.md), [D2 diagrams](ai-tools/skills/diagram-design/references/d2.md) |

### Model tiers and permissions

Claude Code's local `/code-review` uses the [review guide](REVIEW.md) from
the repository's default branch. In an interactive Codex session, open
`/status` to check the active chat's permissions, usage, and rate limits.
Use the [codex-usage skill](ai-tools/skills/codex-usage/SKILL.md) when a
script needs structured usage data.

On macOS, the `org.nix-community.home.codex-usage` user LaunchAgent
checks account usage at 00:05 local time and catches up at login. It
requests a desktop notification on the first reading at or above 80%
of the monthly allowance in each reset period. Allow notifications for
the script in macOS if prompted.

See `~/.local/state/codex-usage/daily.json` for readings. Each `delta`
covers the interval from `since` to `observed_at` across all sessions.
The first reading, a reset or a lower counter starts a new baseline.
Run `jq '.[-1]' ~/.local/state/codex-usage/daily.json` for the latest
entry. For a failed check, see `~/.cache/codex-usage.launchd.log`.

The configured session default is the high tier. Claude uses the `opus` alias
without versioned alias overrides. Copilot's default and a fresh Codex config
use the `sol` family. The `terra` and `luna` families provide the mid and low tiers.
Specialist agents still select a tier by role.

[model-tiers.nix](home-manager/lib/model-tiers.nix) defines the OpenAI model
families and minimum versions. At Home Manager activation,
[resolve-model-tiers.py](scripts/resolve-model-tiers.py) selects the newest
listed version in each family from the locally cached Codex model catalog.
If no catalog is readable, the resolver uses the configured minimum versions.
It doesn't fetch a fresh catalog or check Copilot availability. Update the
CLI/catalog and activate the configuration to adopt newer versions.

On macOS, activation updates versioned Codex choices within their existing
family, preserves explicit aliases, and provides managed `mid.config.toml` and
`low.config.toml` profiles. It leaves existing unmanaged profile files unchanged:

```bash
codex --profile mid
codex --profile low
```

Codex also receives scoped allow rules for selected read-only helpers. Its
macOS configuration seeds **Approve for me** with the workspace-write sandbox
only when no permission choice already exists. Explicit user permission
settings survive later activations.

### Claude hooks and workflow skills

- `bash-habits-hint` supplies advisory shell-tool guidance before Bash calls;
  `BASH_HABITS_HINT=off` disables it.
- `format-on-edit` formats edited `.nix` files in nix-config and its worktrees
  with Alejandra. It lints edited `.md` files in repositories with Markdown
  lint configuration and reports failures back to Claude.
- Cache compression runs asynchronously after a turn, alongside the existing
  session and tool-use capture hooks.
- The brainstorming workflow follows the Superpowers v7.0.2 update, with local
  model-tier guidance and cache destinations for plans and specifications. Workflow skills
  also distinguish lasting regression coverage from disposable implementation
  tests.

Claude uses the format and shell-guidance hooks. Codex and Copilot don't
necessarily provide equivalent behavior. Use `/reconcile-audit` to inspect
upstream skill drift before requesting a re-sync.

### Drizzle ORM

The [Drizzle ORM skill](ai-tools/skills/drizzle-orm/SKILL.md) covers schema
and query changes, driver behavior and upgrades. It checks the owning
workspace's versions and uses matching [Drizzle Kit guidance](https://orm.drizzle.team/docs/drizzle-kit-skills)
when the installed package provides it. The [style guide](ai-tools/skills/drizzle-orm/references/style.md)
covers TypeScript formatting with Prettier, tagged SQL and Drizzle ESLint rules.

The [Drizzle reviewer](ai-tools/agents/drizzle-reviewer.agent.md) reviews
diffs and test evidence without connecting to a database. For example, ask
it to trace existing rows through a column rename and check whether a scoped
update and its audit entry share a transaction. The
[migration guide](ai-tools/skills/drizzle-orm/references/migrations.md)
distinguishes local history checks from testing an upgrade on populated data.
When [dbmate](ai-tools/skills/dbmate/SKILL.md) owns the migrations, use it
for SQL versions, upgrades and recovery. Keep Drizzle mappings and queries
aligned with the database. A TypeScript-only alias can leave the database
unchanged. These tools add no credentials, automatic hooks or database clients.

### MCP tools and skill evaluations

[Serena](https://github.com/oraios/serena) supplies symbol lookup, references,
and targeted code edits through a local Model Context Protocol (MCP) server. Home Manager installs
`serena` and `serena-mcp`, configures Copilot CLI, and seeds missing user-level
entries for Claude Code and macOS Codex. It preserves existing Claude/Codex
server entries. Start a new agent session after activation to load the tools.

The launcher uses Serena 2.1.0 through uv with Nix Python 3.13. Its compact
REPL interface communicates over stdio and discovers the project from the
client's working directory. The dashboard is off. Run `serena --help` for
project setup options.

First use downloads Python dependencies. Individual language servers may need
additional downloads or project-specific configuration.

The same clients receive three complementary MCP servers, including one for
Amazon Web Services (AWS) documentation:

| Server | Purpose | Connection |
| --- | --- | --- |
| [Context7](https://github.com/upstash/context7) | Library documentation and code examples | Hosted documentation service; no key required for the basic tier |
| [AWS Knowledge](https://github.com/awslabs/mcp/tree/main/src/aws-knowledge-mcp-server) | AWS documentation and service information | Public AWS-hosted documentation service; no AWS credentials required |
| [Playwright MCP](https://github.com/microsoft/playwright-mcp) | Browser navigation, interaction, and page inspection | Local stdio server using a headless, isolated browser session |

Documentation queries go to the respective hosted service. Playwright MCP
0.0.88 runs through the managed `playwright-mcp` launcher, uses the installed
Google Chrome on macOS and Nix Chromium on Linux, and puts generated output
under `~/.cache/codex/playwright-mcp`. Its isolated sessions don't reuse your
normal browser profile. The [Playwright CLI skill](ai-tools/skills/web-playwright-cli/SKILL.md)
also supports optional Browser Use discovery in fresh local Chromium.
Playwright verifies the resulting control hints in a separate session.
See [local tool boundaries](docs/local-tool-boundaries.md) for offline
testing and considerations for Mac-only analysis tools.

[Skillgrade](https://github.com/mgechev/skillgrade) runs repeatable tasks to
check how well agent skills work. The managed `skillgrade` launcher uses
version 0.5.0 with a private Nix Node runtime, preserving the shell's nvm choice.
npm downloads its dependencies on first use. The included
[shell-pitfalls evaluation](evals/shell-pitfalls) checks command behavior with
awkward filenames and verifies that unrelated files survive:

```bash
task eval:skills:list       # inspect tasks; no model calls
task eval:skills:validate   # check the reference solution; no model calls
task eval:skills            # run one model-backed trial
```

Model-backed evaluation requires an explicit invocation and uses the selected
agent's credentials. Ordinary lint and build tasks don't run it. Results and temporary workspaces
stay under `~/.cache/codex/skillgrade`. See the evaluation's README for options
and the difference between validating a grader and measuring an agent.

## Editor and report tools

Nix manages VS Code profiles and their extensions. All profiles share YAML and
Markdown linting. The Nix and Shell profiles include Task support, and the Go,
Python, Java, and NodeJS profiles include REST Client. Each profile selects its
formatters. Ruff discovers project configuration normally.

Settings Sync excludes the Nix-managed settings and extension IDs. VS Code's
sync configuration still controls other synced data. Apply changes through
Home Manager rather than editing managed settings.

Home Manager installs JDK 25 LTS and sets `JAVA_HOME`. Maven and the VS Code
Java profile use the same JDK. The managed Java extension keeps language
server and runtime paths at machine scope so stale workspace settings
cannot override them.

For projects that run on Java 11, use `javac --release 11` or set
`maven.compiler.release` to `11` in the project. This checks the available
Java APIs as well as the source and class file versions. Test the resulting
artifact on its target runtime. Check `mvn -version` inside the project
to see whether its environment selects a different JDK.

The repository's [htmlpdf package](pkgs/htmlpdf) renders report PDFs and checks
their layout. Its default report profile uses readable footer text. Agent
document skills provide the corresponding authoring and verification workflow.

### Diagram design

Use the [diagram skill](ai-tools/skills/diagram-design/SKILL.md) to design
or redraw an editable diagram. Its [command guide](ai-tools/skills/diagram-design/references/commands.md)
covers Mermaid, PlantUML, draw.io, and Excalidraw input. The agent commands
are `diagram-design`, `diagram-import`, `diagram-export`, `diagram-profile`,
and `diagram-doctor`. The Nix package is available on demand.

From this checkout, run the following commands for a local example.
Choose unused output names in a scratch directory.

```sh
task diagram-design:check
task diagram-design:doctor
tool=$(nix build --no-link --print-out-paths .#diagram-design)/bin/diagram-design
work=$(mktemp -d)
"$tool" start architecture "$work/example.html" --theme monokai
"$tool" export "$work/example.html" "$work/example.svg"
```

Open the HTML to inspect the example. Replace its sample content before use.
SVG works without a browser. PNG uses Chrome or Chromium. Set
`DIAGRAM_BROWSER` to its executable if needed. PDF export calls the
installed `htmlpdf` converter. Use trusted HTML only.
The package includes local examples and reference material. It starts no
background service and installs no browser.

### Terminal colors

Home Manager reads Monokai Spectrumish from
`chezmoi/dot_config/colors/monokai.toml`. Delta uses the palette for Git
diffs, lnav for log levels, and tealdeer for examples. Glow and
`gum format` share a Markdown style. The other Gum defaults use
command-specific variables so scripts can override them with flags.

For a D2 diagram that needs the same colors, prepend the generated fragment
to a diagram without its own theme settings. Run from the diagram directory
so relative paths resolve correctly.

```sh
cat ~/.config/d2/monokai-spectrumish.d2 diagram.d2 | d2 - diagram.svg
```

### Shared editorial review

The [document-editorial skill](ai-tools/skills/document-editorial/SKILL.md)
covers READMEs, pull request descriptions and review replies, Jira tickets,
commit messages, release notes, Confluence pages, Word documents, and PDFs.
The [code-comments skill](ai-tools/skills/code-comments/SKILL.md) covers inline
comments, API documentation comments, and docstrings in source code.

Use the [tone guide](ai-tools/skills/document-editorial/references/style.md#tone)
to match the writer and audience. The [source guide](ai-tools/skills/document-editorial/references/sources.md)
shows how to cite decisions, shipped changes, and test results.

Home Manager installs Vale and `editorial-lint`. The helper checks explicit
Markdown, HTML, XHTML, or plain-text files using one selected style profile:

| Profile | Suggested use |
| --- | --- |
| `microsoft` (default) | General technical documents and user-facing instructions |
| `google` | Developer guides, API documentation, and technical READMEs |
| `redhat` | Formal product documentation and administration guides |

```bash
editorial-lint README.md
editorial-lint report.md page.html notes.txt
editorial-lint --profile google api-guide.md
editorial-lint --profile redhat operations.xhtml
task editorial-lint:check
```

Choose a profile for the audience and purpose, and keep it across exports of the
same document. Put `--profile` before filenames. The helper returns Vale JSON
and leaves sources unchanged. Use the project's checker or Vale directly when
a project has its own style guide.

The Nix packages pin the checker and style profiles. Checking sources needs no
runtime downloads. The helper's packaged configurations leave project settings
unchanged.

Each profile runs one primary guide plus two proselint checks for ambiguous
noon/midnight times and redundant time wording. Other proselint rules stay off.
To reduce identifier noise, the profiles disable `Vale.Spelling`,
`Google.Spelling`, and `RedHat.Spelling`. Other terminology checks still apply.
They also disable Red Hat's repeated-word check because Vale supplies one.
The editorial pass still checks spelling.

Review each finding before editing. For example, the Microsoft rules suggest
replacing “agent” with “personal digital assistant,” which changes the meaning
in this repository. Keep established technical terms. Style suggestions are
advisory, and Vale doesn't provide a complete grammar or factual review.
See the [profile reference](ai-tools/skills/document-editorial/references/profiles.md)
for rule choices, exceptions, and custom configurations.

For Word and PDF, check a source or extracted review copy, then apply corrections
through the document workflow. Inspect the rendered result before delivery.
XHTML uses [Vale's HTML parser](https://docs.vale.sh/formats/html). Review XML
validity, Confluence macros, and CDATA separately. Preserve macros, links, and
code bodies when applying prose edits.

## Formatting and validation

```bash
task fmt:all
task lint
task check
```

Focused checks are available when iterating:

```bash
task lint:nix
task lint:md
task lint:sh
task lint:py
task lint:yaml
task lint:toml
task check:secret-hygiene
task check:agent-tools   # offline Python and shell regression fixtures
```

See [Task performance and diagnostics](docs/task-performance.md) for the
activation order, lower-memory checks and ways to compare tool choices.

Install the tracked pre-commit hooks once per clone:

```bash
task hooks:install
```

The hooks enforce formatting, generated-instruction consistency, instruction
size, model-agnostic skill metadata, and public-repository secret hygiene.

### CLI security reports

The weekly CLI security workflow checks selected pinned Linux binaries
against RustSec and the Go vulnerability database. Run the same check for
your platform from the repository root.

```sh
nix develop .#cli-audit --command zsh -f scripts/audit-cli.zsh
```

Read `$XDG_CACHE_HOME/cli-security/latest.log` (by default
`~/.cache/cli-security/latest.log`). To scan a deployed profile instead,
pass its `bin` directory as the final argument. The scanner downloads
public advisory databases and checks binaries locally. Matches need a
reachability review. A scanner error fails the job and preserves the last
complete report.

### Host package diff

The `Nix Diff` workflow comments on pull requests that change Nix files with the
packages that differ on the `linux`, `wsl` and `darwin` hosts. It compares
derivations without building them, so it does not show that a host builds. It is
not a required check.

### Darwin CI result

The `Darwin Build` check in `Nix Validation` reads the `Darwin worker`
result for the same push or pull request revision. It accepts a successful
build. It also accepts a cancelled job when GitHub reports both a hosted
runner acquisition failure and macOS capacity constraints, no runner was
assigned, and zero steps ran. The check summary links to the worker and
records when the build was skipped for capacity. The raw worker keeps its
original GitHub status.

A failed build step, unexplained cancellation, or unavailable worker result
blocks validation. After fixing a transient build failure on the same revision,
rerun the worker first, then rerun the `Darwin Build` check. The other host
builds and Gitleaks retain their own checks.

## Shell scripts

Write new scripts in zsh, targeting version 5.9 or later. macOS ships that
version as `/bin/zsh`, so scripts can run on a stock Mac, NixOS, WSL, and any
Home Manager host.

```zsh
#!/usr/bin/env -S zsh -f
# <one-line purpose>
emulate -R zsh
setopt err_exit no_unset pipe_fail
```

- Use bash only for `install.sh` and the legacy scripts in `scripts/bash-allowlist.txt`.
  The bootstrap must work even when zsh isn't installed. Keep it compatible
  with bash 3.2 (`tests/test_install_bootstrap.py`). Scripts built by Nix
  (`writeShellApplication`) keep nixpkgs bash.
- The `-f` in the shebang keeps your `~/.zshenv` from rewriting the script's inherited PATH.
- `task lint:sh` checks zsh with `zsh -n` and `shfmt` (zsh dialect). ShellCheck has no zsh
  support. shfmt can't parse a few zsh short forms (`for k v in`, `for x (…)`,
  `repeat N { }`, `${~x}`/`${=x}`/`${^x}`), so use the long forms.
- Inside a function, `$0` is the function's name: capture `script=${0:A}` at the top.
  Split lines with the quoted form `${(f)"$(cmd)"}`.

## Maintenance

Before changing a host or module, prefer the smallest build that exercises it.
Use `task build` to build without activating, and activate only after the build
passes. Repository-owned packages expose their own namespaced `task` checks.
Use `task update` to review lock-file changes separately, or `task upgrade` for
the combined update and activation workflow described above. `task gc` removes
old generations, and `task optimize` deduplicates the Nix store.

### Updating a release

The primary release inputs currently follow the 26.11 branches for nixpkgs,
nix-darwin, Home Manager, and Stylix. The lock file pins their exact revisions.
Selected desktop and command-line tools use the separate unstable input.
[CLI security overrides](nix/cli-security.nix) select newer releases and
apply temporary fixes until the channels catch up. Review the overrides
after updating the lock file. See [flake.nix](flake.nix) for the
authoritative input choices. The branch labels describe the configured sources,
not proof that a particular host has been activated or tested.

For a future release transition:

1. Read the release notes for the target NixOS, nix-darwin, Home Manager, and
   Stylix versions. Review breaking changes and required migrations for each
   platform. Keep existing system and home `stateVersion` values unless the
   relevant migration instructions call for changing them.
2. Change the four aligned input branches in `flake.nix`. Update just those
   lock-file inputs first, then inspect `flake.lock` and the diff:

   ```bash
   nix flake update nixpkgs nix-darwin home-manager stylix
   git diff -- flake.nix flake.lock
   ```

   `task update` updates all inputs. Use it when a broader update is intended.
3. Run `task check:homes`, `task check`, and `task lint:nix`. The homes check
   evaluates every standalone home and, on macOS, the Darwin system. Evaluation
   alone does not prove that a configuration builds or activates.
4. Build each affected configuration on a suitable platform. Use the build
   commands in the platform table, including `HOST=wsl` on a NixOS-WSL host.
   A build on one architecture does not validate another. Record any skipped
   platforms and resolve evaluation or build failures before activation.
5. Review the resulting changes and the recovery steps below. A host is ready
   for activation when its relevant checks and build have passed, its backup or
   rollback path is available, and its release-specific migrations are understood.
   Activate with its platform's entry point. On macOS, use Terminal.app.

### Rollback and recovery

- **NixOS:** Keep an earlier system generation. Select it from the boot menu if
  a new generation fails to boot. On a running system,
  `sudo nixos-rebuild switch --rollback` activates the previous generation.
  See the [NixOS manual](https://nixos.org/manual/nixos/stable/#sec-rollback).
  Home Manager is integrated into the
  system configuration, but a system rollback does not restore changed user
  data or external application state.
- **macOS:** In Terminal.app, run `task darwin-rollback` to prepare the managed
  Codex skill layout and switch to the previous nix-darwin generation. Check
  application and Homebrew state separately after rollback. The Nix daemon is
  managed independently by Determinate Nix.
- **Standalone Home Manager:** List previous generations with
  `nix run .#home-manager -- generations`, then activate the desired retained
  generation using its reported activation script. Check chezmoi-managed files
  separately because applying dotfiles is a separate operation.
- **NixOS-WSL:** Before a major upgrade, shut down WSL from Windows and export
  the distribution with `wsl --export`, using its registered distribution name
  and a backup file outside the distribution. Verify the export before changing
  the system. If recovery is needed, use Windows' WSL import process to restore
  the backup under a separate distribution name and location, then verify its
  contents before replacing anything. A WSL shutdown and restart may also be
  needed after activation.

`task gc` runs garbage collection with deletion of old user and, outside a
devcontainer, root profile generations. Unreferenced store paths can then be
removed. This can remove generations needed for rollback, so confirm recovery
and backups before running it. It is not a backup of user files.

## License and credits

This is a public, personal configuration. Reuse the parts that fit your system
rather than treating it as a drop-in host configuration. Skill metadata,
references, and upstream notices identify third-party sources and licenses.

Substantial sources and influences include:

| Source | Contribution to this configuration |
| --- | --- |
| [obra/superpowers](https://github.com/obra/superpowers) | Planning, brainstorming, debugging, testing, review, and subagent workflows. The brainstorming adaptation follows v7.0.2. |
| [affaan-m/everything-claude-code](https://github.com/affaan-m/everything-claude-code) | Operational skills marked ECC and inspiration for feedback from formatters and linters. The local hooks follow this repository's tools and boundaries. |
| [anthropics/skills](https://github.com/anthropics/skills) | A separate upstream Claude marketplace. It supplies document skills without copying them into this repository. |
| [kepano/obsidian-skills](https://github.com/kepano/obsidian-skills) | Origin of the adapted Defuddle skill for extracting readable web content. |
| [oraios/serena](https://github.com/oraios/serena) | Local MCP code navigation and editing, connected to the managed coding-agent clients. |
| [mgechev/skillgrade](https://github.com/mgechev/skillgrade) | Behavioral evaluation runner for the repository's skill fixtures and reference-solution checks. |
| [upstash/context7](https://github.com/upstash/context7) | Hosted library-documentation MCP integration. |
| [awslabs/mcp](https://github.com/awslabs/mcp) | AWS Knowledge documentation MCP and the existing AWS API MCP tooling. |
| [microsoft/playwright-mcp](https://github.com/microsoft/playwright-mcp) | Browser automation MCP with isolated browser sessions. |
| [cathrynlavery/diagram-design](https://github.com/cathrynlavery/diagram-design) | Pinned templates, references, importers, checks, and exporters. The Nix package includes the upstream MIT license. |
| [The Elements of Style](https://www.gutenberg.org/ebooks/37134) | Public-domain composition and usage principles adapted for technical documents. |
| [obra/the-elements-of-style](https://github.com/obra/the-elements-of-style) | Inspiration for the document-scoped clarity and concision guidance. The local adaptation avoids loading the full book for each review. |
| [blader/humanizer](https://github.com/blader/humanizer/blob/772ddef05eaca885ea74a24eb3ff56c96a200a3b/SKILL.md) | Guidance on voice, direct openings, and specific attribution. |
| [Microsoft Writing Style Guide](https://learn.microsoft.com/en-us/style-guide/) | Default technical-writing style for the shared editorial workflow. |
| [vale-cli/vale](https://github.com/vale-cli/vale) and [vale-cli/Microsoft](https://github.com/vale-cli/Microsoft) | Pinned prose checker and default Microsoft rule package. Both include their MIT licenses. |
| [Google developer documentation style guide](https://developers.google.com/style) and [vale-cli/Google](https://github.com/vale-cli/Google) | Selectable developer-documentation profile with the rule package's MIT notice. |
| [Red Hat supplementary style guide](https://redhat-documentation.github.io/supplementary-style-guide/) and [Vale at Red Hat](https://github.com/redhat-documentation/vale-at-red-hat) | Selectable product-documentation profile with upstream notices and the MIT license. |
| [vale-cli/proselint](https://github.com/vale-cli/proselint) | Two supplemental time-wording checks. The archive retains its BSD redistribution notice. |

The [chezmoi externals](chezmoi/.chezmoiexternal.toml.tmpl) also retain upstream
checkouts for reconciliation and project-specific guidance. These credits
describe actual use or adaptation. Each upstream retains its own license and
terms.
