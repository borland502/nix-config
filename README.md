# Nix configuration

This repository manages personal configurations for NixOS, macOS, Windows
Subsystem for Linux (WSL), and native Windows. Nix and Home Manager manage
packages and services. Chezmoi deploys dotfiles, encrypted project overlays,
and agent tooling.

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

Clone the repository and enter its dev shell:

```bash
git clone https://github.com/borland502/nix-config.git ~/.config/nix
cd ~/.config/nix
direnv allow
```

If baseline tools or go-task are missing, install them before entering the dev shell:

```bash
bash ./install.sh --tools-only
```

This installs missing git and curl through apt when available. It also installs
go-task to `~/.local/bin` if needed, without running the full bootstrap.

The `.envrc` loads the flake environment. Non-interactive tools must run
commands through `direnv exec ~/.config/nix <command>`. Changing the working
directory alone doesn't load the environment.

### Linux and WSL

```bash
nix develop
task home-switch        # Home Manager only
task switch             # host-aware system activation
```

For a new WSL installation, use the repository bootstrap task first:

```bash
task wsl-bootstrap-windows
task wsl
```

### macOS

Install Nix, then run activation commands in **Apple Terminal.app**:

```bash
nix develop
task switch             # auto-detects darwin
```

Use Terminal.app for every activation or application change, including
`task upgrade`, `task home-switch`, and rollback. This keeps sudo interactive
and uses Terminal's existing macOS app-management permissions.

Terminal must have the required Privacy & Security permission. An embedded
agent terminal or allocated pseudoterminal (PTY) doesn't provide the same
application context.

### Native Windows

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
task home-switch        # activate Home Manager only
task check              # flake evaluation and checks

task fmt                # Nix formatting
task fmt:all            # all configured formatters
task lint               # all linters and policy checks

task update             # update flake inputs
task upgrade            # update, activate, and refresh agent CLIs
task agents:update      # refresh only off-nixpkgs agent CLIs
task gc                 # remove old generations
task optimize           # deduplicate the Nix store
```

Override platform detection with `HOST=<target>`, for example
`task switch HOST=linux`. Short aliases include `task linux`, `task darwin`,
and `task wsl`.

`task switch` takes a safety snapshot when supported and records this repository
as the chezmoi source. It then formats files, generates agent instructions, and
applies chezmoi before building and activating the detected host.

`task home-switch` also applies chezmoi before activation. It skips formatting
and instruction generation.

## Repository layout

| Path | Purpose |
| --- | --- |
| `flake.nix` | Inputs and host outputs |
| `hosts/` | NixOS, WSL, and nix-darwin host definitions |
| `modules/` | Shared system modules |
| `home-manager/` | Shared profiles, modules, packages, and editor settings |
| `chezmoi/` | Dotfile source tree and encrypted project overlays |
| `secrets/` | SOPS-encrypted structured secrets |
| `ai-tools/` | Shared skills, agents, hooks, and automation scripts |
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
sops secrets/example.yaml
task check:secret-hygiene
task lint:secrets
```

The secret-hygiene check rejects plaintext internal endpoints, credentials,
and unencrypted work-repository files before commit.

## Operational helpers

Chezmoi deploys helpers to `~/.local/bin`. Detailed usage lives in
`~/.config/instructions/agent-reference.md`.

| Helper | Purpose |
| --- | --- |
| `agent-context` | Discover repository/worktree context, instructions, and direnv approval |
| `cache-scan` | Summarize retained agent sessions and artifacts |
| `gh-pr-threads` | List unresolved or filtered PR review threads |
| `gh-graphql` | Run file-backed GraphQL and jq pipelines |
| `gh-run-logs` | Persist Actions logs, with an API fallback when the normal log fetch fails |
| `gh-wait-job` | Wait for one named Actions job or a whole run |
| `monitor-gh-run` | Poll Actions without ad-hoc sleep loops |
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

### Cache audits

Agent hooks write a canonical per-session stream under `~/.cache/<agent>`.
Routine reads are intentionally compact:

