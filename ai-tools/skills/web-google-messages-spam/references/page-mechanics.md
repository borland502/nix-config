# Google Messages for web: page mechanics

Selectors and timings the helper depends on, with the failure each one
produces when Google changes the page.

## Tool output limits

- A `javascript_tool` call fails after 45 s ("CDP sendCommand ... timed out"),
  though the page keeps running the script. `loadAll` therefore loads at most
  12 pages per call; after a timeout, re-check the row count before retrying.
- `javascript_tool` results longer than about 1 KB come back cut short with
  `[TRUNCATED]`. Keep `__gm.page()` at 12 rows or fewer and peeks short.
- A result holding a URL query string (`?`, `=`, `&`) is replaced entirely by
  `[BLOCKED: Cookie/query string data]`. `__gm.sanitize` removes links and
  those characters; run any ad-hoc output through it too.
- `get_page_text` returns at most 50,000 characters. After `loadAll` the list
  usually exceeds that, so page through `__gm.triage()` instead.

## Conversation list

- Rows are `mws-conversation-list-item` elements. Each row's `innerText` lines
  are sender, snippet, then a timestamp label: `Now`, `3 min`, `7:18 AM`, a
  weekday, `Nov 25` or `12/9/24`. An empty snippet means the timestamp follows
  the sender directly; `__gm.rows()` handles that.
- Each row's `a[href]` is a stable conversation link. `triage` saves each
  candidate's index and href; `peek` and `target` look indices up in that
  snapshot and open threads by href. A new message or a block that reorders
  the live list therefore cannot swap in another sender. An index that is not
  a candidate throws `not a triage candidate`; re-run `triage` and re-read the
  pages.
- **Load more conversations** is a plain button at the end of the list.
  `loadAll` clicks it up to 12 times per call, waiting 2.5 s per page, and
  reports `done` once the button is gone.
- A snippet of `Picture` is an MMS. These are often campaign or fundraising
  images with text, but also delivery photos, so peek before deciding.

## Thread actions

- The compose box is a `contenteditable` element whose `aria-label` is
  `Type a text message to <sender>`. `open` checks that label against the
  target. On `compose mismatch`, the wrong thread is open; stop and re-list.
- `finish` counts `mws-text-message-part` bubbles whose text is exactly `STOP`.
  `STOP not confirmed` means the keystrokes did not reach the box, usually
  because focus moved. Re-run `open` for that target; do not re-type blindly.
- Blocking goes through **Conversation menu** → **Details** → **Block & report
  spam** → a confirm dialog containing "won't receive" and the sender → the
  report checkbox (ticked by default) → **OK**. `details mismatch` or `confirm
  mismatch` means the dialog named a different sender. Nothing was blocked.
- After a block the page returns to the list and shows a toast with **Undo**.
  `open` and `blockOnly` wait 1 s first, or their click can land before the list
  settles.

## Checking results

- Blocked threads leave the inbox and appear under **Main menu** → **Spam &
  blocked**, a dialog listing each sender with an **Unblock** button and the
  latest message. Opt-out confirmations from blocked senders land there, not
  in the inbox.
- Some carriers answer a STOP with their own "NETWORK MSG" notice, and some
  senders reply "service not available". Both are normal.
- An opt-out notice in the inbox from a sender that was not a target means a
  STOP reached a recycled number now owned by another service. Report it; the
  user decides whether to reply START.
