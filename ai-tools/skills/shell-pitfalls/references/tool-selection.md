# Choosing tools on managed hosts

For each unpinned tool, choose the first compatible installed provider
in this order.

1. **Linuxbrew or Homebrew.** Check the active [Homebrew](https://docs.brew.sh/Manpage)
   prefix and Cellar. Common prefixes include `/home/linuxbrew/.linuxbrew`,
   `/opt/homebrew` and `/usr/local`. A file in `/usr/local/bin` can come
   from another installer. Verify its provenance.
2. **Nix.** Check the approved dev shell, user profile and system profile.
   Follow symlinks to the store. Keep the original invocation path for
   wrappers and project environments.
3. **System.** Check distribution or OS tools last. Verify the actual
   executable works. A macOS shim that only prompts to install tools is
   unavailable.

Apply the project's version, dependency and platform requirements when
judging compatibility. Keep explicit build inputs, service interpreters and
project pins intact. During initial bootstrap use the available tools needed
to provision missing providers, then resume normal selection. A missing
module alone does not justify switching interpreters or installing tools.

## Resolve inside the project environment

Start in the correct checkout and load the allowed direnv environment first.
Inspect `type -a TOOL` for aliases, shims and multiple candidates. Check
the resolved paths and versions before execution. A first PATH hit can be
a lower-priority provider. Avoid changing the global PATH or shell profile.

For a trusted, project-pinned environment, verify its base interpreter
and dependencies and use its own absolute invocation path directly, e.g.
`PYTHON_BIN="$PWD/.venv/bin/python3"`. This preserves the environment
even with `venv --copies`. Skip the host resolver for these pins.

The following Bash and zsh example covers unpinned tools. Pass extra
absolute candidates for custom profiles or versioned formulae. For example, use
`brew --prefix --installed python` to check an unlinked formula and inspect
its bin directory. Make sure the selected version meets the task's needs
before using it. If it does not, check the next compatible candidate.

```bash
resolve_host_tool() {
  local tool="$1" candidate resolved brew_bin prefix cellar last_brew='' system_choice=''
  local remaining="$PATH:" entry
  shift
  case "$tool" in ''|*/*) return 1 ;; esac
  while [ -n "$remaining" ]; do
    entry=${remaining%%:*}
    remaining=${remaining#*:}
    case "$entry" in /*) set -- "$@" "$entry/$tool" ;; esac
  done
  for brew_bin in "$(command -v brew)" /home/linuxbrew/.linuxbrew/bin/brew \
    /opt/homebrew/bin/brew /usr/local/bin/brew; do
    case "$brew_bin" in /*) ;; *) continue ;; esac
    [ -x "$brew_bin" ] && [ "$brew_bin" != "$last_brew" ] || continue
    last_brew=$brew_bin
    prefix=$("$brew_bin" --prefix) || continue
    cellar=$("$brew_bin" --cellar) || continue
    [ -n "$prefix" ] && [ -n "$cellar" ] || continue
    cellar=$(realpath "$cellar") || continue
    for candidate in "$@" "$prefix/bin/$tool"; do
      case "$candidate" in /*) ;; *) continue ;; esac
      [ -x "$candidate" ] && [ -f "$candidate" ] || continue
      resolved=$(realpath "$candidate") || continue
      case "$resolved" in "$cellar"/*) printf '%s\n' "$candidate"; return ;; esac
    done
  done
  for candidate in "$@" \
    "/etc/profiles/per-user/$(id -un)/bin/$tool" \
    "$HOME/.nix-profile/bin/$tool" "/run/current-system/sw/bin/$tool" \
    "/usr/bin/$tool" "/bin/$tool" "/usr/sbin/$tool" "/sbin/$tool"; do
    case "$candidate" in /*) ;; *) continue ;; esac
    [ -x "$candidate" ] && [ -f "$candidate" ] || continue
    resolved=$(realpath "$candidate") || continue
    case "$resolved" in
      /nix/store/*) printf '%s\n' "$candidate"; return ;;
      /usr/bin/*|/bin/*|/usr/sbin/*|/sbin/*) [ -n "$system_choice" ] || system_choice=$candidate ;;
    esac
  done
  [ -n "$system_choice" ] || return 1
  printf '%s\n' "$system_choice"
}

PYTHON_BIN=$(resolve_host_tool python3) && "$PYTHON_BIN" --version
```

## Python and child processes

Use the selection and the command in the same shell. Stop if resolution
fails. `PYTHON_BIN` denotes the verified absolute path. Use it for scripts,
tests and validators. For `env python3` children, scope PATH to the command.
For a versioned executable like `python3.13`, create a private launcher
named `python3` that invokes the selected path exactly. Check for wrappers
that reset PATH or set their own interpreter.

```bash
with_selected_python() (
  case "$PYTHON_BIN" in /*) ;; *) return 1 ;; esac
  [ -x "$PYTHON_BIN" ] && [ -f "$PYTHON_BIN" ] || return 1
  case "$PYTHON_BIN" in
    */python3) python_dir=${PYTHON_BIN%/*} ;;
    *)
      python_dir=$(mktemp -d "${TMPDIR:-/tmp}/python-bin.XXXXXXXX") || return 1
      trap 'rm -f "$python_dir/python3"; rmdir "$python_dir"' EXIT
      export PYTHON_BIN
      printf '%s\n' '#!/bin/sh' 'exec "$PYTHON_BIN" "$@"' > "$python_dir/python3" || return 1
      chmod 700 "$python_dir/python3" || return 1
      ;;
  esac
  PATH="$python_dir:$PATH" "$@"
)
with_selected_python task check:agent-tools
```

Verify the child's interpreter before trusting results.

- Keep project dependencies isolated. Verify a virtual environment's base
  interpreter before using it. To create a separate one when needed, use
  `"$PYTHON_BIN" -m venv NEW_DIRECTORY`. Preserve existing environments.
  Never install into the Nix store or modify a provider's base environment.
- For [uv and uvx](https://docs.astral.sh/uv/reference/environment/) use
  `--python "$PYTHON_BIN"` or `UV_PYTHON="$PYTHON_BIN"` and set
  `UV_PYTHON_DOWNLOADS=never`. Disabling downloads alone still allows
  system discovery. Check existing environments before syncing. For pipx
  pass the selected path with `--python`.
- Use `"$PYTHON_BIN" -m pytest` with project dependencies or the project's
  pinned test task. For Nix expressions reference the declared Python
  package directly. Never paste a machine-specific store hash into a skill.
