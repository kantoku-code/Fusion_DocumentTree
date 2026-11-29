"use strict";

// DocumentTree パレット UI
// 構成は ScriptLauncher の script.js を流用（li.tv-node / .tv-row / ul.tv-children）

const ANIMATION_MS = 150;
const TOOLTIP_DELAY_MS = 400;
const SEARCH_DELAY_MS = 150;
const SETTINGS_ANIMATION_MS = 200;
const ADSK_POLL_MS = 100;
const DEV_FALLBACK_MS = 1000;
// dev フォールバックはブラウザ確認用。URL に ?dev を付けた時のみ有効（Fusion 上で偽データを出さない）
const DEV_ENABLED = /[?&]dev(=|&|$)/.test(location.search);

const treeEl = document.getElementById("tree");
const messageEl = document.getElementById("tree-message");
const messageTextEl = messageEl.querySelector(".tv-message-text");
const messageSpinnerEl = messageEl.querySelector(".tv-spinner");
const statusEl = document.getElementById("status");
const statusTextEl = statusEl.querySelector(".tv-status-text");
const statusSpinnerEl = statusEl.querySelector(".tv-spinner");
const toolbarEl = document.querySelector(".tv-toolbar");
const ctxMenuEl = document.getElementById("ctx-menu");
const tooltipEl = document.getElementById("tooltip");
const tooltipImageEl = tooltipEl.querySelector(".tooltip-image");
const tooltipTextEl = tooltipEl.querySelector(".tooltip-text");
const searchEl = document.getElementById("search");
const settingsEl = document.getElementById("settings");
const settingsPanelEl = settingsEl.querySelector(".settings-panel");
const settingsCloseEl = settingsEl.querySelector(".settings-close");
const settingsBtnEl = toolbarEl.querySelector('.tv-btn[data-cmd="settings"]');
const exportBtnEl = toolbarEl.querySelector('.tv-btn[data-cmd="export"]');
const exportMenuEl = document.getElementById("export-menu");
const themeEl = document.getElementById("setting-theme");

// ---- view（表示中 / バッファのツリー） ----
// view = { root: ul.tv-list, entries: Map<id, entry> }
// entry = { id, node, li, row, depth, key, parent }
function createView() {
  const root = document.createElement("ul");
  root.className = "tv-list";
  root.setAttribute("role", "tree");
  root.setAttribute("aria-label", t("treeLabel"));
  return { root, entries: new Map() };
}

let view = createView();
treeEl.replaceChildren(view.root);

// 展開状態を保つためのパスキーの1要素（プロジェクトはテキスト、ファイルは fileKey）
function segmentOf(node) {
  if (node.kind === "project") return "P:" + (node.text || "");
  // バージョンが上がっても展開状態を保つため ?version=N は除く
  return "F:" + String(node.fileKey || node.fileId || node.text || "").replace(/\?version=\d+$/, "");
}

function createNodeElement(node, depth) {
  const li = document.createElement("li");
  li.className = "tv-node";
  li.setAttribute("role", "treeitem");
  li.dataset.id = String(node.id);
  li.dataset.kind = node.kind || "";

  const row = document.createElement("div");
  row.className = "tv-row";
  row.tabIndex = -1;
  row.style.setProperty("--depth", depth);

  const twisty = document.createElement("span");
  twisty.className = "tv-twisty";
  row.appendChild(twisty);

  const icon = document.createElement("i");
  icon.className = "tv-icon " + (node.icon || "fas fa-file");
  icon.setAttribute("aria-hidden", "true");
  row.appendChild(icon);

  const label = document.createElement("span");
  label.className = "tv-label";
  label.textContent = node.text || "";
  row.appendChild(label);

  // バージョンずれの印（自身がずれ: 警告アイコン / 子孫にずれ: 点）
  const warn = document.createElement("i");
  warn.className = "tv-warn fas fa-exclamation-triangle";
  warn.setAttribute("aria-hidden", "true");
  row.appendChild(warn);
  const dot = document.createElement("span");
  dot.className = "tv-warn-dot";
  dot.setAttribute("aria-hidden", "true");
  row.appendChild(dot);
  if (node.outdated) row.classList.add("is-outdated");

  li.appendChild(row);
  return li;
}

// 祖先の「子孫にずれあり」の印を付け直す
function refreshOutdated(v) {
  const marked = new Set();
  for (const e of v.entries.values()) {
    if (!e.node.outdated) continue;
    for (let p = e.parent; p && !marked.has(p); p = p.parent) marked.add(p);
  }
  for (const e of v.entries.values()) e.row.classList.toggle("has-outdated", marked.has(e));
}

// ノードを1件追加する（親の ul に追記。最初の子が来たら ul とシェブロンを作る）
// openState: captureState() の結果 { open, all }。null、または state に無いキーは既定（プロジェクトのみ展開）
function insertNode(v, node, openState) {
  if (!node || node.id === undefined || node.id === null) return null;
  const id = Number(node.id);
  if (v.entries.has(id)) return null;

  const parent = node.parentId === undefined || node.parentId === null
    ? null
    : v.entries.get(Number(node.parentId)) || null;
  const depth = parent ? parent.depth + 1 : 0;
  const key = (parent ? parent.key + "/" : "") + segmentOf(node);
  const li = createNodeElement(node, depth);
  const entry = { id, node, li, row: li.firstChild, depth, key, parent };
  v.entries.set(id, entry);

  if (parent) {
    let ul = childrenOf(parent.li);
    if (!ul) {
      ul = document.createElement("ul");
      ul.className = "tv-children";
      ul.setAttribute("role", "group");
      ul.style.setProperty("--depth", depth);
      parent.li.appendChild(ul);
      parent.li.classList.add("is-parent");
      parent.li.setAttribute("aria-expanded", String(isOpen(parent.li)));
    }
    ul.appendChild(li);
  } else {
    v.root.appendChild(li);
  }

  const open = openState && openState.all.has(key) ? openState.open.has(key) : node.kind === "project";
  if (open) li.classList.add("is-open");
  return entry;
}

