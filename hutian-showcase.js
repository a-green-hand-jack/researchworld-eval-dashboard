export function esc(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export function createSiteSpec(computeFn) {
  let cached = null;
  let cachedKey = null;
  return {
    get(key = "") {
      const normKey = String(key ?? "");
      if (cached !== null && cachedKey === normKey) {
        return cached;
      }
      cachedKey = normKey;
      cached = computeFn();
      return cached;
    },
    invalidate() {
      cached = null;
      cachedKey = null;
    }
  };
}

export function symmetricGridClass(count, prefix = "ht-grid--") {
  const n = Math.max(1, Number(count) || 1);
  if (n === 1) return `${prefix}1x1`;
  if (n === 2) return `${prefix}1x2`;
  if (n === 3) return `${prefix}1x3`;
  if (n === 4) return `${prefix}1x4`;
  if (n === 5) return `${prefix}1x5`;
  if (n === 6) return `${prefix}2x3`;
  if (n === 7 || n === 8) return `${prefix}2x4`;
  if (n === 9) return `${prefix}3x3`;
  if (n === 10) return `${prefix}2x5`;
  if (n % 4 === 0) return `${prefix}3x4`;
  if (n % 3 === 0) return `${prefix}4x3`;
  if (n % 2 === 0) return `${prefix}2x4`;
  return `${prefix}3x3`;
}

export async function copyDeepLink(hashOrUrl, buttonEl = null, labels = {}) {
  const raw = String(hashOrUrl || "");
  const fullUrl = raw.startsWith("http://") || raw.startsWith("https://")
    ? raw
    : `${window.location.origin}${window.location.pathname}${raw.startsWith("#") ? raw : `#${raw}`}`;
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(fullUrl);
    }
    if (buttonEl) {
      const prev = buttonEl.textContent;
      buttonEl.textContent = labels.copied || "✓ Copied";
      setTimeout(() => {
        buttonEl.textContent = prev;
      }, 1500);
    }
    return fullUrl;
  } catch (_) {
    return fullUrl;
  }
}

