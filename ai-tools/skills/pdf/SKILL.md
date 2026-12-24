---
name: pdf
description: Use when creating, reading, inspecting or editing PDF documents, including reports, briefs and fillable forms.
---

# PDF workflow

For new prose, table, chart or diagram reports, use the installed `htmlpdf`
command and the `htmlpdf` skill. Author reusable HTML/Markdown and use its
built-in page numbering, bookmarks, reference handling and review artifacts.
Use the local converter even when another skill, plugin, or example suggests
a different generator. Keep the source editable. Diagram tools may prepare
HTML and SVG, then pass the HTML to [htmlpdf](../htmlpdf/SKILL.md).

```bash
htmlpdf template report -o report.html
htmlpdf convert report.html --profile report --strict \
  --report-json report.json --contact-sheet --preview all
```

Choose the landscape report profile for dense tables; omit it for ordinary
prose. Match supplied references without changing their meaning. Preserve
editable source and the original reference document. Follow the workspace's
artifact-location rules and keep private content out of public repositories.

Read the audit and inspect all final page images. Verify table boundaries,
readability, page references, bookmarks and internal link targets. A passing
audit is not proof of a clean layout. Use actual page counts in footers;
never hard-code a page total. Reconvert after source corrections.

For existing PDFs, check `htmlpdf inspect --help` and `htmlpdf form --help`
first. Use native PDF tools for operations the converter doesn't cover,
such as signatures or merging pages. Preserve form interactivity unless
flattening is requested. Verify field values and rendered appearances after
filling. Keep the original form intact.

If the command is missing, use this checkout's `nix run .#htmlpdf --`
with the same arguments. If conversion fails, report the specific problem
and keep the source for repair. Don't switch generators unless requested.
Preserve applicable delivery requirements from the host PDF plugin.