function insertNodes(v, nodes, openState) {
  const added = [];
  if (!Array.isArray(nodes)) return added;
  for (const node of nodes) {
    const e = insertNode(v, node, openState);
    if (e) added.push(e);
  }
  return added;
}

// 表示中ツリーの展開・選択・スクロール状態を取得する（空なら null）
function captureState(v) {
  if (!v.entries.size) return null;
  const open = new Set();
  const all = new Set();
  let selected = null;
  let focus = null;
  for (const e of v.entries.values()) {
    all.add(e.key);
    if (e.li.classList.contains("is-open")) open.add(e.key);
    if (!selected && e.row.classList.contains("is-selected")) selected = e.key;
    if (!focus && e.row.tabIndex === 0) focus = e.key;
  }
  return {
    open,
    all,
    selected,
    focus,
    scrollTop: treeEl.scrollTop,
    hadFocus: treeEl.contains(document.activeElement),
  };
}

function applyState(v, state) {
  let sel = null;
  let foc = null;
  for (const e of v.entries.values()) {
    // 以前のツリーに無いノード（別ドキュメント等）は既定の開閉状態のまま
    if (state.all.has(e.key)) setOpenClass(e.li, state.open.has(e.key));
    if (!sel && state.selected && e.key === state.selected) {
      e.row.classList.add("is-selected");
      sel = e;
    }
    if (!foc && state.focus && e.key === state.focus) foc = e;
  }
  const stop = foc || sel;
  if (stop) stop.row.tabIndex = 0;
}

// view を表示に差し替える（state があれば展開・選択・スクロールを復元）
function showView(v, state) {
  hidePopups();
  if (state) applyState(v, state);
  refreshOutdated(v);
  view = v;
  treeEl.replaceChildren(v.root);
  markAllMatches(v);
  ensureTabStop();
  fixHiddenFocus();
  if (state) {
    treeEl.scrollTop = state.scrollTop;
    if (state.hadFocus) {
      const row = treeEl.querySelector(".tv-row[tabindex='0']");
      if (row) row.focus({ preventScroll: true });
    }
  }
  updateMessage();
}

// ---- helpers ----
function nodeOf(row) {
  return row.parentElement;
}

function rowOf(li) {
  return li ? li.querySelector(":scope > .tv-row") : null;
}

function childrenOf(li) {
  return li.querySelector(":scope > .tv-children");
}

function parentNodeOf(li) {
  return li.parentElement ? li.parentElement.closest(".tv-node") : null;
}

function isParent(li) {
  return li.classList.contains("is-parent");
}

function isOpen(li) {
  return li.classList.contains("is-open");
}

function entryOf(li) {
  return li ? view.entries.get(Number(li.dataset.id)) || null : null;
}

// ---- open / close ----
function slide(ul, open) {
  if (!ul) return;
  if (ul._anim) ul._anim.cancel();
  ul.style.display = "block";
  ul.style.overflow = "hidden";
  const full = ul.scrollHeight + "px";
  const anim = ul.animate(
    open ? [{ height: "0px" }, { height: full }] : [{ height: full }, { height: "0px" }],
    { duration: ANIMATION_MS, easing: "ease-out" }
  );
  ul._anim = anim;
  const cleanup = () => {
    ul.style.display = "";
    ul.style.overflow = "";
    ul._anim = null;
  };
  anim.onfinish = cleanup;
  anim.oncancel = cleanup;
}

function setOpenClass(li, open) {
  li.classList.toggle("is-open", open);
  if (isParent(li)) li.setAttribute("aria-expanded", String(open));
}

// アニメーションなしで開閉する
function applyOpen(li, open) {
  const ul = childrenOf(li);
  if (ul && ul._anim) ul._anim.cancel();
  setOpenClass(li, open);
}

function setOpen(li, open) {
  if (!isParent(li) || isOpen(li) === open) return;
  setOpenClass(li, open);
  slide(childrenOf(li), open);
}

function toggle(li) {
  setOpen(li, !isOpen(li));
}

function setAllOpen(open) {
  treeEl.querySelectorAll(".tv-node.is-parent").forEach((li) => applyOpen(li, open));
  if (!open) fixHiddenFocus();
}

// 指定ノード以下をすべて開閉する
function setSubtreeOpen(li, open) {
  li.querySelectorAll(".tv-node.is-parent").forEach((n) => applyOpen(n, open));
  setOpen(li, open);
  if (!open) fixHiddenFocus();
}

// ---- select / focus ----
function select(row) {
  treeEl.querySelectorAll(".tv-row.is-selected").forEach((el) => el.classList.remove("is-selected"));
  row.classList.add("is-selected");
}

function setTabStop(row) {
  treeEl.querySelectorAll(".tv-row[tabindex='0']").forEach((el) => (el.tabIndex = -1));
  row.tabIndex = 0;
}

function focusRow(row) {
  if (!row) return;
  setTabStop(row);
  row.focus();
}

function ensureTabStop() {
  if (view.root.querySelector(".tv-row[tabindex='0']")) return;
  const first = view.root.querySelector(".tv-row");
  if (first) first.tabIndex = 0;
}

function isRowVisible(row) {
  let li = parentNodeOf(nodeOf(row));
  while (li) {
    if (!isOpen(li)) return false;
    li = parentNodeOf(li);
  }
  return true;
}

