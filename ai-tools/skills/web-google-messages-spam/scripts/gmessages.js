// Google Messages for web (messages.google.com/web) spam-cleanup helpers.
//
// Paste the whole file into the browser's javascript_tool on the conversations
// page; it installs `window.__gm`. Pure helpers (sanitize, classify,
// parseListDate, stopPlan) are also exported for offline tests under Node.
//
// Tool-output limits seen in Claude in Chrome: results near 1 KB are cut off
// with [TRUNCATED], and any result holding URL query strings is replaced by
// [BLOCKED: Cookie/query string data]. Every DOM helper below therefore
// returns short, sanitized text.
(function install(root) {
  const gm = {};
  const PHONE = /^\(\d{3}\) \d{3}-\d{4}$/;
  const SHORT_CODE = /^\d{4,6}$/;
  const MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split(" ");
  const DAYS = "sun mon tue wed thu fri sat".split(" ");

  gm.sanitize = (text, max = 60) =>
    String(text || "")
      .replace(/https?:\/\/\S+|\b[\w-]+(\.[\w-]+)+\/\S*/g, "[link]")
      .replace(/[?=&]/g, " ")
      .replace(/\s+/g, " ")
      .trim()
      .slice(0, max);

  // Ordered hints, not verdicts: the agent still reads every candidate.
  // A false "transactional" hides spam from triage; a false "commercial" only
  // costs a second look. So transactional loses ties and stays specific.
  const RULES = [
    ["transactional", /\b(passcode|verification|security code|your code|code:|order\b|delivered|dropped off|pickup|pick up|dasher|lyft|uber|appointment|appt|reservation|receipt|rx\b|prescription|pharmacy|mychart|provider|(virtual |video )?visit|bill .* ready|bus \d+|recall|jury|census|survey|feedback|how we did|thanks for (choosing|confirming|picking)|thank you for (choosing|confirming|trusting|your)|unsubscribed|opted out|welcome (to|back))/i],
    // No opt-out keywords here: "Stop2End" vendors also send charity appeals.
    ["political", /\b(actblue|winred|pac\b|maga|trump|biden|democrat|dems?\b|republican|gop\b|congress|senate|governor|runoff|ballot|voters?|election|petition|campaign|candidate|bluevictory|bold-?lead|boldpac|membership poll|medicare (interview|survey))/i],
    ["charity", /\b(project hope|save the children|unhcr|red cross|refugee|alumni|giving day|foundation)\b/i],
    ["commercial", /\b(free (estimate|quote|savings)|roof|gutter|solar|window replacement|flooring|painting|tree (removal|work)|driveway|dryer vent|chimney|sell(ing)? (your|the) (home|house|property)|parting with your house|home buyer|as.is estimate|health (ins\.?|insurance) (estimate|quote|options|plans)|health plans from|priced health|life insurance|new rates|hiring team|roles that may suit|opening matches|work from home|remote work|paid research|business (funding|expansion)|job opening|java developer|i\.?t\.? job)/i],
    ["scam-opener", /(who are you|is this \w+'?s phone|how was your day|have a nice day|are you free|pick me up|a saved number)/i],
  ];

  gm.classify = (sender, snippet) => {
    const text = String(snippet || "");
    if (!gm.isStranger(sender)) return { cat: "contact-or-group", why: "" };
    if (/^picture$/i.test(text.trim())) return { cat: "picture", why: "peek it" };
    // The user sent the latest message, so this is a conversation, not a blast.
    if (/^you:/i.test(text.trim())) return { cat: "replied", why: "" };
    const hits = RULES.map(([cat, re]) => [cat, (text.match(re) || [])[0]]).filter(([, m]) => m);
    const pick = (c) => hits.find(([cat]) => cat === c);
    // Strong political or commercial wording outranks incidental "order" etc.
    const hit = pick("political") || pick("commercial") || pick("charity") || pick("transactional") || pick("scam-opener");
    return hit ? { cat: hit[0], why: hit[1].toLowerCase() } : { cat: "unknown", why: "" };
  };

  // Strangers are bare numbers, short codes or email addresses. Named senders
  // are contacts; comma lists are group threads. Both are always skipped.
  gm.isStranger = (sender) => {
    const s = String(sender || "").trim();
    return PHONE.test(s) || SHORT_CODE.test(s) || /^[^\s,@]+@[^\s,@]+$/.test(s);
  };

  // Converts a conversation-list timestamp label to a Date, or null.
  gm.parseListDate = (label, now = new Date()) => {
    const s = String(label || "").trim();
    const day = (offset) => new Date(now.getFullYear(), now.getMonth(), now.getDate() - offset);
    let m;
    if (/^now$/i.test(s)) return new Date(now);
    if ((m = s.match(/^(\d+)\s*min$/i))) return new Date(now - m[1] * 60000);
    if ((m = s.match(/^(\d+)\s*(h|hr|hrs|hours?)$/i))) return new Date(now - m[1] * 3600000);
    if (/^\d{1,2}:\d{2}\s*(am|pm)$/i.test(s)) return day(0);
    if (/^yesterday$/i.test(s)) return day(1);
    const wd = DAYS.indexOf(s.slice(0, 3).toLowerCase());
    if (wd >= 0 && /^[a-z]+$/i.test(s)) return day(((now.getDay() - wd + 6) % 7) + 1);
    if ((m = s.match(/^([a-z]{3}) (\d{1,2})$/i)) && MONTHS.includes(m[1].toLowerCase())) {
      const d = new Date(now.getFullYear(), MONTHS.indexOf(m[1].toLowerCase()), +m[2]);
      if (d > now) d.setFullYear(d.getFullYear() - 1);
      return d;
    }
    if ((m = s.match(/^(\d{1,2})\/(\d{1,2})\/(\d{2,4})$/))) {
      const y = +m[3] < 100 ? 2000 + +m[3] : +m[3];
      return new Date(y, m[1] - 1, +m[2]);
    }
    return null;
  };

  // STOP only to recent, number-based senders. Old numbers get recycled by
  // unrelated services, so a STOP there can opt the user out of something real.
  gm.stopPlan = (row, now = new Date(), maxDays = 90) => {
    if (!gm.isStranger(row.sender)) return { stop: false, why: "not a stranger" };
    if (row.sender.includes("@")) return { stop: false, why: "email sender" };
    // Any reply to a wrong-number opener tells the scammer the number is live.
    if (row.cat === "scam-opener") return { stop: false, why: "scam opener" };
    const when = gm.parseListDate(row.when, now);
    if (!when) return { stop: false, why: "unknown age" };
    const age = Math.floor((now - when) / 86400000);
    return age <= maxDays ? { stop: true, why: `${age}d old` } : { stop: false, why: `${age}d old` };
  };

  // ---- DOM helpers (browser only) -----------------------------------------
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const vis = (sel) => [...document.querySelectorAll(sel)].filter((e) => e.offsetParent);
  const items = () => [...document.querySelectorAll("mws-conversation-list-item")];
  const stopCount = () =>
    [...document.querySelectorAll("mws-text-message-part")].filter((e) => e.innerText.trim() === "STOP").length;

  // javascript_tool gives up after 45 s, so each call loads at most 12 pages
  // (about 30 s). Call it again until it reports `done`.
  gm.loadAll = async (maxClicks = 12) => {
    const moreButton = () =>
      [...document.querySelectorAll("button")].find((b) => /Load more conversations/i.test(b.textContent));
    let clicks = 0;
    for (; clicks < maxClicks && moreButton(); clicks++) {
      moreButton().click();
      await sleep(2500);
    }
    return `rows ${items().length} clicks ${clicks} ${moreButton() ? "more remain: call again" : "done"}`;
  };

  gm.rows = () =>
    items().map((el, i) => {
      const t = el.innerText.split("\n").map((s) => s.trim()).filter(Boolean);
      let j = t.findIndex((s, k) => k > 0 && gm.parseListDate(s));
      if (j < 0) j = t.length;
      const a = el.querySelector("a");
      return { i, sender: t[0] || "", snippet: t.slice(1, j).join(" "), when: t[j] || "", href: a && a.getAttribute("href") };
    });

  // Classifies every stranger thread; page through the result with page().
  gm.triage = () => {
    gm.cands = gm.rows().map((r) => ({ ...r, ...gm.classify(r.sender, r.snippet) }))
      .filter((r) => !["contact-or-group", "transactional", "replied"].includes(r.cat));
    const counts = {};
    gm.cands.forEach((r) => (counts[r.cat] = (counts[r.cat] || 0) + 1));
    return `candidates ${gm.cands.length} ` + JSON.stringify(counts);
  };

  gm.page = (start = 0, n = 12, width = 44) =>
    gm.cands.slice(start, start + n)
      .map((r) => `${r.i}|${r.sender}|${r.when}|${r.cat}|${gm.sanitize(r.snippet, width)}`)
      .join("\n");

  // Row indices are the ones triage printed. Looking them up in that snapshot
  // and opening by its saved href keeps a newly arrived message, which shifts
  // the live list, from swapping in an unrelated thread.
  const cand = (i) => {
    const r = (gm.cands || []).find((c) => c.i === i);
    if (!r) throw new Error(`row ${i} is not a triage candidate: run triage again`);
    return r;
  };

  const openHref = async (href, ms, label) => {
    const a = document.querySelector(`a[href="${href}"]`);
    if (!a) throw new Error(`${label} not in list`);
    a.click();
    await sleep(ms);
  };

  gm.openRow = (i) => openHref(cand(i).href, 2000, `row ${i}`);

  // Opens candidate i (marks it read) and returns its first and last text.
  gm.peek = async (i, head = 140, tail = 140) => {
    await gm.openRow(i);
    const pane = document.querySelector("mws-messages-list");
    const text = gm.sanitize((pane ? pane.innerText : "").replace(/Texting with[^\n]*/, ""), 100000);
    return `${i} ${text.slice(0, head)} ... ${text.slice(-tail)}`;
  };

  // Freezes the chosen candidates into targets with a STOP or block-only plan
  // and prints the first page of plans.
  gm.target = (indices, now = new Date()) => {
    const picked = indices.map((i) => cand(i));
    gm.t = picked.map((r, k) => ({ k, ...r, ...gm.stopPlan(r, now) }));
    const stops = gm.t.filter((x) => x.stop).length;
    return `targets ${gm.t.length} stop ${stops} block-only ${gm.t.length - stops}\n${gm.plans(0)}`;
  };

  // Pages the frozen plans, "k|row|sender|plan", to stay under the output cap.
  gm.plans = (start = 0, n = 12) => {
    const lines = gm.t.slice(start, start + n)
      .map((x) => `${x.k}|${x.i}|${x.sender}|${x.stop ? "STOP" : "BLOCK-ONLY"} ${x.why}`);
    const rest = gm.t.length - start - n;
    return lines.join("\n") + (rest > 0 ? `\n${rest} more: __gm.plans(${start + n})` : "");
  };

  const openTarget = async (k) => {
    const x = gm.t[k];
    await openHref(x.href, 2300, `target ${k}`);
    return x;
  };

  const block = async (x) => {
    document.querySelector('button[aria-label="Conversation menu"]').click();
    await sleep(700);
    vis('[role="menuitem"]').find((e) => /Details/.test(e.innerText)).click();
    await sleep(1100);
    if (!vis('[role="dialog"]').map((d) => d.innerText).join(" ").includes(x.sender)) throw new Error("details mismatch");
    vis('[role="dialog"] button').find((e) => e.innerText.trim() === "Block & report spam").click();
    await sleep(1100);
    const confirm = vis('[role="dialog"]').map((e) => e.innerText).find((t) => /won.t receive/.test(t)) || "";
    if (!confirm.includes(x.sender)) throw new Error("confirm mismatch");
    const cb = vis('[role="dialog"] input[type="checkbox"]')[0];
    if (cb && !cb.checked) cb.click();
    vis('[role="dialog"] button').find((e) => e.innerText.trim() === "OK").click();
    await sleep(1600);
    return cb && cb.checked ? "blocked+reported" : "blocked (no report box)";
  };

  // Step 1 of a STOP target: open it and focus the compose box. The caller
  // then sends real keystrokes: cmd+a, type STOP, Enter.
  gm.open = async (k) => {
    await sleep(1000);
    if (!gm.t[k].stop) throw new Error(`target ${k} is block-only`);
    const x = await openTarget(k);
    const box = [...document.querySelectorAll("[contenteditable], textarea")]
      .find((e) => /Type a text message to/.test(e.getAttribute("aria-label") || ""));
    if (!box || !box.getAttribute("aria-label").includes(x.sender)) throw new Error(`compose mismatch ${k}`);
    gm.before = stopCount();
    box.focus();
    return `opened ${k} ${x.sender}`;
  };

  // Step 2: confirm the STOP bubble landed, then block and report.
  gm.finish = async (k) => {
    await sleep(2500);
    if (!(stopCount() > gm.before)) throw new Error(`STOP not confirmed ${k}`);
    return `${k} ${gm.t[k].sender} STOP+${await block(gm.t[k])}`;
  };

  gm.blockOnly = async (k) => {
    await sleep(1000);
    const x = await openTarget(k);
    return `${k} ${x.sender} ${await block(x)}`;
  };

  // Newest rows, to spot opt-out confirmations from services nobody targeted.
  gm.recent = (n = 6) =>
    gm.rows().slice(0, n).map((r) => `${r.i}|${r.sender}|${r.when}|${gm.sanitize(r.snippet, 50)}`).join("\n");

  root.__gm = gm;
  if (typeof module !== "undefined" && module.exports) module.exports = gm;
})(typeof window !== "undefined" ? window : globalThis);