export function createPageToc(options = {}) {
  const hostId = options.hostId || "ht-page-toc";
  const rootId = options.rootId || "app-root";
  const storageKey = options.storageKey || "ht-toc-collapsed";
  const minHeadings = options.minHeadings || 3;
  const selector = options.selector || "section > .sec-head h2, section > .head h2, .run-audit-head b, .dossier-page-sec h3";
  let observer = null;
  let collapsed = false;
  try {
    collapsed = localStorage.getItem(storageKey) === "1";
  } catch (_) {
    collapsed = false;
  }

  function disconnect() {
    if (observer) {
      observer.disconnect();
      observer = null;
    }
  }

  function refresh(lang = "zh") {
    const host = document.getElementById(hostId);
    const root = document.getElementById(rootId);
    if (!host || !root) return;
    disconnect();

    const headings = Array.from(root.querySelectorAll(selector)).filter((el) => {
      const txt = (el.textContent || "").trim();
      return txt.length >= 2 && el.offsetParent !== null;
    });

    if (headings.length < minHeadings) {
      host.hidden = true;
      host.innerHTML = "";
      document.body.classList.remove("has-toc-rail");
      return;
    }

    const zh = lang !== "en";
    const items = headings.map((el, idx) => {
      const sec = el.closest("section, .dossier-page-sec") || el;
      if (!sec.id) sec.id = `ht-sec-${idx + 1}`;
      const raw = el.getAttribute("data-toc-label") || sec.getAttribute("data-toc-label") || el.textContent || "";
      const label = raw.trim().replace(/\s+/g, " ");
      return { id: sec.id, label, target: sec };
    });

    const renderDom = () => {
      if (collapsed) {
        document.body.classList.remove("has-toc-rail");
        host.classList.remove("force-open");
        host.innerHTML = `<button type="button" class="ht-toc-pill" id="ht-toc-open-btn" title="${zh ? "展开本页目录" : "Show page outline"}">☰ ${zh ? `目录 (${items.length})` : `Outline (${items.length})`}</button>`;
        host.querySelector("#ht-toc-open-btn")?.addEventListener("click", () => {
          collapsed = false;
          try { localStorage.setItem(storageKey, "0"); } catch (_) {}
          host.classList.add("force-open");
          renderDom();
        });
        return;
      }

      document.body.classList.add("has-toc-rail");
      host.innerHTML = `
        <div class="ht-toc-card">
          <div class="ht-toc-head">
            <span>☰ ${zh ? "本页目录 · OUTLINE" : "PAGE OUTLINE"}</span>
            <button type="button" class="ht-toc-close" id="ht-toc-hide-btn">${zh ? "收起 ✕" : "Hide ✕"}</button>
          </div>
          <ul class="ht-toc-list">
            ${items.map((it, i) => `<li><a href="#${esc(it.id)}" data-toc-target="${esc(it.id)}" class="${i === 0 ? "active" : ""}">${esc(it.label)}</a></li>`).join("")}
          </ul>
        </div>
      `;
      host.querySelector("#ht-toc-hide-btn")?.addEventListener("click", () => {
        collapsed = true;
        try { localStorage.setItem(storageKey, "1"); } catch (_) {}
        renderDom();
      });
      host.querySelectorAll("[data-toc-target]").forEach((anchor) => {
        anchor.addEventListener("click", (ev) => {
          ev.preventDefault();
          const targetId = anchor.getAttribute("data-toc-target");
          const el = targetId ? document.getElementById(targetId) : null;
          if (el) {
            const top = el.getBoundingClientRect().top + window.scrollY - 74;
            window.scrollTo({ top, behavior: "smooth" });
          }
        });
      });
    };

    host.hidden = false;
    renderDom();

    observer = new IntersectionObserver((entries) => {
      const visible = entries
        .filter((e) => e.isIntersecting)
        .sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
      if (!visible.length) return;
      const activeId = visible[0].target.id;
      host.querySelectorAll("[data-toc-target]").forEach((anchor) => {
        anchor.classList.toggle("active", anchor.getAttribute("data-toc-target") === activeId);
      });
    }, { rootMargin: "-80px 0px -62% 0px", threshold: 0.02 });

    items.forEach((it) => observer.observe(it.target));
  }

  return {
    refresh,
    disconnect,
    isCollapsed() {
      return collapsed;
    },
    setCollapsed(nextVal, lang = "zh") {
      collapsed = Boolean(nextVal);
      try { localStorage.setItem(storageKey, collapsed ? "1" : "0"); } catch (_) {}
      refresh(lang);
    }
  };
}

export function createDossierDrawer(options = {}) {
  const hostId = options.hostId || "task-drawer-host";
  const drawerId = options.drawerId || "task-drawer";
  const scrimId = options.scrimId || "task-drawer-scrim";
  const wideClass = options.wideClass || "wide-dossier-drawer";

  function close() {
    const host = document.getElementById(hostId);
    const drawer = document.getElementById(drawerId);
    if (!host) return;
    host.hidden = true;
    if (drawer) {
      drawer.classList.remove(wideClass);
      drawer.innerHTML = "";
    }
    document.body.style.overflow = "";
  }

  function open(html, afterMount = null) {
    const host = document.getElementById(hostId);
    const drawer = document.getElementById(drawerId);
    const scrim = document.getElementById(scrimId);
    if (!host || !drawer) return;
    drawer.classList.add(wideClass);
    drawer.innerHTML = html;
    host.hidden = false;
    document.body.style.overflow = "hidden";
    drawer.querySelector("#drawer-close-btn")?.addEventListener("click", close);
    drawer.querySelectorAll("[data-copy-dossier]").forEach((btn) => {
      btn.addEventListener("click", () => {
        copyDeepLink(btn.getAttribute("data-copy-dossier") || "", btn);
      });
    });
    drawer.querySelectorAll(".dossier-nav").forEach((link) => {
      link.addEventListener("click", () => close());
    });
    if (scrim && !scrim.dataset.htBound) {
      scrim.dataset.htBound = "1";
      scrim.addEventListener("click", close);
    }
    if (typeof afterMount === "function") {
      afterMount(drawer, close);
    }
  }

  return { open, close };
}