function visibleRows() {
  return Array.from(treeEl.querySelectorAll(".tv-row")).filter(isRowVisible);
}

// フォーカス行が隠れた場合は、表示されている最も外側の祖先へ移す
function fixHiddenFocus() {
  const current = treeEl.querySelector(".tv-row[tabindex='0']");
  if (!current || isRowVisible(current)) return;
  let li = nodeOf(current);
  let top = li;
  while ((li = parentNodeOf(li))) top = li;
  const row = rowOf(top);
  if (document.activeElement === current) focusRow(row);
  else setTabStop(row);
}

// ---- search ----
let searchRe = null;

// ワイルドカード（* ?）を部分一致・大文字小文字無視の正規表現に変換する
function wildcardToRegExp(text) {
  const escaped = text.replace(/[.+^${}()|[\]\\]/g, "\\$&");
  return new RegExp(escaped.replace(/\*/g, ".*").replace(/\?/g, "."), "i");
}

function isMatch(entry) {
  return !!searchRe && searchRe.test(entry.node.text || "");
}

// 追加されたノードへの検索適用（ヒットなら祖先を開く。閉じる操作はしない）
function markMatch(entry) {
  if (!isMatch(entry)) return false;
  entry.row.classList.add("is-match");
  for (let p = entry.parent; p; p = p.parent) if (!isOpen(p.li)) applyOpen(p.li, true);
  return true;
}

function markAllMatches(v) {
  if (!searchRe) return;
  for (const e of v.entries.values()) markMatch(e);
}

// 検索文字列の変更時：ヒットを含むグループは開き、含まないグループは閉じる
function applySearch(text) {
  view.root.querySelectorAll(".tv-row.is-match").forEach((el) => el.classList.remove("is-match"));
  const query = (text || "").trim();
  searchRe = query ? wildcardToRegExp(query) : null;
  if (!searchRe) return;

  const hitAncestors = new Set();
  for (const e of view.entries.values()) {
    if (!isMatch(e)) continue;
    e.row.classList.add("is-match");
    for (let p = e.parent; p && !hitAncestors.has(p); p = p.parent) hitAncestors.add(p);
  }
  for (const e of view.entries.values()) {
    if (isParent(e.li)) applyOpen(e.li, hitAncestors.has(e));
  }

  fixHiddenFocus();
  const firstHit = view.root.querySelector(".tv-row.is-match");
  if (firstHit) firstHit.scrollIntoView({ block: "nearest" });
}

// ---- fusion ----
function sendToFusion(action, data) {
  try {
    if (window.adsk && typeof window.adsk.fusionSendData === "function") {
      return Promise.resolve(window.adsk.fusionSendData(action, data));
    }
    if (dev.active) return devFusionSendData(action, data);
    return Promise.reject(new Error("adsk object not found"));
  } catch (err) {
    return Promise.reject(err);
  }
}

function openFile(entry) {
  if (!entry || entry.node.kind === "project") return;
  const data = JSON.stringify({ id: entry.node.id, fileId: entry.node.fileId ?? null });
  sendToFusion("open_active", data).catch((err) => console.error("ファイルを開けませんでした:", err));
}

function requestReload() {
  phase = "loading";
  texts.loading = t("reloading");
  renderStatus();
  updateMessage();
  sendToFusion("reload", "{}").catch((err) => {
    console.error("再読み込みの要求に失敗しました:", err);
    phase = "error";
    texts.error = t("reloadReqFailed");
    renderStatus();
    updateMessage();
  });
}

// ---- popup position ----
function placePopup(el, x, y, offset) {
  el.style.left = "0px";
  el.style.top = "0px";
  el.hidden = false;
  const w = el.offsetWidth;
  const h = el.offsetHeight;
  const vw = document.documentElement.clientWidth;
  const vh = document.documentElement.clientHeight;
  let left = x + offset;
  let top = y + offset;
  if (left + w > vw) left = Math.max(0, x - offset - w);
  if (top + h > vh) top = Math.max(0, y - offset - h);
  el.style.left = left + "px";
  el.style.top = top + "px";
}

// ---- tooltip ----
const thumbs = Object.create(null); // fileKey -> base64
const tooltipCache = new Map(); // "id|fileId" -> text
const tooltipPending = new Set();
let tooltipTimer = null;
let tooltipTarget = null; // { node, key } 表示中のノード（ツールバーのときは null）
let tooltipAnchor = { x: 0, y: 0 };
let lastMouse = { x: 0, y: 0 };

function tooltipKeyOf(node) {
  if (!node || node.kind === "project") return null;
  return node.id + "|" + (node.fileId ?? "");
}

function thumbKeyOf(node) {
  return (node && (node.thumbKey || node.fileKey)) || null;
}

function hideTooltip() {
  clearTimeout(tooltipTimer);
  tooltipTimer = null;
  tooltipTarget = null;
  tooltipEl.hidden = true;
}

function placeTooltip() {
  placePopup(tooltipEl, tooltipAnchor.x, tooltipAnchor.y, 14);
}

function setTooltipImage(b64) {
  if (b64) {
    const src = b64.startsWith("data:") ? b64 : "data:image/png;base64," + b64;
    if (tooltipImageEl.getAttribute("src") !== src) tooltipImageEl.src = src;
    tooltipImageEl.hidden = false;
  } else {
    tooltipImageEl.hidden = true;
    tooltipImageEl.removeAttribute("src");
  }
}

tooltipImageEl.addEventListener("load", () => {
  if (!tooltipEl.hidden) placeTooltip();
});
tooltipImageEl.addEventListener("error", () => {
  tooltipImageEl.hidden = true;
  if (!tooltipEl.hidden) placeTooltip();
});

