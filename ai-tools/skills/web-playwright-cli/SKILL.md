---
name: web-playwright-cli
description: "Use for Playwright browser automation, session management, element discovery, forms, console or network diagnostics, test generation, debugging, screenshots and traces. Also covers optional Browser Use discovery followed by Playwright verification."
---

# playwright-cli

`playwright-cli` is a token-efficient shell interface to Playwright. It keeps browser state across commands, exposes page snapshots with stable element refs such as `e15`, and prints the Playwright code it ran so the interaction can be converted into tests.

**Install:** it ships in the npm package `@playwright/cli` (the bare
`playwright-cli` package is deprecated and is *not* this tool), and nixpkgs has
no equivalent — `playwright-test` is the test framework, not this CLI. So it is
not in the shared package set:

```bash
npm install -g @playwright/cli   # provides the `playwright-cli` binary
```

Because npm globals land under the active nvm node version
(`~/.nvm/versions/node/<ver>/bin`), the command disappears after an nvm version
switch — re-run the install rather than assuming the skill is broken. Check with
`command -v playwright-cli` before starting a browser workflow.

## Core Workflow

```bash
playwright-cli open https://example.com
playwright-cli snapshot
playwright-cli click e15
playwright-cli fill e5 "user@example.com"
playwright-cli press Enter
playwright-cli close
```

Use refs from the latest snapshot by default. Re-run `snapshot` after navigation, major DOM changes, or a failed ref action. Use CSS selectors or Playwright locators only when refs are unavailable or unstable.

## Optional Browser Use discovery

When explicitly requested for an unfamiliar, non-sensitive page, follow
[Browser Use discovery](references/browser-use.md). The helper uses fresh
local Chromium and returns candidate control labels without a model call.
Verify them in a new Playwright snapshot. Keep login flows, state changes,
traces, debugging and assertions in Playwright. Never transfer a profile,
cookies or element references between the two tools.

## Operating Rules

- Discover exact syntax with `playwright-cli --help` and `playwright-cli <command> --help`; the CLI changes quickly.
- Use `--raw` when piping values into other tools. Use `--json` only if the installed CLI advertises it.
- Use named sessions with `-s=<name>` for concurrent or long-lived work.
- Use `open --persistent` only when disk-persisted cookies/storage are needed.
- Prefer `attach --cdp=chrome`, `attach --cdp=msedge`, or `attach --cdp=http://127.0.0.1:9222` when the task needs an existing browser/session.
- Close sessions when finished. Reserve `close-all` and `kill-all` for cleanup of stale sessions.

## Common Tasks

```bash
playwright-cli open https://example.com --browser=chrome
playwright-cli snapshot --depth=4
playwright-cli screenshot --filename=page.png
playwright-cli console warning
playwright-cli network --filter="/api/.*" --request-headers
playwright-cli run-code "async page => await page.context().grantPermissions(['geolocation'])"
playwright-cli tracing-start
playwright-cli tracing-stop
```

For a broader command map, read `references/cli-reference.md`.

## Playwright Test Debugging

When a Playwright test fails, prefer the CLI debug workflow:

```bash
PLAYWRIGHT_HTML_OPEN=never npx playwright test --debug=cli
# wait for "Debugging Instructions", then attach to the printed session
playwright-cli attach tw-abcdef
```

Keep the test process running while inspecting the paused page. Use snapshots, console/network inspection, and generated Playwright code to identify the fix.

## References

Load only what the task needs:

- `references/cli-reference.md` — command groups, output modes, and version-sensitive features
- `references/playwright-tests.md` — running and debugging Playwright tests
- `references/request-mocking.md` — route mocking and request interception
- `references/running-code.md` — custom Playwright snippets with `run-code`
- `references/session-management.md` — named sessions and cleanup
- `references/storage-state.md` — cookies, localStorage, sessionStorage, auth state
- `references/test-generation.md` — turning CLI output into tests
- `references/tracing.md` — trace capture and inspection
- `references/video-recording.md` — WebM recording and chapter markers
- `references/element-attributes.md` — inspect IDs/classes/data attributes not shown in snapshots
