---
name: code-comments
description: Use when writing or reviewing inline and block comments, API documentation comments, or docstrings in source code. Applies to changes that could make a nearby comment or example stale. For prose posted in a pull request or issue, use document-editorial.
---

# Code comments and docstrings

Start with the repository's conventions and the intended reader. Read the code,
relevant callers and tests before describing a guarantee or the reason for a
workaround. If the evidence leaves the reason open, flag the question.

## Comments for maintainers

- Explain what someone changing the code could miss. Name the constraint and
  its consequence, such as an ordering requirement or when a lock must be held.
  Put the explanation beside the operation it governs.
- Omit a comment that only translates a clear statement into English. If the
  task allows code changes, consider a clearer name or expression. For a
  comment-only edit, preserve the implementation.
- When a change invalidates a comment, correct or remove it in the same change.
  For a temporary workaround, record when it can be removed. Link a known
  issue if it supplies history, and keep enough context in the source for a
  reader who cannot open the link.

For example, a query that resumes from the last emitted timestamp and ID can
explain why both columns participate in the cursor:

```sql
-- Rows can share a timestamp. The ID lets the next page resume within that group.
WHERE (updated_at, id) > (:last_updated_at, :last_id)
ORDER BY updated_at, id
```

## Comments for API callers

Describe the behavior a caller can rely on. Document units, boundary cases,
ownership, side effects, errors, or concurrency guarantees when they affect
correct use. Avoid repeating names or types already clear from the signature.
Put implementation rationale next to the code that needs it.

Follow the language's documentation conventions. For Python, use a concise
summary line and separate any longer explanation with a blank line. For Go,
start a declaration's doc comment with the declared name when the language
guide calls for it. Preserve Javadoc and JSDoc tags used by the project.
Check that examples still match the public interface.

## Preserve tool behavior

Identify comments consumed by compilers, linters, type checkers, doc generators,
or test runners before editing. Keep the syntax and placement of directives
such as `//go:build` and `# noqa`, and preserve license headers. Edit the adjacent
prose independently. When editing a docstring with doctests, preserve prompt
and output formatting and run the relevant doctests if available.

Review the diff for factual accuracy and run the relevant documentation build
or comment-sensitive check when the edit affects its input. A pull request can
contain both a review reply and a proposed source comment. Apply
[document-editorial](../document-editorial/SKILL.md) to the reply and this
skill to the suggested code.

## Guides

- [Google documentation best practices](https://google.github.io/styleguide/docguide/best_practices.html)
  covers implementation rationale and API contracts.
- [PEP 8 on comments](https://peps.python.org/pep-0008/#comments) and
  [PEP 257 on docstrings](https://peps.python.org/pep-0257/) cover Python
  comment maintenance and caller-facing documentation.
- [Go doc comments](https://go.dev/doc/comment) covers declaration comments,
  examples, and directives.
