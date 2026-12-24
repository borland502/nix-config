---
name: ops-ephemeral-audit
description: Use when asked to inventory AWS branch environments by author or owner, check running or stopped ECS services, or see which branches received a deployment branch's commits.
---

# Ephemeral environment audit

Run `ephemeral-audit` in the application checkout with its project environment
loaded. The command uses `gh` for the current repository and `kac-aws` for
CloudFormation and ECS. It makes read-only queries. No checkout or fetch is
required.

```sh
direnv exec . ephemeral-audit
direnv exec . ephemeral-audit --slack
direnv exec . ephemeral-audit --mine
direnv exec . ephemeral-audit --author alex --base release --json
```

Use `--repo OWNER/REPO` outside the checkout. The project prefix defaults to the
first hyphen-delimited part of the repository name. Set `--project` and
`--region` when needed. The default region is `us-east-1`. The expected stack is
`PROJECT-STAGE`, the cluster is `PROJECT-STAGE-cluster`, and its services are
`web` and `data`. The stage must match the GitHub branch name for attribution.

Only top-level stacks count. The helper skips deleting stacks, common permanent
stages, local development stacks and support stacks. Repeat `--exclude STAGE`
for other shared stages or `--stage STAGE` to narrow the inventory. A missing
branch can still have a provisioned stack.

## Interpreting results

- Keep the default order by latest commit author, then environment name, with
  missing authors last. `--author` matches the Git author name or GitHub login.
  `--mine` matches the inferred owner against the authenticated GitHub login.
  Owner evidence in preference order is an Owner tag, the PR author at the
  exact tip, then the commit author. A prior PR on a deleted branch is a
  historical clue. Retain the source when attribution is uncertain.
- Report provisioned and running totals separately. Task counts are
  running/desired for web and data respectively. Both must be at a positive
  target to count as running. Stopped means both are scaled to zero.
  `no-cluster` means the expected cluster was absent. Partial or unknown
  activity needs investigation. Stack and commit dates
  show when code or infrastructure changed. They cannot establish recent user access.
- Use `IN MAIN` to flag work that has reached `main`. **Yes** means the
  current branch commit is in main's history or a PR for that exact commit
  merged into main, including squash or rebase merges. **No** means the
  checks found neither. **Unknown** means the branch is missing or evidence
  is incomplete. A prior merge does not cover new commits. This signal alone
  cannot establish whether testing is finished or a stack can be removed.
  JSON exposes `merged_to_main` as true, false or null. Use `--slack` for
  the compact, author-sorted table.
- Check main, the default branch, all PR targets and repeatable `--base BRANCH`
  targets. Other descendants are discovered from local Git only when their
  tip hashes match live GitHub branches. Use `--base` for a definitive
  comparison against a specific branch absent locally.
- In the JSON `merges` field, `merged` records a merged PR at this exact head.
  `contained` means the current tip is an ancestor of the target. It can
  also be the base of ongoing work. `same-tip` means identical commits.
  `ahead` or `diverged` can still include cherry-picked changes. An older
  merged PR cannot establish that a newer tip landed.
- Exit 2 indicates incomplete lookups. Inspect stderr and the JSON errors
  before making claims about totals. Exit 1 indicates inventory failure.
  Missing evidence never establishes that a branch is safe to delete.

Inventory alone authorizes no changes to branches, PRs or AWS resources.
