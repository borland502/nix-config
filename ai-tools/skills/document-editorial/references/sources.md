# How to document sources

Give readers enough context to understand the claim and a direct way to
check it. For a small correction, a link in the sentence often suffices.
A copyedit preserves the supplied facts. When the task includes research,
verify and cite new details before adding them.

## Choose evidence that answers the question

| Claim | What to cite | What to check |
| --- | --- | --- |
| Agreed scope | Accepted decision or issue with acceptance criteria | Status, scope, and any later decision |
| Released behavior | Release notes or versioned documentation | Version and deployment record for the named environment |
| Test result | Run, report, or reproducible example | Input, baseline, result, units, and limits |
| Field origin | Schema and transformation at a specific commit | Input field, filter, join, and default that affect the value |

Open the cited passage. Follow a summary back to the original when possible.
If only the summary is available, credit it and say what remains uncertain.
When two sources disagree, check their dates, versions, and scope. Flag any
remaining conflict that could change the reader's decision.

## Verify the citation and the claim

1. **Check the destination.** Follow the link to the actual document. A
   search page or a publisher's home page can hide a missing source. A sign-in
   prompt leaves the content unverified. Check access before declaring a
   link broken.
2. **Match the work.** Compare the title, authors, date, and edition with
   the citation. A Digital Object Identifier (DOI) can resolve to a different
   paper. For a book, use the International Standard Book Number (ISBN) to
   check the edition and locate the relevant page in that edition.
3. **Read the passage.** Find the sentence, table, or code that supports
   the claim. Check units, exceptions, and surrounding context. If the
   evidence covers only part of a sentence, split it and narrow the claim
   or flag the unsupported part. Never invent a locator. Flag a supplied
   citation that needs correction and explain the mismatch.
4. **Trace agreement.** Two summaries of the same report count as one
   observation. Name the people or records behind a judgment. A request for
   a change doesn't establish approval. If the original is inaccessible,
   make the indirect attribution clear.

For example, the [study of writing across genres](https://aclanthology.org/2026.findings-emnlp.1375/)
compared eight genres. Its abstract supports that description of the study.
It offers no basis for attributing an individual review comment to a
particular writer or tool. The same link can be valid for one claim and
irrelevant to the next.

## Put the source where the reader needs it

Link descriptive words beside the claim. For several related sources, use a
short **Sources** section. Give each entry a title, the relevant version or
section when needed, and a sentence about what it establishes. Keep the
connection clear in print and exported copies. Respect an existing
citation format and preserve its identifiers.

For a private audience, use links readers can open. In public material, use
public evidence or a shareable example. Leave private URLs, screenshots, and
identifiers out. If a claim depends on restricted evidence, flag the gap to
the writer before publication.

## Example

A ticket proposes faster exports. One test records a result. The distinction
matters to someone deciding whether to change a timeout.

> In the staging test, the same export took 12 seconds before the change and
> 9 seconds after it. Production timings are still unknown.

In the actual report, link “staging test” to the run and name the two builds.
The ticket explains the goal. The run supports the two timings. Neither
establishes the cause of the difference or a safe production timeout.

## Where the tone guidance comes from

- Wikipedia's [Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing)
  is a field guide for encyclopedia editors. Its discussions of
  [attribution](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing#Vague_attributions_and_overgeneralization_of_opinions)
  and [citations](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing#Citations)
  show how to spot exaggerated agreement and mismatched references.
  The [examples of superficial analysis](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing#Superficial_analyses)
  informed the [revision examples](style.md#check-what-the-wording-implies).
- [El Attar and colleagues](https://arxiv.org/abs/2606.04177) found that many
  language patterns varied with the subject and model in their study of
  English text. Sections 6 and 7 describe the limits of those results.
  For editing, check how a word functions in its sentence before replacing it.
- [Rallapalli and colleagues](https://aclanthology.org/2026.findings-emnlp.1375/)
  found that genre had a stronger influence on style than authorship in their
  study. A runbook and a review reply can sound different for good reasons.

Use these observations to decide where a reader might struggle. A phrase or
punctuation mark alone can't establish who wrote a passage.