```bash
cache-scan                         # recent sessions, failures, and artifacts
cache-scan --session <id>          # search all retained history for one id
cache-scan --transcript --limit 5  # native tool failures and decisions
cache-scan --classify --days 30    # heuristic failure families
cache-scan --audit                 # 30-day remediation view
```

`--audit` keeps three evidence classes separate: actual native tool errors,
heuristic failure signals, and recursively discovered script-artifact families.
The audit excludes dependency and build trees, making repeated one-off
automation visible without counting vendored code.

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

Chezmoi's onchange installer installs agent CLIs that release faster than
nixpkgs can package them. Run `task agents:update` to refresh them. The flake
doesn't pin these CLIs.

### Model tiers and permissions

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
0.0.86 runs through the managed `playwright-mcp` launcher, uses the installed
Google Chrome on macOS and Nix Chromium on Linux, and puts generated output
under `~/.cache/codex/playwright-mcp`. Its isolated sessions don't reuse your
normal browser profile. The existing Playwright CLI skill remains available
for repeatable shell-based browser workflows.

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

The managed VS Code Java extension keeps language-server and runtime paths at
machine scope. Project settings can't redirect them to a missing Java
Development Kit (JDK). The
project's build still controls its target Java version.

The repository's [htmlpdf package](pkgs/htmlpdf) renders report PDFs and checks
their layout. Its default report profile uses readable footer text. Agent
document skills provide the corresponding authoring and verification workflow.

### Shared editorial review

The [document-editorial skill](ai-tools/skills/document-editorial/SKILL.md)
reviews grammar, style, and readability for Confluence pages, Word documents,
PDFs, and standalone document sources. It preserves technical meaning, commands,
requirements, and uncertainty. Its trigger excludes ordinary chat, commit
messages, and code comments.

Home Manager installs Vale 3.29.0 and `editorial-lint`. The helper checks explicit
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

The Nix packages pin Vale 3.29.0, Microsoft v0.15.2, Google v0.7.2, RedHat v688,
and proselint v0.4.0 with verified checksums. Checking sources needs no runtime
downloads. The helper's packaged configurations leave project settings unchanged.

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

Install the tracked pre-commit hooks once per clone:

```bash
task hooks:install
```

The hooks enforce formatting, generated-instruction consistency, instruction
size, model-agnostic skill metadata, and public-repository secret hygiene.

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

```bash
task update && task switch
task upgrade
task gc
task optimize
```

Before changing a host or module, prefer the smallest build that exercises it.
Use `task build` to build without activating, and activate only after the build
passes. Repository-owned packages expose their own namespaced `task` checks.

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
| [The Elements of Style](https://www.gutenberg.org/ebooks/37134) | Public-domain composition and usage principles adapted for technical documents. |
| [obra/the-elements-of-style](https://github.com/obra/the-elements-of-style) | Inspiration for the document-scoped clarity and concision guidance. The local adaptation avoids loading the full book for each review. |
| [Microsoft Writing Style Guide](https://learn.microsoft.com/en-us/style-guide/) | Default technical-writing style for the shared editorial workflow. |
| [vale-cli/vale](https://github.com/vale-cli/vale) and [vale-cli/Microsoft](https://github.com/vale-cli/Microsoft) | Pinned prose checker and default Microsoft rule package. Both include their MIT licenses. |
| [Google developer documentation style guide](https://developers.google.com/style) and [vale-cli/Google](https://github.com/vale-cli/Google) | Selectable developer-documentation profile with the rule package's MIT notice. |
| [Red Hat supplementary style guide](https://redhat-documentation.github.io/supplementary-style-guide/) and [Vale at Red Hat](https://github.com/redhat-documentation/vale-at-red-hat) | Selectable product-documentation profile with upstream notices and the MIT license. |
| [vale-cli/proselint](https://github.com/vale-cli/proselint) | Two supplemental time-wording checks. The archive retains its BSD redistribution notice. |

The [chezmoi externals](chezmoi/.chezmoiexternal.toml.tmpl) also retain upstream
checkouts for reconciliation and project-specific guidance. These credits
describe actual use or adaptation. Each upstream retains its own license and
terms.
