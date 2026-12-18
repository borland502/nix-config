---
name: ops-chezmoi
description: Use when editing chezmoi-managed dotfiles, external sources or templates, and when troubleshooting chezmoi diff or apply in this Nix project.
---

# Chezmoi (this project)

The source directory is `<repo>/chezmoi/`. The repository's `.chezmoiroot`
selects it. Home Manager's `configureChezmoi` hook reads the repository path
from `$XDG_STATE_HOME/chezmoi/nix-config-dir`, written by
`_record-nix-config-dir`. If the repository moves, the next `task switch`
updates the pointer. Use `task chezmoi-init` to update it sooner.

## Inspect and apply

- Use `chezmoi managed` to list targets and `chezmoi status` or `chezmoi diff`
  to preview changes.
  For file names, permissions, source and target paths, command examples and
  reinitialization, see [project layout and commands](references/project-layout.md).
- `task switch` and `task home-switch` already run `chezmoi apply` through
  `_chezmoi-ensure`. Use normal Git operations here. Avoid `chezmoi update`,
  which pulls this source repository and applies changes.
- For a partial apply or an external refresh between switches, scope the
  command to the affected path, e.g. `chezmoi apply ~/.local/src/ai-tools`.
  This avoids prompts on unrelated files.

### Investigate a `chezmoi apply` prompt

If a file has changed since chezmoi last wrote it, inspect the local edits.
Use `chezmoi add <path>` to keep them in the source, or
`chezmoi apply --force <path>` to restore that target from source.
Avoid a blanket `--force` because it overwrites every drifted file silently.

## External sources and templates

Git externals under `~/.local/src/` are declared in
[.chezmoiexternal.toml.tmpl](../../../chezmoi/.chezmoiexternal.toml.tmpl).
They refresh every `720h`. For adding one, forcing a scoped refresh, or
debugging a Go template without applying it, read
[project externals and templates](references/externals-and-templates.md).

## SOPS and age

This repository is public. Keep work files under `chezmoi/Development/**`
encrypted with age as `encrypted_<name>`. When `~/.config/sops/age/keys.txt`
exists, the [Home Manager hook](../../../home-manager/common.nix) configures
the age identity in `~/.config/chezmoi/chezmoi.toml` and derives the recipient
for encryption.

Keep endpoints and tokens in SOPS-encrypted `secrets/*.yaml`. Wire them
through [sops-nix](../../../home-manager/modules/sops.nix) for decryption
at activation. See [sec-sops-encrypt](../sec-sops-encrypt/SKILL.md).

## Offline references

- [Command overview](references/command-overview.md) covers upstream commands.
- [Source state attributes](references/source-state-attributes.md) explains
  `dot_`, `private_`, `executable_`, `run_`, `onchange_` and `.tmpl`.
- [External schema](references/chezmoiexternal.md) covers all entry types.
- [Reference index](references/reference-index.md) points to upstream pages.

For anything not covered here, the canonical doc is [chezmoi.io](https://www.chezmoi.io/). Use the upstream pages, then capture the relevant section into a new file under `references/` if it's likely to be needed offline.
