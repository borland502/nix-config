# Choose an editorial profile

Follow an explicit user or project style guide first. Use the project's configured
checker for its house rules. Otherwise, choose one packaged profile for the
document's audience and purpose; use Microsoft when no guide has been selected.
Keep that choice when exporting the same document to Confluence, Word, or PDF.

| Profile | Suggested use | Source |
| --- | --- | --- |
| `microsoft` (default) | General technical documents and user-facing instructions | [Microsoft Writing Style Guide](https://learn.microsoft.com/en-us/style-guide/) |
| `google` | Developer guides, API documentation, and technical READMEs | [Google developer documentation style guide](https://developers.google.com/style) |
| `redhat` | Formal product documentation and administration guides | [Red Hat supplementary style guide](https://redhat-documentation.github.io/supplementary-style-guide/) |

```sh
editorial-lint --profile google api-guide.md
editorial-lint --profile=redhat operations.xhtml
```

Profiles are lowercase and must precede filenames. Each invocation uses one
profile for every supplied source. Unknown, missing, or repeated profile options
fail with exit 2. Without a profile, Microsoft remains the default guide.
The checker passes through Vale's exit status; warnings and suggestions can
appear even when it returns zero.

The helper accepts individual Markdown, HTML, XHTML, and plain-text files and
emits Vale JSON without rewriting them. It rejects directories, binary formats,
and unsupported options. XHTML uses the HTML parser. Check XML validity, macros,
and CDATA separately when working with storage markup. Use editorial judgment
for grammar and meaning. When a checker is unavailable, review the text manually
and record that limitation. Preserve project lint rules during a prose edit.

## Review Vale alerts

For a failing prose check, start with errors in the requested files. Read
the surrounding sentence before editing. Check the rule's intent against
the project vocabulary, especially for command names and quoted output.
Treat warnings and suggestions as review prompts. Rerun the same check
and report any unresolved errors. Keep changes to shared rules separate
from copy edits unless the request covers both.

See [Vale's editing skill](https://github.com/vale-cli/agent-tools/blob/main/skills/fix/SKILL.md)
for triage and [Vale's agent tools](https://vale.sh/agents) for rule testing.
The existing project checker or `editorial-lint` handles the local run.

## Deliberate rule choices

The package pins Vale 3.29.0, Microsoft v0.15.2, Google v0.7.2, RedHat v688,
and proselint v0.4.0. Style archives and runtime releases have fixed checksums;
checking a source needs no network access.

- Each profile enables Vale and one primary guide. Microsoft encourages common
  contractions; Red Hat discourages them. Do not combine those complete guides.
- Two proselint rules supplement every profile at warning level:
  `DateMidnight` flags ambiguous 12 AM/PM wording; `DateRedundancy` flags phrases
  such as “9 AM in the morning.” The package corrects an inaccurate upstream
  message about PM times without changing the matching logic. Review intended
  times before editing.
- Other proselint rules stay off. In particular, its numeric-range advice
  conflicts with Google's, and its hedging advice can remove needed uncertainty.
- No separate write-good style is enabled. Red Hat includes derived checks;
  another adverb, passive-voice, or wordiness pass would overlap the guides.
- `Vale.Spelling`, `Google.Spelling`, and `RedHat.Spelling` are disabled.
  Primary-guide terminology rules can still flag spelling variants. The
  editorial pass reviews spelling and established technical terms.
- `RedHat.RepeatedWords` is disabled because `Vale.Repetition` handles that check.

These profiles are a selected implementation of each guide, not certification
that the complete guide has been followed. Preserve technical meaning when a
style recommendation does not fit.

## Project-specific rules

Use `vale --config=path/to/project.ini SOURCE` when a project needs custom rules,
vocabulary, or exceptions. That configuration must provide its own styles.
The helper deliberately accepts only its packaged profiles and source files.

Vale supports individual overrides such as `Microsoft.Contractions = NO` and
path-based configuration sections. Multiple enabled guides can give duplicate
or conflicting advice; review additions against representative documents.
See [BasedOnStyles](https://docs.vale.sh/keys/basedonstyles) for rule selection.

The packaged configurations and styles are available under
`share/editorial-lint` in the Nix package output for inspection. Preserve them
as immutable defaults rather than editing the Nix store.

## Sources and notices

- [Microsoft Vale rules](https://github.com/vale-cli/Microsoft) and
  [Google Vale rules](https://github.com/vale-cli/Google): MIT notices are bundled.
- [Vale at Red Hat](https://github.com/redhat-documentation/vale-at-red-hat):
  the package retains its upstream notices and adds the release-tagged MIT license.
- [proselint Vale rules](https://github.com/vale-cli/proselint):
  the archive's `README.md` carries its BSD redistribution notice.
- [Vale](https://github.com/vale-cli/vale): the pinned runtime includes its MIT license.
