# Style principles for technical documents

Use these principles with the document's house style and audience. They adapt
William Strunk Jr.'s public-domain *The Elements of Style* (1918), as packaged
for agents by [obra/the-elements-of-style](https://github.com/obra/the-elements-of-style).
Apply the same principles to README instructions, pull request discussions, and
issue descriptions, taking the reader and the destination into account.

## Tone

Start with what readers need to know or do. A review reply can say “I added
a test for empty files.” A runbook should tell the operator what to expect
when a file is empty. Keep a direct answer short when it already works.

If the writer supplies an example, listen for their level of formality, choice
of words, and rhythm. Leave the example's dates, opinions, and commitments
behind. Keep the writer's reservations and any humor that suits the reader.

Read the edited passage aloud. Cut a ceremonial opening, an exaggerated
claim or a closing sentence that repeats the heading. Keep repetition when
it helps someone compare steps or spot a warning. Avoid inventing personal
experience or agreement to make the text sound conversational.

## Sentence and paragraph choices

- Give each paragraph one main purpose. Lead with the point when it helps the
  reader, then supply the explanation, evidence, or example.
- Prefer definite, concrete language. Name the actor when responsibility matters
  and is known; do not invent one to force active voice.
- Remove repetition and empty introductory phrases. Keep prerequisites,
  exceptions, evidence, and uncertainty even when they add length.
- Keep related words close together and use parallel construction for comparable
  steps or list items. Use a consistent tense appropriate to the subject.
- Prefer familiar words: “use” often works better than “utilize.” Preserve exact
  UI labels, technical terms, quotations, and command syntax.
- Vary sentence length to express the relationships clearly. Split a sentence
  when it contains competing ideas, not simply because it crosses a threshold.
- Use punctuation to make structure unambiguous. Apply the selected house style
  consistently instead of treating every historical prescription as a rule.

## Technical meaning takes priority

Original: “In order to rollback, utilize `appctl rollback --keep-data`.
This may reduce latency by up to 5%, but the result has not been verified.”

Revision: “To roll back, run `appctl rollback --keep-data`.
This may reduce latency by up to 5%, but the result has not been verified.”

The command, bound, and uncertainty stay intact. A linter's preference for
positive phrasing does not justify deleting “not verified,” and a preference
for simple words does not justify changing literal identifiers.

## Sources and automation

See [how to document sources](sources.md) for attribution, links, an example
with test results and the sources behind the tone guidance.

- [The Elements of Style](https://www.gutenberg.org/ebooks/37134):
  composition and usage principles.
- [Elements of Style agent skill](https://github.com/obra/the-elements-of-style/blob/main/skills/writing-clearly-and-concisely/SKILL.md):
  the inspiration for this narrowly scoped adaptation.
- [Microsoft Writing Style Guide](https://learn.microsoft.com/en-us/style-guide/):
  the default modern technical-writing style.
- [Microsoft Vale rules](https://github.com/vale-cli/Microsoft):
  a partial executable implementation of that guide, pinned by the Nix package.
- [Vale](https://vale.sh/): configurable prose checking. Its findings are inputs
  to editorial judgment, not a complete grammar or factual review.
