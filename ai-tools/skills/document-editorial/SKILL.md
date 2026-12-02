---
name: document-editorial
description: Use when drafting, revising, or proofreading technical documents for Confluence, PDF, Word/DOCX, or standalone document files, including their source drafts. Covers grammar, style, and readability; excludes ordinary chat, commit/PR messages, code comments, and formatting-only work.
---

# Document editorial review

Apply a shared prose review before the destination-specific document workflow.
Respect the requested audience, scope, established terminology, and house style.
Read [style principles](references/style.md) when editing; they adapt Elements
of Style for modern technical documents. Use the project's chosen style guide
first, with Microsoft as the default.

## Preserve meaning

Keep requirements and their strength (MUST, SHOULD, MAY), negation, warnings,
quantities, units, version constraints, uncertainty, and attribution intact.
Preserve executable examples, identifiers, URLs, quotations, and citations.
If an edit needs a new fact or a decision between plausible meanings, flag the
specific ambiguity rather than silently choosing. Existing authorization still
applies; an editorial review adds no publishing or deployment permission.

## Review the prose

Work at the requested scale. For a whole document, check purpose, audience,
heading order, prerequisites, and whether a reader can follow the procedure.
For a narrow correction, preserve the surrounding structure.

Check grammar and usage: agreement, punctuation, tense, ambiguous pronouns,
parallel lists, and terms used consistently. Then improve clarity and flow:
prefer concrete actors and familiar verbs, remove redundant wording, and keep
related ideas together. Explain technical terms when the audience needs it.
Retain useful detail; concision is not a word-count target.

Treat active voice and short sentences as choices. Passive voice can correctly
emphasize a result or an unknown actor. Do not turn uncertain claims into facts
or remove a negative condition merely to make a sentence positive.

## Check source text

Use the project's configured prose checker when one exists. Otherwise,
`editorial-lint` offers pinned Microsoft (default), Google, and Red Hat profiles.
Read [profile selection](references/profiles.md) for audience guidance, rule
exceptions, and custom configurations. Honor the chosen guide and keep it across
Confluence, Word, and PDF exports.

```sh
editorial-lint report.md
editorial-lint --profile google page.xhtml notes.txt
```

The helper accepts explicit Markdown, HTML, XHTML, and plain-text files. It emits
Vale JSON without rewriting sources. Its packaged configuration is independent
of the project's `.vale.ini`. Put `--profile` before files; unsupported options,
directories, and binary formats are rejected. `Vale.Spelling`, `Google.Spelling`,
and `RedHat.Spelling` are disabled; other term rules still apply. Review spelling
and technical identifiers in the editorial pass.

Inspect the findings, including suggestions even when exit status is zero.
Apply only changes that preserve meaning. Recheck changed sources; report
unresolved findings when material. Do not install tools or alter project rules
just to obtain a clean report. If the checker is unavailable, complete the
editorial review and state that automated checks were not run. Vale provides
style checks, not comprehensive grammar validation. XHTML uses the HTML parser;
review XML validity, Confluence macros, and CDATA separately.

## Preserve the output format

- **Confluence:** Use the available Confluence workflow. Edit prose text while
  retaining storage macros, code bodies, mentions, attachments, and link targets.
  Lint a separate prose/source copy when storage markup needs conversion; never
  publish the flattened copy as the replacement page.
- **Word/DOCX:** Use the available document-editing skill to retain styles,
  tables, fields, comments, and tracked changes. Extracted text is a review
  aid, not a replacement DOCX. Apply edits in the document, then render and
  inspect the final pages.
- **PDF:** Prefer editing the source and regenerating with the available
  PDF/HTMLPDF skill. If only a PDF exists, inspect its text and layout first;
  extraction can lose reading order or hyphenation and scans need OCR.
  Apply verified corrections through a PDF-editing or reconstruction workflow,
  then inspect every final page. Do not claim a text check validates layout.
- **Markdown/HTML/XHTML sources:** Preserve code, links, anchors, and renderer-specific
  structure; use the Markdown skill when applicable.

Before delivery, compare the revision with the original for technical meaning
and completeness. Check the rendered output with its artifact skill. Keep
validation notes and unresolved questions in the handoff, outside the document
unless the user requested annotations.
