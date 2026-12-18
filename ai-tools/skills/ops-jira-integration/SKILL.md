---
name: ops-jira-integration
description: Use when creating, updating, or transitioning Jira issues, adding comments or attachments, running JQL searches, or extracting testable requirements from a ticket on the standalone (Server/DC) instance. For Confluence pages, attachments, or images use the ops-confluence skill instead. NOT needed for a plain ticket read — use `jira-get 'issue/KEY-123?fields=summary,status'` or `ops-agent --tool jira_get_issue '{"ticket_id":"KEY-123"}'` directly, without loading this skill. Likewise NOT needed for a single comment or transition — prefer `ops-agent --tool jira_comment` / `jira_transition`; this skill earns its load for issue creation, JQL, attachments, and multi-step write workflows.
metadata:
  origin: ECC
---

# Jira Integration Skill

Prefer direct REST API calls with configured tokens, as specified in the
[agent defaults](../../../chezmoi/dot_config/instructions/agent-defaults.md).
Use the MCP alternative only when already configured for this user.

## Reads Don't Need This Skill

For lookups (summary, status, description, comments), use the pre-built
helpers and stop here:

- `jira-get 'issue/KEY-123?fields=summary,status'` — any Jira GET, prints JSON
  for `jq`; paths are API-root-relative (helper owns the `/rest/api/2` suffix)
- `ops-agent --tool jira_get_issue '{"ticket_id":"KEY-123"}'` — issue details;
  also `jira_get_transitions`, and (writes) `jira_comment`, `jira_transition`

Both are cataloged in `~/.config/instructions/agent-reference.md`. The same
goes for a **single comment or transition** — `ops-agent --tool jira_comment`
/ `jira_transition` handles those without loading this skill. This skill
earns its load for **issue creation, JQL, attachments, multi-step write
workflows, and analysis**.

**Confluence work belongs to the ops-confluence skill**, which owns pages,
attachments, images, and the Confluence pitfall list, backed by the
`confluence-get` / `confluence-page` helpers. Load that one instead when the
task is a Confluence read or write; stay here for Jira, and for linking a
ticket to an RFC page.

## Standalone Jira and Confluence

These instances run Server/Data Center. Use a bearer PAT, Jira REST v2 and
plain string bodies with wiki markup. See the
[REST recipes](references/rest-recipes.md) for Cloud API differences and
Confluence page moves.

Both hostnames are secrets, not constants — this repo is public. They live
encrypted in `secrets/ops-agent.yaml` (`ops_agent.jira_base_url`,
`ops_agent.confluence_base_url`) and `home-manager/modules/sops.nix`
materializes them to `~/.config/ops-agent/jira-base-url` and
`~/.config/confluence/base-url`. Read them from those paths; never inline a
hostname back into this repo.

## Credentials

Sops-decrypted at activation (preferred over env vars); populated by
[home-manager/modules/sops.nix](../../../home-manager/modules/sops.nix) when
`~/.config/sops/age/keys.txt` is present. See
[sec-credentials](../sec-credentials/SKILL.md) for lookup precedence.

| File | Contents |
| ---- | -------- |
| `~/.config/ops-agent/jira-base-url` | Jira base URL **including** `/rest/api/2` |
| `~/.config/ops-agent/jira-token` | Jira PAT — send as `Authorization: Bearer` |
| `~/.config/confluence/base-url` | Confluence base URL (no API suffix) |
| `~/.config/confluence/token` | Confluence PAT — send as `Authorization: Bearer` |

Never hardcode tokens, keep them out of argv (the recipes file shows the
stdin-config pattern), and validate credentials exist before calling — fail
fast with a clear message. Token creation steps are in the recipes file.

## References (read the one you need)

- [references/rest-recipes.md](references/rest-recipes.md) — the default
  path: `jira_curl`/`confluence_curl` helpers (token out of argv), Jira
  write/transition/JQL recipes, Confluence fetch/update/re-parent, fresh-token
  steps, and the troubleshooting table (401/403/404, ADF-vs-plain-string,
  cloud-endpoint 404s, VPN resets).
- [references/workflow-templates.md](references/workflow-templates.md) —
  extracting testable requirements/acceptance criteria from a ticket, the
  structured analysis output format, when to update a ticket during the dev
  workflow, and comment templates.
- [references/mcp-option.md](references/mcp-option.md) — the `mcp-atlassian`
  MCP server alternative: config, requirements, and tool reference. Only when
  it's already configured; don't introduce it for a one-off task.