function scheduleTooltip(row) {
  hideTooltip();
  if (!ctxMenuEl.hidden || isSettingsOpen()) return;
  const entry = entryOf(nodeOf(row));
  if (!entry) return;
  const node = entry.node;
  tooltipTimer = setTimeout(() => {
    tooltipTimer = null;
    const key = tooltipKeyOf(node);
    tooltipTarget = { node, key };
    tooltipAnchor = { x: lastMouse.x, y: lastMouse.y };
    tooltipTextEl.textContent = (key && tooltipCache.get(key)) || node.text || "";
    setTooltipImage(thumbs[thumbKeyOf(node)]);
    placeTooltip();
    if (key && !tooltipCache.has(key)) requestTooltip(node, key);
  }, TOOLTIP_DELAY_MS);
}

// ツールチップ文字列を Fusion から取得（id + fileId ごとにキャッシュ）
function requestTooltip(node, key) {
  if (tooltipPending.has(key)) return;
  tooltipPending.add(key);
  const data = JSON.stringify({ id: node.id, fileId: node.fileId ?? null });
  sendToFusion("getTooltip", data).then(
    (ret) => {
      tooltipPending.delete(key);
      if (typeof ret !== "string" || ret === "") return;
      tooltipCache.set(key, ret);
      // まだ同じノードにホバーしている場合だけ差し替える
      if (tooltipTarget && tooltipTarget.key === key && !tooltipEl.hidden) {
        tooltipTextEl.textContent = ret;
        placeTooltip();
      }
    },
    (err) => {
      tooltipPending.delete(key);
      console.error("ツールチップの取得に失敗しました:", err);
    }
  );
}

function scheduleButtonTooltip(btn) {
  hideTooltip();
  const text = btn.dataset.tooltip;
  if (!text || !ctxMenuEl.hidden || isSettingsOpen()) return;
  tooltipTimer = setTimeout(() => {
    tooltipTimer = null;
    tooltipAnchor = { x: lastMouse.x, y: lastMouse.y };
    tooltipTextEl.textContent = text;
    setTooltipImage(null);
    placeTooltip();
  }, TOOLTIP_DELAY_MS);
}

// ---- context menu ----
let ctxTarget = null;

function hideContextMenu() {
  ctxMenuEl.hidden = true;
  ctxTarget = null;
}

function hidePopups() {
  hideContextMenu();
  hideExportMenu();
  hideTooltip();
}

// ---- export ----
// exportInfo: null | { state: "running" | "done" | "error", text }
let exportInfo = null;

function hideExportMenu() {
  exportMenuEl.hidden = true;
}

function canExport() {
  return phase === "done" && view.entries.size > 0 && !(exportInfo && exportInfo.state === "running");
}

function updateExportButton() {
  exportBtnEl.disabled = !canExport();
}

function showExportMenu() {
  if (!canExport()) return;
  const r = exportBtnEl.getBoundingClientRect();
  placePopup(exportMenuEl, r.left, r.bottom, 2);
}

function requestExport(format) {
  if (!canExport()) return;
  exportInfo = { state: "running", text: t("selectDest") };
  renderStatus();
  sendToFusion("export", JSON.stringify({ format })).catch((err) => {
    console.error("エクスポートの要求に失敗しました:", err);
    exportInfo = { state: "error", text: t("exportReqFailed") };
    renderStatus();
  });
}

function showContextMenu(entry, x, y) {
  ctxTarget = entry;
  const hasChildren = isParent(entry.li);
  ctxMenuEl.querySelectorAll(".ctx-item").forEach((item) => {
    const action = item.dataset.action;
    const disabled = action === "open" ? !entry.node.fileId : !hasChildren;
    item.classList.toggle("is-disabled", disabled);
    item.setAttribute("aria-disabled", String(disabled));
  });
  placePopup(ctxMenuEl, x, y, 2);
}

// ---- settings ----
let settingsTimer = null;
let settings = { theme: "light" };

function isSettingsOpen() {
  return settingsEl.classList.contains("is-open");
}

function openSettings() {
  if (isSettingsOpen()) return;
  hidePopups();
  clearTimeout(settingsTimer);
  settingsEl.hidden = false;
  void settingsPanelEl.offsetHeight; // reflow してから transition を開始する
  settingsEl.classList.add("is-open");
  settingsCloseEl.focus();
}

function closeSettings() {
  if (!isSettingsOpen()) return;
  settingsEl.classList.remove("is-open");
  clearTimeout(settingsTimer);
  // transitionend が来ない場合の保険を兼ねて、アニメーション時間後に非表示にする
  settingsTimer = setTimeout(() => {
    if (!isSettingsOpen()) settingsEl.hidden = true;
  }, SETTINGS_ANIMATION_MS);
  settingsBtnEl.focus();
}

function applySettings(s) {
  settings = { theme: s && s.theme === "dark" ? "dark" : "light" };
  document.documentElement.dataset.theme = settings.theme;
  themeEl.value = settings.theme;
}

function saveSettings() {
  sendToFusion("saveSettings", JSON.stringify(settings)).catch((err) =>
    console.error("設定の保存に失敗しました:", err)
  );
}

settingsCloseEl.addEventListener("click", closeSettings);
settingsEl.querySelector(".settings-backdrop").addEventListener("click", closeSettings);
themeEl.addEventListener("change", () => {
  applySettings({ ...settings, theme: themeEl.value });
  saveSettings();
});

// ---- status / message ----
// phase: connecting | cache | loading | done | error
let phase = "connecting";
let texts = { loading: "", done: "", error: "" };
let statusCount = null;
let receivedCount = 0;

