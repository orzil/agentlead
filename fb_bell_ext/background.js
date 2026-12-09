// AgentLead bell reader - service worker.
// Keeps ONE pinned facebook.com/notifications tab open. Facebook pushes new bell
// entries into an open tab live (measured 2026-11-22: a new entry appeared 58 s in,
// no reload), so the content script's MutationObserver does the real work and
// costs no requests. The reload here is only a safety net in case that live
// connection drops: every 30-45 min (random), 07:00-23:30 local time, never while
// Or is looking at the tab. Any block/checkpoint sign stops it for 3 days.
//
// 2026-11-24: a reload that fires right after the laptop wakes hits a dead network,
// leaves the tab on Chrome's error page, and the reader stays blind until the next
// alarm (33 min lost after the 14:35 wake). So every reload now waits for the content
// script's "loaded" and retries at 1, 2, 4, 8 min. A retry costs Facebook nothing:
// it only happens when the page never arrived.

const RECV = "http://127.0.0.1:8765/fb";
const VERSION_URL = "http://127.0.0.1:8765/ext-version";
const BELL = "https://www.facebook.com/notifications";
const MIN_GAP = 30, MAX_GAP = 45;             // minutes between safety-net reloads
const DAY_START = 7 * 60, DAY_END = 23 * 60 + 30;
const KILL_MS = 3 * 24 * 3600 * 1000;
const RETRY_MIN = [1, 2, 4, 8];               // waits before re-checking a reload
const SELF_RELOAD_GAP_MS = 6 * 3600 * 1000;   // never self-update more than this often

async function post(body) {
  try {
    await fetch(RECV, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-AgentLead-Bell": "1" },
      body: JSON.stringify({ ...body, at: Date.now() }),
    });
  } catch (e) { /* receiver down: nothing is lost that the next reload won't resend */ }
}

function schedule() {
  chrome.alarms.create("bell", { delayInMinutes: MIN_GAP + Math.random() * (MAX_GAP - MIN_GAP) });
}

async function killedUntil() {
  const { killedUntil = 0 } = await chrome.storage.local.get("killedUntil");
  return killedUntil;
}

async function ensureTab() {
  // returns the bell tab, opening it (pinned, in the background) when missing
  const tabs = await chrome.tabs.query({ url: BELL + "*" });
  if (tabs.length) return { tab: tabs[0], opened: false };
  const t = await chrome.tabs.create({ url: BELL, active: false, pinned: true });
  chrome.tabs.update(t.id, { autoDiscardable: false });
  return { tab: t, opened: true };
}

async function userOnTab(t) {
  const win = await chrome.windows.get(t.windowId);
  return t.active && win.focused;
}

// a reload (or a new tab) is only done once the content script says "loaded"
async function expectLoad() {
  await chrome.storage.local.set({ awaitSince: Date.now(), retry: 0 });
  chrome.alarms.create("verify", { delayInMinutes: RETRY_MIN[0] });
}

async function verify() {
  const { awaitSince = 0, retry = 0 } = await chrome.storage.local.get(["awaitSince", "retry"]);
  if (!awaitSince || Date.now() < (await killedUntil())) return;
  if (retry + 1 >= RETRY_MIN.length) {
    await chrome.storage.local.set({ awaitSince: 0, retry: 0 });
    post({ type: "heartbeat", state: "load_failed" });   // the normal schedule tries again
    return;
  }
  const { tab: t, opened } = await ensureTab();
  if (!opened && !(await userOnTab(t))) chrome.tabs.reload(t.id);
  await chrome.storage.local.set({ retry: retry + 1 });
  chrome.alarms.create("verify", { delayInMinutes: RETRY_MIN[retry + 1] });
  post({ type: "heartbeat", state: "retry" + (retry + 1) });
}

// Unpacked extensions do not pick up edited files by themselves. The receiver serves
// the version in fb_bell_ext/manifest.json from disk; a newer one reloads this
// extension, at most once per 6 h so a mismatch can never loop.
function newer(a, b) {
  const x = String(a).split(".").map(Number), y = String(b).split(".").map(Number);
  for (let i = 0; i < Math.max(x.length, y.length); i++) {
    if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) > (y[i] || 0);
  }
  return false;
}

async function selfUpdate() {
  try {
    const r = await fetch(VERSION_URL);
    if (!r.ok) return;
    const { version } = await r.json();
    if (!version || !newer(version, chrome.runtime.getManifest().version)) return;
    const { selfReloadAt = 0 } = await chrome.storage.local.get("selfReloadAt");
    if (Date.now() - selfReloadAt < SELF_RELOAD_GAP_MS) return;
    await chrome.storage.local.set({ selfReloadAt: Date.now() });
    post({ type: "heartbeat", state: "self_update " + version });
    chrome.runtime.reload();
  } catch (e) { /* receiver down: try again on the next check */ }
}