export function createModalController(options = {}) {
  const modalId = options.modalId || "global-modal";
  const fogId = options.fogId || "global-modal-fog";
  const cardId = options.cardId || "global-modal-card";

  function close() {
    const modal = document.getElementById(modalId);
    const card = document.getElementById(cardId);
    if (!modal) return;
    modal.hidden = true;
    if (card) {
      card.innerHTML = "";
      card.style.width = "";
    }
  }

  function open(html, widthCss = "") {
    const modal = document.getElementById(modalId);
    const fog = document.getElementById(fogId);
    const card = document.getElementById(cardId);
    if (!modal || !card) return;
    card.style.width = widthCss || "";
    card.innerHTML = html;
    modal.hidden = false;
    card.querySelectorAll("[data-close-modal-nav], [data-modal-close]").forEach((el) => {
      el.addEventListener("click", close);
    });
    if (fog && !fog.dataset.htBound) {
      fog.dataset.htBound = "1";
      fog.addEventListener("click", close);
    }
  }

  return { open, close };
}

export function renderTldrDisclosure({ label = "TL;DR", summaryHtml = "", detailSummary = "", detailHtml = "", open = false } = {}) {
  const disc = detailHtml
    ? `<details class="ht-disclosure" ${open ? "open" : ""}><summary>${esc(detailSummary || "Details")}</summary><div class="ht-disclosure-body">${detailHtml}</div></details>`
    : "";
  return `
    <div class="ht-tldr">
      <span class="ht-tldr-tag mono">${esc(label)}</span>
      <div class="ht-tldr-body">${summaryHtml}</div>
    </div>
    ${disc}
  `;
}

export function renderSplitPageHeader({ kicker = "", title = "", leadHtml = "", specTitle = "", specBadge = "", specRows = [] } = {}) {
  const rowsHtml = specRows.map((row) => {
    const inner = `<span>${esc(row.label)}</span><b>${esc(row.value)}</b>`;
    if (row.href) {
      const ext = row.external ? ` target="_blank" rel="noopener noreferrer"` : "";
      return `<a class="ht-head-spec-row" href="${esc(row.href)}"${ext}>${inner}</a>`;
    }
    return `<div class="ht-head-spec-row">${inner}</div>`;
  }).join("");
  const specBlock = rowsHtml
    ? `<aside class="ht-head-spec"><div class="ht-head-spec-title"><span>${esc(specTitle)}</span><span>${esc(specBadge)}</span></div>${rowsHtml}</aside>`
    : "";
  return `
    <header class="page-head">
      ${kicker ? `<p class="kicker">${esc(kicker)}</p>` : ""}
      <h1>${esc(title)}</h1>
      ${leadHtml ? `<p class="lead">${leadHtml}</p>` : ""}
      ${specBlock}
    </header>
  `;
}

export function buildProvenanceSealModalHtml({
  seal = "HT",
  subtitle = "HUTIAN REPO-GRAPH WORLD SYSTEM",
  title = "",
  lead = "",
  pillars = [],
  footerNote = "",
  actions = []
} = {}) {
  const boxesHtml = pillars.map((p, idx) => `
    <div class="rt-box">
      <h4>${idx + 1} · ${esc(p.title)}</h4>
      <ul>${(p.items || []).map((item) => `<li>${esc(item)}</li>`).join("")}</ul>
    </div>
  `).join("");
  const actionsHtml = actions.map((a) => `
    <a class="btn ${a.primary ? "primary " : ""}small" href="${esc(a.href)}" data-close-modal-nav="1">${esc(a.label)}</a>
  `).join("");
  return `
    <div style="display:flex;align-items:center;gap:10px;margin-bottom:10px">
      <span class="hutian-seal">${esc(seal)}</span>
      <span class="mono muted" style="font-size:11.5px">${esc(subtitle)}</span>
    </div>
    <h3>${esc(title)}</h3>
    <p class="ol-sub">${esc(lead)}</p>
    <div class="rt-stages">${boxesHtml}</div>
    <div class="way-foot">
      <span class="mono">${esc(footerNote)}</span>
      <div style="display:flex;gap:8px">${actionsHtml}</div>
    </div>
  `;
}

const HuTianShowcase = {
  esc,
  createSiteSpec,
  symmetricGridClass,
  copyDeepLink,
  createPageToc,
  createDossierDrawer,
  createModalController,
  renderTldrDisclosure,
  renderSplitPageHeader,
  buildProvenanceSealModalHtml
};

if (typeof globalThis !== "undefined") {
  globalThis.HuTianShowcase = HuTianShowcase;
}

export default HuTianShowcase;
