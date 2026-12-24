# Task performance and diagnostics

Use `task --list-all` to discover targets. Inspect a target with
`task --summary NAME` and follow its nested calls in [the root
Taskfile](../taskfile.yaml), [quality checks](../taskfiles/quality.yml)
or the relevant package Taskfile. Treat command blocks as executable
operations. A dry run can still resolve dynamic variables.

## Shorten the edit loop

| Target | What runs | Where to focus |
| --- | --- | --- |
| `lint:nix` | Statix, Deadnix, instruction checks and secret hygiene | Time `check:secret-hygiene` separately. Its clean path searches the tree once. Keep the full scan before committing. |
| `lint:sh` | Shebang discovery, Bash allowlist, ShellCheck, Zsh and shfmt | Compatible files share processes. Four workers handle independent checks. Keep individual Zsh syntax checks and extensionless files. |
| `lint:actions` | Workflow policy and syntax | Run `nix develop .#validation --command task lint:actions` for both actionlint and zizmor. |
| `check:homes` | Home activation derivations, then the Darwin system on macOS | One evaluation shares common inputs across homes. Use `HOMES_SERIAL=1 task check:homes` for lower peak memory or to isolate a failure. |
| `check:packages` | Discover checks and build the current system’s set in one Nix invocation | Reuse the store. Run the individual package check while editing. |
| `check:agent-tools` | Python tests and shell fixtures | Start with the relevant test file. Run the whole suite before integration. Keep shared fixtures isolated. |
| `eval:skills` | Model-backed evaluation | Run `eval:skills:list` and `eval:skills:validate` first. Compare only affected scenarios before a full evaluation. |

For repeated read-only checks, run Hyperfine inside the same development
shell. Keep warm and cold measurements separate. Compare exit codes and
diagnostics as well as wall time.

```sh
hyperfine --warmup 1 --runs 5 'task lint:sh'
hyperfine --warmup 1 --runs 5 'task check:secret-hygiene'
```

Use jq for one JSON result. Miller can group a stream of CSV or JSONL
measurements by target. DuckDB helps compare many revisions against CI
history. Keep these tools outside the activation path. For a tight edit
loop, point watchexec at the relevant package and run its check only.
Inside the matching development shell, `htmlpdf:check:nix` and
`technitium-dash:check:nix` run the Python tools directly. Keep the Go
build and test caches, Bun’s existing watch mode and the real Vale
integration checks.

## Follow a switch

1. Task resolves the host and platform. A guarded pre-switch snapshot runs
   once where supported, before other helpers can interfere with a prompt.
2. `switch` and `upgrade` record the checkout directory, format Nix,
   generate instructions, then initialize and apply chezmoi. The apply
   wrapper bounds network waits and retries only classified external
   failures or timeouts without externals. A clean Git tree alone cannot
   establish that deployed files are current.
3. [Host dispatch](../scripts/host-action.sh) selects Darwin, NixOS,
   standalone Home Manager or a devcontainer. On macOS, `switch` runs a
   Homebrew update and the Darwin rebuild runs the bundle after Home
   Manager. Measure those phases separately before changing update cadence.
   The platform switch shortcuts omit formatting and generation.
   `home-switch` still takes the system path on Darwin and NixOS.
4. `upgrade` updates flake inputs before activating and runs the native
   agent CLI updater afterward. For an evaluation without activation,
   use `task dry-build`. Use `task build` for an actual build.

Measure phases during an ordinary authorized switch. Avoid repeating
activation, deployment, rollback or cleanup as a benchmark. Record
durations and exit codes without shell tracing or captured secret data.
Use lnav to compare existing timestamped logs. Interactive builds already
use nom where available.

## Further investigations

- Compare old and new closures with dix and trace unexpected dependencies
  with nix-tree or `nix why-depends`. Check compiler changes across macOS,
  Linux and WSL before deciding how broadly to apply an override.
- Rehearse a clean bootstrap and a failed switch on disposable hosts.
  Verify identity provisioning, SOPS, chezmoi, backup restoration and
  rollback against both current and previous generations.
- For remote installs, measure SSH setup and local builds independently.
  Consider scoped connection reuse and parallel local builds. Keep remote
  backup, verification, replacement and service restart ordered.
  Test any uv cache change against the zipapp portability check.
- Compare bounded parallel read-only lints after measuring CPU and memory
  pressure. Keep formatters separate from readers of the same files.
