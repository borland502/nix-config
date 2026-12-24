---
name: cli-gum-tables
description: Use when presenting a comparison, status report, or CSV, TSV, or JSON rows in a terminal with Gum, or choosing between a static table, an interactive picker, and machine-readable output.
---

# Show a table in the terminal

Choose the output for the reader. A chat reply can use a Markdown table
directly. A person reading terminal output can use a static Gum table.
A script consuming the result needs the original data.

## Choose the output

| Destination | Use |
| --- | --- |
| Terminal comparison or agent command preview | `gum table --print` |
| Terminal preview of existing Markdown | `gum format --type markdown` |
| Chat, pull request, or README | A [Markdown table](../markdown/SKILL.md) with descriptive headers |
| Another program, redirected script output, or stored data | The requested JSON, CSV, or TSV format |
| A person explicitly choosing a row in an interactive terminal | `gum table` with a stable identifier for the selection |

The default picker waits for input. Use `--print` in agent runs even when
a terminal is attached. In a reusable script, check whether stdout is a
terminal and whether Gum supports `--print` before adding presentation.
When it doesn't, keep the requested data format. Don't install Gum just to
display a result. Check `gum table --help` for the local flags and the
[Gum documentation](https://github.com/charmbracelet/gum) for other widgets.

## Render a static preview

The first record supplies the column names. Give headerless data explicit
names with `--columns`. Use a real tab as the TSV delimiter.

```bash
gum table --print --file "build report.csv"
gum table --print --separator $'\t' < checks.tsv
gum format --type markdown < summary.md
```

For a JSON array, project the relevant fields and let a CSV encoder quote
commas and double quotes. This example expects service names, check counts,
and outcomes from a trusted report.

```bash
set -o pipefail
jq -r '(["Service","Checks","Result"], (.[] | [.service,.checks,.result])) | @csv' report.json |
  gum table --print
```

Check the producer's exit status. A header alone can mean no records or
a failed query. Report an empty result only after verifying the query
succeeded. For untrusted input, remove terminal control sequences from a
display copy and exclude sensitive fields before rendering.

## Keep the comparison readable

- Put the deciding column near the row identifier. Name units in headers.
  Preserve zeros, missing values, and skipped checks as distinct states.
- Keep status words visible without color. Inherit the configured Gum theme.
  Check the widest row in the actual output, including non-ASCII names.
- If a table wraps, drop incidental columns or move long explanations below
  it. Keep identifiers distinguishable. For a sample, give the selection
  rule and total when known.
- Keep structured records for later processing. Never parse borders, color
  codes, or aligned spaces to recover values.

For an interactive picker, handle cancellation before using the selected
value. A selection alone grants no permission to change a resource.
