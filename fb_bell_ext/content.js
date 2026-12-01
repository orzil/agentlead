// AgentLead bell reader - content script. READ-ONLY by design: it never clicks,
// types or calls Facebook's APIs. It reads what the page already shows.
//
// On facebook.com/notifications each entry is an <a href="/groups/<g>/?multi_permalinks=<post>
// &notif_id=..&notif_t=group_activity"> whose text nodes are:
//   ["Unread"], ["Now in"], <b>group</b>, ': "first ~50 chars..."', "42m"
// (measured 2026-11-22). On any other facebook.com page it only runs the block check,
// plus the feed read below when the service worker asks for it.
//
// Feed read (2026-12-01): in the reader tab the service worker opens a group feed
// sorted newest first and sends "read_feed". The only thing this does beyond reading
// is scroll a few screens, as a person would, so more posts render. Measured on a
// group feed: ~5 posts' text is in the page at a time, so it collects after every
// step; text is cut at "See more" (~120-450 chars); many posts have no permalink.

(() => {
  const BLOCK_PATH_RE = /^\/(checkpoint|login|two_step_verification|auth_platform)\b/i;
  const BLOCK_TEXT_RE = /temporarily blocked|going too fast|suspect(ed)? automated|automated behavior|confirm (it'?s|that it'?s) you|נחסמת|חסומ(ה|ים)? זמנית|התנהגות אוטומטית|פעילות אוטומטית/i;
  const AGO_RE = /^(just now|now|\d+\s*[smhdwy])$/i;

  function blockedReason() {
    if (BLOCK_PATH_RE.test(location.pathname)) return "url:" + location.pathname;
    // Facebook's warnings come as dialogs. The notifications list itself also sits
    // in a role=dialog, so skip any dialog that holds notification links.
    for (const d of document.querySelectorAll('[role="dialog"], [role="alertdialog"]')) {
      if (d.querySelector('a[href*="notif_id"]')) continue;
      // chat windows and composers are dialogs too: a message saying "blocked" must not stop us
      if (d.querySelector('[role="textbox"], [contenteditable="true"]')) continue;
      const m = (d.innerText || "").slice(0, 2000).match(BLOCK_TEXT_RE);
      if (m) return "dialog:" + m[0];
    }
    return "";
  }

  function readEntries() {
    const out = new Map();
    for (const a of document.querySelectorAll('a[href*="notif_id"]')) {
      let u;
      try { u = new URL(a.getAttribute("href"), location.href); } catch (e) { continue; }
      const id = u.searchParams.get("notif_id");
      if (!id || out.has(id)) continue;
      const texts = [];
      const w = document.createTreeWalker(a, NodeFilter.SHOW_TEXT);
      let n;
      while ((n = w.nextNode())) {
        const t = n.textContent.replace(/[‎‏‪-‮]/g, "").trim();
        if (t) texts.push({ t, tag: n.parentElement ? n.parentElement.tagName : "" });
      }
      if (!texts.length) continue;   // the avatar link of an entry: no text
      const bold = texts.find((x) => x.tag === "B");
      const last = texts[texts.length - 1].t;
      out.set(id, {
        notif_id: id,
        notif_t: u.searchParams.get("notif_t") || "",
        path: u.pathname,
        post: u.searchParams.get("multi_permalinks") || "",
        group: bold ? bold.t : "",
        ago: AGO_RE.test(last) ? last : "",
        unread: texts[0].t === "Unread",
        text: texts.map((x) => x.t).join(" "),
      });
    }
    return [...out.values()];
  }

  let lastSent = "";
  function send(via) {
    const reason = blockedReason();
    if (reason) {
      chrome.runtime.sendMessage({ type: "blocked", reason, url: location.href });
      return;
    }
    if (!location.pathname.startsWith("/notifications")) return;
    const entries = readEntries();
    // tells the service worker the page really arrived (a reload right after the
    // laptop wakes can land on Chrome's offline page, where this script never runs)
    if (via === "load") chrome.runtime.sendMessage({ type: "loaded", n: entries.length });
    // a group's bundle is updated in place (same notif_id, new newest post), so the
    // post list is part of the signature - with ids alone an update was never sent
    const sig = entries.map((e) => e.notif_id + ":" + e.post).join(",");
    if (!entries.length || sig === lastSent) return;
    lastSent = sig;
    chrome.runtime.sendMessage({ type: "entries", via, entries });
  }

  const MSG_SEL = '[data-ad-rendering-role="story_message"], [data-ad-preview="message"], [data-ad-comet-preview="message"]';
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  async function readFeed(scrolls) {
    let reason = blockedReason();
    if (reason) return { blocked: reason };
    const seen = new Map();
    const collect = () => {
      const feed = document.querySelector('[role="feed"]');
      if (!feed) return;
      for (const unit of feed.children) {
        const msg = unit.querySelector(MSG_SEL);
        if (!msg) continue;
        const text = (msg.innerText || "").trim();
        if (text.length < 25) continue;
        const a = unit.querySelector('a[href*="/posts/"], a[href*="/permalink/"]');
        let link = "";
        if (a) { try { link = new URL(a.getAttribute("href"), location.href).href.split("?")[0]; } catch (e) {} }
        const key = text.slice(0, 80);
        const had = seen.get(key);
        if (!had || (!had.link && link) || had.text.length < text.length) seen.set(key, { text: text.slice(0, 3000), link: link || (had && had.link) || "" });
      }
    };
    await sleep(1500);
    collect();
    for (let i = 0; i < scrolls; i++) {
      window.scrollBy(0, 1500 + Math.random() * 700);
      await sleep(2500 + Math.random() * 2000);
      collect();
      reason = blockedReason();
      if (reason) return { blocked: reason };
    }
    const name = document.title.replace(/^\(\d+\)\s*/, "").replace(/\s*\|\s*Facebook\s*$/, "").trim();
    return { posts: [...seen.values()], hidden: document.hidden, steps: scrolls, name };
  }

  chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
    if (!msg || msg.type !== "read_feed") return;
    readFeed(msg.scrolls || 4).then(sendResponse, (e) => sendResponse({ error: String(e) }));
    return true;   // the answer comes asynchronously
  });

  // first read once the list has rendered, then on every DOM change (debounced):
  // if Facebook pushes new bell entries into the open tab, they arrive as 'live'.
  setTimeout(() => send("load"), 3000);
  let timer = null;
  new MutationObserver(() => {
    clearTimeout(timer);
    timer = setTimeout(() => send("live"), 2000);
  }).observe(document.documentElement, { childList: true, subtree: true });
})();
