---
name: ops-kde-pitfalls
description: Use when KDE Plasma 6 desktop integrations silently fail or when editing Dolphin service menus, desktop entries or KIO settings.
---

# KDE / Plasma Pitfalls

KDE may silently omit an action without logging a diagnostic. Start with the
[KIO probe and build instructions](references/kio-probe.md) to list the MIME
type and actions Dolphin would render for a file. Build outside a Nix shell
with the distro Qt/KF6 libraries and run offscreen. Restore the original
`.desktop` file after testing variants.

All findings verified against Plasma 6.7.3 / KF6 6.29.0.

## `X-KDE-Submenu` deletes your service menu entry

The single most expensive trap. A service menu that sets `X-KDE-Submenu` **does not appear at all**
— not in a submenu, not at top level, nowhere.

KIO honours the key by filing the action into a submenu list that `KFileItemActions` then never
renders. The entry is parsed, matched against the mimetype, and dropped on the floor.

```ini
# WRONG — this entry is invisible, with no diagnostic anywhere
Actions=myAction;
X-KDE-Submenu=My Tools

# RIGHT — actions render flat in the context menu
Actions=myAction;
```

`X-KDE-Show-In-Submenu` is the key KIO 6.29 actually reads, but it applies to *plugin* actions
rather than service menus. Setting it stops the suppression yet still renders flat, so it buys
nothing. **There is no working way to group service-menu actions under a heading on Plasma 6.7.**

The consequence is a design constraint, not just a bug: if you cannot nest entries, you cannot
afford broad mimetypes. An action matching `inode/directory` lands in *every* folder's context
menu. Scope the `MimeType` list tightly and expose the broad case through the CLI instead.

## Things that are NOT the problem (stop checking them)

Each of these looks like the obvious culprit and is not. KIO's own source
(`src/widgets/kfileitemactions.cpp`) settles it:

| Suspicion | Reality |
| --- | --- |
| `Type=Service` vs `Type=Application` | **Not checked at all** for files in `kio/servicemenus`. Both behave identically. |
| `NoDisplay=true` hides it | **Not consulted.** `KService::noDisplay()` appears in KIOWidgets but not on this path. |
| Needs `kbuildsycoca6` | Service menus are read live from disk. **None** of them are in sycoca — verify with `grep -ac konsolerun ~/.cache/ksycoca6*` → 0. |
| Missing `kservicemenurc` entry | The `[Show]` group defaults to `true` when an entry is absent, so a missing file shows everything. |
| Not executable | No executable requirement during discovery. |
| Wrong mimetype spelling | Matching uses `inherits()`, so subclasses and aliases work. Check with `xdg-mime query filetype`. |

`NoDisplay` is unnecessary for a different reason worth knowing: the application launcher only
scans `applications/` directories, never `kio/servicemenus`, so a service menu was never at risk
of showing up there.

## `desktop-file-validate` false-positives on `Type=Service`

It reports `required key "Name" ... is not present` and `key "MimeType"/"Actions" ... only valid
for type "Application"`. These are not real errors — `Type=Service` is a KDE extension the
freedesktop validator does not know.

Confirm before chasing one: KDE's own shipped file fails identically.

```bash
desktop-file-validate /usr/share/kio/servicemenus/filelight.desktop   # same three "errors"
```

## Qt strings are UTF-16 — plain `strings` finds nothing

`QStringLiteral` stores UTF-16, so an ASCII `strings`/`grep -a` over a Qt or KF6 binary misses every
literal. This makes it look like the code you are hunting for does not exist.

```bash
strings /usr/lib/libKF6KIOWidgets.so.6 | grep servicemenus     # no hits — misleading
strings -e l /usr/lib/libKF6KIOWidgets.so.6 | grep servicemenus # kio/servicemenus, kservicemenurc
```

Use `strings -e l` (16-bit little-endian) on anything Qt-based. It is often the fastest way to learn
which config keys and paths a KDE component actually reads.

## Where service menus live

`~/.local/share/kio/servicemenus/` (per `XDG_DATA_HOME`) and `$XDG_DATA_DIRS/kio/servicemenus/`.
The three KDE ships — `filelight`, `konsolerun`, `installfont` — are the reference examples for
what actually works.

In this repo they are chezmoi-managed templates under
`chezmoi/dot_local/share/kio/servicemenus/`, deployed by `chezmoi apply`. See
[ops-chezmoi](../ops-chezmoi/SKILL.md) for the deployment mechanics.
