# Confluence page content

A Confluence page is for a teammate who wants to understand or decide something.
They did not see the agent session, the ticket history, or the plan. Write the
page for that person and keep agent working material out of the main text.

## Body, attachment, or appendix

| Material | Where it goes |
| --- | --- |
| Purpose, behavior, decisions and reasons, open questions, owners | Body |
| Agent plan, prompt, handoff, step-by-step task list | Attachment |
| Raw query output, evidence ledger, long logs | Attachment |
| Short supporting detail a reader may want to check | Appendix |

Prefer an attachment. Use an appendix when the material is short enough to read
on the page; make it the last section and collapse it. Mention either one in a
single sentence of the body, saying what it contains. The body must make sense
to someone who never opens it.

A request to "put the plan on Confluence" follows the same split: write a page
that explains the work, and attach the plan. If the user explicitly asks for
the plan itself as the page body, do that.

Attachments and appendices are as visible as the page. Remove credentials,
local paths, and session details that the page's audience should not see.

## Shape the body

1. Open with what the subject is, why it matters, and the current state or
   decision, in a few sentences.
2. Explain the general pattern before exceptions and field-level detail.
3. Give each question its own section. How a component works and how it compares
   with another system are separate questions; use separate sections, or
   separate pages when both are long.
4. Use a table for mappings. For a component that reads or writes data, show
   which fields come from which tables, so readers can apply the pattern to the
   next case.
5. End with open questions and their owners, then any appendix.

Leave out instructions to an executor ("Task 3: run…", "do not modify…",
"verify before proceeding"), Measured/Assumed labels, tool and skill names, and
accounts of what the agent tried. Turn a finding that matters into a plain
statement with its source. A runbook is an exception: its steps are for people,
so they belong in the body.

## Help readers check a claim

Link the decision, test run or versioned reference beside the statement it
supports. A ticket can explain what the team planned. Use release or
deployment records to say what changed for users. For a field mapping, put
the source column and any transformation in the same row.

If several claims share a source, link it once where the group starts.
For a longer list, follow the [source guidance](../../document-editorial/references/sources.md)
and put the sources before the appendix. Check that the intended audience
can open the links. Keep existing page links, macros, and anchors intact.

When combining pages, trace repeated statements back to the original record.
Two pages quoting one incident report still describe one observation.
State the time window and environment if either affects the conclusion.
For example, “The staging log shows no retries during the ten-minute test”
leaves production behavior open.

Check the rendered page for stray drafting notes and missing references.
Inspect storage comments before changing them. Preserve functional markup,
intentional template fields, and instructions inside code examples.

## Add the plan to the page

Attach the file, then link to it from the body:

```bash
confluence-page attach "$page_id" implementation-plan.md
```

```xml
<p>The step-by-step implementation plan is attached:
<ac:link><ri:attachment ri:filename="implementation-plan.md" /><ac:plain-text-link-body><![CDATA[implementation plan]]></ac:plain-text-link-body></ac:link>.</p>
```

For an appendix, put a collapsed section at the end of the body:

```xml
<h2>Appendix: validation queries</h2>
<ac:structured-macro ac:name="expand">
  <ac:parameter ac:name="title">Show the queries</ac:parameter>
  <ac:rich-text-body><p>…</p></ac:rich-text-body>
</ac:structured-macro>
```

## Before publishing

Read only the headings and the first paragraph. A teammate new to the work
should be able to say what the page is about and why it matters. If the
headings read like a task list, rewrite the page before publishing it.

When revising an existing page that is mostly an agent plan, save the original
as an attachment before replacing the body, and keep any facts or decisions
that people added.