function renderStatus() {
  let text = "";
  let spin = false;
  const count = typeof statusCount === "number" ? statusCount : receivedCount;
  switch (phase) {
    case "connecting":
      spin = true;
      text = t("connecting");
      break;
    case "cache":
      text = t("cacheShown", view.entries.size);
      break;
    case "loading":
      spin = true;
      if (bufferView) text = t("cacheUpdating", count);
      else text = texts.loading || t("loadingN", count);
      break;
    case "done":
      text = texts.done || t("loadDoneN", view.entries.size);
      if (versionCheck && versionCheck.checked < versionCheck.total) {
        spin = true;
        text += t("versionChecking", versionCheck.checked, versionCheck.total);
      }
      break;
    case "error":
      text = texts.error || t("loadFailed");
      break;
  }
  // エクスポートの状況はロード完了後の表示より優先する
  let isError = phase === "error";
  if (exportInfo && phase === "done") {
    text = exportInfo.text;
    spin = exportInfo.state === "running";
    isError = exportInfo.state === "error";
  }
  statusTextEl.textContent = text;
  statusEl.title = phase === "loading" && texts.loading ? texts.loading : text;
  statusSpinnerEl.hidden = !spin;
  statusEl.classList.toggle("is-error", isError);
  updateExportButton();
}

function updateMessage() {
  if (view.entries.size > 0) {
    messageEl.hidden = true;
    return;
  }
  let text;
  let spin = false;
  if (phase === "error") {
    text = texts.error || t("loadFailed");
  } else if (phase === "done" || phase === "cache") {
    text = t("noDocs");
  } else {
    spin = true;
    text = phase === "connecting" ? t("connecting") : t("fetching");
  }
  messageTextEl.textContent = text;
  messageSpinnerEl.hidden = !spin;
  messageEl.classList.toggle("is-error", phase === "error");
  messageEl.hidden = false;
}

// ---- protocol (Python -> JS) ----
let latestLoadId = -Infinity; // 受け取った begin / tree の最新 loadId
let activeLoadId = null; // begin を受けたロード
let bufferView = null; // buffer モードで裏に組み立て中のツリー
let liveRestore = null; // live モードで復元する状態
let versionCheck = null; // バージョン確認の進捗 { checked, total }

function isStale(d) {
  return typeof d.loadId === "number" && d.loadId < latestLoadId;
}

function resetLoad() {
  activeLoadId = null;
  bufferView = null;
  liveRestore = null;
  versionCheck = null;
  exportInfo = null; // 新しいロードが始まると Fusion 側のエクスポートも中止される
  receivedCount = 0;
  statusCount = null;
  texts = { loading: "", done: "", error: "" };
}

// キャッシュからの全ツリー：即時表示
function onTree(d) {
  if (isStale(d)) return;
  if (typeof d.loadId === "number") latestLoadId = d.loadId;
  resetLoad();
  const state = captureState(view);
  const v = createView();
  insertNodes(v, d.nodes, null);
  phase = "cache";
  showView(v, state);
  renderStatus();
}

// ライブロード開始
function onBegin(d) {
  if (isStale(d)) return;
  if (typeof d.loadId === "number") latestLoadId = d.loadId;
  resetLoad();
  activeLoadId = typeof d.loadId === "number" ? d.loadId : null;
  phase = "loading";
  if (d.mode === "buffer" && view.entries.size > 0) {
    // 表示中（キャッシュ）のツリーは残し、裏で組み立てる
    bufferView = createView();
  } else {
    // 空のツリーから段階的に表示する（直前の展開状態は引き継ぐ）
    liveRestore = captureState(view);
    showView(createView(), null);
  }
  renderStatus();
  updateMessage();
}

function onAddNodes(d) {
  if (isStale(d)) return;
  if (typeof d.loadId === "number" && d.loadId > latestLoadId) {
    // begin を取りこぼした場合は live として開始する
    onBegin({ loadId: d.loadId, mode: "live" });
  }

  if (bufferView) {
    receivedCount += insertNodes(bufferView, d.nodes, null).length;
  } else {
    const added = insertNodes(view, d.nodes, liveRestore);
    receivedCount += added.length;
    for (const e of added) {
      markMatch(e);
      if (liveRestore && liveRestore.selected === e.key && !view.root.querySelector(".tv-row.is-selected")) {
        e.row.classList.add("is-selected");
        setTabStop(e.row);
      }
    }
    if (added.some((e) => e.node.outdated)) refreshOutdated(view);
    ensureTabStop();
    updateMessage();
  }
  if (phase !== "error") {
    phase = "loading";
    renderStatus();
  }
}

function onStatus(d) {
  if (isStale(d)) return;
  const text = typeof d.text === "string" ? d.text : "";
  if (typeof d.count === "number") statusCount = d.count;
  if (d.state === "error") {
    texts.error = text;
    phase = "error";
    // エラー時は done が来ないので、バッファは捨てて表示中のツリーを残す
    bufferView = null;
    liveRestore = null;
  } else if (d.state === "loading") {
    texts.loading = text;
    phase = "loading";
  } else if (d.state === "done") {
    texts.done = text;
    // buffer の差し替えは done メッセージで行う
    if (!bufferView) phase = "done";
  }
  renderStatus();
  updateMessage();
}

function onDone(d) {
  if (isStale(d)) return;
  if (typeof d.loadId === "number" && d.loadId !== activeLoadId) return;
  if (bufferView) {
    const state = captureState(view);
    const v = bufferView;
    bufferView = null;
    showView(v, state);
  }
  liveRestore = null;
  if (phase !== "error") phase = "done";
  renderStatus();
  updateMessage();
}

