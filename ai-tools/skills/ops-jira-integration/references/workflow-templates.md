# Ticket Analysis & Update Templates

## Analyzing a Ticket

When retrieving a ticket for development or test automation, extract:

### 1. Testable Requirements

- **Functional requirements** — What the feature does
- **Acceptance criteria** — Conditions that must be met
- **Testable behaviors** — Specific actions and expected outcomes
- **User roles** — Who uses this feature and their permissions
- **Data requirements** — What data is needed
- **Integration points** — APIs, services, or systems involved

### 2. Test Types Needed

- **Unit tests** — Individual functions and utilities
- **Integration tests** — API endpoints and service interactions
- **E2E tests** — User-facing UI flows
- **API tests** — Endpoint contracts and error handling

### 3. Edge Cases & Error Scenarios

- Invalid inputs (empty, too long, special characters)
- Unauthorized access
- Network failures or timeouts
- Concurrent users or race conditions
- Boundary conditions
- Missing or null data
- State transitions (back navigation, refresh, etc.)

### 4. Structured Analysis Output

```text
Ticket: PROJ-1234
Summary: [ticket title]
Status: [current status]
Priority: [High/Medium/Low]
Test Types: Unit, Integration, E2E

Requirements:
1. [requirement 1]
2. [requirement 2]

Acceptance Criteria:
- [ ] [criterion 1]
- [ ] [criterion 2]

Test Scenarios:
- Happy Path: [description]
- Error Case: [description]
- Edge Case: [description]

Test Data Needed:
- [data item 1]
- [data item 2]

Dependencies:
- [dependency 1]
- [dependency 2]
```

## Updating Tickets

### When to Update

| Workflow Step | Jira Update |
| --- | --- |
| Start work | Transition to "In Progress" |
| Tests written | Comment with test coverage summary |
| Branch created | Comment with branch name |
| PR/MR created | Comment with link, link issue |
| Tests passing | Comment with results summary |
| PR/MR merged | Transition to "Done" or "In Review" |

### Comment Templates

Use these templates only for updates the user has authorized. Report
results from the actual test run, including failures and skipped checks.
Omit unmeasured coverage. If a check was skipped, explain why. Never
infer a passing result from the presence of a test file.

Treat the examples as prompts. Replace placeholders with verified details
and drop unused sections. Keep a proposed change, a reviewer's request, and
an approved decision distinct. Link the relevant comment or run when the
distinction matters. See the [source guide](../../document-editorial/references/sources.md)
for conflicting reports and indirect attribution.

For example, if one reviewer requests a test at the retry limit and the
run covers only the first of three retries, write “One reviewer asked
about the retry limit. This run passed after one retry. It didn't reach
the limit of three.”

**Starting Work:**

```text
Starting implementation for this ticket.
Branch: feat/PROJ-1234-feature-name
```

**Tests Implemented:**

```text
Automated tests implemented:

Unit Tests:
- [test file 1] — [what it covers]
- [test file 2] — [what it covers]

Integration Tests:
- [test file] — [endpoints/flows covered]

[Command, observed outcome and link to evidence if available]
```

**PR Created:**

```text
Pull request created:
[PR Title](https://github.com/org/repo/pull/XXX)

Ready for review.
```

**Work Complete:**

```text
Implementation complete.

PR merged: [link]
[Verified checks, outcomes and outstanding limitations]
```

## Best Practices

- Update Jira as you go, not all at once at the end
- Keep comments concise but informative
- Link rather than copy — point to PRs, test reports, and dashboards
- Use @mentions if you need input from others
- Check linked issues to understand full feature scope before starting
- If acceptance criteria are vague, ask for clarification before writing code
