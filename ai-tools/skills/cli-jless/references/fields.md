# Read fields from JSON and YAML

An agent can inspect a configuration without opening an interactive viewer.
Use these commands on a trusted fixture. Assume `services` is an array of
objects, each with a `name` and an optional `enabled` flag.

## JSON with jq

```sh
jq --arg name 'reports' '.services[] | select(.name == $name) | {name, enabled, present: has("enabled")}' config.json
```

A missing field produces `null` when accessed directly. `has` distinguishes
that case from an explicit `null`. Preserve `false` when it means a feature is off.
The `//` operator supplies its fallback for both `false` and `null`. With
`-e`, a final `false` or `null` makes the command exit nonzero even if the
field exists. Test presence explicitly when that is the question.

Use `--arg` for a string value. Put larger filters in a file as described in
[the pipeline guide](../../gh-graphql-jq-pipelines/SKILL.md). The
[jq manual](https://jqlang.org/manual/) documents types and exit statuses.

## YAML with yq

Verify `yq --version` reports Mike Farah's Go implementation. Read the
target as a string to preserve names such as `007`.

```sh
SERVICE=reports yq '.services[] | select(.name == strenv(SERVICE)) | .enabled' config.yaml
```

This selects the value in each matching record. Check for duplicates
before assuming the result is unique. Preview any requested update without
`-i` and review the diff for comments, anchors, and unrelated changes. See
[environment operators](https://mikefarah.gitbook.io/yq/operators/env-variable-operators).

## Discover an unfamiliar path

On a small, non-sensitive response, [gron](https://github.com/tomnomnom/gron)
can expose the path to a nested field.

```sh
gron config.json | rg -F '.enabled ='
```

Flattened lines can include values. For private data inspect keys with
`jq 'keys'` first. Use the discovered path in a structured query and select
records by a stable identifier. Array positions can change.