// バージョン情報（fileKey 単位）の反映
function onPatchNodes(d) {
  if (isStale(d)) return;
  const patches = d.patches;
  if (patches && typeof patches === "object") {
    const v = bufferView || view;
    for (const e of v.entries.values()) {
      const p = e.node.fileKey ? patches[e.node.fileKey] : null;
      if (!p) continue;
      e.node.latestVersionNumber = p.latestVersionNumber;
      e.node.outdated = p.outdated;
      e.row.classList.toggle("is-outdated", !!p.outdated);
    }
    refreshOutdated(v);
  }
  if (typeof d.checked === "number" && typeof d.total === "number") {
    versionCheck = { checked: d.checked, total: d.total };
  }
  renderStatus();
}

function onExportStatus(d) {
  if (d.state === "cancel") exportInfo = null;
  else exportInfo = { state: d.state, text: typeof d.text === "string" ? d.text : "" };
  renderStatus();
}

function onThumbs(d) {
  const data = d && d.data;
  if (!data || typeof data !== "object") return;
  Object.assign(thumbs, data);
  // 表示中のツールチップの画像が届いたら更新する
  if (tooltipTarget && !tooltipEl.hidden) {
    const k = thumbKeyOf(tooltipTarget.node);
    if (k && k in data) {
      setTooltipImage(thumbs[k]);
      placeTooltip();
    }
  }
}

const handlers = {
  tree: onTree,
  begin: onBegin,
  addNodes: onAddNodes,
  status: onStatus,
  done: onDone,
  thumbs: onThumbs,
  patchNodes: onPatchNodes,
  exportStatus: onExportStatus,
};

window.fusionJavaScriptHandler = {
  handle: function (action, data) {
    try {
      const fn = handlers[action];
      if (!fn) {
        console.warn("未知のアクション:", action);
        return "OK";
      }
      let obj = data;
      if (typeof data === "string") obj = data ? JSON.parse(data) : {};
      fn(obj && typeof obj === "object" ? obj : {});
    } catch (err) {
      console.error(`handle(${action}) でエラー:`, err);
    }
    return "OK";
  },
};

// ---- events: mouse ----
document.documentElement.addEventListener("mouseleave", hideTooltip);

treeEl.addEventListener("mouseover", (e) => {
  const row = e.target.closest(".tv-row");
  if (row && !row.contains(e.relatedTarget)) {
    lastMouse = { x: e.clientX, y: e.clientY };
    scheduleTooltip(row);
  }
});
treeEl.addEventListener("mouseout", (e) => {
  const row = e.target.closest(".tv-row");
  if (row && !row.contains(e.relatedTarget)) hideTooltip();
});
treeEl.addEventListener("mousemove", (e) => {
  lastMouse = { x: e.clientX, y: e.clientY };
});

treeEl.addEventListener("click", (e) => {
  const row = e.target.closest(".tv-row");
  if (!row) return;
  if (e.target.closest(".tv-twisty")) {
    toggle(nodeOf(row));
    return;
  }
  select(row);
  focusRow(row);
});

treeEl.addEventListener("dblclick", (e) => {
  const row = e.target.closest(".tv-row");
  if (!row || e.target.closest(".tv-twisty")) return;
  const sel = window.getSelection && window.getSelection();
  if (sel) sel.removeAllRanges();
  const li = nodeOf(row);
  if (isParent(li)) toggle(li);
});

treeEl.addEventListener("contextmenu", (e) => {
  e.preventDefault();
  hidePopups();
  const row = e.target.closest(".tv-row");
  if (!row) return;
  const entry = entryOf(nodeOf(row));
  // プロジェクトノードではメニューを出さない
  if (!entry || entry.node.kind === "project") return;
  select(row);
  focusRow(row);
  showContextMenu(entry, e.clientX, e.clientY);
});

ctxMenuEl.addEventListener("contextmenu", (e) => e.preventDefault());
ctxMenuEl.addEventListener("click", (e) => {
  const item = e.target.closest(".ctx-item");
  if (!item || !ctxTarget || item.classList.contains("is-disabled")) return;
  const entry = ctxTarget;
  hideContextMenu();
  switch (item.dataset.action) {
    case "open":
      openFile(entry);
      break;
    case "expand":
      setSubtreeOpen(entry.li, true);
      break;
    case "collapse":
      setSubtreeOpen(entry.li, false);
      break;
  }
});

// ツールバーボタンのツールチップ
toolbarEl.addEventListener("mouseover", (e) => {
  const btn = e.target.closest(".tv-btn");
  if (!btn || btn.contains(e.relatedTarget)) return;
  lastMouse = { x: e.clientX, y: e.clientY };
  scheduleButtonTooltip(btn);
});
toolbarEl.addEventListener("mouseout", (e) => {
  const btn = e.target.closest(".tv-btn");
  if (btn && !btn.contains(e.relatedTarget)) hideTooltip();
});
toolbarEl.addEventListener("mousemove", (e) => {
  lastMouse = { x: e.clientX, y: e.clientY };
});

toolbarEl.addEventListener("click", (e) => {
  const btn = e.target.closest(".tv-btn");
  if (!btn) return;
  const wasExportOpen = !exportMenuEl.hidden;
  hidePopups();
  switch (btn.dataset.cmd) {
    case "export":
      // 開いている時に押したら閉じるだけ
      if (!wasExportOpen) showExportMenu();
      break;
    case "expandAll":
      setAllOpen(true);
      break;
    case "collapseAll":
      setAllOpen(false);
      break;
    case "reload":
      requestReload();
      break;
    case "settings":
      openSettings();
      break;
  }
});

let searchTimer = null;
searchEl.addEventListener("input", () => {
  hidePopups();
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => applySearch(searchEl.value), SEARCH_DELAY_MS);
});
searchEl.addEventListener("keydown", (e) => {
  if (e.key !== "Escape") return;
  clearTimeout(searchTimer);
  searchEl.value = "";
  applySearch("");
});