async function tick() {
  schedule();
  const until = await killedUntil();
  if (Date.now() < until) { post({ type: "heartbeat", state: "killed", until }); return; }
  const now = new Date();
  const mins = now.getHours() * 60 + now.getMinutes();
  if (mins < DAY_START || mins > DAY_END) { post({ type: "heartbeat", state: "night" }); return; }

  const { tab: t, opened } = await ensureTab();
  if (opened) { post({ type: "heartbeat", state: "opened_tab" }); await expectLoad(); return; }
  chrome.tabs.update(t.id, { autoDiscardable: false });
  if (await userOnTab(t)) { post({ type: "heartbeat", state: "user_on_tab" }); return; }
  chrome.tabs.reload(t.id);
  post({ type: "heartbeat", state: "reloaded" });
  await expectLoad();
}

async function start(state, reloadTab) {
  schedule();
  chrome.alarms.create("version", { periodInMinutes: 5 });
  chrome.alarms.create("feed", { delayInMinutes: 2, periodInMinutes: FEED_TICK_MIN });
  await chrome.storage.local.set({ feedPending: null });
  if (Date.now() < (await killedUntil())) { post({ type: "heartbeat", state: "killed" }); return; }
  const { tab: t, opened } = await ensureTab();
  // after an install/update the old content script in an open tab is orphaned (its
  // messages throw), so the live reader is dead until that tab reloads
  if (!opened && reloadTab) chrome.tabs.reload(t.id);
  post({ type: "heartbeat", state });
  if (opened || reloadTab) await expectLoad();
}

// --- feed reader (2026-12-01) --------------------------------------------------
// The bell stopped listing some groups (cladue, after 2026-11-26) and shows ~50 chars.
// So a second pinned tab visits the groups the receiver lists (config.FB_FEED_GROUPS),
// one group per visit, each group every gap_min+0-15 minutes, newest posts first, and
// the content script scrolls a few screens and reads the posts' text. Same rails as
// the bell: day window only, never while Or is on Facebook, any block sign stops all.
const FEED_URL = "http://127.0.0.1:8765/feed-groups";
const FEED_TICK_MIN = 4;
const FEED_TIMEOUT_MS = 3 * 60 * 1000;

// 0.3.1: the reader lives in its OWN small window. A background tab is hidden, Chrome
// stops rendering it, and Facebook then renders 1 post however far it scrolls (measured
// 2026-12-03: posts=1 hidden=True on 3 groups vs 16 posts visible). A separate window
// counts as visible unless another window covers it completely.
// 0.3.2: a MINIMIZED window is hidden even with the flag (2026-12-04: 203 visits, all
// hidden=True, 1 post each, after the window was minimized). So the window is parked
// at the right screen edge (Chrome clamps an off-screen left to a visible sliver), and
// restored to "normal" whenever it is found minimized. Chrome refuses bounds less than
// half on screen, so it sits half over the right edge of the screen Or's windows use.
const W = 520, H = 900;

async function parkBounds() {
  let right = 1280;
  try {
    const wins = await chrome.windows.getAll({ windowTypes: ["normal"] });
    const max = wins.filter((w) => w.state === "maximized");
    const pool = max.length ? max : wins.filter((w) => w.state === "normal");
    if (pool.length) right = Math.max(...pool.map((w) => (w.left || 0) + (w.width || 0)));
  } catch (e) { /* keep the default */ }
  return { left: Math.max(0, right - Math.ceil(W / 2) - 8), top: 0, width: W, height: H };
}

async function keepVisible(t, park) {
  try {
    const w = await chrome.windows.get(t.windowId);
    if (w.state === "minimized") {
      await chrome.windows.update(w.id, { state: "normal", focused: false });
      post({ type: "heartbeat", state: "reader_unminimized" });
      park = true;
    }
    // 0.3.4: the reader tab must be the ACTIVE tab of its window. 2026-12-09 18:08 the
    // visits turned hidden=True (1 post each) for the rest of the day with the window
    // neither minimized nor covered: a link opened as a second tab in the reader's
    // window leaves the reader tab in the background, and a background tab is hidden.
    // Selecting its own tab does not focus the window or touch Facebook.
    if (!t.active) {
      await chrome.tabs.update(t.id, { active: true });
      post({ type: "heartbeat", state: "reader_reactivated" });
    }
    if (park) await chrome.windows.update(w.id, { ...(await parkBounds()), focused: false });
  } catch (e) { post({ type: "heartbeat", state: "reader_park_failed " + String(e).slice(0, 80) }); }
}

