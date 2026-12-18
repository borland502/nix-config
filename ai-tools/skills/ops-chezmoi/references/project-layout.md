# Chezmoi project layout and commands

## Repo Layout

```text
<repo>/
├── .chezmoiroot                              points to ./chezmoi
├── chezmoi/                                  source directory (overrides ~/.local/share/chezmoi)
│   ├── .chezmoi.toml.tmpl                    init-time chezmoi config template
│   ├── .chezmoiexternal.toml.tmpl            git-repo externals (Go CLIs + ai-tools)
│   ├── .chezmoiignore.tmpl                   per-OS ignore rules
│   ├── dot_claude/                           → ~/.claude/
│   ├── dot_config/                           → ~/.config/
│   ├── dot_Documents/                        → ~/Documents/
│   ├── dot_local/                            → ~/.local/
│   ├── run_install-go-tools.sh.tmpl          run_ scripts execute on apply
│   └── run_onchange_deploy-vscode-instructions.ps1.tmpl
└── home-manager/common.nix                   contains the configureChezmoi
                                              activation hook
```

**Naming attributes** (see [source state attributes](source-state-attributes.md)):

- `dot_foo` → `.foo` in the target.
- `private_foo` → mode `0600`/`0700` in the target.
- `executable_foo` → executable bit set.
- `run_foo.sh.tmpl` → executed every `chezmoi apply`.
- `run_onchange_foo.ps1.tmpl` → executed when contents change.
- Suffix `.tmpl` → file is rendered through chezmoi's template engine.

## Quick Reference

```bash
# Preview what would change
chezmoi diff

# Apply pending changes (Home Manager runs this automatically on task switch)
chezmoi apply

# Apply only a subset of the target tree (avoids interactive prompts on
# unrelated managed files like flameshot.ini)
chezmoi apply ~/.local/src/ai-tools

# Force-refresh externals beyond their refreshPeriod
chezmoi apply --refresh-externals

# Edit a managed file in-place (opens $EDITOR on the source file)
chezmoi edit ~/.config/some-tool/config.yaml

# Show what's managed and current source-vs-target status
chezmoi managed
chezmoi status

# Add a new file from $HOME into the source state
chezmoi add ~/.config/foo/bar.toml
```

Use automatic session logging for routine output. Only when the full output
would exceed the 30,000-character limit and must be preserved verbatim,
capture it in a timestamped file in the agent's private cache. This example
uses the Codex cache.

```bash
chezmoi diff 2>&1 | tee ~/.cache/codex/chezmoi-diff-$(date +%Y%m%d-%H%M%S).log
```

## Find what manages a given path

```bash
chezmoi source-path ~/.config/foo/bar.toml      # source file backing this target
chezmoi target-path chezmoi/dot_config/foo/bar.toml  # target file produced by this source
```

## Re-init after moving the repo

If the repo path changes, the activation hook in `common.nix` re-points chezmoi automatically *after* the next `task switch`. Until then, run `task chezmoi-init` (defined in [taskfile.yaml](../../../../taskfile.yaml)) to update the chezmoi source pointer manually:

```bash
task chezmoi-init
task chezmoi-apply
```
