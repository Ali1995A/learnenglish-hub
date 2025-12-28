const STORAGE_KEYS = {
  theme: "elnav_theme",
  favorites: "elnav_favorites",
};

function clampString(input) {
  return String(input ?? "").trim();
}

function normalizeText(input) {
  return clampString(input).toLowerCase();
}

function safeHostname(url) {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return "";
  }
}

function hashHue(str) {
  let hash = 0;
  for (let i = 0; i < str.length; i++) hash = (hash * 31 + str.charCodeAt(i)) >>> 0;
  return hash % 360;
}

function uniq(arr) {
  return Array.from(new Set(arr));
}

function loadJSON(key, fallback) {
  try {
    const raw = localStorage.getItem(key);
    if (!raw) return fallback;
    return JSON.parse(raw);
  } catch {
    return fallback;
  }
}

function saveJSON(key, value) {
  localStorage.setItem(key, JSON.stringify(value));
}

function getSystemTheme() {
  return window.matchMedia?.("(prefers-color-scheme: dark)")?.matches ? "dark" : "light";
}

function applyTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
}

async function loadLinks() {
  const res = await fetch("data/links_7cat.json", { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to load links_7cat.json: ${res.status}`);
  const data = await res.json();
  if (!Array.isArray(data)) throw new Error("links_7cat.json must be an array");
  return data
    .map((x) => ({
      id: clampString(x.id),
      name: clampString(x.name),
      url: clampString(x.url),
      category: clampString(x.category),
      description: clampString(x.description),
      tags: Array.isArray(x.tags) ? x.tags.map(clampString).filter(Boolean) : [],
    }))
    .filter((x) => x.id && x.name && x.url && x.category);
}

function createChip({ label, pressed, onClick }) {
  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "chip";
  btn.textContent = label;
  btn.setAttribute("aria-pressed", pressed ? "true" : "false");
  btn.addEventListener("click", onClick);
  return btn;
}

function el(tag, props = {}, children = []) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "className") node.className = v;
    else if (k === "text") node.textContent = v;
    else if (k === "html") node.innerHTML = v;
    else if (k.startsWith("on") && typeof v === "function") node.addEventListener(k.slice(2).toLowerCase(), v);
    else if (v !== undefined && v !== null) node.setAttribute(k, String(v));
  }
  for (const child of children) node.append(child);
  return node;
}

function buildCard({ item, isFav, onToggleFav }) {
  const host = safeHostname(item.url);
  const badgeText = (host || item.name).slice(0, 2).toUpperCase();
  const hue = hashHue(host || item.id);
  const badge = el("div", { className: "badge" }, []);
  badge.style.background = `linear-gradient(135deg, hsl(${hue} 80% 55%), hsl(${(hue + 45) % 360} 80% 50%))`;
  badge.textContent = badgeText;

  const titleWrap = el("div", {}, [
    el("div", { className: "card__title", text: item.name }),
    el("div", { className: "card__host", text: host }),
  ]);

  const star = el("button", {
    className: "star",
    type: "button",
    title: isFav ? "取消收藏" : "收藏",
    "aria-label": isFav ? "取消收藏" : "收藏",
    "aria-pressed": isFav ? "true" : "false",
    onClick: onToggleFav,
  });
  star.textContent = isFav ? "★" : "☆";

  const top = el("div", { className: "card__top" }, [badge, titleWrap, star]);

  const body = el("div", { className: "card__body", text: item.description || "—" });

  const tags = el(
    "div",
    { className: "card__tags" },
    (item.tags || []).slice(0, 8).map((t) => el("span", { className: "tag", text: t })),
  );

  const openBtn = el("a", { className: "btn", href: item.url, target: "_blank", rel: "noreferrer" }, [
    el("span", { text: "打开" }),
    el("span", { "aria-hidden": "true", text: "↗" }),
  ]);

  const copyBtn = el("button", {
    className: "btn btn--ghost",
    type: "button",
    title: "复制链接",
    onClick: async () => {
      try {
        await navigator.clipboard.writeText(item.url);
        copyBtn.textContent = "已复制";
        setTimeout(() => (copyBtn.textContent = "复制"), 900);
      } catch {
        copyBtn.textContent = "失败";
        setTimeout(() => (copyBtn.textContent = "复制"), 900);
      }
    },
  });
  copyBtn.textContent = "复制";

  const actions = el("div", { className: "card__actions" }, [
    el("span", { className: "category", text: item.category }),
    el("div", {}, [openBtn, copyBtn]),
  ]);

  return el("article", { className: "card" }, [top, body, tags, actions]);
}

function computeScore(item, qTokens) {
  if (qTokens.length === 0) return 1;
  const hay = normalizeText([item.name, item.category, item.description, ...(item.tags || [])].join(" "));
  let score = 0;
  for (const t of qTokens) {
    if (!t) continue;
    if (hay.includes(t)) score += 1;
  }
  return score;
}

function render({ links, favorites, q, selectedCategory, favOnly }) {
  const cardsEl = document.getElementById("cards");
  const emptyEl = document.getElementById("emptyState");
  const metaEl = document.getElementById("metaLine");
  cardsEl.replaceChildren();

  const qTokens = uniq(normalizeText(q).split(/\s+/).filter(Boolean));
  const filtered = links
    .filter((x) => (selectedCategory === "全部" ? true : x.category === selectedCategory))
    .filter((x) => (favOnly ? favorites.has(x.id) : true))
    .map((x) => ({ item: x, score: computeScore(x, qTokens) }))
    .filter((x) => x.score > 0)
    .sort((a, b) => b.score - a.score || a.item.name.localeCompare(b.item.name, "zh-Hans-CN"));

  metaEl.textContent = `共 ${links.length} 项 · 当前显示 ${filtered.length} 项`;

  if (filtered.length === 0) {
    emptyEl.hidden = false;
    return;
  }
  emptyEl.hidden = true;

  const frag = document.createDocumentFragment();
  for (const { item } of filtered) {
    const card = buildCard({
      item,
      isFav: favorites.has(item.id),
      onToggleFav: () => {
        if (favorites.has(item.id)) favorites.delete(item.id);
        else favorites.add(item.id);
        saveJSON(STORAGE_KEYS.favorites, Array.from(favorites));
        render({ links, favorites, q, selectedCategory, favOnly });
      },
    });
    frag.append(card);
  }
  cardsEl.append(frag);
}

function renderChips({ categories, selectedCategory, onSelect }) {
  const chipWrap = document.getElementById("categoryChips");
  chipWrap.replaceChildren();
  for (const c of categories) {
    chipWrap.append(
      createChip({
        label: c,
        pressed: c === selectedCategory,
        onClick: () => onSelect(c),
      }),
    );
  }
}

function initShortcuts({ focusSearch, clearSearch }) {
  window.addEventListener("keydown", (e) => {
    if (e.key === "/" && !e.ctrlKey && !e.metaKey && !e.altKey) {
      const active = document.activeElement;
      const isTyping =
        active && (active.tagName === "INPUT" || active.tagName === "TEXTAREA" || active.getAttribute("contenteditable"));
      if (!isTyping) {
        e.preventDefault();
        focusSearch();
      }
    }
    if (e.key === "Escape") clearSearch();
  });
}

async function main() {
  const qEl = document.getElementById("q");
  const clearBtn = document.getElementById("clearBtn");
  const themeBtn = document.getElementById("themeBtn");
  const favOnlyBtn = document.getElementById("favOnlyBtn");

  const favorites = new Set(loadJSON(STORAGE_KEYS.favorites, []).filter((x) => typeof x === "string"));
  const savedTheme = loadJSON(STORAGE_KEYS.theme, null);
  const initialTheme = savedTheme === "dark" || savedTheme === "light" ? savedTheme : getSystemTheme();
  applyTheme(initialTheme);
  themeBtn.setAttribute("aria-pressed", initialTheme === "dark" ? "true" : "false");

  let links = [];
  try {
    links = await loadLinks();
  } catch (e) {
    document.getElementById("metaLine").textContent = `加载失败：${String(e?.message || e)}`;
    return;
  }

  const categories = ["全部", ...uniq(links.map((x) => x.category)).sort((a, b) => a.localeCompare(b, "zh-Hans-CN"))];

  let q = "";
  let selectedCategory = "全部";
  let favOnly = false;

  const updateClearBtn = () => {
    const hasQuery = q.trim().length > 0;
    clearBtn.hidden = !hasQuery;
  };

  const selectCategory = (c) => {
    selectedCategory = c;
    renderChips({ categories, selectedCategory, onSelect: selectCategory });
    render({ links, favorites, q, selectedCategory, favOnly });
  };

  const focusSearch = () => qEl.focus();
  const clearSearch = () => {
    q = "";
    qEl.value = "";
    updateClearBtn();
    render({ links, favorites, q, selectedCategory, favOnly });
  };

  initShortcuts({ focusSearch, clearSearch });

  renderChips({
    categories,
    selectedCategory,
    onSelect: selectCategory,
  });

  render({ links, favorites, q, selectedCategory, favOnly });
  updateClearBtn();

  qEl.addEventListener("input", () => {
    q = qEl.value;
    updateClearBtn();
    render({ links, favorites, q, selectedCategory, favOnly });
  });

  clearBtn.addEventListener("click", clearSearch);

  favOnlyBtn.addEventListener("click", () => {
    favOnly = !favOnly;
    favOnlyBtn.setAttribute("aria-pressed", favOnly ? "true" : "false");
    render({ links, favorites, q, selectedCategory, favOnly });
  });

  themeBtn.addEventListener("click", () => {
    const current = document.documentElement.getAttribute("data-theme") || getSystemTheme();
    const next = current === "dark" ? "light" : "dark";
    applyTheme(next);
    saveJSON(STORAGE_KEYS.theme, next);
    themeBtn.setAttribute("aria-pressed", next === "dark" ? "true" : "false");
  });
}

main();
