---
name: github-ops
description: GitHub repository operations, automation, and management. Issue triage, PR management, CI/CD operations, release management, and security monitoring using the gh CLI. Use when the user wants to manage GitHub issues, PRs, CI status, releases, contributors, stale items, or any GitHub operational task beyond simple git commands.
metadata:
  origin: ECC
---

# GitHub Operations

Manage GitHub repositories with a focus on community health, CI reliability, and contributor experience.

## When to Activate

- Triaging issues (classifying, labeling, responding, deduplicating)
- Managing PRs (review status, CI checks, stale PRs, merge readiness)
- Debugging CI/CD failures
- Preparing releases and changelogs
- Monitoring Dependabot and security alerts
- Managing contributor experience on open-source projects
- User says "check GitHub", "triage issues", "review PRs", "merge", "release", "CI is broken"

## Tool Requirements

- **gh CLI** for all GitHub API operations
- Repository access configured via `gh auth login`

**Companion skills — load before composing the call, not after it fails:**

- [gh-graphql-jq-pipelines](../gh-graphql-jq-pipelines/SKILL.md) — REQUIRED before
  any `gh api graphql` call or any `jq` filter over ~200 chars. File-backed
  `.graphql` + `.jq` is the only sanctioned shape.
- [shell-pitfalls](../shell-pitfalls/SKILL.md) — quote every `gh api` path
  containing `?`, `*`, or `[`. An unquoted query string is a zsh glob:
  `gh api repos/O/R/contents/f.ts?ref=prod` aborts with
  `no matches found: repos/O/R/contents/f.ts?ref=prod` before `gh` ever runs.

## Issue Triage

Classify each issue by type and priority:

**Types:** bug, feature-request, question, documentation, enhancement, duplicate, invalid, good-first-issue

**Priority:** critical (breaking/security), high (significant impact), medium (nice to have), low (cosmetic)

### Triage Workflow

1. Read the issue title, body, and comments
2. Check if it duplicates an existing issue (search by keywords)
3. Apply appropriate labels via `gh issue edit --add-label`
4. For questions: draft and post a helpful response
5. For bugs needing more info: ask for reproduction steps
6. For good first issues: add `good-first-issue` label
7. For duplicates: comment with link to original, add `duplicate` label

```bash
# Search for potential duplicates
gh issue list --search "keyword" --state all --limit 20

# Add labels
gh issue edit <number> --add-label "bug,high-priority"

# Comment on issue
gh issue comment <number> --body "Thanks for reporting. Could you share reproduction steps?"
```

## PR reviews and CI

Use `gh-pr-threads <pr>` to list unresolved review threads. Add `--all --context`
for replies, PR comments and reviews. Use `gh-run-logs <run-id> --tail 0` to
capture the failed-job log path on stdout.

Use `monitor-gh-run <run-id> --wait-for-completion` when the final workflow
conclusion matters. The default monitor returns early on job failure.
`gh-wait-job <run-id> --job NAME` follows one named job.

The [PR and CI guide](references/reviews-and-ci.md) covers review filters, stale
PRs, CI failure triage, reruns and explicit duplicate cancellation.

For nix-config, consult the [Darwin CI rule](references/reviews-and-ci.md#nix-config-darwin-ci)
when a macOS worker fails. Only confirmed runner acquisition failure can
qualify. Verify all checks on the current head and confirm `MERGED` after merging.

## Release Management

When preparing a release:

1. Check all CI is green on main
2. Review unreleased changes: `gh pr list --state merged --base main`
3. Generate changelog from PR titles
4. Create release: `gh release create`

```bash
# List merged PRs since last release
gh pr list --state merged --base main --search "merged:>2026-03-01"

# Create a release
gh release create v1.2.0 --title "v1.2.0" --generate-notes

# Create a pre-release
gh release create v1.3.0-rc1 --prerelease --title "v1.3.0 Release Candidate 1"
```

## Security Monitoring

```bash
# Check Dependabot alerts
gh api repos/{owner}/{repo}/dependabot/alerts --jq '.[].security_advisory.summary'

# Check secret scanning alerts
gh api repos/{owner}/{repo}/secret-scanning/alerts --jq '.[].state'

# Review and auto-merge safe dependency bumps
gh pr list --label "dependencies" --json number,title
```

- Review and auto-merge safe dependency bumps
- Flag any critical/high severity alerts immediately
- Check for new Dependabot alerts weekly at minimum

## Quality Gate

Before completing any GitHub operations task:

- all issues triaged have appropriate labels
- no PRs older than 7 days without a review or comment
- CI failures have been investigated (not just re-run)
- releases include accurate changelogs
- security alerts are acknowledged and tracked
