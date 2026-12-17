---
name: clipboard
description: Use when copying content to the system clipboard or preparing text and links to paste into Slack, Confluence, or another desktop editor.
---

# Copy for the destination editor

“Copy this for Slack” means the user will paste it into a message composer. The same applies to a Confluence page or comment. Preserve the message, links, and paragraph breaks. Writing the clipboard completes the copy request; posting or publishing is a separate action.

## Choose a paste format

- **Slack or Confluence, ordinary paste:** default to plain Unicode text. Use short paragraphs, literal bullets or numbered items, and a label followed by whitespace and the complete URL. Put each reference on its own line and end that line at the last character of the URL. This keeps sentence punctuation out of the link while preserving the original query and fragment.
- **Clickable labels or styled text requested:** supply a rich clipboard item with real hyperlinks and a plain-text fallback containing visible URLs. For example, the HTML representation can contain `<a href="https://example.org/review#L12">Review line 12</a>` and the plain representation `Review line 12 — https://example.org/review#L12`. Write both representations in one operation. A second plain-text copy replaces the rich item. For a single named link, the editor's Insert Link action also works.
- **Slack API:** use `<URL|label>` only in an explicitly requested API `mrkdwn` payload. Pasting those characters into the composer can turn the pipe and label into part of the URL. Slack's optional client markup mode also has its own syntax. [Slack composer](https://slack.com/help/articles/360039953113-Format-your-messages-in-Slack-with-markup) · [Slack API formatting](https://docs.slack.dev/messaging/formatting-message-text/)
- **Confluence:** the page editor accepts pasted URLs and may show them as Smart Links. Use wiki syntax such as `[label|URL]` for a legacy **Insert → Markup** request. Storage-format XML and API JSON are for requests that explicitly need those representations. [Editor links](https://support.atlassian.com/confluence-cloud/docs/insert-and-manage-links-on-your-pages/) · [Legacy markup](https://support.atlassian.com/confluence-cloud/docs/insert-confluence-wiki-markup/)
- **Source text:** when the user asks to copy raw Markdown, code, or an API payload verbatim, preserve its literal syntax.

## Choose the clipboard the user will paste from

Use the graphical session that owns the destination app. The commands below copy a prepared UTF-8 `message.txt`. Feed the message as data so shell expansion leaves dollar signs, backticks, and URLs intact.

| Destination | Copy plain text | Read back |
| --- | --- | --- |
| macOS desktop | `LC_ALL=en_US.UTF-8 pbcopy < message.txt` | `LC_ALL=en_US.UTF-8 pbpaste` |
| Windows desktop, PowerShell | `Set-Clipboard -Value (Get-Content -Raw -Encoding UTF8 -LiteralPath .\message.txt)` | `Get-Clipboard -Raw` |
| Linux Wayland | `wl-copy --type 'text/plain;charset=utf-8' < message.txt` | `wl-paste --no-newline --type 'text/plain;charset=utf-8'` |
| Linux X11 | `xclip -selection clipboard -in < message.txt` | `xclip -selection clipboard -out` |

On Linux, check the session (`WAYLAND_DISPLAY` or `DISPLAY`) and tool availability. On SSH or in a headless container, use a known bridge to the user's desktop if available. If the desktop clipboard is unreachable, return paste-ready content and identify the limitation.

For a Windows app reached from WSL, use Windows PowerShell through interop. This reads UTF-8 directly from the WSL file, including multiline text and Unicode punctuation.

```sh
powershell.exe -NoProfile -NonInteractive -Command \
  '[Console]::InputEncoding = [Text.UTF8Encoding]::new($false); Set-Clipboard -Value ([Console]::In.ReadToEnd())' < message.txt
```

For rich paste from a browser with clipboard access, write a single `ClipboardItem` offering both `text/html` and `text/plain`. Escape text and URL attributes when building HTML. Plain-text commands above carry HTML tags literally. [Clipboard.write](https://developer.mozilla.org/en-US/docs/Web/API/Clipboard/write)

## Verify the handoff

After a write, compare the readback with the intended text without printing the clipboard. For example, on macOS run `LC_ALL=en_US.UTF-8 pbpaste | cmp -s - message.txt`. For rich content, also inspect the HTML link targets and plain fallback. In a destination draft, check a representative link retains its exact address, including any fragment, and the label stays outside the address. Report clipboard verification and editor preview according to what you actually checked.
