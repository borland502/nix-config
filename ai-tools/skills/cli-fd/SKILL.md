---
name: cli-fd
description: Use when locating files or directories by name, extension or path with fd, checking hidden or ignored entries, or passing filenames safely between commands.
---

# Locate paths with fd

Put the pattern first and the search root second. Use `.` as the pattern
when the filters do all the work. By default `fd` applies a regular expression to each
basename. A lowercase pattern ignores case unless you specify `--case-sensitive`.

```sh
fd --type f --extension ts . src
fd --type f --glob --case-sensitive 'Taskfile.yml' .
fd --type d --fixed-strings 'v1.2' src
fd --type f --full-path '/handlers/.*\.ts$' src
```

Use `--glob` for a whole name and `--fixed-strings` for a literal substring.
Quote both patterns. A slash in the pattern needs `--full-path`. To search
only inside a known directory, give that directory as the root instead.

## Check omissions and handle unusual filenames

```sh
fd --hidden --exclude .git --type f --glob '*.toml' .
fd --type f --extension ts --print0 . src
```

`--hidden` includes dotfiles. Ignore rules still apply. Add `--no-ignore`
only for a scoped search that needs ignored results. Include symlink targets
with `--follow` only if they stay within the intended tree. A plain listing
can succeed with zero results. For a presence test use `--quiet`.

Use the second command with a NUL-aware consumer such as `xargs -0` or
`fzf --read0`. If [fzf](https://github.com/junegunn/fzf) passes the selection
to another tool, add `--print0` to preserve line breaks in names.
Avoid splitting command output on whitespace. For an agent
session, inspect a selected file directly with `bat -p`. Keep interactive
pickers for a user at a terminal.

Use [rg](../cli-rg/SKILL.md) for file contents. See the
[fd examples](https://github.com/sharkdp/fd#how-to-use)
and [manual](https://github.com/sharkdp/fd/blob/master/doc/fd.1)
for exclusions, path matching and command execution.
