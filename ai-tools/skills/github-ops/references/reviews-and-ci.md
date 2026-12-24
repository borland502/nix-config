# Pull request reviews and CI

## PR management

For read-only inspection, use `gh pr view` and `gh pr diff`. Pass
`--repo OWNER/REPO` when the checkout points elsewhere. To include general
discussion in structured output, request `comments` in `--json`. Inline
review threads need a separate query.

List commands have result limits. Set `--limit` for a sample and record
that bound. For a complete REST collection, check pagination with
`gh api --paginate`. Use `--slurp` if the consumer expects a single array
of pages. Check the [official gh skill](https://github.com/cli/cli/blob/trunk/skills/gh/SKILL.md)
for command-specific options and verify them with local help.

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

### Monitor a whole pull request

```bash
monitor-gh-run --pr 123 --repo OWNER/REPO --interval 20 --timeout 2400
```

This read-only mode reports the head SHA, outstanding checks and links when
they change. It reads check runs and commit statuses for that SHA, then
checks the head again. A push discards the previous results. It waits for
at least one result and requires all reported checks to succeed. A draft,
a blocked merge or a required review prevents success.

For `borland502/nix-config`, the monitor also requires all six Nix Validation
jobs, Gitleaks and the Darwin runner. The capacity exception below needs the
validation log's exact link to the cancelled worker job. Missing evidence
blocks the exception. The monitor reports when the macOS build did not run.

Exit codes are 0 for success, 1 for a failed or unverifiable result, 64 for
invalid arguments and 124 for timeout. A connection reset, TLS handshake
timeout or HTTP 502, 503 or 504 can trigger two retries within the original
deadline. Use `--timeout 0` for one poll without retries.
Keep the run ID, `--job`, `--wait-for-completion` and `--cancel-duplicates`
for single-run monitoring. PR mode never cancels, approves or merges.

### nix-config Darwin CI

Apply this exception only to `borland502/nix-config`. A failed `Darwin worker`
workflow can leave the PR `UNSTABLE` even when the merge checks pass.

1. Record the PR head SHA. Require a successful `Darwin Build` check in
   `Nix Validation` for that revision and success on every other check apart
   from the raw `Darwin runner`. Wait for pending checks.
2. A successful worker passes normally. Otherwise follow the validation
   summary to the matching PR event, revision and worker attempt. Apply
   `scripts/check-darwin-build.py`'s rule only if the job was cancelled
   before it acquired a runner. Verify the job and its check annotations
   with `gh api repos/{owner}/{repo}/actions/jobs/<job-id>` and
   `gh api --paginate repos/{owner}/{repo}/check-runs/<check-id>/annotations`.
   Use the check ID from the job's `check_run_url`.
3. Require `macos-15`, runner ID zero, an empty runner name and no steps.
   GitHub must report both a hosted runner acquisition failure and a macOS
   capacity notice. Block on missing, ambiguous or conflicting evidence,
   manual or concurrency cancellation, timeout, or any build failure.
   Report when the macOS build did not run.
4. Respect reviews and branch protections. When authorized to merge, use
   `gh pr merge <number> --match-head-commit "$sha"`. Recheck CI if the
   head changes. Confirm `MERGED` and record the merge commit with
   `gh pr view <number> --json state,mergedAt,mergeCommit` before reporting
   success. A queued merge is still pending.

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

Use `gh-run-logs` to save CI logs in the agent cache so later sessions can
read them. Avoid `/tmp` for these logs. For large runs, search the saved
file instead of printing `gh run view --log-failed` into the transcript.
Use `monitor-gh-run` for polling. See `agent-reference.md` for both helpers.

The default monitor reports an early failure when a job fails, times out or is
cancelled. `--wait-for-completion` polls the workflow state alone.
Only `--cancel-duplicates` authorizes the
helper to cancel older active runs and follow the newest one. A completed
failed, cancelled, or skipped job is not success; `gh-wait-job` returns zero
only for success and 124 on timeout. Use the job waiter when a deploy job
finishes before a long-running workflow does.