async function readerTab() {
  const { readerTabId, readerInWindow, readerParked } =
    await chrome.storage.local.get(["readerTabId", "readerInWindow", "readerParked"]);
  if (readerTabId) {
    try {
      const t = await chrome.tabs.get(readerTabId);
      if (readerInWindow) {
        await keepVisible(t, !readerParked);  // a 0.3.1 window at the left edge: move it once
        await chrome.storage.local.set({ readerParked: true });
        return t;
      }
      chrome.tabs.remove(t.id);            // the 0.3.0 pinned tab in Or's own window
    } catch (e) { /* closed */ }
  }
  let w;
  try {
    w = await chrome.windows.create({ url: "about:blank", focused: false, type: "normal", ...(await parkBounds()) });
  } catch (e) {
    w = await chrome.windows.create({ url: "about:blank", focused: false, type: "normal", width: W, height: H });
  }
  await chrome.storage.local.set({ readerParked: true });
  const t = w.tabs[0];
  chrome.tabs.update(t.id, { autoDiscardable: false });
  await chrome.storage.local.set({ readerTabId: t.id, readerInWindow: true });
  return t;
}

async function orOnFacebook() {
  // the tab Or is looking at right now: never read while he is on Facebook himself
  const [t] = await chrome.tabs.query({ active: true, lastFocusedWindow: true });
  if (!t || !/^https:\/\/www\.facebook\.com\//.test(t.url || "")) return false;
  const win = await chrome.windows.get(t.windowId);
  return win.focused;
}

async function feedTick() {
  if (Date.now() < (await killedUntil())) return;
  const now = new Date();
  const mins = now.getHours() * 60 + now.getMinutes();
  if (mins < DAY_START || mins > DAY_END) return;
  const { feedPending } = await chrome.storage.local.get("feedPending");
  if (feedPending && Date.now() - feedPending.at < FEED_TIMEOUT_MS) return;
  if (await orOnFacebook()) { post({ type: "heartbeat", state: "feed_skip_user" }); return; }
  let cfg;
  try { cfg = await (await fetch(FEED_URL)).json(); } catch (e) { return; }   // receiver down
  const groups = cfg.groups || [];
  if (!groups.length) return;
  const { feedNext = {} } = await chrome.storage.local.get("feedNext");
  const due = groups.filter((g) => (feedNext[g] || 0) <= Date.now())
                    .sort((a, b) => (feedNext[a] || 0) - (feedNext[b] || 0));
  if (!due.length) return;
  const slug = due[0];
  feedNext[slug] = Date.now() + ((cfg.gap_min || 45) + Math.random() * 15) * 60 * 1000;
  const t = await readerTab();
  if (await userOnTab(t)) return;
  await chrome.storage.local.set({ feedNext, feedPending: { slug, tabId: t.id, at: Date.now(), scrolls: cfg.scrolls || 4 } });
  chrome.tabs.update(t.id, { url: `https://www.facebook.com/groups/${encodeURIComponent(slug)}/?sorting_setting=CHRONOLOGICAL` });
}

chrome.tabs.onUpdated.addListener(async (tabId, info, tab) => {
  if (info.status !== "complete" || !/facebook\.com\/groups\//.test(tab.url || "")) return;
  const { feedPending } = await chrome.storage.local.get("feedPending");
  if (!feedPending || feedPending.tabId !== tabId || feedPending.done) return;
  await chrome.storage.local.set({ feedPending: { ...feedPending, done: true } });
  await new Promise((r) => setTimeout(r, 3000));
  let res;
  try {
    res = await chrome.tabs.sendMessage(tabId, { type: "read_feed", scrolls: feedPending.scrolls });
  } catch (e) { res = { error: String(e) }; }
  res = res || {};
  if (res.blocked) {
    if (Date.now() >= (await killedUntil())) {
      chrome.storage.local.set({ killedUntil: Date.now() + KILL_MS });
      post({ type: "blocked", reason: "feed " + res.blocked, url: tab.url });
    }
  } else {
    post({ type: "feed", slug: feedPending.slug, name: res.name || "", posts: res.posts || [],
           hidden: res.hidden, steps: res.steps, error: res.error });
  }
  await chrome.storage.local.set({ feedPending: null });
  chrome.tabs.update(tabId, { url: "about:blank" });   // nothing keeps loading between visits
});

chrome.runtime.onInstalled.addListener(() => start("installed", true));
chrome.runtime.onStartup.addListener(() => start("startup", false));
chrome.alarms.onAlarm.addListener((a) => {
  if (a.name === "bell") tick();
  if (a.name === "verify") verify();
  if (a.name === "version") selfUpdate();
  if (a.name === "feed") feedTick();
});

chrome.runtime.onMessage.addListener(async (msg) => {
  if (msg.type === "loaded") {
    chrome.alarms.clear("verify");
    await chrome.storage.local.set({ awaitSince: 0, retry: 0 });
    post({ type: "heartbeat", state: "loaded", n: msg.n });
  }
  if (msg.type === "entries") post({ type: "entries", via: msg.via, entries: msg.entries });
  if (msg.type === "blocked") {
    if (Date.now() < (await killedUntil())) return;   // already stopped: alert once, not per DOM change
    chrome.storage.local.set({ killedUntil: Date.now() + KILL_MS });
    post({ type: "blocked", reason: msg.reason, url: msg.url });
  }
});
