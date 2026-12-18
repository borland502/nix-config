# Project externals and templates

## Externals

External git repos live under `~/.local/src/`. They are declared in [chezmoi/.chezmoiexternal.toml.tmpl](../../../../chezmoi/.chezmoiexternal.toml.tmpl) and refreshed every `720h` (~1 month). To force a refresh sooner, run:

```bash
chezmoi apply --refresh-externals ~/.local/src
```

Two groups of externals are managed:

1. **Go CLI sources** — `go-sea`. Built into `~/.local/bin` by `chezmoi/run_install-go-tools.sh.tmpl` on every apply. `wordgen` and `gopwgen` used to live here; they build from the flake (`pkgs/`) now, and `.chezmoiremove` deletes the stale `~/.local/bin` copies that would otherwise shadow the Nix binaries.
2. **AI-tools sources** — `anthropic-skills`, `superpowers`, `everything-claude-code`, `webmaton`, `angular-skills`. Read by the `/reconcile-audit` command when auditing or re-syncing `ai-tools/`. The Anthropic checkout is also registered as a separate Claude Code marketplace by [Home Manager agent tooling](../../../../home-manager/modules/agent-tooling.nix).

See [the external schema](chezmoiexternal.md) for the full schema (all 25+ entry fields).

## Templates

`.tmpl` files use Go's `text/template` syntax with chezmoi additions. Conditionals on OS, hostname, or arch are common:

```toml
{{- if ne .chezmoi.os "windows" }}
[".local/src/go-sea"]
    type = "git-repo"
    url = "https://github.com/borland502/go-sea.git"
    refreshPeriod = "720h"
{{- end }}
```

Useful template data (run `chezmoi data` to dump the full set):

- `.chezmoi.os` — `linux`, `darwin`, `windows`
- `.chezmoi.arch` — `amd64`, `arm64`
- `.chezmoi.hostname`
- `.chezmoi.homeDir`
- `.chezmoi.username`

To debug a template without applying:

```bash
chezmoi execute-template '{{ .chezmoi.os }}-{{ .chezmoi.arch }}'
chezmoi cat ~/.config/some-templated-file
```

## Add a new external repo

1. Edit [chezmoi/.chezmoiexternal.toml.tmpl](../../../../chezmoi/.chezmoiexternal.toml.tmpl) and add a new entry.

   ```toml
   [".local/src/<name>"]
       type = "git-repo"
       url = "https://github.com/<org>/<repo>.git"
       refreshPeriod = "720h"
       [".local/src/<name>".pull]
           args = ["--ff-only"]
   ```

2. Run `chezmoi diff` to confirm only the expected change is pending.
3. Run `chezmoi apply --refresh-externals ~/.local/src/<name>` to clone immediately. Scoping the apply to the new path avoids prompts on unrelated managed files.
4. Verify: `ls ~/.local/src/<name>` and `cd ~/.local/src/<name> && git log -1`.
