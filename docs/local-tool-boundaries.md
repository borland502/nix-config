# Local browser and analysis tools

Decide separately where a process runs, who receives its output and which
network connections it can make. A locally launched tool can feed a hosted
agent. A browser can fetch external resources even when the test page is local.

## Browser Use

The [Playwright skill](../ai-tools/skills/web-playwright-cli/references/browser-use.md)
includes an optional discovery helper. It starts disposable Chromium and
uses no model service. Keep personal sessions separate. For an offline
fixture, prefetch the dependencies and isolate outbound networking.
Keep any results that must stay on the machine out of hosted agent chats.

## REA on an M4 Mac

[REA](https://github.com/morluto/rea) can run locally. Its
[upstream flake](https://github.com/morluto/rea/blob/main/flake.nix)
currently exports Linux packages. An ARM Linux output cannot run as a
native Darwin package. This repository does not install or register REA.

For a deployment restricted to one M4 Mac, use an explicit host opt-in
outside the shared package set. A Darwin ARM architecture check covers
multiple Apple generations. A launcher can additionally check
`/usr/sbin/sysctl -n machdep.cpu.brand_string` locally and refuse an
unexpected or unreadable result. This limits accidental launches through
that entry point. It does not prevent other ways of starting a program.

For data that must stay on the machine, use a disposable environment
with no external network adapter, shared clipboard, cloud sync or shared
home directory. Stage only the required tools and authorized inputs.
Keep the client, any model, providers, logs and caches in that environment.
Use standard input and output for local communication. Avoid hosted
agent connections, cloud providers and listening services. Confirm outbound
access is blocked before introducing sensitive inputs.

See [REA's security policy](https://github.com/morluto/rea/blob/main/SECURITY.md)
for provider, execution and data retention boundaries. Hardware selection
alone cannot enforce a network policy.
