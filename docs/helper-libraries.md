# Shared helper libraries

Managed helpers share Python code in [agent_tools](../chezmoi/dot_local/lib/agent_tools) and source-only Bash code in [shell](../chezmoi/dot_local/lib/shell). Chezmoi installs these under `~/.local/lib`. Keep command arguments, presentation, and service-specific policy in the entry points.

| Module | Responsibility |
| --- | --- |
| `agent_tools.transcripts` | Shared session discovery and timestamp conversions for cache readers |
| `agent_tools.script_inventory` | Compare script modification dates and distinct bodies across two windows |
| `agent_tools.rds_data` | Decode named rows from RDS Data API responses offline |
| `agent_tools.pr_monitor` | Observe a PR at its current revision and report outstanding checks |
| `agent_tools.darwin_gate` | Verify the macOS worker evidence shared by CI and the PR monitor |
| `agent_tools.sources` | Git-aware Python and shell source discovery for the lint commands |
| `agent_tools.atlassian_cli` | Common Jira/Confluence GET command behavior |
| `agent_tools.process` | Checked subprocess execution, timeout errors, and JSON decoding |
| `agent_tools.artifacts` | Private directories and atomic file publication |
| `shell/agent-cache.bash` | Agent-name normalization and existing home-cache path construction |
| `shell/hook-log.bash` | Session log path, truncation, hook record formatting, and private append |

## Loading libraries

Every helper, including the agent hook scripts, is a chezmoi file in `~/.local/bin` and loads the library installed beside it in `~/.local/lib`. Chezmoi copies files rather than linking them, so the sibling directory is reliable.

Python consumers retain small entry-point bootstraps for source-tree and installed execution. `AGENT_TOOLS_LIB` selects an explicit library directory where supported; a global `PYTHONPATH` is unnecessary. Repository lint commands always import the checkout's library.

Shell hooks default `AGENT_TOOLS_SHELL_LIB` to the `lib/shell` directory beside their `bin` directory; fixtures set it to the checkout's copy. The zsh `gh-run-logs` command resolves the same sibling from `${0:A}`, so `agent-cache.bash` must stay valid under both bash and `emulate -R zsh` with `no_unset`. Hook scripts run under whichever `bash` the agent finds on `PATH`, so they stay compatible with bash 3.2; timers pin a Nix `bash` or `python3` themselves.

[agent-tools-libraries.nix](../home-manager/lib/agent-tools-libraries.nix) defines the Python store source that Home Manager activation helpers, such as the settings reconcilers, import from a fixed store path. It excludes bytecode and non-Python files.

## Behavior contracts

- Sourcing a shell module defines functions without changing options, traps, cwd, or umask. `agent_hook_append` scopes its private umask to a subshell.
- `agent_cache_path` takes a home directory and normalized agent name. Callers retain their existing cache-root overrides and fallback policies; the helper does not select a new XDG policy.
- Hook callers own event parsing, stderr classification, redaction, cursor state, and truncation messages. The shared formatter retains the scanner's session record schema, and `agent_hook_session_log` owns the `session_<id>.log` name the scanner reads.
- `get_main` preserves raw successful response bytes; HTTP configuration and pagination stay in the existing Atlassian client.
- `ProcessTimeout` is a `ProcessError` subtype. `run_json` decodes only successful command output. Callers choose timeout budgets and distinguish prose-producing commands from JSON reads.
- `atomic_output` publishes only after its context exits successfully. Validate stream content inside the context; use `before_publish` for a final check after the temporary file has been synced and closed. `private_directory` rejects a symlink at the target directory; ancestry containment and target-file policy remain caller responsibilities.
- Kion's locking and multi-file publication protocol remains separate from single-file artifact helpers.

## Reading Data API results

Use `decode_rows` on the response object from
[ExecuteStatement](https://docs.aws.amazon.com/rdsdataservice/latest/APIReference/API_ExecuteStatement.html).
The decoder makes no service calls. Callers supply their own connection and
query. Keep any private inputs outside this repository.

```python
from agent_tools.rds_data import decode_rows

rows = decode_rows({"formattedRecords": '[{"count":0}]'})
assert rows == [{"count": 0}]

rows = decode_rows({
    "columnMetadata": [{"label": "active"}],
    "records": [[{"booleanValue": False}]],
})
assert rows == [{"active": False}]
```

Use distinct SQL aliases. Duplicate labels raise an error and unnamed
columns receive one-based keys like `column_1`. JSON fractions become
`Decimal` values. Typed strings and blobs retain their input representation.

## Validation

Declare source-only Bash libraries with `# shellcheck shell=bash` so shell discovery includes them, and list them in [bash-allowlist.txt](../scripts/bash-allowlist.txt) until their bash callers convert to zsh. Keep fixtures offline, using temporary homes and fake commands; do not run installed automation hooks by hand.

Run the repository's allowed direnv environment, then:

```sh
task check:agent-tools
task lint:py
task lint:sh
task check:secret-hygiene
```

Tests cover source-tree, installed sibling-directory, and relocated-script library loading. Configuration builds verify packaging separately from host activation.
