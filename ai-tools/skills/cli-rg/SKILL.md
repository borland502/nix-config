---
name: cli-rg
description: Use when searching file contents with ripgrep (rg), matching literal text or regexes, filtering source files, or investigating missing matches.
---

# Search text with ripgrep

Give `rg` an explicit path so it searches files even when stdin is a pipe.
Start with the smallest directory that answers
the question. These examples search a source tree named `src`.

```sh
rg -n -F -- 'cache.hit' src
rg -n -w -g '*.ts' -g '!*.test.ts' -- 'loadConfig' src
rg -l -0 -F -- 'cache.hit' src
```

- The first search treats the dot literally. Without `-F`, it also matches
  `cacheXhit`. The `--` allows a pattern that starts with a dash.
- The second prints line numbers and limits a whole-word search to selected
  files. Quote globs so the shell leaves them for `rg`. For caller analysis,
  pair `rg -w` with Serena's `find_referencing_symbols` and check both lists.
  Text can include comments, and references can miss unresolved imports.
- The last command emits each matching path once, separated by NUL bytes.
  Send it to a NUL-aware consumer. For structured match details use `--json`.

## Check a proposed replacement

Inspect a match in context with [bat](https://github.com/sharkdp/bat).
For a requested literal edit, preview it with [sd](https://github.com/chmln/sd).
These commands leave the file unchanged.

```sh
bat --paging=never -p -r 1:40 'src/handlers/a b.ts'
sd --preview --fixed-strings 'cache.hit' 'cache.read' 'src/handlers/a b.ts'
```

## Investigate a missing match

```sh
rg --files --hidden -g '!.git' src
rg --no-config --debug -F -- 'cache.hit' src
```

First check whether the candidate file appears. Hidden paths and ignore
rules are separate filters. If an ignore rule explains the omission, retry
with `--no-ignore` inside the relevant directory. Keep private files out of
the search and the debug log. The default search skips binary data and
doesn't follow symlinks. Follow links only after checking their targets.

For ordinary searches, exit 0 means a match, 1 means no match, and 2 signals
an error. Check stderr before declaring a search complete. In a pipeline,
preserve the search status.

Use [fd](../cli-fd/SKILL.md) for paths, [ast-grep](../cli-ast-grep/SKILL.md)
for syntax and [rga](../cli-rga/SKILL.md) for text in documents or archives.
See the [ripgrep guide](https://github.com/BurntSushi/ripgrep/blob/master/GUIDE.md)
for filtering precedence and `rg --help` for the installed flags.
