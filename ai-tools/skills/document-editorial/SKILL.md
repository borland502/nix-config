---
name: document-editorial
description: Use when drafting, revising, or proofreading engineering prose, including READMEs, pull request (PR) titles, descriptions and review comments, Jira tickets, commit messages, release notes, Confluence pages, Word documents, PDFs, and their drafts. Use code-comments for in-source comments and docstrings.
---

# Document editorial review

Use the project's chosen style guide and [style principles](references/style.md)
for engineering prose. For source comments and docstrings, use
[code-comments](../code-comments/SKILL.md). A review reply on a line of code
is editorial prose. A suggested replacement comment in that reply follows the
source-comment conventions.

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

## Write for the destination

- **README files.** Lead with what readers can do. Give prerequisites before
  commands and describe how to recognize success. Preserve literal commands,
  relative links, and anchors when revising.
- **Pull requests.** Follow the repository template. Name the change in the
  title. In the description, explain why it matters, what behavior changes,
  and which checks ran. Use absolute URLs. In a review comment, identify
  the affected behavior and its consequence. In a reply, answer the question or
  identify the fix and how it was verified.
- **Jira tickets.** Give the summary a specific outcome or symptom. Preserve
  scope, issue keys, and field structure. For a bug, distinguish observed and
  expected behavior. Phrase agreed acceptance criteria as observable outcomes.
  Flag missing requirements for the owner.
- **Commit messages and release notes.** Explain the change at the level the
  reader needs. Follow repository conventions and use verified details.

## Check source text

Use the project's prose checker when configured. Otherwise, run `editorial-lint`
on explicit Markdown, HTML, XHTML, or plain-text sources. Microsoft is the
default. See [profile selection](references/profiles.md) for Google and Red Hat
profiles, spelling exclusions, and project configurations.

Inspect suggestions even when the checker exits successfully. Review spelling
and technical terms, apply changes that preserve meaning, and recheck the
edited text. If the checker is unavailable, complete a manual review and say
which check was skipped. Check XHTML validity and Confluence macros separately.

## Preserve the output format

- **Confluence:** Use [ops-confluence](../ops-confluence/SKILL.md), including its
  page-content rules. Edit prose while retaining storage macros, code bodies,
  mentions, attachments, and link targets.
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

Compare the revision with the original for accuracy and completeness. Report
material validation gaps in the handoff unless the user requested annotations.