exportMenuEl.addEventListener("contextmenu", (e) => e.preventDefault());
exportMenuEl.addEventListener("click", (e) => {
  const item = e.target.closest(".ctx-item");
  if (!item) return;
  hideExportMenu();
  requestExport(item.dataset.format);
});

document.addEventListener("mousedown", (e) => {
  hideTooltip();
  if (!ctxMenuEl.contains(e.target)) hideContextMenu();
  // エクスポートボタン自体のクリックはトグルとして click 側で処理する
  if (!exportMenuEl.contains(e.target) && !exportBtnEl.contains(e.target)) hideExportMenu();
});
document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape") return;
  if (isSettingsOpen()) {
    e.preventDefault();
    closeSettings();
  }
  hidePopups();
});
treeEl.addEventListener("scroll", hidePopups);
window.addEventListener("blur", hidePopups);

// ---- events: keyboard ----
treeEl.addEventListener("keydown", (e) => {
  const row = e.target.closest(".tv-row");
  if (!row) return;
  const li = nodeOf(row);
  const list = visibleRows();
  const idx = list.indexOf(row);
  switch (e.key) {
    case "ArrowUp":
      focusRow(list[idx - 1]);
      break;
    case "ArrowDown":
      focusRow(list[idx + 1]);
      break;
    case "ArrowRight":
      if (isParent(li)) {
        if (!isOpen(li)) setOpen(li, true);
        else focusRow(rowOf(childrenOf(li).querySelector(":scope > .tv-node")));
      }
      break;
    case "ArrowLeft":
      if (isParent(li) && isOpen(li)) setOpen(li, false);
      else focusRow(rowOf(parentNodeOf(li)));
      break;
    case "Home":
      focusRow(list[0]);
      break;
    case "End":
      focusRow(list[list.length - 1]);
      break;
    case "Enter":
      select(row);
      break;
    default:
      return;
  }
  e.preventDefault();
});

// ---- dev fallback（adsk が無い通常ブラウザ用の疑似 Fusion） ----
// ?mode=live : キャッシュなし（live）で開始 / ?error=1 : エラーを返す / ?theme=dark
const dev = { active: false, timers: [], loadId: 0 };

function devParam(name) {
  try {
    return new URLSearchParams(location.search).get(name);
  } catch (err) {
    return null;
  }
}

function devPost(action, data) {
  window.fusionJavaScriptHandler.handle(action, JSON.stringify(data));
}

function devSchedule(fn, ms) {
  dev.timers.push(
    setTimeout(() => {
      if (dev.active) fn();
    }, ms)
  );
}

function devClearTimers() {
  dev.timers.forEach(clearTimeout);
  dev.timers = [];
}

function devSampleNodes() {
  const P = "fab fa-fort-awesome";
  const D3 = "fas fa-dice-d6";
  const D2 = "fas fa-drafting-compass";
  // キャッシュ上は Shaft(k4) のみバージョンずれ（ライブ後は patchNodes で Bolt(k6) も）
  const f = (id, parentId, text, kind, key, extra) => ({
    id, parentId, text, kind, icon: kind === "f2d" ? D2 : D3, fileId: "v-" + key, fileKey: key, thumbKey: null,
    versionNumber: 1, latestVersionNumber: null, outdated: key === "k4" ? true : null, extra: !!extra,
  });
  return [
    { id: -1, parentId: null, text: "-- プロジェクト名:サンプル --", kind: "project", icon: P, fileId: null, fileKey: null, thumbKey: "k1" },
    f(1, -1, "Assy.f3d", "f3d", "k1"),
    { id: -2, parentId: null, text: "-- プロジェクト名:共通部品 --", kind: "project", icon: P, fileId: null, fileKey: null, thumbKey: "k6" },
    f(10, -2, "Bolt.f3d", "f3d", "k6"),
    f(2, 1, "Frame.f3d", "f3d", "k2"),
    f(3, 1, "Sub-Assy.f3d", "f3d", "k3"),
    f(4, 3, "Shaft.f3d", "f3d", "k4"),
    f(5, 3, "Frame.f3d", "f3d", "k2"),
    f(6, 3, "Washer.f3d", "f3d", "k5", true),
    f(7, 4, "Bolt.f3d", "f3d", "k6"),
    f(8, 1, "Assy.f2d", "f2d", "k7"),
    f(9, 2, "Frame.f2d", "f2d", "k8", true),
  ];
}

function devThumb(key, index) {
  try {
    const canvas = document.createElement("canvas");
    canvas.width = 160;
    canvas.height = 120;
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = `hsl(${(index * 57) % 360}, 55%, 60%)`;
    ctx.fillRect(0, 0, 160, 120);
    ctx.fillStyle = "#ffffff";
    ctx.font = "bold 20px sans-serif";
    ctx.textAlign = "center";
    ctx.fillText(key, 80, 68);
    return canvas.toDataURL("image/png").split(",")[1];
  } catch (err) {
    return "";
  }
}

function devThumbs(keys) {
  const data = {};
  keys.forEach((k) => (data[k] = devThumb(k, Number(k.slice(1)) || 0)));
  return data;
}

