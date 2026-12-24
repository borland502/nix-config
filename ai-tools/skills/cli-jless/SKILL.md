---
name: cli-jless
description: Use when exploring JSON or YAML in jless, selecting fields with jq or yq, or discovering nested paths with gron.
---

# Browse JSON and YAML with jless

Use jless to explore nested responses without printing the whole document into an
agent transcript. Honor an explicitly requested tool.

## Choose a tool

```text
Need structured data?
|-- Interactive, collapsible JSON/YAML viewer -> jless
|-- Exact JSON fields, filtering, aggregation, or automation -> jq
|-- YAML-specific queries or edits -> yq (Mike Farah's Go version here)
|-- Shared queries/updates or conversion across formats -> dasel
|-- Discover unknown JSON key paths with text search -> gron, then rg
`-- Literal text search without parsing -> rg
```

For a noninteractive task, see [jq, yq, and gron](references/fields.md)
for filtering records, preserving false values and locating nested fields.
For cross-format examples, see [dasel](../cli-dasel/SKILL.md).

## Use

```sh
jless response.json
jless config.yaml
jless --yaml < config.yaml
```

Use `j`/`k` to move, `h`/`l` to collapse/expand, `/` to search, `F1`
for help, and `q` to quit. YAML comments and anchors are not presented as source;
inspect the original file when those matter.

An agent without an interactive terminal should select a bounded result with
`jq`, `yq`, or `dasel`. Do not launch a pager and wait for unavailable input.

[Upstream](https://github.com/PaulJuliusMartinez/jless)
