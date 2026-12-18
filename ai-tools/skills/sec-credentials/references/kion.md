# Kion credential selection

`kion-aws-refresh` maintains two copies of the same session: the Kion cache at `~/.cache/kion-aws-cache/`, and `~/.aws/credentials` as the `default` and `<account>_<car>` profiles. It runs every two hours against a four-hour Kion session, so the file is normally valid.

**Which one to use depends on who is calling.**

- **A process that cannot inherit a sourced shell** — an SDK, IDE, container, launchd job, or anything started before you sourced anything — reads `~/.aws/credentials` natively and needs no help. This is the supported path; don't contort it into sourcing `kac`.
- **A shell — including yours** — should still source `kac`. The file is only as fresh as the last timer run; `kac ensure` validates live and refreshes at the moment of the call. That difference is why the interval is half the session length rather than equal to it.

Never hand-edit `~/.aws/credentials` to fix an expiry: it is machine-written and your edit is gone within two hours. Re-source `kac` instead.

```bash
# Preferred: load valid creds into the current shell (must be sourced; works
# from bash or zsh)
source ~/.local/bin/kac ensure
```

**Run `kac ensure` *before* the first `aws` call, not as recovery after one
fails, and gate the call on its exit code.** Firing `aws` against an inherited
stale token wastes round-trips on `ExpiredTokenException` and then sends agents
off exploring. For a one-shot, non-interactive invocation, chain both with `&&`
so the refresh always precedes the call and a failed refresh stops the chain:

```bash
zsh -lc 'source ~/.local/bin/kac ensure >/dev/null && aws sts get-caller-identity --output text'
```

**`ensure`, not `load`.** `kac load` validates the cached creds but does **not**
refresh them — on expiry it fails (stopping an `&&` chain) instead of
self-healing via `kion-aws-refresh`. `load` is for a human who just refreshed;
agents and scripts always use `ensure`.

**Shell PATH note:** a bare `zsh -c '…'` (no `-l`) or `env -i` strips the
nix/Homebrew `PATH`, which used to make the refresher and `aws` "vanish"
mid-refresh. The
`kac` lib now prepends the known tool dirs itself, but prefer the current
(already-provisioned) shell or `zsh -lc` anyway — other tools in the same
command line don't get that rescue (see shell-pitfalls "Subshell PATH loss").

Anti-patterns (observed wasting time in real sessions):

- **Do not reach for `aws sso login`** — Kion, not raw SSO, owns auth here; `kac`
  refreshes via `kion-aws-refresh` for you.
- **Do not `find` / `zstdcat` for the cache location.** `kac` owns
  `~/.cache/kion-aws-cache/`; the path is documented here and in
  `agent-reference.md`. Re-deriving it from cold burns tokens and risks a stale
  path.
- **Do not `cat` the cache files into `export`s**
  (`export AWS_ACCESS_KEY_ID=$(/bin/cat ~/.cache/kion-aws-cache/…)`). Raw reads
  carry **no freshness guarantee** — this is the exact observed stale-creds
  pattern. `kac ensure` reads the same files *and* validates/refreshes them;
  there is no situation where the raw `cat` is the better move.

If an `aws` call fails with an expired-token error, the inherited env vars (`AWS_ACCESS_KEY_ID`, etc.) are likely overriding both the cache and the file — clear them and re-source `kac`. If it fails with no AWS env vars set, the App API key underneath has probably died; see **sec-kion-credential-recovery**. Full `kac` subcommand reference is in `agent-reference.md`.
