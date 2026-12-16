# Pull request reviews and CI

## PR management

For review-thread inspection, use the deployed helper before composing GraphQL:

```bash
gh-pr-threads <pr>                         # unresolved threads
gh-pr-threads <pr> --author <login>        # unresolved threads by author
gh-pr-threads <pr> --all --json            # automation-friendly full set
gh-pr-threads <pr> --all --context         # replies, IDs, timestamps, PR comments/reviews
```

It passes `--no-snapshot` to `gh-graphql` to read the packaged queries in place.
Only compose a new query when this interface cannot express the
request. `--author` matches the first comment (thread opener), and the helper
follows all thread pages. `--context` returns JSON with `threads`, `comments`,
and `reviews`, and follows reply/discussion pages too. Author/resolution
filters apply to threads, not the PR-wide discussion.

### Review Checklist

1. Check CI status: `gh pr checks <number>`
2. Check if mergeable: `gh pr view <number> --json mergeable`
3. Check age and last activity
4. Flag PRs >5 days with no review
5. For community PRs: ensure they have tests and follow conventions

### Stale Policy

- Issues with no activity in 14+ days: add `stale` label, comment asking for update
- PRs with no activity in 7+ days: comment asking if still active
- Auto-close stale issues after 30 days with no response (add `closed-stale` label)

```bash
# Find stale issues (no activity in 14+ days)
gh issue list --label "stale" --state open

# Find PRs with no recent activity
gh pr list --json number,title,updatedAt --jq '.[] | select(.updatedAt < "2026-03-01")'
```

## CI/CD Operations

When CI fails:

1. Persist the failed-job logs first: `gh-run-logs <run-id>` (helper on PATH)
2. Identify the failing step
3. Check if it is a flaky test vs real failure
4. For real failures: identify the root cause and suggest a fix
5. For flaky tests: note the pattern for future investigation

```bash
# List recent failed runs
gh run list --status failure --limit 10

# Save failed-job logs to ~/.cache/<agent>/run-<id>-failed.log and tail them
gh-run-logs <run-id>            # add --all for every job, --tail 0 for path only

# Wait for the final workflow conclusion, including jobs that finish after a failure
monitor-gh-run <run-id> --wait-for-completion
gh-wait-job <run-id> --job Deploy --repo owner/repo --timeout 2400

# Re-run a failed workflow
gh run rerun <run-id> --failed
```

**Local conventions (this environment):** always land CI logs in the agent
cache dir via `gh-run-logs` — never `/tmp` (doesn't survive for follow-up
sessions) and never inline `gh run view --log-failed` dumps into the terminal
for large runs (buries the log in the session transcript). `monitor-gh-run`
replaces `sleep N; gh run list` polling loops; both helpers are documented in
`agent-reference.md`.

The default monitor reports an early failure when a job fails, times out or is
cancelled. `--wait-for-completion` polls the workflow state alone.
Only `--cancel-duplicates` authorizes the
helper to cancel older active runs and follow the newest one. A completed
failed, cancelled, or skipped job is not success; `gh-wait-job` returns zero
only for success and 124 on timeout. Use the job waiter when a deploy job
finishes before a long-running workflow does.