function devRunLoad() {
  devClearTimers();
  const loadId = ++dev.loadId;
  const all = devSampleNodes();
  // extra（キャッシュ保存後に増えたノード）を除いたものをキャッシュとして扱う
  const strip = ({ extra, ...rest }) => rest;
  const live = devParam("mode") === "live" && loadId === 1;

  if (!live) {
    devPost("tree", { loadId, source: "cache", nodes: all.filter((n) => !n.extra).map(strip) });
  }
  devPost("begin", { loadId, mode: live ? "live" : "buffer" });

  if (devParam("error")) {
    devSchedule(() => devPost("status", { loadId, state: "error", text: "参照情報を取得できませんでした（dev）", count: 0 }), 600);
    return;
  }

  const ids = [[-1, 1, -2, 10], [2, 3], [4, 5, 6, 7], [8, 9]];
  const byId = new Map(all.map((n) => [n.id, strip(n)]));
  let sent = 0;
  ids.forEach((chunk, i) => {
    devSchedule(() => {
      sent += chunk.length;
      devPost("addNodes", { loadId, nodes: chunk.map((id) => byId.get(id)) });
      devPost("status", { loadId, state: "loading", text: `読み込み中... ${sent}件`, count: sent });
    }, 600 * (i + 1));
  });
  const doneAt = 600 * (ids.length + 1);
  devSchedule(() => {
    devPost("status", { loadId, state: "done", text: `読み込み完了 ${sent}件`, count: sent });
    devPost("done", { loadId });
  }, doneAt);
  const verKeys = ["k1", "k2", "k3", "k4", "k5", "k6", "k7", "k8"];
  const outdatedKeys = new Set(["k4", "k6"]);
  verKeys.forEach((k, i) => {
    devSchedule(() => {
      const patches = { [k]: { latestVersionNumber: outdatedKeys.has(k) ? 3 : 1, outdated: outdatedKeys.has(k) } };
      devPost("patchNodes", { loadId, patches, checked: i + 1, total: verKeys.length });
      if (i === verKeys.length - 1) {
        devPost("status", { loadId, state: "done", text: `${sent} 件 (最新でない参照: 2 件)`, count: sent });
      }
    }, doneAt + 200 * (i + 1));
  });
  devSchedule(() => devPost("thumbs", { data: devThumbs(["k1", "k2", "k3"]) }), doneAt + 300);
  devSchedule(() => devPost("thumbs", { data: devThumbs(["k4", "k5", "k6", "k7", "k8"]) }), doneAt + 1500);
}

function devFusionSendData(action, data) {
  console.log("[dev] fusionSendData:", action, data);
  switch (action) {
    case "htmlLoaded":
      setTimeout(() => dev.active && devRunLoad(), 50);
      return Promise.resolve(JSON.stringify({ lang: devParam("lang") || "1033", settings: { theme: devParam("theme") === "dark" ? "dark" : "light" } }));
    case "reload":
      setTimeout(() => dev.active && devRunLoad(), 50);
      return Promise.resolve("");
    case "export": {
      // 疑似エクスポート（?exportError=1 で失敗させる）
      let format = "csv";
      try {
        format = JSON.parse(data).format || format;
      } catch (err) {
        /* ignore */
      }
      const total = 8;
      for (let i = 1; i <= total; i++) {
        devSchedule(() => devPost("exportStatus", { state: "running", text: `エクスポート中... (${i}/${total})`, done: i, total }), 400 + 150 * i);
      }
      devSchedule(() => {
        if (devParam("exportError")) devPost("exportStatus", { state: "error", text: "エクスポートに失敗しました: (dev)" });
        else devPost("exportStatus", { state: "done", text: `出力しました: C:\\dev\\Assy_DocumentTree.${format}`, done: total, total });
      }, 400 + 150 * (total + 1));
      return Promise.resolve("");
    }
    case "getTooltip":
      return new Promise((resolve) => {
        setTimeout(() => {
          let obj = {};
          try {
            obj = JSON.parse(data);
          } catch (err) {
            /* ignore */
          }
          const e = view.entries.get(Number(obj.id));
          const name = e ? e.node.text : "?";
          resolve(`${name}\nid: ${obj.id}\nfileId: ${obj.fileId}\n(dev のツールチップ)`);
        }, 300);
      });
    default:
      return Promise.resolve("");
  }
}

function startDev() {
  console.warn("adsk が見つからないため dev モードで起動します");
  dev.active = true;
  startFusion();
}

// 遅れて adsk が見つかった場合は dev モードを止めて初期状態に戻す
function stopDev() {
  if (!dev.active) return;
  dev.active = false;
  devClearTimers();
  latestLoadId = -Infinity;
  resetLoad();
  phase = "connecting";
  showView(createView(), null);
  renderStatus();
}

// ---- init ----
function startFusion() {
  sendToFusion("htmlLoaded", "").then(
    (ret) => {
      let obj = null;
      try {
        obj = JSON.parse(ret || "null");
      } catch (err) {
        console.error("htmlLoaded の戻り値を解釈できません:", err);
      }
      if (obj && obj.settings) applySettings(obj.settings);
      if (obj && obj.lang) {
        applyLanguage(obj.lang);
        renderStatus();
        updateMessage();
      }
    },
    (err) => console.error("Fusion への通知に失敗しました:", err)
  );
  if (phase === "connecting") {
    phase = "loading";
    renderStatus();
    updateMessage();
  }
}

function waitForAdsk() {
  const started = Date.now();
  const timer = setInterval(() => {
    if (window.adsk) {
      clearInterval(timer);
      stopDev();
      // Fusion へ準備完了を通知（データは fusionJavaScriptHandler で非同期に受け取る）
      setTimeout(startFusion, 100);
      return;
    }
    if (DEV_ENABLED && !dev.active && dev.loadId === 0 && Date.now() - started >= DEV_FALLBACK_MS) startDev();
  }, ADSK_POLL_MS);
}

applyLanguage(currentLang);
applySettings(settings);
renderStatus();
updateMessage();

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", waitForAdsk);
} else {
  waitForAdsk();
}
