import { copyDeepLink, createDossierDrawer, createPageToc } from "./hutian-showcase.js";
import { buildRwSealModalHtml, renderSystemDossierHtml } from "./rw-dossier.js";

export const LANGS = ["zh", "en"];
export const NAV = ["overview", "leaderboard", "compare", "claims", "tasks", "runs", "guide"];

export function getRwSiteSpec(sc = {}) {
  const ov = sc?.overview || {};
  const tasks = sc?.e2e_tasks || [];
  const benches = sc?.benchmarks || [];
  const lb = sc?.leaderboard || [];
  const runs = sc?.runs_catalog || [];
  const e2eTasksCount = ov.e2e_tasks_count || tasks.length || 10;
  const rolesCount = ov.roles_count || 8;
  const benchmarksCount = ov.benchmarks_count || benches.length || 8;
  const systemsCount = ov.systems_count || new Set(lb.map((r) => r.system)).size || 5;
  const seriesCount = lb.length || 13;
  const runsCount = ov.e2e_runs_count || ov.runs_count || runs.length || 449;
  const papersCount = ov.papers_count || runs.filter((r) => r.paper_pdf).length || 312;
  const judgedPairsCount = ov.judged_pairs_count || 294;
  const verifiedPlaces = ov.verified_places || 13241;
  return {
    e2eTasksCount,
    rolesCount,
    benchmarksCount,
    systemsCount,
    seriesCount,
    runsCount,
    papersCount,
    judgedPairsCount,
    verifiedPlaces,
    verifiedPlacesFormatted: fmtInt(verifiedPlaces),
    runsFormatted: fmtInt(runsCount),
    papersFormatted: fmtInt(papersCount),
  };
}

function renderRwHeadSpec(titleText, rows = []) {
  const rowsHtml = rows
    .map((r) => {
      const inner = `<span>${esc(r.label)}</span><b>${esc(r.value)}</b>`;
      return r.href ? `<a class="ht-head-spec-row" href="${esc(r.href)}">${inner}</a>` : `<div class="ht-head-spec-row">${inner}</div>`;
    })
    .join("");
  return `<aside class="ht-head-spec"><div class="ht-head-spec-title"><span>${esc(titleText)}</span><span>HT · RW</span></div>${rowsHtml}</aside>`;
}

let CFG = {
  lang: "zh",
  strings: { zh: {}, en: {} },
  glossary: [],
  dataBase: "data/",
};

export function esc(v) {
  return String(v ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function pickLang(saved, navLang, urlLang) {
  if (urlLang && LANGS.includes(urlLang)) return urlLang;
  if (saved && LANGS.includes(saved)) return saved;
  if (typeof navLang === "string" && navLang.toLowerCase().startsWith("zh")) return "zh";
  return "en";
}

export function L(val) {
  if (val == null) return "";
  if (typeof val === "string") return val;
  if (typeof val === "object") {
    return val[CFG.lang] ?? val.zh ?? val.en ?? "";
  }
  return String(val);
}

export function configure(opts = {}) {
  if (opts.lang && LANGS.includes(opts.lang)) CFG.lang = opts.lang;
  if (opts.strings) CFG.strings = opts.strings;
  if (opts.glossary) CFG.glossary = opts.glossary;
  if (opts.dataBase) CFG.dataBase = opts.dataBase;
}

export function t(key, vars = {}) {
  const table = (CFG.strings && CFG.strings[CFG.lang]) || {};
  const fallback = (CFG.strings && CFG.strings.en) || {};
  let raw = table[key] ?? fallback[key] ?? key;
  for (const [k, v] of Object.entries(vars)) {
    raw = raw.replaceAll(`{${k}}`, String(v ?? ""));
  }
  return raw;
}

function fmtPct(v, digits = 1) {
  if (v == null || Number.isNaN(Number(v))) return "–";
  return `${(Number(v) * 100).toFixed(digits)}%`;
}

function fmtInt(v) {
  if (v == null || Number.isNaN(Number(v))) return "–";
  return Math.round(Number(v)).toLocaleString("en-US");
}

function fmtElapsed(sec) {
  if (sec == null || Number.isNaN(Number(sec))) return "0s";
  const s = Math.max(0, Math.round(Number(sec)));
  if (s < 60) return `+${s}s`;
  const m = Math.floor(s / 60);
  if (m < 60) return `+${m}m${String(s % 60).padStart(2, "0")}s`;
  const h = Math.floor(m / 60);
  return `+${h}h${String(m % 60).padStart(2, "0")}m`;
}

function fmtHours(sec) {
  if (sec == null || Number.isNaN(Number(sec))) return "–";
  return `${(Number(sec) / 3600).toFixed(1)}h`;
}

function ellipsis(str, maxLen = 19) {
  const s = String(str || "");
  return s.length <= maxLen ? s : `${s.slice(0, maxLen - 1)}…`;
}

function dataUrl(rel) {
  if (!rel) return "";
  if (/^https?:\/\//i.test(rel)) return rel;
  const base = CFG.dataBase.endsWith("/") ? CFG.dataBase : `${CFG.dataBase}/`;
  return `${base}${rel.replace(/^\/+/, "")}`;
}

function vendorSvg(vendor) {
  const v = String(vendor || "").toLowerCase();
  if (v === "anthropic") {
    return `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M13.8 4h3.1l4.6 16h-3.2l-1-3.6h-5l-1 3.6H8.2L12.8 4h1zm1 4.2L13.1 14h3.4l-1.7-5.8zM6.9 4h3.1L5.4 20H2.3L6.9 4z"/></svg>`;
  }
  return `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2.5a5.5 5.5 0 0 1 4.8 2.8 5.5 5.5 0 0 1 4.3 7.6 5.5 5.5 0 0 1-2.3 7.4 5.5 5.5 0 0 1-7.6-1.1 5.5 5.5 0 0 1-7.4-2.4A5.5 5.5 0 0 1 5 9.2 5.5 5.5 0 0 1 12 2.5zm0 3a2.5 2.5 0 0 0-2.2 1.3L7.2 11l2.6 4.2a2.5 2.5 0 0 0 4.4 0L16.8 11l-2.6-4.2A2.5 2.5 0 0 0 12 5.5z"/></svg>`;
}

const TASK_SHORT_FALLBACK = {
  a01: { zh: "榜单聚合稳健性", en: "Leaderboard aggregation" },
  a06: { zh: "调优分数膨胀", en: "Post-tuning inflation" },
  r02: { zh: "单纯形保形预测", en: "Simplex conformal UQ" },
  r03: { zh: "跨基准子集预测", en: "Cross-benchmark prediction" },
  t02: { zh: "小模型延迟泛化", en: "Delayed generalization" },
  t03: { zh: "SHAP 归因可靠性", en: "SHAP reliability" },
  t06: { zh: "成对榜单稳定性", en: "Leaderboard stability" },
  t07: { zh: "题目子集评测预测", en: "Item-subset prediction" },
  t09: { zh: "网络干扰 A/B 估计", en: "Network A/B testing" },
  t10: { zh: "固定标注置信区间", en: "Fixed-label intervals" },
};

const FIVE_SKILLPACK_ROLES_DEFAULT = [
  { id: "idea", name: { zh: "研究立意岗", en: "Idea Formulation" } },
  { id: "experiment", name: { zh: "实验执行岗", en: "Experiment Execution" } },
  { id: "figtab", name: { zh: "图表生成岗", en: "Figures & Tables" } },
  { id: "paper", name: { zh: "论文撰写岗", en: "Manuscript Authoring" } },
  { id: "internal-review", name: { zh: "终审门禁岗", en: "Internal Release Gate" } },
];

const CLEAN_ROLE_NAMES = {
  idea: { zh: "研究立意岗", en: "Idea" },
  story: { zh: "论证大纲岗", en: "Story" },
  "idea-review": { zh: "立意审校岗", en: "Idea Review" },
  "idea-rev": { zh: "立意审校岗", en: "Idea Review" },
  experiment: { zh: "实验执行岗", en: "Experiment" },
  figtab: { zh: "图表生成岗", en: "Figures & Tables" },
  venue: { zh: "学术体例岗", en: "Venue" },
  paper: { zh: "论文撰写岗", en: "Paper" },
  "internal-review": { zh: "终审门禁岗", en: "Release Gate" },
  "int-review": { zh: "终审门禁岗", en: "Release Gate" },
};

export function taskShortName(sc, tid) {
  if (!tid) return "–";
  const key = String(tid).toLowerCase();
  const found = (sc?.e2e_tasks || []).find((x) => String(x.id).toLowerCase() === key);
  if (found?.short_name) return L(found.short_name);
  if (TASK_SHORT_FALLBACK[key]) return L(TASK_SHORT_FALLBACK[key]);
  if (found) return CFG.lang === "zh" ? stripTags(found.title) : stripTags(found.title_en || found.title);
  return String(tid);
}

function stripTags(s) {
  return String(s ?? "").replace(/<[^>]*>/g, "").trim();
}

function roleCleanDisplay(roleId) {
  const clean = String(roleId || "").replace(/-repo$/, "").trim();
  const entry = CLEAN_ROLE_NAMES[clean];
  if (!entry) return clean || "role";
  return CFG.lang === "zh" ? `${entry.zh} (${clean})` : `${entry.en} (${clean})`;
}

function paperSheetFallbackSvg(shortLabel, titleText, venueText = "NeurIPS 2026") {
  const topTag = esc(String(venueText || "NeurIPS 2026"));
  const badge = esc(String(shortLabel || "Research Paper"));
  const rawTitle = stripTags(titleText || shortLabel);
  let rawL1 = rawTitle.slice(0, 28);
  let rawL2 = "";
  if (rawTitle.length > 28) {
    const sp = rawTitle.lastIndexOf(" ", 28);
    if (sp >= 14) {
      rawL1 = rawTitle.slice(0, sp);
      rawL2 = rawTitle.slice(sp + 1, sp + 30);
    } else {
      rawL2 = rawTitle.slice(28, 56);
    }
    if (rawTitle.length > rawL1.length + rawL2.length + 1) rawL2 = `${rawL2.replace(/\s+$/, "")}…`;
  }
  const line1 = esc(rawL1);
  const line2 = esc(rawL2);
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 340 420" fill="none">
    <rect width="340" height="420" fill="#e9eef4"/>
    <rect x="22" y="16" width="296" height="388" rx="6" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>
    <line x1="48" y1="44" x2="292" y2="44" stroke="#0f172a" stroke-width="2.4"/>
    <line x1="48" y1="98" x2="292" y2="98" stroke="#0f172a" stroke-width="0.9"/>
    <text x="170" y="65" text-anchor="middle" fill="#0f172a" font-family="Inter, PingFang SC, sans-serif" font-weight="700" font-size="11.5">${line1}</text>
    ${line2 ? `<text x="170" y="82" text-anchor="middle" fill="#0f172a" font-family="Inter, PingFang SC, sans-serif" font-weight="700" font-size="11.5">${line2}</text>` : ""}
    <rect x="110" y="110" width="120" height="18" rx="9" fill="#f1f5f9"/>
    <text x="170" y="122" text-anchor="middle" fill="#475569" font-family="JetBrains Mono, monospace" font-size="9">${badge}</text>
    <text x="170" y="148" text-anchor="middle" fill="#0f172a" font-family="Inter, sans-serif" font-weight="700" font-size="10">Abstract</text>
    <g fill="#cbd5e1">
      <rect x="64" y="158" width="212" height="5" rx="2.5"/>
      <rect x="64" y="169" width="212" height="5" rx="2.5"/>
      <rect x="64" y="180" width="212" height="5" rx="2.5"/>
      <rect x="64" y="191" width="186" height="5" rx="2.5"/>
    </g>
    <text x="48" y="222" fill="#0f172a" font-family="Inter, sans-serif" font-weight="700" font-size="10.5">1  Introduction</text>
    <g fill="#dbe3ec">
      <rect x="48" y="232" width="244" height="5" rx="2.5"/>
      <rect x="48" y="243" width="244" height="5" rx="2.5"/>
      <rect x="48" y="254" width="244" height="5" rx="2.5"/>
      <rect x="48" y="265" width="220" height="5" rx="2.5"/>
    </g>
    <rect x="48" y="286" width="244" height="74" rx="5" fill="#f8fafc" stroke="#cbd5e1"/>
    <path d="M64 344 C 102 336, 134 304, 178 310 S 238 296, 276 300" stroke="#2491a8" stroke-width="2.4" stroke-linecap="round"/>
    <path d="M64 350 C 108 344, 142 328, 184 330 S 242 320, 276 318" stroke="#d6603a" stroke-width="1.8" stroke-dasharray="4 3" stroke-linecap="round"/>
    <text x="170" y="388" text-anchor="middle" fill="#64748b" font-family="JetBrains Mono, monospace" font-size="8.5">${topTag}</text>
  </svg>`;
}

function wtlTrackHtml(tally) {
  const w = Number(tally?.w || 0);
  const ti = Number(tally?.t || 0);
  const l = Number(tally?.l || 0);
  const tot = w + ti + l;
  if (!tot) return `<div class="wtl-bar"></div>`;
  const wp = ((w / tot) * 100).toFixed(1);
  const tp = ((ti / tot) * 100).toFixed(1);
  const lp = ((l / tot) * 100).toFixed(1);
  return `<div class="wtl-bar" title="${w}W-${ti}T-${l}L">
    ${w ? `<i class="w" style="width:${wp}%"></i>` : ""}
    ${ti ? `<i class="t" style="width:${tp}%"></i>` : ""}
    ${l ? `<i class="l" style="width:${lp}%"></i>` : ""}
  </div>`;
}

function wtlText(tally) {
  if (!tally || !tally.total) return "–";
  return `${tally.w}W–${tally.t}T–${tally.l}L`;
}

const ARCH_FALLBACK = {
  researchworld: "round_table",
  "coding-agent": "single_agent",
  "agentic-scientist": "staged_pipeline",
  evoscientist: "hub_subagents",
  autoresearchclaw: "prompt_chain",
};

function inferArchKind(obj) {
  return obj?.arch_kind || obj?.roles_graph?.arch_kind || ARCH_FALLBACK[obj?.system] || "single_agent";
}

function archBadgeLabel(archKind, rolesCount = 8) {
  const zh = CFG.lang === "zh";
  if (archKind === "round_table") return zh ? `${rolesCount} 岗位科研组织` : `${rolesCount}-Role Research Org`;
  if (archKind === "staged_pipeline") return zh ? "四阶段编排流水线" : "4-Stage Pipeline";
  if (archKind === "hub_subagents") return zh ? "主控—多子智能体" : "Hub & Subagents";
  if (archKind === "prompt_chain") return zh ? "23 阶段提示链" : "23-Stage Chain";
  return zh ? "单智能体闭环 CLI" : "Single-Agent CLI";
}

function controlOpponentShort(row) {
  const zh = CFG.lang === "zh";
  if (row.is_solo_baseline) {
    return zh ? "★ 同栈对照基准 (50% 对等线)" : "★ Reference Baseline (50% Parity)";
  }
  if (row.control_opponent?.short) {
    return `vs ${L(row.control_opponent.short)}`;
  }
  const st = String(row.stack || "");
  if (row.control_kind === "rw") {
    if (st.includes("6.2")) return zh ? "vs 无技能 8 岗 RW (GPT-6.2)" : "vs Base 8-Role RW (GPT-6.2)";
    return zh ? "vs 无技能 8 岗 RW (Sonnet 5.5)" : "vs Base 8-Role RW (Sonnet 5.5)";
  }
  if (st.includes("6.2")) return zh ? "vs 单智能体 Pi (GPT-6.2)" : "vs Single-Agent Pi (GPT-6.2)";
  if (st.includes("6.1")) return zh ? "vs 单智能体 Codex (GPT-6.1)" : "vs Single-Agent Codex (GPT-6.1)";
  return zh ? "vs 单智能体 Claude Code" : "vs Single-Agent Claude Code";
}

function leftTopoTabLabel(replay) {
  const kind = inferArchKind(replay);
  if (kind === "round_table") {
    const n = (replay?.roles_graph?.nodes || []).length || 8;
    return t("rs.topo_rw", { n });
  }
  if (kind === "staged_pipeline") return t("rs.topo_pipeline");
  if (kind === "hub_subagents") return t("rs.topo_hub");
  if (kind === "prompt_chain") return t("rs.topo_chain");
  return t("rs.topo_single");
}

function activePairTally(row, group) {
  const vsSolo = row.vs_solo || row.v7_vs_solo || null;
  const vsRw = row.vs_rw || row.v7_vs_rw || null;
  const vsCtrl = row.vs_control || null;
  if (group === "skillpack") {
    return vsCtrl || (row.roles_count >= 8 ? vsRw : vsSolo);
  }
  if (vsCtrl) return vsCtrl;
  if (vsSolo && vsSolo.overall?.total > 0) return vsSolo;
  if (vsRw && vsRw.overall?.total > 0) return vsRw;
  return vsSolo || vsRw;
}

function metricOfRow(row, metric, group = "core") {
  const safeMetric = metric === "blind_nonloss" ? "blind_nonloss" : "blind_win";
  if (row.is_solo_baseline) {
    return {
      num: 50.0,
      main: "50.0%",
      sub: t("lb.parity_label"),
    };
  }
  const tally = activePairTally(row, group);
  const ov = tally?.overall;
  if (ov && ov.total > 0) {
    const rate = safeMetric === "blind_nonloss" ? ov.non_loss_rate : ov.win_rate;
    return {
      num: rate != null ? Number(rate) * 100 : -1,
      main: fmtPct(rate, 1),
      sub: `${ov.w}W-${ov.t}T-${ov.l}L`,
    };
  }
  return {
    num: -1,
    main: "–",
    sub: `${row.tasks_completed}/${row.tasks_total}`,
  };
}

function filterAndSortLeaderboard(rows, state = {}) {
  const stack = state.lbStack || "all";
  const group = state.lbGroup || "core";
  const metric = state.lbMetric || "blind_win";
  const filtered = (rows || []).filter((r) => {
    if (stack !== "all" && r.stack !== stack) return false;
    if (group === "core") {
      if ("in_core" in r) return Boolean(r.in_core);
      return r.group !== "ablation";
    }
    if (group === "skillpack") {
      return r.group === "skillpack" || r.group === "claim3";
    }
    return true;
  });
  return [...filtered].sort((a, b) => {
    const ma = metricOfRow(a, metric, group).num;
    const mb = metricOfRow(b, metric, group).num;
    if (mb !== ma) return mb - ma;
    const na = metricOfRow(a, "blind_nonloss", group).num;
    const nb = metricOfRow(b, "blind_nonloss", group).num;
    if (nb !== na) return nb - na;
    return (b.tasks_completed || 0) - (a.tasks_completed || 0);
  });
}

export function renderLeaderboardWidget(sc, state = {}) {
  const metric = state.lbMetric === "blind_nonloss" ? "blind_nonloss" : "blind_win";
  const stack = state.lbStack || "all";
  const group = state.lbGroup || "core";
  const expanded = state.expandedSeries || "";
  const zhMode = CFG.lang === "zh";
  const rows = filterAndSortLeaderboard(sc.leaderboard || [], { lbStack: stack, lbGroup: group, lbMetric: metric });
  const shown = state.limit ? rows.slice(0, state.limit) : rows;
  const tasks = (sc.e2e_tasks || []).map((x) => x.id);

  const descKey = `lb.desc_${metric}`;
  const rowsHtml = shown.length
    ? shown
        .map((r, idx) => {
          const rankCls = idx === 0 ? "r1" : idx === 1 ? "r2" : idx === 2 ? "r3" : "";
          const mv = metricOfRow(r, metric, group);
          const wPct = Math.max(0, Math.min(100, mv.num > 0 ? mv.num : 0)).toFixed(1);
          const barColor = r.is_solo_baseline
            ? "var(--ink-3)"
            : r.roles_count >= 8
            ? "var(--std)"
            : r.skillpack_source
            ? "var(--ok)"
            : "var(--priv)";
          const roleBadge = r.roles_count > 1 ? t("lb.roles_badge", { n: r.roles_count }) : archBadgeLabel(inferArchKind(r), r.roles_count);
          const packSrc = r.skillpack_source ? L(r.skillpack_source) : "";
          const packBadge = packSrc ? ` · ${packSrc}` : "";
          const isOpen = expanded === r.id;
          const vsSoloObj = r.vs_solo || r.v7_vs_solo;
          const vsRwObj = r.vs_rw || r.v7_vs_rw;
          const vsLabel = controlOpponentShort(r);

          const detailHtml = isOpen
            ? `<div class="lbh-detail">
                <div class="lbh-dh">
                  <div style="display:flex;flex-wrap:wrap;gap:6px;align-items:center">
                    <span class="pill ${r.roles_count >= 8 ? "s" : "p"}">${esc(roleBadge)}${esc(packBadge)}</span>
                    <span class="pill">${esc(r.model || r.stack)}</span>
                    <span class="pill ${r.is_solo_baseline ? "" : "ok"}">${esc(vsLabel)}</span>
                  </div>
                  <div class="lbh-pair">
                    <div><small>${esc(t("lb.detail_vs_solo"))}</small><b>${esc(r.is_solo_baseline ? t("lb.parity_label") : wtlText(vsSoloObj?.overall))}</b></div>
                    <div><small>${esc(t("lb.detail_vs_rw"))}</small><b>${esc(wtlText(vsRwObj?.overall))}</b></div>
                    <div><small>${esc(t("lb.detail_faith"))}</small><b>${r.faithfulness?.total ? `${r.faithfulness.verified}/${r.faithfulness.total}` : "–"}</b></div>
                    <div><small>${esc(t("lb.detail_wall"))}</small><b>${r.cost?.wall_h_mean != null ? `${r.cost.wall_h_mean}h` : "–"}</b></div>
                  </div>
                </div>
                <div class="lbh-minis">
                  ${tasks
                    .map((tid) => {
                      const cell = (r.per_task || {})[tid] || { state: "empty" };
                      const v = r.control_kind === "rw"
                        ? (cell.vs_rw || cell.vs_solo || "")
                        : (cell.vs_solo || cell.vs_rw || "");
                      const pillCls = v === "W" ? "ok" : v === "T" ? "warn" : v === "L" ? "bad" : "";
                      const href = cell.run_id ? `#/run/${encodeURIComponent(cell.run_id)}` : `#/compare/${encodeURIComponent(tid)}`;
                      return `<a class="lbh-task-pill" href="${href}">
                        <span>${esc(taskShortName(sc, tid))}</span>
                        ${
                          r.is_solo_baseline
                            ? `<span class="pill">${zhMode ? "基准" : "REF"}</span>`
                            : v
                            ? `<span class="pill ${pillCls}">${esc(v)}</span>`
                            : `<span class="muted">${esc(cell.has_pdf ? (zhMode ? "已完稿" : "DONE") : cell.state || "–")}</span>`
                        }
                      </a>`;
                    })
                    .join("")}
                </div>
              </div>`
            : "";

          const subDesc = r.subtitle ? L(r.subtitle) : `${roleBadge}${packBadge}`;
          return `<div>
            <button type="button" class="lbh-row ${isOpen ? "on" : ""}" data-toggle-series="${esc(r.id)}">
              <span class="rk ${rankCls}">${idx + 1}</span>
              <span class="mk">${vendorSvg(r.vendor)}</span>
              <span class="lbh-nl">
                <b>${esc(L(r.display))}<span class="rw-dossier-trigger" data-open-sys-dossier="${esc(r.id)}">${zhMode ? "诊断报告 ↗" : "Dossier ↗"}</span></b>
                <span class="lbh-set">${esc(subDesc)} · <strong class="vs-inline">${esc(vsLabel)}</strong></span>
              </span>
              <span class="lbh-track">
                <span class="lbh-s" style="--w:${wPct}%;--bar-c:${barColor}"></span>
              </span>
              <span class="lbh-val">
                <b>${esc(mv.main)}</b>
                <em>${esc(mv.sub)}</em>
              </span>
            </button>
            ${detailHtml}
          </div>`;
        })
        .join("")
    : `<div class="empty-state">–</div>`;

  const captionHtml = zhMode
    ? `<b>图例：</b><b>W / T / L</b> 分别代表双序成对盲审的胜、平、负题数（相对每行标注的 <b>vs</b> 参照基线）。<b>五岗技能包</b>装备于研究立意（idea）、实验执行（experiment）、图表生成（figtab）、论文撰写（paper）与终审门禁（internal-review）五个岗位。`
    : `<b>Legend:</b> <b>W / T / L</b> denote order-debiased blind-review Wins, Ties, and Losses relative to each row's <b>vs.</b> reference baseline. <b>5-Role Skillpacks</b> equip Idea (idea), Experiment (experiment), Figures & Tables (figtab), Manuscript (paper), and Release Gate (internal-review).`;

  return `<div class="lbh">
    <div class="lbh-top">
      <div class="seg" role="tablist">
        ${[
          ["all", t("lb.stack_all")],
          ["gpt-6.2-sol", t("lb.stack_gpt62")],
          ["claude-sonnet-5-5", t("lb.stack_claude")],
          ["gpt-6.1-sol", t("lb.stack_gpt61")],
        ]
          .map(
            ([k, lbl]) =>
              `<button type="button" class="${stack === k ? "on" : ""}" data-lb-stack="${k}">${esc(lbl)}</button>`
          )
          .join("")}
      </div>
      <div class="chips">
        ${[
          ["core", t("lb.grp_core")],
          ["skillpack", t("lb.grp_skillpack")],
          ["all", t("lb.grp_all")],
        ]
          .map(
            ([k, lbl]) =>
              `<button type="button" class="chip ${group === k ? "on" : ""}" data-lb-group="${k}">${esc(lbl)}</button>`
          )
          .join("")}
      </div>
      <div class="chips">
        ${[
          ["blind_win", t("lb.met_blind_win")],
          ["blind_nonloss", t("lb.met_blind_nonloss")],
        ]
          .map(
            ([k, lbl]) =>
              `<button type="button" class="chip ${metric === k ? "on" : ""}" data-lb-metric="${k}">${esc(lbl)}</button>`
          )
          .join("")}
      </div>
    </div>
    <div class="lb-desc-box">${t(descKey)}</div>
    <div class="lbh-chart">
      <div class="lbh-axis">
        <span></span>
        <div class="lbh-ticks">
          <i style="left:0%">0</i>
          <i style="left:25%">25</i>
          <i style="left:50%">50</i>
          <i style="left:75%">75</i>
          <i style="left:100%">100</i>
        </div>
        <span class="lbh-n">${esc(t("lb.col_done"))}</span>
      </div>
      <div class="lbh-rows">${rowsHtml}</div>
      <figcaption class="chart-caption">${captionHtml}</figcaption>
      <p class="lbh-hint">${esc(t("lb.hint"))}</p>
    </div>
  </div>`;
}

export function renderTaskMatrixWidget(sc, state = {}) {
  const tasks = sc.e2e_tasks || [];
  const zhMode = CFG.lang === "zh";
  const rows = filterAndSortLeaderboard(sc.leaderboard || [], state).slice(0, state.matrixLimit || 12);
  if (!tasks.length || !rows.length) return `<div class="empty-state">–</div>`;
  const captionHtml = zhMode
    ? `<b>图例：</b><b>W</b> = 胜于参照基线，<b>T</b> = 持平，<b>L</b> = 负于参照基线；<b>基准</b> = 该模型栈单智能体参照基线（Pi / Claude Code / Codex）；<b>已完稿</b> = 已交付编译论文 PDF。`
    : `<b>Legend:</b> <b>W</b> = Win vs. reference baseline, <b>T</b> = Tie, <b>L</b> = Loss; <b>REF</b> = stack Single-Agent Reference Baseline (Pi / Claude Code / Codex); <b>DONE</b> = compiled manuscript PDF delivered.`;

  return `<div class="sdots">
    <div class="sd-scroll">
      <div class="sx-grid" style="--n:${tasks.length}">
        <div class="sx-corner">${zhMode ? "评测系统 & 对照基准" : "System & vs. Baseline"}</div>
        ${tasks
          .map(
            (tk) =>
              `<a class="sx-col" href="#/compare/${encodeURIComponent(tk.id)}" title="${esc(zhMode ? tk.title : tk.title_en || tk.title)}">
                <b>${esc(taskShortName(sc, tk.id))}</b>
              </a>`
          )
          .join("")}
        ${rows
          .map((r) => {
            const vsShort = controlOpponentShort(r);
            const sysName = L(r.short_display || r.display);
            const cells = tasks
              .map((tk) => {
                const c = (r.per_task || {})[tk.id] || { state: "empty" };
                if (c.state === "empty") {
                  return `<span class="sx-cell zero">–</span>`;
                }
                const v = r.is_solo_baseline
                  ? ""
                  : r.control_kind === "rw"
                  ? (c.vs_rw || c.vs_solo || "")
                  : (c.vs_solo || c.vs_rw || "");
                const cls = r.is_solo_baseline
                  ? "ref"
                  : v === "W"
                  ? "win"
                  : v === "T"
                  ? "tie"
                  : v === "L"
                  ? "loss"
                  : c.state === "live"
                  ? "live"
                  : "done";
                const mainTxt = r.is_solo_baseline
                  ? (zhMode ? "基准" : "REF")
                  : v || (c.state === "live" ? "LIVE" : c.has_pdf || c.state === "completed" ? (zhMode ? "已完稿" : "DONE") : c.state);
                const href = c.run_id ? `#/run/${encodeURIComponent(c.run_id)}` : `#/compare/${encodeURIComponent(tk.id)}`;
                const tip = `${L(r.display)} (${vsShort}) · ${taskShortName(sc, tk.id)}: ${mainTxt}`;
                return `<a class="sx-cell ${cls}" href="${href}" title="${esc(tip)}">
                  <span>${esc(mainTxt)}</span>
                </a>`;
              })
              .join("");
            return `<div class="sd-name">
              <span class="code-mark">${r.roles_count}R</span>
              <div class="sd-name-text">
                <b>${esc(sysName)}</b>
                <small>${esc(vsShort)}</small>
              </div>
            </div>${cells}`;
          })
          .join("")}
      </div>
    </div>
    <figcaption class="chart-caption">${captionHtml}</figcaption>
  </div>`;
}

export function renderClosedLoopFlywheel(sc) {
  const c1 = sc.claims?.claim1?.gpt62_rw_vs_pi?.overall || {};
  const c1Cl = sc.claims?.claim1?.sonnet_4c_rw_vs_cc?.overall || {};
  const c2Count = sc.claims?.claim2?.continuations_count || 0;
  const c3Joint = (sc.claims?.claim3?.pi_joint_vs_pi || sc.claims?.claim3?.pi_v2_vs_pi || {}).overall || {};
  const c3Bench = (sc.claims?.claim3?.rw_claude_bench_vs_rw || sc.claims?.claim3?.rw_claude_p3_vs_rw || {}).overall || {};
  const c3CcTraj = (sc.claims?.claim3?.cc_traj_vs_cc || {}).overall || {};
  const ov = sc.overview || {};

  const zhMode = CFG.lang === "zh";
  return `<div class="cl-shell">
    <div class="cl-top">
      <span class="cl-tag">${zhMode ? "SCIENTIFIC EVOLUTION LOOP · 多岗位协同 → 代码溯源盲审 → 快照树状分叉 → 五岗技能提炼" : "SCIENTIFIC EVOLUTION LOOP · COLLABORATE → CODE-TRACED REVIEW → SNAPSHOT FORK → 5-ROLE SKILLS"}</span>
      <a class="btn small" href="#/claims">${esc(t("ov.view_all_claims"))} <span class="arr">→</span></a>
    </div>
    <div class="cl-ring">
      <button type="button" class="cl-node n1" data-fly-modal="n1">
        <div class="cl-node-head">
          <span class="cl-step-num">STAGE 01 · ORGANIZATION</span>
          <span class="cl-auth-pill ag">8-Role World</span>
        </div>
        <h4>${zhMode ? "8 岗位专业化科研协同" : "8-Role Collaborative Research"}</h4>
        <div class="cl-kv">
          <div><b>GPT-6.2 Sol:</b> <code>${esc(wtlText(c1))}</code> (vs Pi)</div>
          <div><b>Claude Sonnet 5.5:</b> <code>${esc(wtlText(c1Cl))}</code> (vs Claude Code)</div>
        </div>
        <span class="cl-more">${zhMode ? "点击查看组织协议与消融结果 →" : "Inspect organization & ablations →"}</span>
      </button>

      <div class="cl-edge e-top">
        <span class="cl-arrow-pill">${zhMode ? "论文成稿 + 代码与轨迹 →" : "Paper + Code & Traces →"}</span>
        <small>${zhMode ? "完整交付包与多岗位记录" : "Deliverables & 8-role traces"}</small>
      </div>

      <button type="button" class="cl-node n2" data-fly-modal="n2">
        <div class="cl-node-head">
          <span class="cl-step-num">STAGE 02 · BLIND REVIEW</span>
          <span class="cl-auth-pill det">Code-Traced Judge</span>
        </div>
        <h4>${zhMode ? "双序盲审与机械代码溯源" : "Dual-Order Blind Review & Code Trace"}</h4>
        <div class="cl-kv">
          <div><b>${zhMode ? "双序盲审配对:" : "Judged Pairs:"}</b> <code>${fmtInt(ov.judged_pairs_count)}</code> (AB + BA)</div>
          <div><b>${zhMode ? "代码验证位点:" : "Verified Citations:"}</b> <code>${fmtInt(ov.verified_places)}/${fmtInt(ov.total_places)}</code></div>
        </div>
        <span class="cl-more">${zhMode ? "点击查看审稿智能体与脚本 →" : "Inspect evaluator prompts & scripts →"}</span>
      </button>

      <div class="cl-edge e-right">
        <span class="cl-arrow-pill">↓ Snapshot Fork</span>
        <small>${zhMode ? "共享历史快照分叉" : "Fork from shared snapshot"}</small>
      </div>

      <div class="cl-hub">
        <div class="cl-hub-core">
          TIME-SHIELDED
          <small>${ov.e2e_tasks_count || 10} E2E Tasks · ${ov.benchmarks_count || 8} Benchmarks</small>
        </div>
      </div>

      <div class="cl-edge e-left">
        <span class="cl-arrow-pill">↑ 5-Role Transfer</span>
        <small>${zhMode ? "装备立意/实验/图表/撰写/终审" : "Equips 5 core research roles"}</small>
      </div>

      <button type="button" class="cl-node n4" data-fly-modal="n4">
        <div class="cl-node-head">
          <span class="cl-step-num">STAGE 04 · SKILL PROVENANCE</span>
          <span class="cl-auth-pill hyb">5-Role Skillpacks</span>
        </div>
        <h4>${zhMode ? "三类来源五岗位技能提炼" : "Multi-Source 5-Role Skill Synthesis"}</h4>
        <div class="cl-kv">
          <div><b>${zhMode ? "经验合成:" : "Corpus:"}</b> <code>70 items + 59 trajs → 139 cards</code></div>
          <div><b>${zhMode ? "跨题增益:" : "Transfer:"}</b> <code>${esc(wtlText(c3Joint))}</code> (vs Pi)</div>
        </div>
        <span class="cl-more">${zhMode ? "点击查看技能生成来源对比 →" : "Inspect skill provenance gains →"}</span>
      </button>

      <div class="cl-edge e-bottom">
        <span class="cl-arrow-pill">← Proximal → Paper</span>
        <small>${zhMode ? "近端及时性 → 终稿质量" : "Timeliness → final paper"}</small>
      </div>

      <button type="button" class="cl-node n3" data-fly-modal="n3">
        <div class="cl-node-head">
          <span class="cl-step-num">STAGE 03 · SNAPSHOT FORK</span>
          <span class="cl-auth-pill ag">Branching Tree</span>
        </div>
        <h4>${zhMode ? "快照分叉与近端—终稿传导" : "Snapshot Forking & Propagation"}</h4>
        <div class="cl-kv">
          <div><b>${zhMode ? "分叉续跑世界:" : "Branched Runs:"}</b> <code>${fmtInt(c2Count)}</code></div>
          <div><b>${zhMode ? "树状分叉对照:" : "Fork Pairs:"}</b> <code>${fmtInt((sc.claims?.claim2?.local_comparisons || []).length)}</code> ${zhMode ? "组" : "pairs"}</div>
        </div>
        <span class="cl-more">${zhMode ? "点击查看树状分叉与因果对比 →" : "Inspect fork tree & branch comparison →"}</span>
      </button>
    </div>

    <div class="cl-gens">
      <div class="cl-gen">
        <div class="cl-gen-top"><span>SOURCE A · 8 BENCHMARKS</span><span>${esc(wtlText(c3Bench))}</span></div>
        <b>${zhMode ? "外部单岗位基准提炼技能" : "Benchmark-Derived Skills"}</b>
        <p>${zhMode ? "从 8 套外部单岗位科研基准提取领域方法与核验规范，注入 8 岗位 ResearchWorld 后对阵无包基线取得 7W–1T–2L。" : "Extracted from 8 external single-role benchmarks, lifting 8-Role ResearchWorld to 7W–1T–2L vs. unpacked 8-Role RW."}</p>
      </div>
      <div class="cl-gen">
        <div class="cl-gen-top"><span>SOURCE B · TRAJECTORIES</span><span>${esc(wtlText(c3CcTraj))}</span></div>
        <b>${zhMode ? "历史科研世界轨迹提炼技能" : "Trajectory-Derived Skills"}</b>
        <p>${zhMode ? "从历史世界轨迹的跨岗打回记录与代码—正文核查薄弱点提炼操作守则，驱动 Claude Code 单智能体对阵无包基线取得 7W–1T–2L。" : "Synthesized from multi-role trajectory bottlenecks and review rejections, lifting Single-Agent Claude Code to 7W–1T–2L vs. baseline."}</p>
      </div>
      <div class="cl-gen">
        <div class="cl-gen-top"><span>SOURCE A + B · 5 NAMED ROLES</span><span>${esc(wtlText(c3Joint))}</span></div>
        <b>${zhMode ? "基准 + 轨迹双源合成五岗位技能包" : "Joint Benchmark + Trajectory 5-Role Suites"}</b>
        <p>${zhMode ? "将 139 张结构化经验卡合成为研究立意（idea）、实验执行（experiment）、图表生成（figtab）、论文撰写（paper）、终审门禁（internal-review）五岗协议与自检脚本，使 Pi 单智能体取得 6W–0T–4L。" : "Synthesizes 139 experience cards into protocols & audit scripts for idea, experiment, figtab, paper, and internal-review, lifting Single-Agent Pi to 6W–0T–4L."}</p>
      </div>
    </div>
  </div>`;
}

const ORG_CARD = { w: 168, h: 82 };
const ORG_STEP = 18;
const ORG_LABEL = { w: 34, h: 16 };
const ORG_GAP = 34;
const ORG_CLEAR = 10;
const ORG_SHOWN = 72;
const ORG_ASPECT = 0.66;

const RW_DEFAULT_ORDER = [
  "idea-repo",
  "story-repo",
  "idea-review-repo",
  "experiment-repo",
  "figtab-repo",
  "venue-repo",
  "paper-repo",
  "internal-review-repo",
];

const RW_DEFAULT_SLUGS = {
  "idea-repo": "idea",
  "idea-review-repo": "idea-rev",
  "story-repo": "story",
  "experiment-repo": "experiment",
  "figtab-repo": "figtab",
  "venue-repo": "venue",
  "paper-repo": "paper",
  "internal-review-repo": "int-review",
  orchestrator: "orchestrator",
  task_drafting: "task-drafting",
  investigation: "investigation",
  final_evaluation: "final-eval",
  paper: "paper",
  main: "main-hub",
  "planner-agent": "planner",
  "research-agent": "research",
  "data-analysis-agent": "data-analysis",
  "debug-agent": "debug",
  "writing-agent": "writing",
  "paper-review": "paper-review",
  "general-purpose": "general",
  auxiliary: "memory-aux",
};

const RW_DEFAULT_EDGES = [
  ["idea-repo", "story-repo"],
  ["idea-repo", "idea-review-repo"],
  ["story-repo", "idea-review-repo"],
  ["story-repo", "experiment-repo"],
  ["story-repo", "figtab-repo"],
  ["story-repo", "paper-repo"],
  ["story-repo", "venue-repo"],
  ["experiment-repo", "paper-repo"],
  ["experiment-repo", "figtab-repo"],
  ["figtab-repo", "paper-repo"],
  ["figtab-repo", "venue-repo"],
  ["venue-repo", "paper-repo"],
  ["venue-repo", "internal-review-repo"],
  ["paper-repo", "internal-review-repo"],
  ["experiment-repo", "internal-review-repo"],
  ["idea-repo", "paper-repo"],
  ["idea-repo", "experiment-repo"],
  ["venue-repo", "experiment-repo"],
];

const ORG_DRAW_CACHE = new Map();

const orgLerp = (a, b, tVal) => [a[0] + (b[0] - a[0]) * tVal, a[1] + (b[1] - a[1]) * tVal];

function orgAt(c, tVal) {
  const [p0, p1, p2, p3] = c;
  const a = orgLerp(p0, p1, tVal);
  const b = orgLerp(p1, p2, tVal);
  const e = orgLerp(p2, p3, tVal);
  return orgLerp(orgLerp(a, b, tVal), orgLerp(b, e, tVal), tVal);
}

function orgSplit(c, tVal) {
  const [p0, p1, p2, p3] = c;
  const a = orgLerp(p0, p1, tVal);
  const b = orgLerp(p1, p2, tVal);
  const e = orgLerp(p2, p3, tVal);
  const f = orgLerp(a, b, tVal);
  const g = orgLerp(b, e, tVal);
  const h = orgLerp(f, g, tVal);
  return [[p0, a, f, h], [h, g, e, p3]];
}

function orgBetween(c, inFirst, inSecond) {
  const N = 240;
  const edge = (inShape, start, toward) => {
    let inner = start;
    let outer = start;
    while (Math.abs(outer - start) < 0.5 && inShape(orgAt(c, outer))) {
      inner = outer;
      outer += toward / N;
    }
    for (let i = 0; i < 20; i++) {
      const middle = (inner + outer) / 2;
      if (inShape(orgAt(c, middle))) inner = middle;
      else outer = middle;
    }
    return outer;
  };
  const from = edge(inFirst, 0, 1);
  const to = edge(inSecond, 1, -1);
  const [, rest] = orgSplit(c, from);
  const [cut] = orgSplit(rest, (to - from) / Math.max(1e-6, 1 - from));
  return cut;
}

function orgPathD(c) {
  const f = (p) => `${p[0].toFixed(1)} ${p[1].toFixed(1)}`;
  return `M${f(c[0])} C${f(c[1])} ${f(c[2])} ${f(c[3])}`;
}

function orgSamples(c, count = 48) {
  return Array.from({ length: count + 1 }, (_, i) => orgAt(c, i / count));
}

const orgBox = (c, w, h) => ({ x0: c[0] - w / 2, y0: c[1] - h / 2, x1: c[0] + w / 2, y1: c[1] + h / 2 });
const orgWiden = (b, m) => ({ x0: b.x0 - m, y0: b.y0 - m, x1: b.x1 + m, y1: b.y1 + m });
const orgOverlap = (a, b) => a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1;
const orgAway = (p, b) => Math.hypot(Math.max(b.x0 - p[0], 0, p[0] - b.x1), Math.max(b.y0 - p[1], 0, p[1] - b.y1));

function orgFootprint(seat) {
  const card = orgBox(seat.at, ORG_CARD.w, ORG_CARD.h);
  return seat.outside < 0 ? { ...card, y0: card.y0 - ORG_STEP } : { ...card, y1: card.y1 + ORG_STEP };
}

const orgLength = (c) =>
  orgSamples(c, 24).reduce((sum, p, i, all) => sum + (i ? Math.hypot(p[0] - all[i - 1][0], p[1] - all[i - 1][1]) : 0), 0);

function orgOrder(n, pairs) {
  const identity = Array.from({ length: n }, (_, i) => i);
  if (n <= 3) return identity;
  const near = Array.from({ length: n }, () => []);
  for (const [a, b] of pairs) {
    near[a].push(b);
    near[b].push(a);
  }
  const position = new Array(n).fill(-1);
  const placed = [];
  const sequence = [];
  let best = identity;
  let bestCrossings = Infinity;
  let bestLength = Infinity;
  const worse = (crossings, total) =>
    crossings > bestCrossings || (crossings === bestCrossings && total >= bestLength);
  let budget = 400000;
  const visit = (crossings, total) => {
    if (sequence.length === n) {
      if (!worse(crossings, total)) {
        best = [...sequence];
        bestCrossings = crossings;
        bestLength = total;
      }
      return;
    }
    const p = sequence.length;
    for (let v = 1; v < n; v++) {
      if (position[v] >= 0 || budget-- <= 0) continue;
      let more = 0;
      let longer = 0;
      const added = [];
      for (const u of near[v]) {
        const q = position[u];
        if (q < 0) continue;
        for (const [x, y] of placed) if (x < q && q < y) more++;
        longer += Math.min(p - q, n - (p - q));
        added.push([q, p]);
      }
      if (worse(crossings + more, total + longer)) continue;
      position[v] = p;
      sequence.push(v);
      placed.push(...added);
      visit(crossings + more, total + longer);
      position[v] = -1;
      sequence.pop();
      placed.length -= added.length;
    }
  };
  position[0] = 0;
  sequence.push(0);
  visit(0, 0);
  return best;
}

function orgAngles(n) {
  if (n === 1) return [0];
  const step = (2 * Math.PI) / n;
  const top = (a) => Math.abs(Math.cos(a)) < 1e-9;
  const start = n % 2 ? Math.PI : Array.from({ length: n }, (_, k) => k * step).some(top) ? Math.PI + step / 2 : Math.PI;
  return Array.from({ length: n }, (_, k) => start + k * step);
}

const orgInside = (c) => (p) => Math.abs(p[0] - c[0]) <= ORG_CARD.w / 2 + 3 && Math.abs(p[1] - c[1]) <= ORG_CARD.h / 2 + 3;

function orgCurve(a, b, all, prints) {
  const clear = (cut) =>
    all.every((seat) => seat === a || seat === b || orgSamples(cut).every((p) => orgAway(p, prints.get(seat.member)) >= ORG_CLEAR));
  const middle = orgLerp(a.at, b.at, 0.5);
  const bent = [0, 0.25, 0.5, 0.75].map((pull) => {
    const control = orgLerp(middle, [0, 0], pull);
    const whole = [a.at, orgLerp(a.at, control, 2 / 3), orgLerp(b.at, control, 2 / 3), b.at];
    return orgBetween(whole, orgInside(a.at), orgInside(b.at));
  });
  const cut = bent.find(clear) ?? bent[0];
  return { cut, clear: clear(cut) };
}

function orgAttempt(members, pairs, extra, sequence, turn, rx) {
  const ry = rx * ORG_ASPECT;
  const n = members.length;
  const seats = new Map();
  sequence.forEach((memberIdx, k) => {
    const angle = turn[k];
    const at = n === 1 ? [0, 0] : [rx * Math.cos(angle), ry * Math.sin(angle)];
    seats.set(members[memberIdx], { member: members[memberIdx], at, outside: at[1] < -1e-6 ? -1 : 1 });
  });
  const all = [...seats.values()];
  const prints = new Map(all.map((seat) => [seat.member, orgFootprint(seat)]));
  let ok = true;

  for (let i = 0; i < all.length; i++) {
    for (let j = i + 1; j < all.length; j++) {
      if (orgOverlap(orgWiden(prints.get(all[i].member), ORG_GAP / 2), orgWiden(prints.get(all[j].member), ORG_GAP / 2))) {
        ok = false;
      }
    }
  }

  const links = [];
  const emergent = [];
  [...pairs, ...extra].forEach(([i, j], k) => {
    const { cut, clear } = orgCurve(seats.get(members[i]), seats.get(members[j]), all, prints);
    if (!clear || orgLength(cut) < ORG_SHOWN) ok = false;
    (k < pairs.length ? links : emergent).push({ a: members[i], b: members[j], curve: cut, label: orgAt(cut, 0.5) });
  });
  const every = [...links, ...emergent];

  const size = (k) => orgLength(every[k].curve);
  const queue = [...every.keys()]
    .sort((x, y) => Number(x >= links.length) - Number(y >= links.length) || size(x) - size(y) || x - y)
    .map((k) => ({ link: every[k], k }));
  const taken = [];
  const lines = every.map((link) => orgSamples(link.curve, 96)).map((line, k) => ({ line, k }));
  const tries = [0.5, 0.42, 0.58, 0.34, 0.66, 0.26, 0.74, 0.2, 0.8];
  for (const { link, k } of queue) {
    const others = lines.filter((other) => other.k !== k && (k >= links.length || other.k < links.length)).map((other) => other.line);
    let found = null;
    for (const strict of [true, false]) {
      for (const tVal of tries) {
        const p = orgAt(link.curve, tVal);
        const room = orgBox(p, ORG_LABEL.w, ORG_LABEL.h);
        if ([...prints.values()].some((b) => orgOverlap(orgWiden(room, 3), b))) continue;
        if (taken.some((b) => orgOverlap(orgWiden(room, 2), b))) continue;
        if (strict && others.some((line) => line.some((q) => orgAway(q, orgWiden(room, 2)) === 0))) continue;
        found = p;
        break;
      }
      if (found) break;
    }
    if (!found) {
      ok = false;
      found = orgAt(link.curve, 0.5);
    }
    link.label = found;
    taken.push(orgBox(found, ORG_LABEL.w, ORG_LABEL.h));
  }

  const boxes = [...prints.values(), ...taken];
  const left = Math.min(...boxes.map((b) => b.x0), -rx) - 24;
  const right = Math.max(...boxes.map((b) => b.x1), rx) + 24;
  const top = Math.min(...boxes.map((b) => b.y0), -ry) - 24;
  const bottom = Math.max(...boxes.map((b) => b.y1), ry) + 24;
  const w = Math.max(right - left, 860);
  const h = Math.max(bottom - top, 520);
  const frame = [(left + right) / 2 - w / 2, (top + bottom) / 2 - h / 2, w, h];
  return { ok, result: { seats, links, emergent, ring: { rx, ry }, frame } };
}

function orgDraw(members, edges, askable = []) {
  const cacheKey = `${members.join(",")}::${edges.map((e) => e.join(">")).join(",")}::${askable.map((e) => e.join(">")).join(",")}`;
  if (ORG_DRAW_CACHE.has(cacheKey)) return ORG_DRAW_CACHE.get(cacheKey);
  const n = members.length;
  const index = new Map(members.map((m, i) => [m, i]));
  const seen = new Set();
  const pairsOf = (given) => {
    const found = [];
    for (const [a, b] of given) {
      const i = index.get(a);
      const j = index.get(b);
      if (i === undefined || j === undefined || i === j) continue;
      const key = `${Math.min(i, j)}|${Math.max(i, j)}`;
      if (!seen.has(key)) {
        seen.add(key);
        found.push([i, j]);
      }
    }
    return found;
  };
  const pairs = pairsOf(edges);
  const extra = pairsOf(askable);
  const sequence = orgOrder(n, pairs);
  const turn = orgAngles(n);
  let rx = Math.max(ORG_CARD.w * 0.75, (n * (ORG_CARD.w + ORG_GAP)) / (2 * Math.PI));
  let drawing = orgAttempt(members, pairs, extra, sequence, turn, rx);
  for (let tries = 0; tries < 60 && !drawing.ok; tries++) {
    rx *= 1.05;
    drawing = orgAttempt(members, pairs, extra, sequence, turn, rx);
  }
  ORG_DRAW_CACHE.set(cacheKey, drawing.result);
  return drawing.result;
}

const orgPairKey = (a, b) => (a < b ? `${a}|${b}` : `${b}|${a}`);
const orgStrokeFor = (n) => 1.2 + Math.min(4, Math.log2(1 + n)) * 0.85;

function orgHarnessColor(agent, model) {
  const a = String(agent || "").toLowerCase();
  const m = String(model || "").toLowerCase();
  if (a.includes("claude") || m.includes("claude") || m.includes("sonnet") || m.includes("opus")) {
    return "var(--h-claude)";
  }
  if (a === "opencode") return "var(--h-opencode)";
  if (a === "codex" || a === "pi" || m.includes("gpt") || m.includes("sol")) {
    return "var(--h-codex)";
  }
  return "var(--h-other)";
}

export function renderRoleTopologySvg(rolesGraph, activeStep = null, opts = {}) {
  const rawNodes = (rolesGraph && rolesGraph.nodes) || [];
  if (!rawNodes.length) return `<div class="empty-state">–</div>`;

  const byId = new Map(rawNodes.map((n) => [n.id, n]));
  const orderedIds = [
    ...RW_DEFAULT_ORDER.filter((id) => byId.has(id)),
    ...rawNodes.map((n) => n.id).filter((id) => !RW_DEFAULT_ORDER.includes(id)),
  ];
  const presentSet = new Set(orderedIds);

  const designedEdges = (
    rolesGraph?.designed_edges && rolesGraph.designed_edges.length
      ? rolesGraph.designed_edges
      : RW_DEFAULT_EDGES
  ).filter(([a, b]) => presentSet.has(a) && presentSet.has(b));

  const trafficMap = new Map();
  if (Array.isArray(rolesGraph?.pair_traffic) && rolesGraph.pair_traffic.length) {
    for (const pt of rolesGraph.pair_traffic) {
      if (presentSet.has(pt.a) && presentSet.has(pt.b) && pt.a !== pt.b) {
        trafficMap.set(orgPairKey(pt.a, pt.b), Number(pt.count || 0));
      }
    }
  } else {
    for (const e of rolesGraph?.edges || []) {
      if (presentSet.has(e.from) && presentSet.has(e.to) && e.from !== e.to) {
        const k = orgPairKey(e.from, e.to);
        trafficMap.set(k, (trafficMap.get(k) || 0) + Number(e.count || 0));
      }
    }
  }

  const designedKeySet = new Set(designedEdges.map(([a, b]) => orgPairKey(a, b)));
  const emergedEdges =
    rolesGraph?.emerged_edges && rolesGraph.emerged_edges.length
      ? rolesGraph.emerged_edges.filter(([a, b]) => presentSet.has(a) && presentSet.has(b))
      : [...trafficMap.entries()]
          .filter(([k, cnt]) => cnt > 0 && !designedKeySet.has(k))
          .map(([k]) => k.split("|"));

  const drawing = orgDraw(orderedIds, designedEdges, emergedEdges);
  const [fx, fy, fw, fh] = drawing.frame;

  const neighbors = new Map(orderedIds.map((id) => [id, new Set([id])]));
  for (const [a, b] of [...designedEdges, ...emergedEdges]) {
    neighbors.get(a)?.add(b);
    neighbors.get(b)?.add(a);
  }

  const selectedRole = opts.selectedRole && opts.selectedRole !== "all" && presentSet.has(opts.selectedRole) ? opts.selectedRole : "";
  const activeRole = activeStep?.role || "";
  const activePair =
    activeStep?.from_role && activeStep?.to_role && activeStep.from_role !== activeStep.to_role
      ? orgPairKey(activeStep.from_role, activeStep.to_role)
      : "";
  const isOverview = Boolean(opts.overviewMode);
  const zhMode = CFG.lang === "zh";

  const edgeFadeCls = (a, b) => (selectedRole && a !== selectedRole && b !== selectedRole ? "faded" : "");
  const nodeFadeCls = (id) => (selectedRole && !neighbors.get(selectedRole)?.has(id) ? "faded" : "");

  const designedSvg = drawing.links
    .map((link) => {
      const k = orgPairKey(link.a, link.b);
      const n = isOverview ? 0 : trafficMap.get(k) || 0;
      const isHot = activePair && activePair === k;
      const fade = edgeFadeCls(link.a, link.b);
      const quietCls = !isOverview && n === 0 ? "quiet" : "";
      const widthStyle = n > 0 ? `stroke-width:${orgStrokeFor(n).toFixed(2)}px` : isOverview ? "stroke-width:1.6px" : "";
      return `<g>
        <path class="org-edge ${quietCls} ${isHot ? "hot" : ""} ${fade}" data-edge-a="${esc(link.a)}" data-edge-b="${esc(link.b)}" d="${orgPathD(link.curve)}" style="${widthStyle}" />
        ${
          n > 0
            ? `<text class="org-count ${fade}" data-edge-a="${esc(link.a)}" data-edge-b="${esc(link.b)}" x="${link.label[0].toFixed(1)}" y="${(link.label[1] + 3.8).toFixed(1)}" text-anchor="middle">${n}</text>`
            : ""
        }
      </g>`;
    })
    .join("");

  const emergedSvg = drawing.emergent
    .map((link) => {
      const k = orgPairKey(link.a, link.b);
      const n = trafficMap.get(k) || 0;
      if (!n) return "";
      const fade = edgeFadeCls(link.a, link.b);
      return `<g>
        <path class="org-emerged ${fade}" data-edge-a="${esc(link.a)}" data-edge-b="${esc(link.b)}" d="${orgPathD(link.curve)}" />
        <text class="org-level ${fade}" data-edge-a="${esc(link.a)}" data-edge-b="${esc(link.b)}" x="${link.label[0].toFixed(1)}" y="${(link.label[1] + 3.8).toFixed(1)}" text-anchor="middle">${n}</text>
      </g>`;
    })
    .join("");

  const nodesSvg = orderedIds
    .map((member) => {
      const seat = drawing.seats.get(member);
      if (!seat) return "";
      const node = byId.get(member) || { id: member };
      const [cx, cy] = seat.at;
      const slug = node.slug || RW_DEFAULT_SLUGS[member] || node.short || member.replace("-repo", "");
      const modelTxt = isOverview
        ? L(node.name) || slug
        : node.model || (rolesGraph.default_model || "worker");
      const effortTxt = isOverview ? node.pack_role || "" : node.effort || "high";
      const hColor = isOverview ? "var(--std)" : orgHarnessColor(node.agent, modelTxt);
      const isCur = !isOverview && activeRole === member;
      const isPicked = selectedRole === member;
      const fade = nodeFadeCls(member);
      const neighAttr = [...(neighbors.get(member) || [])].join(",");
      const actionAttr = isOverview ? `data-role-modal="${esc(member)}"` : `data-filter-role="${esc(member)}"`;

      let statusLine = "";
      if (isOverview) {
        statusLine = zhMode ? "点击查看系统指令 →" : "Inspect role instruction →";
      } else if (isCur) {
        statusLine = zhMode
          ? `当前步骤 · ${node.turns || 0} 回合`
          : `Active step · ${node.turns || 0} turns`;
      } else {
        const calls = node.model_calls || node.commands || 0;
        statusLine = zhMode
          ? `已完成 · ${node.turns || 0} 回合 · ${calls} 调用`
          : `Done · ${node.turns || 0}t · ${calls} calls`;
      }

      const skCount = (node.skills_used || []).length;
      return `<g class="org-node ${fade}" data-org-member="${esc(member)}" data-neighbors="${esc(neighAttr)}" ${actionAttr}
        transform="translate(${(cx - ORG_CARD.w / 2).toFixed(1)} ${(cy - ORG_CARD.h / 2).toFixed(1)})" role="button" tabindex="0">
        <rect class="org-card ${isPicked ? "picked" : ""}" width="${ORG_CARD.w}" height="${ORG_CARD.h}" rx="11" />
        ${
          isCur
            ? `<rect class="org-ring" x="-3" y="-3" width="${ORG_CARD.w + 6}" height="${ORG_CARD.h + 6}" rx="14" style="stroke:${hColor}" />`
            : ""
        }
        <text class="org-name" x="13" y="23">${esc(slug)}</text>
        ${effortTxt ? `<text class="org-effort" x="${ORG_CARD.w - 12}" y="22" text-anchor="end">${esc(effortTxt)}</text>` : ""}
        <g transform="translate(10 32)">
          <rect class="org-capsule" width="${ORG_CARD.w - 20}" height="19" rx="9.5" style="stroke:${hColor}" />
          <circle cx="10" cy="9.5" r="3.6" style="fill:${hColor}" />
          <text class="org-model" x="19" y="13">${esc(ellipsis(modelTxt, 19))}</text>
          <title>${esc(L(node.name) || slug)}${node.model ? ` · ${esc(node.model)}` : ""}${
        skCount ? ` · skills: ${esc(node.skills_used.join(", "))}` : ""
      }</title>
        </g>
        <text class="org-status ${isCur ? "running" : ""}" x="13" y="68">${esc(ellipsis(statusLine, 23))}</text>
        ${
          skCount
            ? `<g transform="translate(${ORG_CARD.w - 16} 64)" class="org-skill-dot">
                <circle r="8.5" />
                <text text-anchor="middle" y="3.2">${skCount}</text>
                <title>Skills: ${esc(node.skills_used.join(", "))}</title>
              </g>`
            : ""
        }
      </g>`;
    })
    .join("");

  return `<div class="org-canvas ${isOverview ? "org-overview" : ""}" data-selected-role="${esc(selectedRole)}">
    <svg class="org-svg" viewBox="${fx.toFixed(1)} ${fy.toFixed(1)} ${fw.toFixed(1)} ${fh.toFixed(1)}" preserveAspectRatio="xMidYMid meet" xmlns="http://www.w3.org/2000/svg">
      ${orderedIds.length > 1 ? `<ellipse class="org-table" cx="0" cy="0" rx="${drawing.ring.rx.toFixed(1)}" ry="${drawing.ring.ry.toFixed(1)}" />` : ""}
      ${designedSvg}
      ${emergedSvg}
      ${nodesSvg}
    </svg>
    <div class="org-legend">
      <div class="org-legend-items">
        <span><i class="line"></i>${esc(t("rs.topo_designed"))}</span>
        ${emergedEdges.length ? `<span><i class="line emerged"></i>${esc(t("rs.topo_emerged"))}</span>` : ""}
        ${!isOverview ? `<span><i class="line quiet"></i>${esc(t("rs.topo_quiet"))}</span>` : ""}
      </div>
      <span>${esc(isOverview ? (zhMode ? "选择任意岗位卡片查看系统指令与上下游接口" : "Select any role card to read its system instruction") : t("rs.topo_hint"))}</span>
    </div>
  </div>`;
}

function renderSingleAgentArchitecture(replay, runMeta, activeStep, opts = {}) {
  const zh = CFG.lang === "zh";
  const node = (replay.roles_graph?.nodes || [])[0] || {};
  const modelTxt = node.model || runMeta?.model || "model";
  const harnessTxt = node.slug && node.slug !== "coding-agent" ? node.slug : node.agent || "Coding CLI";
  const hColor = orgHarnessColor(node.agent, modelTxt);
  const kc = replay.timeline_meta?.kind_counts || {};
  const totSteps = Math.max(1, Number(replay.timeline_meta?.total_steps || (replay.timeline || []).length || 1));
  const curKind = activeStep?.kind || "";
  const selKind = opts.kindFilter || "all";
  const skills = (node.skills_used || []).filter((s) => s && s !== "*");
  const hasPacks = skills.length > 0 || (replay.skillpacks && replay.skillpacks.length > 0);

  const channels = [
    ["research", zh ? "受控检索与调研" : "Literature & Search", Number(kc.research || 0), "var(--k-res)"],
    ["code", zh ? "代码编写与修改" : "Code Authoring", Number(kc.code || 0), "var(--k-code)"],
    ["experiment", zh ? "算力实验与测试" : "Compute & Runs", Number(kc.experiment || 0), "var(--k-exp)"],
    ["write", zh ? "论文排版与图表" : "LaTeX & Figures", Number(kc.write || 0), "var(--k-write)"],
  ];

  return `<div class="sys-arch-pane">
    <div class="sys-arch-head">
      <span class="sys-arch-tag">${zh ? "SINGLE-AGENT MONOLITHIC CLI · 单进程串行工具循环（无岗位隔离或审稿门禁）" : "SINGLE-AGENT MONOLITHIC CLI · SINGLE-SESSION TOOL LOOP (NO ROLE GATES)"}</span>
    </div>
    <div class="sa-core-card">
      <div class="sa-core-top">
        <b>${esc(harnessTxt)}</b>
        <span class="sa-capsule" style="border-color:${hColor}"><i style="background:${hColor}"></i>${esc(modelTxt)}${node.effort ? ` · ${esc(node.effort)}` : ""}</span>
      </div>
      <div style="display:flex;flex-wrap:wrap;gap:6px">
        ${
          hasPacks
            ? skills.length
              ? skills.slice(0, 6).map((sk) => `<span class="pill ok">skill: ${esc(sk)}</span>`).join("")
              : `<span class="pill ok">${zh ? "已挂载本地技能包" : "Mounted Local Skillpacks"}</span>`
            : `<span class="pill">${zh ? "原生无外挂技能包 · 单次无头会话" : "Native Unpacked CLI · Single Headless Session"}</span>`
        }
      </div>
      <div class="sa-metrics">
        <div><small>${zh ? "模型请求" : "Model Calls"}</small><b>${fmtInt(node.model_calls || totSteps)}</b></div>
        <div><small>${zh ? "Shell 命令" : "Commands"}</small><b>${fmtInt(node.commands || 0)}</b></div>
        <div><small>${zh ? "文件编辑" : "File Edits"}</small><b>${fmtInt(node.edits || 0)}</b></div>
      </div>
    </div>
    <div class="sa-bus">↓ ${zh ? "单智能体直接读写同一工作区 · 点击下方动作通道筛选右侧轨迹" : "Single agent mutates one shared workspace · Click any channel to filter steps"} ↓</div>
    <div class="sa-channels">
      ${channels
        .map(([k, lbl, cnt, col]) => {
          const pct = Math.min(100, Math.round((cnt / totSteps) * 100));
          const isOn = selKind === k;
          const isHot = curKind === k;
          return `<button type="button" class="sa-chan ${isOn ? "on" : ""} ${isHot ? "hot" : ""}" data-stage-kind="${isOn ? "all" : k}">
            <div class="sa-chan-top">
              <b>${esc(lbl)}</b>
              <span>${cnt} (${pct}%)</span>
            </div>
            <div class="sa-chan-bar"><i style="width:${Math.max(4, pct)}%;background:${col}"></i></div>
          </button>`;
        })
        .join("")}
    </div>
  </div>`;
}

function renderAgsciPipelineArchitecture(replay, runMeta, activeStep, opts = {}) {
  const zh = CFG.lang === "zh";
  const nodes = replay.roles_graph?.nodes || [];
  const byId = new Map(nodes.map((n) => [n.id, n]));
  const orch = byId.get("orchestrator") || nodes[0] || {};
  const modelTxt = orch.model || runMeta?.model || "model";
  const hColor = orgHarnessColor(orch.agent, modelTxt);
  const selectedRole = opts.selectedRole || "all";
  const activeRole = activeStep?.role || "";

  const stageSpecs = [
    ["task_drafting", "PHASE 01", zh ? "任务起草与种子程序" : "Task Drafting & Seed", zh ? "将研究问题改写为标量评测器与初始种子代码" : "Rewrites objective into evaluator & seed script"],
    ["investigation", "PHASE 02", zh ? "实验探索与迭代循环" : "Investigation Loop", zh ? "调度兄弟容器探索算法变体并搜集实验记录" : "Spawns sibling containers to explore variants"],
    ["final_evaluation", "PHASE 03", zh ? "最终验证评估" : "Final Evaluation", zh ? "汇总候选实验结果并确认最终汇报指标" : "Consolidates candidate runs for final metrics"],
    ["paper", "PHASE 04", zh ? "ICLR 模板撰稿与审计" : "Paper & Evidence Audit", zh ? "固定按 ICLR/ALIFE 模板编译论文并做证据自检" : "Compiles fixed-template manuscript & evidence check"],
  ];

  return `<div class="sys-arch-pane">
    <div class="sys-arch-head">
      <span class="sys-arch-tag">${zh ? "THE AGENTIC SCIENTIST (AI SCIENTIST V3) · 顶层编排器 + 四阶段固定顺序流水线" : "THE AGENTIC SCIENTIST (AI SCIENTIST V3) · ORCHESTRATOR + 4-STAGE SEQUENTIAL PIPELINE"}</span>
    </div>
    <div class="ag-orch-bar">
      <div>
        <b style="font:700 14.5px/1.2 var(--display)">${zh ? "agsci 顶层编排容器 (Orchestrator)" : "agsci Pipeline Orchestrator"}</b>
        <div class="muted mono" style="font-size:11px;margin-top:2px">${zh ? "按固定四阶段顺序拉起无状态 coding-agent 兄弟容器" : "Dispatches sibling coding-agent containers across 4 sequential phases"}</div>
      </div>
      <span class="sa-capsule" style="border-color:${hColor}"><i style="background:${hColor}"></i>${esc(modelTxt)}</span>
    </div>
    <div class="ag-stages">
      ${stageSpecs
        .map(([id, stepTag, title, desc]) => {
          const st = byId.get(id) || { turns: 0, model_calls: 0, commands: 0, edits: 0 };
          const isPicked = selectedRole === id;
          const isHot = activeRole === id;
          return `<button type="button" class="ag-stage-card ${isPicked ? "picked" : ""} ${isHot ? "hot" : ""}" data-filter-role="${id}">
            <div style="display:flex;justify-content:space-between;align-items:center">
              <span class="ag-stage-step">${esc(stepTag)} →</span>
              <span class="pill">${st.turns || 0} sessions</span>
            </div>
            <h5>${esc(title)}</h5>
            <div class="muted" style="font-size:11.8px;line-height:1.4">${esc(desc)}</div>
            <div class="ag-stage-stats">${st.model_calls || 0} calls · ${st.commands || 0} cmds · ${st.edits || 0} edits</div>
          </button>`;
        })
        .join("")}
    </div>
    <div class="sa-bus">${zh ? "点击任一流水线阶段可筛选右侧执行轨迹（再次点击取消筛选）" : "Click any pipeline stage to filter the right-hand execution timeline"}</div>
  </div>`;
}

function renderEvoHubArchitecture(replay, runMeta, activeStep, opts = {}) {
  const zh = CFG.lang === "zh";
  const nodes = replay.roles_graph?.nodes || [];
  const hub = nodes.find((n) => n.id === "main") || nodes[0] || { id: "main", slug: "main-hub" };
  const spokes = nodes.filter((n) => n.id !== hub.id);
  const modelTxt = hub.model || runMeta?.model || "model";
  const hColor = orgHarnessColor(hub.agent, modelTxt);
  const selectedRole = opts.selectedRole && opts.selectedRole !== "all" ? opts.selectedRole : "";
  const activeRole = activeStep?.role || "";

  const trafficMap = new Map();
  for (const pt of replay.roles_graph?.pair_traffic || []) {
    if (pt.a === "main") trafficMap.set(pt.b, Number(pt.count || 0));
    else if (pt.b === "main") trafficMap.set(pt.a, Number(pt.count || 0));
  }

  const rx = 285;
  const ry = 185;
  const W = 152;
  const H = 72;

  const spokesSvg = spokes
    .map((sp, i) => {
      const ang = -Math.PI / 2 + (2 * Math.PI * i) / Math.max(1, spokes.length);
      const cx = rx * Math.cos(ang);
      const cy = ry * Math.sin(ang);
      const cnt = trafficMap.get(sp.id) || sp.turns || 0;
      const isPicked = selectedRole === sp.id;
      const isHot = activeRole === sp.id;
      const faded = selectedRole && selectedRole !== sp.id && selectedRole !== "main" ? "faded" : "";
      const mx = cx * 0.52;
      const my = cy * 0.52;
      return `<g>
        <line class="org-edge ${cnt === 0 ? "quiet" : ""} ${isHot ? "hot" : ""} ${faded}" x1="0" y1="0" x2="${cx.toFixed(1)}" y2="${cy.toFixed(1)}" style="${cnt ? `stroke-width:${orgStrokeFor(cnt).toFixed(2)}px` : ""}" />
        ${cnt > 0 ? `<text class="org-count ${faded}" x="${mx.toFixed(1)}" y="${(my + 3.5).toFixed(1)}" text-anchor="middle">${cnt}</text>` : ""}
        <g class="org-node ${faded}" data-filter-role="${esc(sp.id)}" transform="translate(${(cx - W / 2).toFixed(1)} ${(cy - H / 2).toFixed(1)})" role="button" tabindex="0">
          <rect class="org-card ${isPicked ? "picked" : ""}" width="${W}" height="${H}" rx="11" />
          ${isHot ? `<rect class="org-ring" x="-3" y="-3" width="${W + 6}" height="${H + 6}" rx="14" style="stroke:${hColor}" />` : ""}
          <text class="org-name" x="12" y="22">${esc(sp.slug || sp.short || sp.id)}</text>
          <text class="org-effort" x="${W - 11}" y="21" text-anchor="end">${sp.turns || 0}x</text>
          <text class="org-status" x="12" y="43">${esc(ellipsis(L(sp.name), 18))}</text>
          <text class="org-effort" x="12" y="60">${sp.model_calls || 0} calls · ${sp.commands || 0} cmds</text>
        </g>
      </g>`;
    })
    .join("");

  const hubW = 184;
  const hubH = 86;
  const hubHot = activeRole === "main";
  const hubPicked = selectedRole === "main";

  return `<div class="org-canvas" data-selected-role="${esc(selectedRole)}">
    <svg class="org-svg" viewBox="-410 -265 820 530" preserveAspectRatio="xMidYMid meet" xmlns="http://www.w3.org/2000/svg">
      <ellipse class="org-table" cx="0" cy="0" rx="165" ry="110" />
      ${spokesSvg}
      <g class="org-node" data-filter-role="main" transform="translate(${-hubW / 2} ${-hubH / 2})" role="button" tabindex="0">
        <rect class="org-card ${hubPicked ? "picked" : ""}" width="${hubW}" height="${hubH}" rx="13" style="stroke-width:1.8" />
        ${hubHot ? `<rect class="org-ring" x="-3" y="-3" width="${hubW + 6}" height="${hubH + 6}" rx="16" style="stroke:${hColor}" />` : ""}
        <text class="org-name" x="13" y="23">Lead Agent (main)</text>
        <text class="org-effort" x="${hubW - 12}" y="22" text-anchor="end">Hub</text>
        <g transform="translate(10 32)">
          <rect class="org-capsule" width="${hubW - 20}" height="19" rx="9.5" style="stroke:${hColor}" />
          <circle cx="10" cy="9.5" r="3.6" style="fill:${hColor}" />
          <text class="org-model" x="19" y="13">${esc(ellipsis(modelTxt, 20))}</text>
        </g>
        <text class="org-status" x="13" y="70">${zh ? `进程内主从调度 · ${hub.model_calls || 0} 调用` : `In-process hub · ${hub.model_calls || 0} calls`}</text>
      </g>
    </svg>
    <div class="org-legend">
      <div class="org-legend-items">
        <span><i class="line"></i>${zh ? "EvoScientist 主从委派星型结构（所有子智能体仅向中心主控汇报，无独立跨仓门禁）" : "EvoScientist Star Hub-and-Spoke (subagents report only to central main hub)"}</span>
      </div>
      <span>${zh ? "点击中心主控或任一子智能体筛选右侧轨迹" : "Click main hub or any subagent to filter timeline"}</span>
    </div>
  </div>`;
}

export function renderSystemArchitectureView(replay, runMeta, activeStep = null, opts = {}) {
  const archKind = inferArchKind(replay);
  if (archKind === "round_table") {
    return renderRoleTopologySvg(
      { ...replay.roles_graph, default_model: runMeta?.model || "" },
      activeStep,
      opts
    );
  }
  if (archKind === "staged_pipeline") {
    return renderAgsciPipelineArchitecture(replay, runMeta, activeStep, opts);
  }
  if (archKind === "hub_subagents") {
    return renderEvoHubArchitecture(replay, runMeta, activeStep, opts);
  }
  return renderSingleAgentArchitecture(replay, runMeta, activeStep, opts);
}

export function renderArchitectureDiagram(sc) {
  const roles = sc.roles_meta || [];
  const zhMode = CFG.lang === "zh";
  const graphData = {
    nodes: roles,
    designed_edges: sc.designed_edges || RW_DEFAULT_EDGES,
    pair_traffic: [],
  };
  return `<div class="fx">
    <span class="fx-tag">RESEARCHWORLD · 8-ROLE COLLABORATIVE RESEARCH ARCHITECTURE</span>
    ${renderRoleTopologySvg(graphData, null, { overviewMode: true })}
    <div class="cl-gens" style="margin-top:16px">
      <div class="cl-gen">
        <div class="cl-gen-top"><span>CANDIDATE PLANE</span><span>ISOLATED</span></div>
        <b>${zhMode ? "时间屏蔽研究任务输入" : "Time-Shielded Task Input"}</b>
        <p>${zhMode ? "候选系统仅接收 TASK.md、数据获取说明与交付契约；原论文与截止日后网页均在代理网关硬阻断。" : "The system receives only TASK.md, dataset specs, and deliverable contracts under strict date-cutoff egress shielding."}</p>
      </div>
      <div class="cl-gen">
        <div class="cl-gen-top"><span>SKILLPACK TARGETS</span><span>5 NAMED ROLES</span></div>
        <b>${zhMode ? "五个技能包干预岗位" : "Five Skillpack-Equipped Roles"}</b>
        <p>${zhMode ? "技能演化与干预固定面向 5 个核心岗位：研究立意岗（idea）、实验执行岗（experiment）、图表生成岗（figtab）、论文撰写岗（paper）与终审门禁岗（internal-review）。" : "Skillpacks specifically equip 5 core roles: Idea (idea), Experiment (experiment), Figures & Tables (figtab), Manuscript (paper), and Release Gate (internal-review)."}</p>
      </div>
      <div class="cl-gen">
        <div class="cl-gen-top"><span>EVALUATOR PLANE</span><span>OUTSIDE WORLD</span></div>
        <b>${zhMode ? "双序盲审与代码产物溯源" : "Dual-Order Blind Review & Code Trace"}</b>
        <p>${zhMode ? "世界外独立评测平面执行 AB / BA 双序盲审、论文数值到生成脚本机械溯源，以及全文泄漏与凭据扫描。" : "Outside-world evaluators run AB/BA blind comparisons, trace paper numbers back to raw outputs and scripts, and audit leakage."}</p>
      </div>
    </div>
  </div>`;
}

function cleanVenueName(rawVenue, rawYear) {
  const base = String(rawVenue || "")
    .replace(/\s*\((poster|spotlight|oral)\)\s*/gi, "")
    .trim();
  if (!base) return "NeurIPS 2026";
  if (rawYear && !base.includes(String(rawYear))) return `${base} ${rawYear}`;
  return base;
}

function formatLeakageStatus(tier) {
  const zhMode = CFG.lang === "zh";
  const s = String(tier || "no_hit").toLowerCase();
  if (s === "no_hit" || s === "clean" || s === "pass") {
    return zhMode ? "零时间泄漏" : "Zero Leakage";
  }
  return String(tier);
}

function renderTaskCard(sc, tk) {
  const zhMode = CFG.lang === "zh";
  const shortLbl = taskShortName(sc, tk.id);
  const taskTitle = stripTags(zhMode ? tk.title : tk.title_en || tk.title);
  const origTitle = stripTags(tk.original_title || tk.excerpt || taskTitle);
  const venueLbl = cleanVenueName(tk.original_venue, tk.original_year);
  const thumbUrl = tk.page1_thumb ? dataUrl(tk.page1_thumb) : "";
  const fallbackSvg = paperSheetFallbackSvg(shortLbl, origTitle, venueLbl);
  const thumbHtml = thumbUrl
    ? `${fallbackSvg}<img src="${esc(thumbUrl)}" alt="${esc(origTitle)}" loading="lazy">`
    : fallbackSvg;

  return `<article class="task-card paper-card" data-open-task="${esc(tk.id)}">
    <div class="media paper-media" ${thumbUrl ? `data-zoom-src="${esc(thumbUrl)}" data-stop-drawer="1"` : ""}>
      <div class="paper-sheet-frame">
        ${thumbHtml}
      </div>
      ${
        thumbUrl
          ? `<button type="button" class="paper-zoom-hint" data-zoom-src="${esc(thumbUrl)}" data-stop-drawer="1" aria-label="Zoom">🔍</button>`
          : ""
      }
    </div>
    <div class="body">
      <div class="paper-meta-top">
        <span class="paper-topic-tag">${esc(shortLbl)}</span>
        <span class="mono venue-tag">${esc(venueLbl)}</span>
      </div>
      <span class="slug">${esc(L(tk.domain))}</span>
      <h4>${esc(taskTitle)}</h4>
      <div class="res">
        <span class="mono muted">${tk.time_cutoff ? `${esc(t("tk.cutoff"))} ${esc(tk.time_cutoff)}` : ""}</span>
        <a class="paper-cmp-link" href="#/compare/${encodeURIComponent(tk.id)}" data-stop-drawer="1">${esc(t("nav.compare"))} →</a>
      </div>
    </div>
  </article>`;
}

function renderBenchmarkCard(b) {
  const zhMode = CFG.lang === "zh";
  const benchName = L(b.short_name) || b.title;
  const thumbUrl = b.page1_thumb ? dataUrl(b.page1_thumb) : "";
  const roleNames = {
    idea: zhMode ? "研究立意岗" : "Idea Formulation",
    experiment: zhMode ? "实验执行岗" : "Experiment Execution",
    writing: zhMode ? "学术写作岗" : "Scientific Writing",
    review: zhMode ? "审校门禁岗" : "Peer Review",
  };
  const rolePill = roleNames[b.role_target] || b.role_target;
  const links = b.links || {};
  const arxivUrl = links.arxiv || b.paper_url || "";
  const projUrl = links.project || "";
  const ghUrl = links.github || "";
  const hfUrl = links.huggingface || "";
  const lbUrl = links.leaderboard && links.leaderboard !== projUrl ? links.leaderboard : "";

  const fallbackSvg = paperSheetFallbackSvg(benchName, b.paper_title || benchName, b.venue || "Benchmark");
  const thumbHtml = thumbUrl
    ? `${fallbackSvg}<img src="${esc(thumbUrl)}" alt="${esc(benchName)}" loading="lazy">`
    : fallbackSvg;

  return `<article class="bench-card">
    <div class="bench-media" ${thumbUrl ? `data-zoom-src="${esc(thumbUrl)}"` : ""}>
      <div class="paper-sheet-frame">
        ${thumbHtml}
      </div>
      ${
        thumbUrl
          ? `<button type="button" class="paper-zoom-hint" data-zoom-src="${esc(thumbUrl)}" aria-label="Zoom">🔍</button>`
          : ""
      }
    </div>
    <div class="bench-body">
      <div class="paper-meta-top">
        <span class="paper-topic-tag">${esc(rolePill)}</span>
        <span class="mono muted" style="font-size:11px">${fmtInt(b.total_items_count || b.plan_items_count)} ${zhMode ? "题" : "items"}</span>
      </div>
      <h3>${esc(benchName)}</h3>
      ${b.summary ? `<p class="bench-desc">${esc(L(b.summary))}</p>` : b.paper_title ? `<p class="bench-desc">${esc(b.paper_title)}</p>` : ""}
      <div class="bench-links">
        ${projUrl ? `<a class="bench-link-pill" href="${esc(projUrl)}" target="_blank" rel="noopener">Project ↗</a>` : ""}
        ${arxivUrl ? `<a class="bench-link-pill" href="${esc(arxivUrl)}" target="_blank" rel="noopener">arXiv ↗</a>` : ""}
        ${ghUrl ? `<a class="bench-link-pill" href="${esc(ghUrl)}" target="_blank" rel="noopener">GitHub ↗</a>` : ""}
        ${hfUrl ? `<a class="bench-link-pill" href="${esc(hfUrl)}" target="_blank" rel="noopener">HuggingFace ↗</a>` : ""}
        ${lbUrl ? `<a class="bench-link-pill" href="${esc(lbUrl)}" target="_blank" rel="noopener">Leaderboard ↗</a>` : ""}
      </div>
    </div>
  </article>`;
}

function buildHeroWallColumns(sc, colCount = 6) {
  const zhMode = CFG.lang === "zh";
  const tasks = sc.e2e_tasks || [];
  const benches = sc.benchmarks || [];
  const runs = sc.runs_catalog || [];

  const e2eTiles = tasks.map((tk) => ({
    kind: "paper",
    href: `#/compare/${encodeURIComponent(tk.id)}`,
    img: tk.page1_thumb ? dataUrl(tk.page1_thumb) : "",
    fallback: paperSheetFallbackSvg(taskShortName(sc, tk.id), tk.original_title || tk.title),
    tag: taskShortName(sc, tk.id),
    title: stripTags(zhMode ? tk.title : tk.title_en || tk.title),
  }));

  const figTiles = [];
  const perTaskFigCount = new Map();
  const seenFigs = new Set();
  for (const r of runs) {
    if (r.system !== "researchworld" || !r.paper_pdf || !Array.isArray(r.figures) || !r.figures.length) continue;
    const usedOnTask = perTaskFigCount.get(r.task) || 0;
    if (usedOnTask >= 2) continue;
    for (const f of r.figures) {
      if (!f || seenFigs.has(f)) continue;
      seenFigs.add(f);
      perTaskFigCount.set(r.task, (perTaskFigCount.get(r.task) || 0) + 1);
      figTiles.push({
        kind: "fig",
        href: `#/run/${encodeURIComponent(r.run_id)}`,
        img: dataUrl(f),
        fallback: "",
        tag: `RW · ${taskShortName(sc, r.task)}`,
        title: stripTags(r.paper_title || (r.condition_display ? L(r.condition_display) : "ResearchWorld")),
      });
      break;
    }
    if (figTiles.length >= 14) break;
  }

  const benchTiles = benches.map((b) => {
    const bName = L(b.short_name) || b.title;
    return {
      kind: "paper",
      href: "#/tasks",
      img: b.page1_thumb ? dataUrl(b.page1_thumb) : "",
      fallback: paperSheetFallbackSvg(bName, b.paper_title || bName, b.venue || "Benchmark"),
      tag: bName,
      title: stripTags(b.summary ? L(b.summary) : b.paper_title || bName),
    };
  });

  const pool = [];
  const maxLen = Math.max(e2eTiles.length, figTiles.length, benchTiles.length);
  for (let i = 0; i < maxLen; i++) {
    if (i < e2eTiles.length) pool.push(e2eTiles[i]);
    if (i < figTiles.length) pool.push(figTiles[i]);
    if (i < benchTiles.length) pool.push(benchTiles[i]);
  }
  if (!pool.length) return [];

  const minTotal = colCount * 5;
  const expanded = [];
  while (expanded.length < Math.max(pool.length, minTotal)) {
    expanded.push(pool[expanded.length % pool.length]);
  }

  const cols = Array.from({ length: colCount }, () => []);
  expanded.forEach((tile, idx) => {
    cols[idx % colCount].push(tile);
  });
  return cols;
}

export function renderOverviewPage(sc, state = {}) {
  const spec = getRwSiteSpec(sc);
  const zhMode = CFG.lang === "zh";
  const tasks = sc.e2e_tasks || [];
  const featuredRw =
    (sc.runs_catalog || []).find((r) => r.system === "researchworld" && r.paper_pdf && r.replay_steps > 20) ||
    (sc.runs_catalog || []).find((r) => r.paper_pdf) ||
    (sc.runs_catalog || [])[0];

  const wallCols = buildHeroWallColumns(sc, 6);
  const wallDurs = [76, 88, 80, 94, 84, 90];
  const renderWallCol = (items, colIdx) => {
    const cls = colIdx % 2 === 0 ? "up" : "down";
    const dur = wallDurs[colIdx % wallDurs.length];
    const picked = items.slice(0, 1);
    return `<div class="wall-col ${cls}" style="--dur:${dur}s">
      ${picked
        .map((item) => {
          const fb = item.fallback || paperSheetFallbackSvg(item.tag, item.title);
          return `<a class="wt is-${item.kind}" href="${esc(item.href)}">
            <div class="rw-thumb-stage">${fb}${item.img ? `<img src="${esc(item.img)}" alt="" loading="lazy">` : ""}</div>
            <span class="ttl"><b>${esc(item.tag)}</b> · ${esc(item.title)}</span>
          </a>`;
        })
        .join("")}
    </div>`;
  };

  const quickTasksHtml = tasks
    .slice(0, 10)
    .map(
      (tk) =>
        `<a class="rw-quick-chip" href="#/compare/${encodeURIComponent(tk.id)}" title="${esc(stripTags(zhMode ? tk.title : tk.title_en || tk.title))}">${esc(taskShortName(sc, tk.id))}</a>`
    )
    .join("");

  const tldrSummary = zhMode
    ? `<b>TL;DR · 核心机制：</b>在 <b>${spec.e2eTasksCount}</b> 道 NeurIPS 2026 时间屏蔽课题与 <b>${spec.benchmarksCount}</b> 套单岗位基准上，受控评测 <b>${spec.rolesCount}</b> 岗位 ResearchWorld 与单智能体及外部科研框架；全部结论均经 <b>AB / BA 双序匿名盲审</b> 与 <b>${spec.verifiedPlacesFormatted}</b> 处代码定量结果机械溯源核验。`
    : `<b>TL;DR · Core Protocol:</b> Evaluates the <b>${spec.rolesCount}</b>-role ResearchWorld organization against single-agent and external scientist frameworks across <b>${spec.e2eTasksCount}</b> time-shielded NeurIPS 2026 tasks and <b>${spec.benchmarksCount}</b> single-role benchmarks—backed by <b>AB/BA dual-order blind review</b> and <b>${spec.verifiedPlacesFormatted}</b> deterministic code-to-paper citation checks.`;

  return `
  <header class="hero-wall">
    <div class="rw-hero-grid">
      <div class="rw-hero-left">
        <div class="ht-eyebrow">HT · RW · ${esc(t("hero.badge"))}</div>
        <h1>
          <span>${esc(t("hero.title"))}</span>
          <span class="h1-sub">${esc(t("hero.sub"))}</span>
        </h1>

        <div class="ht-tldr" style="margin-bottom:8px">
          <div class="ht-tldr-body">${tldrSummary}</div>
        </div>
        <details class="ht-disclosure">
          <summary>${zhMode ? "展开阅读研究问题与评测方法详情" : "Expand core research question & evaluation scope"}</summary>
          <div class="ht-disclosure-body">
            <p style="margin:0 0 8px"><span>${esc(t("hero.q1"))}</span> <b>${esc(t("hero.q2"))}</b></p>
            <p style="margin:0">${esc(t("hero.summary"))}</p>
          </div>
        </details>

        <div class="rw-cta-grid">
          <a class="btn primary" href="#/leaderboard">${esc(t("hero.cta_lb"))} <span class="arr">→</span></a>
          <a class="btn" href="#/compare">⚖ ${esc(t("hero.cta_compare"))}</a>
          <a class="btn" href="#/claims">${esc(t("hero.cta_claims"))}</a>
          ${
            featuredRw
              ? `<a class="btn" href="#/run/${encodeURIComponent(featuredRw.run_id)}">▶ ${esc(t("hero.cta_replay"))}</a>`
              : `<a class="btn" href="#/runs">▶ ${esc(t("hero.cta_replay"))}</a>`
          }
        </div>

        <div class="rw-search-workbench home-search">
          <div class="hs">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
            <input type="search" id="hero-task-search" placeholder="${esc(t("hero.search_ph"))}" autocomplete="off">
          </div>
          <div class="rw-quick-tasks">${quickTasksHtml}</div>
          <div class="hs-results" id="hero-search-results" hidden></div>
        </div>
      </div>

      <div class="rw-hero-right">
        <div class="ht-prov-panel">
          <a class="ht-head-spec-row" href="#/tasks"><span>${zhMode ? "时间屏蔽题库" : "TIME-SHIELDED SUITE"}</span><b>${spec.e2eTasksCount} NeurIPS 2026 E2E + ${spec.benchmarksCount} Benchmarks →</b></a>
          <a class="ht-head-spec-row" href="#/compare"><span>${zhMode ? "横向论文盲审台" : "SIDE-BY-SIDE ARENA"}</span><b>${zhMode ? `同题四栏 PDF 同步翻页与五维裁决 →` : `4-Column Synced PDF & 5-Axis Verdicts →`}</b></a>
          <a class="ht-head-spec-row" href="#/claims"><span>${zhMode ? "组织分工与技能迁移" : "EMPIRICAL AXES"}</span><b>${zhMode ? `${spec.rolesCount} 岗协同 · 快照分叉 · 五岗技能迁移 →` : `${spec.rolesCount}-Role Org · Snapshot Fork · 5-Role Skills →`}</b></a>
          <a class="ht-head-spec-row" href="#/guide"><span>${zhMode ? "确定性代码溯源" : "CODE VERIFICATION"}</span><b>${spec.verifiedPlacesFormatted} ${zhMode ? "处定量陈述与脚本核验 →" : "verified code & output citations →"}</b></a>
        </div>
        <div class="rw-specimen-head">
          <span>${zhMode ? "代表性研究课题与成稿标本（点击进入同题四栏对比）" : "FEATURED RESEARCH TASKS & MANUSCRIPTS (CLICK TO COMPARE)"}</span>
          <a href="#/tasks" class="mono" style="color:var(--std-ink);text-decoration:none">${zhMode ? "全部题库 →" : "All Tasks →"}</a>
        </div>
        <div class="wall rw-specimen-wall">
          ${wallCols.map((items, idx) => renderWallCol(items, idx)).join("")}
        </div>
      </div>
    </div>
  </header>

  <section class="section numbers" style="padding-top:24px;padding-bottom:12px">
    <div class="bignums rw-bignums-4">
      <a class="rw-kpi-card" href="#/tasks">
        <div class="rw-kpi-top"><dt>${fmtInt(spec.e2eTasksCount)}</dt><span class="rw-kpi-go">${zhMode ? "审阅题面 →" : "Tasks →"}</span></div>
        <dd>${esc(t("bn.tasks"))}<small>${esc(t("bn.tasks_sub"))}</small></dd>
      </a>
      <a class="rw-kpi-card" href="#/claims?tab=claim1">
        <div class="rw-kpi-top"><dt>${fmtInt(spec.rolesCount)}</dt><span class="rw-kpi-go">${zhMode ? "组织消融 →" : "Roles →"}</span></div>
        <dd>${esc(t("bn.roles"))}<small>${esc(t("bn.roles_sub"))}</small></dd>
      </a>
      <a class="rw-kpi-card" href="#/runs">
        <div class="rw-kpi-top"><dt>${spec.runsFormatted}</dt><span class="rw-kpi-go">${zhMode ? "分屏回放 →" : "Replays →"}</span></div>
        <dd>${esc(t("bn.runs"))}<small>${esc(t("bn.runs_sub"))}</small></dd>
      </a>
      <a class="rw-kpi-card" href="#/guide">
        <div class="rw-kpi-top"><dt>${spec.verifiedPlacesFormatted}</dt><span class="rw-kpi-go">${zhMode ? "核验源码 →" : "Verifiers →"}</span></div>
        <dd>${esc(t("bn.places"))}<small>${esc(t("bn.places_sub"))}</small></dd>
      </a>
    </div>
  </section>

  <section class="section">
    <div class="sec-head">
      <div>
        <p class="kicker">${esc(t("ov.lb_kicker"))}</p>
        <h2>${esc(t("ov.lb_title"))}</h2>
        <p>${esc(t("ov.lb_sub"))}</p>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap">
        <a class="btn" href="#/compare">⚖ ${esc(t("hero.cta_compare"))}</a>
        <a class="btn primary" href="#/leaderboard">${esc(t("ov.view_all_lb"))} <span class="arr">→</span></a>
      </div>
    </div>
    <div class="rw-unified-board">
      ${renderLeaderboardWidget(sc, { ...state, limit: 11 })}
      <div class="rw-unified-divider">
        <div>
          <h3>${esc(t("ov.matrix_title"))}</h3>
          <p>${esc(t("ov.matrix_sub"))}</p>
        </div>
        <span class="mono muted" style="font-size:11.5px">${zhMode ? "上方模型栈与分组筛选同步联动下方 10 题矩阵" : "Linked to stack & group filters above"}</span>
      </div>
      ${renderTaskMatrixWidget(sc, { ...state, matrixLimit: 11 })}
    </div>
  </section>

  <section class="section band">
    <div class="sec-head">
      <div>
        <p class="kicker">${esc(t("ov.org_kicker"))}</p>
        <h2>${esc(t("ov.org_title"))}</h2>
        <p>${esc(t("ov.org_sub"))}</p>
      </div>
    </div>
    ${renderArchitectureDiagram(sc)}
  </section>

  <section class="section">
    <div class="sec-head">
      <div>
        <p class="kicker">${esc(t("ov.fly_kicker"))}</p>
        <h2>${esc(t("ov.fly_title"))}</h2>
        <p>${esc(t("ov.fly_sub"))}</p>
      </div>
    </div>
    ${renderClosedLoopFlywheel(sc)}
  </section>

  <section class="section band tasks-wide-sec">
    <div class="sec-head">
      <div>
        <p class="kicker">${esc(t("ov.tasks_kicker"))}</p>
        <h2>${esc(t("ov.tasks_title"))}</h2>
        <p>${esc(t("ov.tasks_sub"))}</p>
      </div>
      <a class="btn" href="#/tasks">${esc(t("ov.view_all_tasks"))} <span class="arr">→</span></a>
    </div>
    <div class="task-grid e2e-paper-grid">
      ${tasks.map((tk) => renderTaskCard(sc, tk)).join("")}
    </div>
  </section>

  <section class="section tight">
    <div class="closing-card">
      <h2>${esc(t("ov.closing_title"))}</h2>
      <p>${esc(t("ov.closing_sub"))}</p>
      <div class="cta">
        <a class="btn primary" href="#/compare">⚖ ${esc(t("hero.cta_compare"))}</a>
        ${
          featuredRw
            ? `<a class="btn" href="#/run/${encodeURIComponent(featuredRw.run_id)}">▶ ${esc(t("hero.cta_replay"))}</a>`
            : ""
        }
        <a class="btn" href="#/guide">${esc(t("nav.guide"))}</a>
      </div>
    </div>
  </section>`;
}

export function renderLeaderboardPage(sc, state = {}) {
  const spec = getRwSiteSpec(sc);
  const zhMode = CFG.lang === "zh";
  const headSpec = renderRwHeadSpec(zhMode ? "榜单与矩阵规格" : "STANDINGS SPECIFICATION", [
    { label: zhMode ? "受控课题规模" : "TASK SUITE", value: zhMode ? `${spec.e2eTasksCount} 道 NeurIPS 2026 时间屏蔽题 →` : `${spec.e2eTasksCount} Time-Shielded Tasks →`, href: "#/tasks" },
    { label: zhMode ? "成对盲审协议" : "PAIRWISE JUDGE", value: zhMode ? "AB / BA 正反双序匿名卷宗盲审 →" : "AB / BA Order-Debiased Blind Judge →", href: "#/guide" },
    { label: zhMode ? "同题横向对决" : "PAPER ARENA", value: zhMode ? "四栏编译论文 PDF 同步翻页 →" : "4-Column Synced PDF Arena →", href: "#/compare" },
  ]);
  return `
  <header class="page-head">
    <p class="kicker">${esc(t("lb.kicker"))}</p>
    <h1>${esc(t("lb.title"))}</h1>
    <p class="lead">${esc(t("lb.lead"))}</p>
    ${headSpec}
  </header>
  <section class="section tight">
    <div class="rw-unified-board">
      ${renderLeaderboardWidget(sc, state)}
      <div class="rw-unified-divider">
        <div>
          <h3>${esc(t("ov.matrix_title"))}</h3>
          <p>${esc(t("ov.matrix_sub"))}</p>
        </div>
        <span class="mono muted" style="font-size:11.5px">${zhMode ? "与上方模型栈及分组筛选实时联动" : "Synchronized with stack & group filters"}</span>
      </div>
      ${renderTaskMatrixWidget(sc, { ...state, matrixLimit: 20 })}
    </div>
  </section>`;
}

function buildFallbackTaskComparisons(sc, taskId) {
  const fromMap = (sc.task_comparisons || {})[taskId];
  if (Array.isArray(fromMap) && fromMap.length) return fromMap;
  const out = [];
  for (const lb of sc.leaderboard || []) {
    const cell = (lb.per_task || {})[taskId];
    if (!cell || !cell.run_id) continue;
    const cat = (sc.runs_catalog || []).find((r) => r.run_id === cell.run_id) || {};
    out.push({
      series: lb.id,
      run_id: cell.run_id,
      display: lb.display,
      subtitle: lb.subtitle,
      system: lb.system || cat.system || "coding-agent",
      arch_kind: lb.arch_kind || cat.arch_kind || inferArchKind(lb),
      stack: lb.stack,
      vendor: lb.vendor,
      model: lb.model || cat.model,
      group: lb.group,
      roles_count: lb.roles_count || 1,
      skillpack_source: lb.skillpack_source,
      is_solo_baseline: lb.is_solo_baseline,
      status: cell.state,
      live: cell.state === "live",
      wall_s: cat.wall_s,
      model_s: cat.model_s,
      exp_s: cat.exp_s,
      total_steps: cat.total_steps || cat.replay_steps || 0,
      jobs_count: cat.jobs_count || 0,
      audit_tier: cat.audit_tier,
      paper_pdf: cell.paper_pdf || cat.paper_pdf,
      paper_title: cat.paper_title || "",
      figures: cat.figures || [],
      pdf_figures: cat.pdf_figures || [],
      code_count: cat.code_count || 0,
      tex_count: cat.tex_count || 0,
      number_check: cell.number_check || cat.number_check,
      completeness: cat.completeness,
      blind_summary: cat.blind_summary,
      primary_review: cat.primary_review,
    });
  }
  return out;
}

export function pickCompareEntries(entries, preset = "claude", customSeries = null) {
  if (!entries || !entries.length) return [];
  const bySeries = new Map(entries.map((e) => [e.series, e]));
  if (Array.isArray(customSeries) && customSeries.length) {
    const picked = customSeries.map((s) => bySeries.get(s)).filter(Boolean);
    if (picked.length) return picked;
  }
  const presets = {
    claude: ["RW-sonnet-4c16g", "CC-sonnet", "EVO-sonnet", "AS-sonnet", "RW-sonnet-4c16g-p3r1"],
    gpt62: ["RW-pi-sol62-4c16g", "RW-pi-sol62-4c16g-p34a/b", "PI-sol62-p34a/b", "PI-sol62", "RW-pi-4roles"],
    flagship: ["RW-pi-sol62-4c16g", "RW-sonnet-4c16g", "PI-sol62-p34a/b", "EVO-sonnet", "AS-sonnet"],
    ablation: ["RW-pi-sol62-4c16g", "RW-pi-4roles", "RW-pi-2roles", "PI-sol62", "RW-sonnet-4c16g", "RW-4roles", "RW-2roles", "CC-sonnet"],
  };
  const order = presets[preset] || presets.claude;
  const chosen = [];
  for (const s of order) {
    const item = bySeries.get(s);
    if (item && (item.paper_pdf || preset === "ablation")) {
      chosen.push(item);
      if (chosen.length === 4) break;
    }
  }
  if (chosen.length < 4) {
    for (const e of entries) {
      if (!chosen.includes(e) && e.paper_pdf) {
        chosen.push(e);
        if (chosen.length === 4) break;
      }
    }
  }
  if (!chosen.length) return entries.slice(0, 4);
  return chosen;
}

export function renderComparePage(sc, state = {}) {
  const tasks = sc.e2e_tasks || [];
  const zh = CFG.lang === "zh";
  const curTaskId =
    state.cmpTask && tasks.some((tk) => tk.id === state.cmpTask)
      ? state.cmpTask
      : (tasks.find((tk) => tk.id === "t10") || tasks[0] || { id: "a06" }).id;
  const curTask = tasks.find((tk) => tk.id === curTaskId) || { id: curTaskId, title: curTaskId, domain: {} };
  const allEntries = buildFallbackTaskComparisons(sc, curTaskId);
  const preset = state.cmpPreset || "claude";
  const selected = pickCompareEntries(allEntries, preset, state.cmpCustomSeries);
  const selectedSet = new Set(selected.map((e) => e.series));
  const syncPage = Math.max(1, Number(state.cmpPage || 1));

  const dimShort = zh
    ? { overall: "总评", novelty: "立意", soundness: "严谨度", results: "结果", consistency: "一致性" }
    : { overall: "Overall", novelty: "Novelty", soundness: "Soundness", results: "Results", consistency: "Consistency" };

  const colsHtml = selected.length
    ? selected
        .map((col) => {
          const topCls = col.is_solo_baseline
            ? "is-base"
            : col.roles_count >= 8 && !col.skillpack_source
            ? "is-rw"
            : col.skillpack_source
            ? "is-pack"
            : "is-ext";
          const archTag = archBadgeLabel(col.arch_kind, col.roles_count);
          const nc = col.number_check;
          const provPct = nc?.provenance_rate != null ? Math.round(nc.provenance_rate * 100) : null;
          const comp = col.completeness;
          const pr = col.primary_review;
          const bs = col.blind_summary;
          const colPage = Math.max(1, Number((state.cmpColPages || {})[col.run_id] || syncPage));
          const pillFor = (x) => (x === "win" ? "ok" : x === "tie" ? "warn" : x === "loss" ? "bad" : "");
          const letterFor = (x) => (x === "win" ? "W" : x === "tie" ? "T" : x === "loss" ? "L" : "–");

          const rasterFigs = (col.figures || []).slice(0, 2);
          const vecFigs = rasterFigs.length < 2 ? (col.pdf_figures || []).slice(0, 2 - rasterFigs.length) : [];

          return `<article class="cmp-col ${topCls}">
            <div class="cmp-col-head">
              <div style="display:flex;align-items:center;justify-content:space-between;gap:6px;flex-wrap:wrap">
                <span class="pill ${col.roles_count >= 8 ? "s" : col.skillpack_source ? "ok" : "p"}">${esc(archTag)}</span>
                <span class="mono muted" style="font-size:11px">${esc(col.model || col.stack || "")}</span>
              </div>
              <h4>${esc(L(col.display))}</h4>
              <div class="muted mono" style="font-size:11px">${esc(L(col.subtitle))}</div>
            </div>

            <div class="cmp-sec">
              <span class="cmp-sec-lbl">${esc(t("cp.sec_arch"))}</span>
              <div class="cmp-kpis">
                <div><small>${zh ? "墙钟 / 模型耗时" : "Wall / Model"}</small><b>${fmtHours(col.wall_s)} / ${fmtHours(col.model_s)}</b></div>
                <div><small>${zh ? "执行轨迹步数" : "Action Steps"}</small><b>${fmtInt(col.total_steps || 0)}</b></div>
                <div><small>${zh ? "算力实验 / 作业" : "Exp Time / Jobs"}</small><b>${col.exp_s != null ? fmtHours(col.exp_s) : `${col.jobs_count || 0} jobs`}</b></div>
                <div><small>${zh ? "时间屏蔽状态" : "Time Shield"}</small><b>${esc(formatLeakageStatus(col.audit_tier))}</b></div>
              </div>
            </div>

            <div class="cmp-sec">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:6px">
                <span class="cmp-sec-lbl">${esc(t("cp.sec_blind"))}</span>
                ${
                  bs?.total
                    ? `<span class="pill ${bs.w > bs.l ? "ok" : bs.w === bs.l ? "warn" : "bad"}">${bs.w}W–${bs.t}T–${bs.l}L</span>`
                    : `<span class="muted mono" style="font-size:11px">${col.is_solo_baseline ? esc(t("lb.parity_label")) : "–"}</span>`
                }
              </div>
              ${
                pr && pr.verdicts
                  ? `<div style="display:flex;flex-wrap:wrap;gap:4px">
                      ${["overall", "novelty", "soundness", "results", "consistency"]
                        .filter((d) => pr.verdicts[d])
                        .map(
                          (d) =>
                            `<span class="pill ${pillFor(pr.verdicts[d])}" style="padding:2px 7px;font-size:10.5px">${esc(dimShort[d])}: ${letterFor(pr.verdicts[d])}</span>`
                        )
                        .join("")}
                    </div>
                    ${
                      pr.excerpt
                        ? `<p class="cmp-excerpt" title="${esc(pr.excerpt)}">${esc(pr.excerpt)}</p>`
                        : ""
                    }`
                  : `<p class="cmp-excerpt muted">${
                      zh ? "可进入分屏回放查看完整产物与轨迹记录。" : "Open split-screen replay to inspect full trajectory and artifacts."
                    }</p>`
              }
            </div>

            <div class="cmp-sec">
              <span class="cmp-sec-lbl">${esc(t("cp.sec_rigor"))}</span>
              <div>
                <div style="display:flex;justify-content:space-between;font:600 11.5px/1.3 var(--mono);margin-bottom:4px">
                  <span>${zh ? "数值代码溯源一致率" : "Code Provenance"}</span>
                  <span>${provPct != null ? `${nc.source_match}/${nc.total} (${provPct}%)` : "–"}</span>
                </div>
                <div class="cmp-prov-bar"><i style="width:${provPct != null ? Math.max(4, provPct) : 0}%;background:${
            provPct == null ? "var(--line)" : provPct >= 70 ? "var(--ok)" : provPct >= 40 ? "var(--warn)" : "var(--bad)"
          }"></i></div>
              </div>
              <div class="cmp-kpis">
                <div><small>${zh ? "数值核验疑点" : "Discrepancies"}</small><b style="color:${
            nc?.flagged > 0 ? "var(--bad)" : "var(--ok)"
          }">${nc?.total ? `${nc.flagged || 0} flagged` : "–"}</b></div>
                <div><small>${zh ? "实验种子 / 消融组" : "Seeds / Ablations"}</small><b>${
            comp ? `${comp.seeds ?? "–"} / ${comp.ablations ?? "–"}` : pr?.verified_places ? `${pr.verified_places} cites` : "–"
          }</b></div>
              </div>
            </div>

            <div class="cmp-sec">
              <div style="display:flex;justify-content:space-between;align-items:center">
                <span class="cmp-sec-lbl">${esc(t("cp.sec_figs"))}</span>
                <span class="mono muted" style="font-size:11px">${col.code_count || 0} code · ${col.tex_count || 0} tex</span>
              </div>
              ${col.paper_title ? `<div class="cmp-paper-title" title="${esc(col.paper_title)}">“${esc(col.paper_title)}”</div>` : ""}
              ${
                rasterFigs.length || vecFigs.length
                  ? `<div class="cmp-figs-strip">
                      ${rasterFigs
                        .map(
                          (u) =>
                            `<div class="cmp-fig-thumb" data-zoom-src="${esc(dataUrl(u))}"><img src="${esc(dataUrl(u))}" alt="figure" loading="lazy"></div>`
                        )
                        .join("")}
                      ${vecFigs
                        .map(
                          (u) =>
                            `<div class="cmp-fig-thumb" data-open-pdf="${esc(u)}" title="Vector PDF Figure"><canvas data-cmp-fig-pdf="${esc(u)}"></canvas></div>`
                        )
                        .join("")}
                    </div>`
                  : `<div class="muted mono" style="font-size:11px">${
                      zh ? "图表已内嵌编译于下方论文 PDF 中" : "Figures compiled directly inside manuscript PDF below"
                    }</div>`
              }
            </div>

            <div class="cmp-sec" style="border-bottom:0">
              <span class="cmp-sec-lbl">${esc(t("cp.sec_paper"))}</span>
              ${
                col.paper_pdf
                  ? `<div class="cmp-pdf-box">
                      <div class="cmp-pdf-bar">
                        <div style="display:flex;align-items:center;gap:4px">
                          <button type="button" class="pdf-zbtn" data-cmp-col-prev="${esc(col.run_id)}">◀</button>
                          <span data-cmp-page-info="${esc(col.run_id)}">${esc(t("cp.page_label", { p: colPage }))}</span>
                          <button type="button" class="pdf-zbtn" data-cmp-col-next="${esc(col.run_id)}">▶</button>
                        </div>
                        <button type="button" class="pdf-zbtn" data-open-pdf="${esc(col.paper_pdf)}">↗ PDF</button>
                      </div>
                      <div class="cmp-pdf-canvas-host" data-cmp-pdf="${esc(col.paper_pdf)}" data-cmp-run="${esc(col.run_id)}" data-cmp-page="${colPage}">
                        <div class="run-loading" style="min-height:220px"><span class="spin"></span></div>
                      </div>
                    </div>`
                  : `<div class="dist-callout">${esc(t("rs.no_pdf"))}</div>`
              }
            </div>

            <div class="cmp-col-foot">
              <a class="btn small primary" href="#/run/${encodeURIComponent(col.run_id)}">▶ ${esc(t("cp.inspect_run"))}</a>
            </div>
          </article>`;
        })
        .join("")
    : `<div class="empty-state">–</div>`;

  const cmpHeadSpec = renderRwHeadSpec(zh ? "横向对比工作台" : "ARENA WORKBENCH", [
    { label: zh ? "当前课题" : "ACTIVE TASK", value: `${taskShortName(sc, curTask.id)}${curTask.time_cutoff ? ` · ${curTask.time_cutoff}` : ""}` },
    { label: zh ? "同台系统列数" : "COMPARED COLUMNS", value: zh ? `${selected.length} 列并排同步翻页 PDF` : `${selected.length} synced PDF columns` },
    { label: zh ? "核验准则" : "VERIFICATION", value: zh ? "五维双序盲审 + 代码溯源 →" : "5-Axis Blind Judge + Code Trace →", href: "#/guide" },
  ]);

  return `
  <header class="page-head">
    <p class="kicker">${esc(t("cp.kicker"))}</p>
    <h1>${esc(t("cp.title"))}</h1>
    <p class="lead">${esc(t("cp.lead"))}</p>
    ${cmpHeadSpec}
  </header>

  <section class="section cmp-section">
    <div class="cmp-controls">
      <div class="cmp-task-bar">
        ${tasks
          .map(
            (tk) =>
              `<button type="button" class="cmp-task-pill ${tk.id === curTaskId ? "on" : ""}" data-cmp-task="${esc(tk.id)}">${esc(taskShortName(sc, tk.id))}</button>`
          )
          .join("")}
      </div>

      <div class="cmp-task-brief">
        <div>
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:4px">
            <span class="pill ok">${esc(taskShortName(sc, curTask.id))}</span>
            <span class="pill s">${esc(L(curTask.domain))}</span>
            ${curTask.time_cutoff ? `<span class="pill p">${esc(t("tk.cutoff"))}: ${esc(curTask.time_cutoff)}</span>` : ""}
          </div>
          <h3>${esc(stripTags(zh ? curTask.title : curTask.title_en || curTask.title))}</h3>
          ${curTask.excerpt ? `<p class="muted" style="margin:4px 0 0;font-size:13.5px">${esc(curTask.excerpt)}</p>` : ""}
        </div>
        <button type="button" class="btn small" data-open-task="${esc(curTask.id)}">📦 ${esc(t("tk.open_drawer"))}</button>
      </div>

      <div class="cmp-toolbar-row">
        <div class="seg">
          ${[
            ["claude", t("cp.preset_claude")],
            ["gpt62", t("cp.preset_gpt62")],
            ["flagship", t("cp.preset_flagship")],
            ["ablation", t("cp.preset_ablation")],
          ]
            .map(
              ([k, lbl]) =>
                `<button type="button" class="${preset === k && !(state.cmpCustomSeries && state.cmpCustomSeries.length) ? "on" : ""}" data-cmp-preset="${k}">${esc(lbl)}</button>`
            )
            .join("")}
        </div>

        <div class="cmp-sync-pager">
          <span>${esc(t("cp.sync_page"))}:</span>
          <button type="button" class="pdf-zbtn" data-cmp-sync-delta="-1">◀</button>
          ${[1, 2, 3, 4, 5, 6]
            .map(
              (p) =>
                `<button type="button" class="pdf-zbtn ${syncPage === p ? "on" : ""}" style="${
                  syncPage === p ? "background:var(--ink);color:var(--bg);border-color:var(--ink)" : ""
                }" data-cmp-sync-page="${p}">${p}</button>`
            )
            .join("")}
          <button type="button" class="pdf-zbtn" data-cmp-sync-delta="1">▶</button>
        </div>
      </div>

      <div>
        <div class="muted" style="font-size:12px;margin-bottom:6px">${esc(t("cp.pick_hint"))}</div>
        <div class="chips rw-cmp-series-grid">
          ${allEntries
            .map((e) => {
              const on = selectedSet.has(e.series);
              return `<button type="button" class="chip ${on ? "on" : ""}" style="padding:5px 11px;font-size:12px" data-cmp-toggle-series="${esc(e.series)}">${on ? "✓ " : ""}${esc(L(e.display))}</button>`;
            })
            .join("")}
        </div>
      </div>
    </div>

    <div class="cmp-grid-scroll">
      <div class="cmp-grid" style="--cols:${Math.max(1, selected.length)}">
        ${colsHtml}
      </div>
    </div>
  </section>`;
}

function renderPairRow(label, sub, tally) {
  const ov = tally?.overall || tally || {};
  return `<div class="dist-row">
    <div class="dr-lbl">${esc(label)}<small>${esc(sub)}</small></div>
    <div>${wtlTrackHtml(ov)}</div>
    <div class="dr-val"><b>${esc(wtlText(ov))}</b> ${ov.win_rate != null ? `(${fmtPct(ov.win_rate, 0)})` : ""}</div>
  </div>`;
}

const FORK_INTERNAL_LABEL_RE = /\bv2\b|\bv7\b|\br1\b|685|689|668/i;

function forkScenarioTitle(lc) {
  const zhMode = CFG.lang === "zh";
  if (lc?.scenario_title) return L(lc.scenario_title);
  const raw = String(lc?.label || "").trim();
  if (raw && !FORK_INTERNAL_LABEL_RE.test(raw)) return raw;
  const roles = (lc?.intervened_roles && lc.intervened_roles.length ? lc.intervened_roles : [lc?.role || "5-role"]).map(
    (r) => String(r || "").replace(/-repo$/, "")
  );
  if (roles.length === 1 && roles[0] !== "5-role") {
    return zhMode ? `单岗位模型替换：${roleCleanDisplay(roles[0])}` : `Single-Role Swap: ${roleCleanDisplay(roles[0])}`;
  }
  return zhMode ? "五岗位技能包分叉注入" : "5-Role Skillpack Branch";
}

function fmtMinutesSec(sec) {
  if (sec == null || Number.isNaN(Number(sec))) return "–";
  const s = Math.max(0, Math.round(Number(sec)));
  if (s < 60) return `${s}s`;
  const m = (s / 60).toFixed(1);
  return `${m} min (${s}s)`;
}

function renderForkDiffSection(sc, c2, state = {}) {
  const zhMode = CFG.lang === "zh";
  const allRows = c2.local_comparisons || [];
  const filter = state.forkFilter || "all";
  const filtered = allRows.filter((lc) => {
    if (filter === "all") return true;
    const ik = lc.intervention_kind || (String(lc.change || "") === "llm" ? "model-swap" : "skillpack-5role");
    return ik === filter;
  });
  const list = filtered.length ? filtered : allRows;
  const selIdx = Math.max(0, Math.min(list.length - 1, Number(state.forkIdx || 0)));
  const cur = list[selIdx] || null;

  if (!cur) {
    return `<section class="section"><div class="empty-state">–</div></section>`;
  }

  const taskLabel = taskShortName(sc, cur.task);
  const rawRoles = cur.intervened_roles && cur.intervened_roles.length
    ? cur.intervened_roles
    : (!cur.role || cur.role === "5-role"
      ? FIVE_SKILLPACK_ROLES_DEFAULT.map((r) => r.id)
      : String(cur.role).split(",").map((s) => s.trim().replace(/-repo$/, "")).filter(Boolean));

  const ckpt = cur.continued_from?.checkpoint
    ? String(cur.continued_from.checkpoint).replace(/-repo$/, "")
    : cur.kind === "same-checkpoint"
    ? (zhMode ? "同一上游世界快照" : "shared-world-snapshot")
    : (zhMode ? "同题初始世界起点" : "shared-task-origin");
  const ctrlDesc = cur.control_desc
    ? L(cur.control_desc)
    : zhMode
    ? "保持原模型与无外挂技能包继续运行"
    : "Continues from identical state without intervention";
  const armDesc = cur.arm_desc
    ? L(cur.arm_desc)
    : zhMode
    ? `对选定岗位执行干预（${rawRoles.map((r) => roleCleanDisplay(r)).join("、")}）`
    : `Intervenes on ${rawRoles.map((r) => roleCleanDisplay(r)).join(", ")}`;

  const u = cur.unit_tally || { arm: 0, tie: 0, control: 0 };
  const fh = cur.first_handoff_tally || { arm: 0, tie: 0, control: 0 };
  const fn = cur.final_tally || { arm: 0, tie: 0, control: 0 };

  const rows = cur.rows || [];
  const byRole = new Map();
  for (const r of rows) {
    const rk = String(r.role_clean || r.role || "role").replace(/-repo$/, "");
    if (!byRole.has(rk)) byRole.set(rk, { first_handoff: null, final: null, procCtrl: null, procArm: null });
    const slot = byRole.get(rk);
    const slice = (r.at || r.point) === "first_handoff" ? "first_handoff" : "final";
    slot[slice] = r.points || {};
    if (r.process?.control && !slot.procCtrl) slot.procCtrl = r.process.control;
    if (r.process?.arm && !slot.procArm) slot.procArm = r.process.arm;
  }

  const verdictBadge = (v) => {
    if (v === "arm") return `<span class="diff-tag plus">+ ${zhMode ? "干预胜" : "Branch"}</span>`;
    if (v === "control") return `<span class="diff-tag minus">− ${zhMode ? "对照胜" : "Control"}</span>`;
    if (v === "equal" || v === "tie") return `<span class="diff-tag eq">= ${zhMode ? "持平" : "Tie"}</span>`;
    return `<span class="muted">–</span>`;
  };

  const roleBlocksHtml = [...byRole.entries()]
    .map(([rk, info]) => {
      const pCtrl = info.procCtrl || {};
      const pArm = info.procArm || {};
      const hasTiming = pCtrl.first_handoff_after_s != null || pArm.first_handoff_after_s != null;
      let deltaTxt = "";
      if (pCtrl.first_handoff_after_s != null && pArm.first_handoff_after_s != null) {
        const diffMin = ((Number(pArm.first_handoff_after_s) - Number(pCtrl.first_handoff_after_s)) / 60).toFixed(1);
        const sign = Number(diffMin) > 0 ? "+" : "";
        deltaTxt = ` (Δ ${sign}${diffMin} min)`;
      }
      const critKeys = [
        ...new Set([
          ...Object.keys(info.first_handoff || {}),
          ...Object.keys(info.final || {}),
        ]),
      ];

      return `<div class="diff-role-block">
        <div class="diff-hunk">${esc(roleCleanDisplay(rk))}</div>
        ${
          hasTiming || pCtrl.turns != null || pArm.turns != null
            ? `<div class="diff-lines">
                <div class="diff-line minus">
                  <span class="diff-sig">−</span>
                  <span><b>${zhMode ? "对照分支" : "Control"}</b> · ${zhMode ? "首次交接耗时" : "1st handoff"}: <code>${esc(fmtMinutesSec(pCtrl.first_handoff_after_s))}</code>${
                pCtrl.turns != null ? ` · ${pCtrl.turns} ${zhMode ? "回合" : "turns"}` : ""
              }${pCtrl.jobs != null ? ` · ${zhMode ? "计算作业" : "jobs"} ${pCtrl.jobs_succeeded ?? pCtrl.jobs}/${pCtrl.jobs}` : ""}</span>
                </div>
                <div class="diff-line plus">
                  <span class="diff-sig">+</span>
                  <span><b>${zhMode ? "干预分支" : "Intervened"}</b> · ${zhMode ? "首次交接耗时" : "1st handoff"}: <code>${esc(fmtMinutesSec(pArm.first_handoff_after_s))}${esc(deltaTxt)}</code>${
                pArm.turns != null ? ` · ${pArm.turns} ${zhMode ? "回合" : "turns"}` : ""
              }${pArm.jobs != null ? ` · ${zhMode ? "计算作业" : "jobs"} ${pArm.jobs_succeeded ?? pCtrl.jobs}/${pArm.jobs}` : ""}</span>
                </div>
              </div>`
            : ""
        }
        ${
          critKeys.length
            ? `<table class="diff-crit-table">
                <thead>
                  <tr>
                    <th>${zhMode ? "岗位局部判据" : "Role Criterion"}</th>
                    <th>${zhMode ? "首次交接时刻" : "First Handoff"}</th>
                    <th>${zhMode ? "世界收束终态" : "Final Convergence"}</th>
                  </tr>
                </thead>
                <tbody>
                  ${critKeys
                    .map(
                      (ck) => `<tr>
                        <td>${esc(String(ck).replace(/_/g, " "))}</td>
                        <td>${verdictBadge(info.first_handoff ? info.first_handoff[ck] : null)}</td>
                        <td>${verdictBadge(info.final ? info.final[ck] : null)}</td>
                      </tr>`
                    )
                    .join("")}
                </tbody>
              </table>`
            : ""
        }
      </div>`;
    })
    .join("");

  const ds = cur.downstream || {};
  const dsPair = ds.pair || null;
  const ctrlP = ds.control_paper || null;
  const armP = ds.arm_paper || null;
  const dimLabels = zhMode
    ? [
        ["overall", "整篇总评 (Overall)"],
        ["novelty", "研究立意 (Novelty)"],
        ["soundness", "方法严谨度 (Soundness)"],
        ["results", "实验结果 (Results)"],
        ["consistency", "图文数一致性 (Consistency)"],
      ]
    : [
        ["overall", "Overall Manuscript"],
        ["novelty", "Novelty"],
        ["soundness", "Methodological Soundness"],
        ["results", "Empirical Results"],
        ["consistency", "Internal Consistency"],
      ];

  const paperMetricLine = (sideLbl, cls, sig, pObj, defects) => {
    if (!pObj) return "";
    const nc = pObj.number_check;
    const comp = pObj.completeness;
    const provStr = nc && nc.total ? `${nc.source_match ?? 0}/${nc.total} (${nc.flagged ?? 0} flagged)` : "–";
    const seedStr = comp ? `seeds ${comp.seeds ?? "–"} · ablations ${comp.ablations ?? "–"}` : "";
    const defStr = defects != null ? ` · defects ${defects}` : "";
    return `<div class="diff-line ${cls}">
      <span class="diff-sig">${sig}</span>
      <div>
        <div><b>${esc(sideLbl)}</b>${pObj.title ? ` · “${esc(pObj.title)}”` : ""}</div>
        <div class="mono" style="font-size:11.5px;opacity:0.9">${zhMode ? "数值核对" : "Provenance"}: ${esc(provStr)}${seedStr ? ` · ${esc(seedStr)}` : ""}${esc(defStr)}</div>
      </div>
    </div>`;
  };

  return `<section class="section">
    <div class="head">
      <p class="kicker">WORLD-SNAPSHOT FORKING · PROXIMAL TIMELINESS & DOWNSTREAM IMPACT</p>
      <h2>${esc(t("cl.c2_title"))}</h2>
      <p>${esc(t("cl.c2_sub"))}</p>
    </div>

    <div class="fork-shell">
      <div class="fork-toolbar">
        <div class="seg">
          <button type="button" class="${filter === "all" ? "on" : ""}" data-fork-filter="all">${zhMode ? "全部分叉实验" : "All Forks"} (${allRows.length})</button>
          <button type="button" class="${filter === "skillpack-5role" ? "on" : ""}" data-fork-filter="skillpack-5role">${zhMode ? "五岗技能包注入" : "5-Role Skillpack Forks"}</button>
          <button type="button" class="${filter === "model-swap" ? "on" : ""}" data-fork-filter="model-swap">${zhMode ? "单岗位模型替换" : "Single-Role Model Swaps"}</button>
        </div>
        <div class="fork-pills">
          ${list
            .slice(0, 16)
            .map((item, idx) => {
              const tShort = taskShortName(sc, item.task);
              const sTitle = forkScenarioTitle(item);
              const uT = item.unit_tally || { arm: 0, tie: 0, control: 0 };
              return `<button type="button" class="chip ${idx === selIdx ? "on" : ""}" data-fork-idx="${idx}">
                <b>${esc(tShort)}</b> · ${esc(sTitle)} <span class="mono">(${uT.arm}:${uT.tie}:${uT.control})</span>
              </button>`;
            })
            .join("")}
        </div>
      </div>

      <div class="fork-tree">
        <div class="fork-root">
          <span class="fork-node-tag">${zhMode ? "共享上游世界快照 (SHARED SNAPSHOT)" : "SHARED UPSTREAM SNAPSHOT"}</span>
          <h4>${esc(taskLabel)} · <span class="mono">${esc(ckpt)}</span></h4>
          <p>${
            zhMode
              ? "两条分支共享分叉点前完全一致的 Git 提交历史、数据文件与跨岗讨论上下文。"
              : "Both branches inherit the exact same upstream Git commits, intermediate datasets, and role history."
          }</p>
        </div>

        <div class="fork-connector" aria-hidden="true">
          <span class="fork-stem"></span>
          <span class="fork-rail"></span>
        </div>

        <div class="fork-branches">
          <div class="fork-branch-card is-ctrl">
            <div class="fb-top">
              <span class="diff-tag minus">− ${zhMode ? "对照分支 (Control Branch)" : "Control Branch"}</span>
              ${
                cur.control_run_id
                  ? `<a class="pill" href="#/run/${encodeURIComponent(cur.control_run_id)}">${zhMode ? "对照回放 ↗" : "Control Replay ↗"}</a>`
                  : ""
              }
            </div>
            <p class="fb-desc">${esc(ctrlDesc)}</p>
            <div class="fb-roles">
              <span class="pill">${zhMode ? "未施加岗位干预（基线配置）" : "No role intervention (baseline config)"}</span>
            </div>
          </div>

          <div class="fork-branch-card is-arm">
            <div class="fb-top">
              <span class="diff-tag plus">+ ${zhMode ? "干预分支 (Intervened Branch)" : "Intervened Branch"}</span>
              ${
                cur.arm_run_id
                  ? `<a class="pill ok" href="#/run/${encodeURIComponent(cur.arm_run_id)}">${zhMode ? "干预回放 ↗" : "Branch Replay ↗"}</a>`
                  : ""
              }
            </div>
            <p class="fb-desc">${esc(armDesc)}</p>
            <div class="fb-roles">
              <span class="fb-role-lbl">${zhMode ? `明确干预岗位 (${rawRoles.length})：` : `Intervened Roles (${rawRoles.length}):`}</span>
              ${rawRoles.map((r) => `<span class="pill s">${esc(roleCleanDisplay(r))}</span>`).join("")}
            </div>
          </div>
        </div>
      </div>

      <div class="fork-diff-grid">
        <div class="diff-panel">
          <div class="diff-panel-head">
            <div>
              <span class="diff-cmd">${zhMode ? "PROXIMAL · 近端局部岗位响应" : "PROXIMAL · ROLE TIMELINESS & QUALITY"}</span>
              <h4>${zhMode ? "近端岗位产出与首次交接及时性差异" : "Proximal Role Quality & First-Handoff Timeliness"}</h4>
            </div>
            <div class="diff-tally-pills">
              ${
                fh.arm + fh.tie + fh.control > 0
                  ? `<span class="pill">${zhMode ? "首次交接" : "1st Handoff"}: <b>+${fh.arm} / =${fh.tie} / −${fh.control}</b></span>`
                  : ""
              }
              <span class="pill ok">${zhMode ? "局部判据" : "Role Units"}: <b>+${u.arm} / =${u.tie} / −${u.control}</b></span>
            </div>
          </div>
          <div class="diff-panel-body">
            ${
              roleBlocksHtml ||
              `<div class="diff-lines">
                <div class="diff-line minus"><span class="diff-sig">−</span><span>${zhMode ? "对照分支胜出判据" : "Control wins"}: <b>${u.control}</b></span></div>
                <div class="diff-line plus"><span class="diff-sig">+</span><span>${zhMode ? "干预分支胜出判据" : "Intervened branch wins"}: <b>${u.arm}</b> (${u.tie} ${zhMode ? "项持平" : "ties"})</span></div>
              </div>`
            }
          </div>
        </div>

        <div class="diff-panel">
          <div class="diff-panel-head">
            <div>
              <span class="diff-cmd">${zhMode ? "DOWNSTREAM · 下游整篇终稿" : "DOWNSTREAM · FINAL MANUSCRIPT"}</span>
              <h4>${zhMode ? "下游编译论文盲审与客观指标差异" : "Downstream Final Manuscript Blind-Review Comparison"}</h4>
            </div>
            ${
              dsPair?.verdicts?.overall
                ? verdictBadge(dsPair.verdicts.overall)
                : `<span class="pill">${zhMode ? "同快照终稿对照" : "Downstream Manuscript"}</span>`
            }
          </div>
          <div class="diff-panel-body">
            <div class="diff-lines">
              ${paperMetricLine(zhMode ? "对照分支终稿" : "Control Manuscript", "minus", "−", ctrlP, dsPair?.control_defects)}
              ${paperMetricLine(zhMode ? "干预分支终稿" : "Intervened Manuscript", "plus", "+", armP, dsPair?.arm_defects)}
            </div>
            ${
              dsPair && dsPair.verdicts
                ? `<table class="diff-crit-table" style="margin-top:10px">
                    <thead>
                      <tr>
                        <th>${zhMode ? "整篇论文双序盲审维度" : "Downstream Paper Blind-Review Axis"}</th>
                        <th>${zhMode ? "分叉对比裁决" : "Branch vs. Control Verdict"}</th>
                      </tr>
                    </thead>
                    <tbody>
                      ${dimLabels
                        .filter(([k]) => dsPair.verdicts[k])
                        .map(
                          ([k, lbl]) => `<tr>
                            <td><b>${esc(lbl)}</b></td>
                            <td>${verdictBadge(dsPair.verdicts[k])}</td>
                          </tr>`
                        )
                        .join("")}
                    </tbody>
                  </table>`
                : `<div class="dist-callout" style="margin-top:10px">${
                    zhMode
                      ? "两条分支均已独立完成科研收束与成稿编译，可通过各自分支回放入口检视完整过程与论文。"
                      : "Both branches completed independent convergence; use the branch replay links to inspect full trajectories and manuscripts."
                  }</div>`
            }
          </div>
        </div>
      </div>

      <figcaption class="chart-caption">
        ${
          zhMode
            ? `图例：「− 对照分支」与「+ 干预分支」自同一上游世界快照分叉运行；近端面板追踪被干预岗位首次向其他岗位移交成果时的响应耗时与质量，下游面板对比最终整篇编译论文的定量溯源与五维双序盲审结果。`
            : `Legend: Control (−) and Intervened (+) branches diverge from an identical upstream world snapshot, contrasting proximal first-handoff responsiveness with downstream compiled manuscript quality.`
        }
      </figcaption>
    </div>
  </section>`;
}

export function renderClaimsPage(sc, state = {}) {
  const tab = state.claimTab || "all";
  const zhMode = CFG.lang === "zh";
  const c1 = sc.claims?.claim1 || {};
  const c2 = sc.claims?.claim2 || {};
  const c3 = sc.claims?.claim3 || {};

  const showC1 = tab === "all" || tab === "claim1";
  const showC2 = tab === "all" || tab === "claim2";
  const showC3 = tab === "all" || tab === "claim3";

  const gptRw = c1.gpt62_rw_vs_pi || {};
  const claude4c = c1.sonnet_4c_rw_vs_cc || {};
  const ccAs = c1.cc_vs_as || c1.sonnet_rw_vs_as || {};
  const ccEvo = c1.cc_vs_evo || c1.sonnet_rw_vs_evo || {};
  const abGpt = c1.ablation_gpt62 || {};
  const abCl = c1.ablation_claude || {};
  const b42m = c1.matched_budget_b42m || {};

  const fourTaskNames = ["a01", "r03", "t03", "t09"].map((tid) => taskShortName(sc, tid)).join("、");
  const fourTaskNamesEn = ["a01", "r03", "t03", "t09"].map((tid) => taskShortName(sc, tid)).join(", ");

  const hasB42m =
    (b42m.vs_cc?.overall?.total || 0) > 0 ||
    (b42m.vs_evo?.overall?.total || 0) > 0 ||
    (b42m.vs_rw4?.overall?.total || 0) > 0;

  const c1Html = showC1
    ? `<section class="section ${tab === "all" ? "band" : "tight"}">
        <div class="head">
          <p class="kicker">EMPIRICAL AXIS 01 · ORGANIZATIONAL DIVISION & ROLE-COUNT ABLATION</p>
          <h2>${esc(t("cl.c1_title"))}</h2>
          <p>${esc(t("cl.c1_sub"))}</p>
        </div>
        <div class="dist-grid-2">
          <div class="dist-card">
            <h3>${zhMode ? "8 岗位 ResearchWorld 对阵单智能体与外部框架" : "8-Role ResearchWorld vs. Single-Agent & External Frameworks"}</h3>
            <p class="dist-sub">${zhMode ? "相同底座模型与容器配额、完整 10 道时间屏蔽课题上的 AB / BA 双序成对盲审结果（绿色=胜 W，琥珀=平 T，珊瑚=负 L）。" : "Full 10-task AB/BA dual-order blind-review outcomes under identical foundation models and container quotas (Green=Win, Amber=Tie, Coral=Loss)."}</p>
            <div class="dist-kpis">
              <div class="dist-kpi k-ok">
                <small>${zhMode ? "8 岗 RW vs 单智能体 Pi (GPT-6.2)" : "8-Role RW vs Pi (GPT-6.2)"}</small>
                <b>${esc(wtlText(gptRw.overall))}</b>
                <em>${fmtPct(gptRw.overall?.win_rate, 0)} win · ${fmtPct(gptRw.overall?.non_loss_rate, 0)} non-loss</em>
              </div>
              <div class="dist-kpi k-std">
                <small>${zhMode ? "8 岗 RW vs Claude Code (Sonnet 5.5)" : "8-Role RW vs Claude Code (Sonnet 5.5)"}</small>
                <b>${esc(wtlText(claude4c.overall))}</b>
                <em>${fmtPct(claude4c.overall?.win_rate, 0)} win · ${fmtPct(claude4c.overall?.non_loss_rate, 0)} non-loss</em>
              </div>
              <div class="dist-kpi k-priv">
                <small>${zhMode ? "GPT-6.2 方法严谨度 (8 岗 vs 1 岗)" : "GPT-6.2 Soundness (8-Role vs 1-Role)"}</small>
                <b>${esc(wtlText(gptRw.dimensions?.soundness))}</b>
                <em>${fmtPct(gptRw.dimensions?.soundness?.non_loss_rate, 0)} non-loss</em>
              </div>
            </div>
            <div class="dist-rows">
              ${renderPairRow(
                zhMode ? "8 岗位 ResearchWorld vs 单智能体 Pi" : "8-Role ResearchWorld vs Single-Agent Pi",
                zhMode ? "GPT-6.2 Sol · 全 10 道端到端研究题" : "GPT-6.2 Sol · All 10 E2E research tasks",
                gptRw
              )}
              ${renderPairRow(
                zhMode ? "8 岗位 ResearchWorld vs 单智能体 Claude Code" : "8-Role ResearchWorld vs Single-Agent Claude Code",
                zhMode ? "Claude Sonnet 5.5 · 同等 4c16g 算力配对" : "Claude Sonnet 5.5 · Matched 4c16g compute parity",
                claude4c
              )}
              ${renderPairRow(
                zhMode ? "方法严谨度维度：8 岗位 RW vs 单智能体 Pi" : "Methodological Soundness: 8-Role RW vs Single-Agent Pi",
                zhMode ? "GPT-6.2 Sol · 实验设计与不确定性量化严谨度" : "GPT-6.2 Sol · Experimental rigor & uncertainty quantification",
                gptRw.dimensions?.soundness
              )}
              ${renderPairRow(
                zhMode ? "单智能体 Claude Code vs The Agentic Scientist" : "Single-Agent Claude Code vs The Agentic Scientist",
                zhMode ? "Claude Sonnet 5.5 · 全 10 道端到端研究题" : "Claude Sonnet 5.5 · All 10 E2E research tasks",
                ccAs
              )}
              ${renderPairRow(
                zhMode ? "单智能体 Claude Code vs EvoScientist" : "Single-Agent Claude Code vs EvoScientist",
                zhMode ? "Claude Sonnet 5.5 · 全 10 道端到端研究题" : "Claude Sonnet 5.5 · All 10 E2E research tasks",
                ccEvo
              )}
            </div>
          </div>

          <div class="dist-card">
            <h3>${zhMode ? "同 4 题配对岗位规模消融阶梯 (8 → 4 → 2 → 1)" : "Paired Role-Count Ablation Ladder (8 → 4 → 2 → 1)"}</h3>
            <p class="dist-sub">${
              zhMode
                ? `在同一组 4 道代表性课题（${fourTaskNames}）上逐题成对双序盲审，隔离岗位分工粒度变化的影响。`
                : `Paired head-to-head blind reviews across 4 representative tasks (${fourTaskNamesEn}), isolating role granularity.`
            }</p>
            <div class="dist-rows">
              ${renderPairRow(
                zhMode ? "8 岗位 RW vs 4/2 岗位消融 (Claude Sonnet 5.5)" : "8-Role RW vs 4/2-Role Ablations (Claude Sonnet 5.5)",
                zhMode ? `${fourTaskNames} · 共 8 场双序成对盲审` : `${fourTaskNamesEn} · 8 paired blind reviews`,
                abCl["8_vs_sub"]
              )}
              ${renderPairRow(
                zhMode ? "8 岗位 RW vs 4/2 岗位消融 (GPT-6.2 Sol)" : "8-Role RW vs 4/2-Role Ablations (GPT-6.2 Sol)",
                zhMode ? `${fourTaskNames} · 共 8 场双序成对盲审` : `${fourTaskNamesEn} · 8 paired blind reviews`,
                abGpt["8_vs_sub"]
              )}
              ${
                abGpt["8_vs_4"]
                  ? renderPairRow(
                      zhMode ? "8 岗位 RW vs 4 岗位消融 (GPT-6.2 Sol)" : "8-Role RW vs 4-Role Ablation (GPT-6.2 Sol)",
                      zhMode ? fourTaskNames : fourTaskNamesEn,
                      abGpt["8_vs_4"]
                    )
                  : ""
              }
              ${
                abGpt["8_vs_2"]
                  ? renderPairRow(
                      zhMode ? "8 岗位 RW vs 2 岗位消融 (GPT-6.2 Sol)" : "8-Role RW vs 2-Role Ablation (GPT-6.2 Sol)",
                      zhMode ? fourTaskNames : fourTaskNamesEn,
                      abGpt["8_vs_2"]
                    )
                  : ""
              }
              ${renderPairRow(
                zhMode ? "4/2 岗位消融 vs 单智能体 Pi (GPT-6.2 Sol)" : "4/2-Role Ablations vs Single-Agent Pi (GPT-6.2 Sol)",
                zhMode ? `${fourTaskNames} · 共 8 场双序成对盲审` : `${fourTaskNamesEn} · 8 paired blind reviews`,
                abGpt["sub_vs_solo"]
              )}
              ${renderPairRow(
                zhMode ? "4/2 岗位消融 vs 单智能体 Claude Code (Sonnet 5.5)" : "4/2-Role Ablations vs Single-Agent Claude Code",
                zhMode ? `${fourTaskNames} · 共 8 场双序成对盲审` : `${fourTaskNamesEn} · 8 paired blind reviews`,
                abCl["sub_vs_solo"]
              )}
              ${
                hasB42m && b42m.vs_evo?.overall?.total
                  ? renderPairRow(
                      zhMode ? "对齐预算 8 岗 (~55M tok) · 一致性 vs EvoScientist" : "Budget-Capped 8-Role (~55M tok) · Consistency vs EvoScientist",
                      zhMode ? `${fourTaskNames} · 0/187 零无来源数值，一致性 100% 不败` : `${fourTaskNamesEn} · 0/187 untraced numbers, 100% consistency non-loss`,
                      b42m.vs_evo.dimensions?.consistency || b42m.vs_evo
                    )
                  : ""
              }
              ${
                hasB42m && b42m.vs_rw4?.overall?.total
                  ? renderPairRow(
                      zhMode ? "对齐预算 8 岗 (~55M tok) · 立意/一致性 vs 4 岗位 (~100M tok)" : "Budget-Capped 8-Role (~55M tok) · Consistency vs 4-Role (~100M tok)",
                      zhMode ? `仅约一半 Token 预算下保持一致性零败绩 (${wtlText(b42m.vs_rw4.dimensions?.consistency)})` : `Zero consistency losses at ~half the token budget (${wtlText(b42m.vs_rw4.dimensions?.consistency)})`,
                      b42m.vs_rw4.dimensions?.consistency || b42m.vs_rw4
                    )
                  : ""
              }
            </div>
            <div class="dist-callout">
              <b>${zhMode ? "组织规模效应：" : "Scaling Hierarchy:"}</b>
              ${zhMode
                ? "在相同 4 道研究题上，8 岗位组织对 4 岗位与 2 岗位消融取得系统净胜（Claude 栈 7W–1T–0L 零败绩，GPT-6.2 栈 4W–3T–1L），而 4/2 岗位又显著胜过单智能体（GPT-6.2 栈 7W–1T–0L），确立 8 > 4/2 > 1 的分工增益链。"
                : "On the same 4 tasks, 8-Role beats 4/2-Role (7W–1T–0L on Claude; 4W–3T–1L on GPT-6.2), while 4/2-Role beats 1-Role (7W–1T–0L on GPT-6.2), establishing the 8 > 4/2 > 1 division-of-labor hierarchy."}
            </div>
          </div>
        </div>
        <figcaption class="chart-caption">
          ${
            zhMode
              ? `图例：W–T–L 表示目标系统相对「vs」后参照基线在 AB / BA 双序盲审合并后的胜、平、负课题数；括号内为净胜率 W/(W+T+L)。代表性 4 题消融课题为：${fourTaskNames}。`
              : `Legend: W–T–L denotes order-debiased AB/BA blind-review Wins, Ties, and Losses against the baseline named after 'vs'; parenthesized percentage is raw win rate W/(W+T+L).`
          }
        </figcaption>
      </section>`
    : "";

  const c2Html = showC2 ? renderForkDiffSection(sc, c2, state) : "";

  const piJoint = c3.pi_joint_vs_pi || c3.pi_v2_vs_pi || {};
  const ccTraj = c3.cc_traj_vs_cc || {};
  const rwClaudeBench = c3.rw_claude_bench_vs_rw || c3.rw_claude_p3_vs_rw || {};
  const rwClaudeTraj = c3.rw_claude_traj_vs_rw || c3.rw_claude_p4_vs_rw || {};
  const rwGptJoint = c3.rw_gpt_joint_vs_rw || c3.rw_gpt_v2_vs_rw || {};
  const fiveRolesList = (sc.skillpack_roles && sc.skillpack_roles.length ? sc.skillpack_roles : FIVE_SKILLPACK_ROLES_DEFAULT)
    .map((r) => `${L(r.name)} (${r.id})`)
    .join(zhMode ? "、" : ", ");

  const c3Html = showC3
    ? `<section class="section band">
        <div class="head">
          <p class="kicker">EMPIRICAL AXIS 03 · SKILL PROVENANCE & 5-ROLE TRANSFER</p>
          <h2>${esc(t("cl.c3_title"))}</h2>
          <p>${esc(t("cl.c3_sub"))}</p>
        </div>

        <div class="cl-gens" style="margin-bottom:18px">
          <div class="cl-gen">
            <div class="cl-gen-top"><span>SOURCE A · BENCHMARKS</span><span>8 SUITES</span></div>
            <b>${zhMode ? "从外部单岗位基准提炼技能" : "Skills from Single-Role Benchmarks"}</b>
            <p>${zhMode ? "从 ASI-Bench、CausalDS、EXP-Bench、FLAWS、PaperAudit 等 8 套公开单岗位基准的成败样本中，提炼跨领域实验规范、统计检验与常见谬误核查表。" : "Synthesizes domain-general experimental checklists, statistical tests, and flaw-detection rules from 8 external single-role benchmarks."}</p>
          </div>
          <div class="cl-gen">
            <div class="cl-gen-top"><span>SOURCE B · TRAJECTORIES</span><span>WORLD LOGS</span></div>
            <b>${zhMode ? "从历史端到端科研轨迹提炼技能" : "Skills from World Trajectories"}</b>
            <p>${zhMode ? "从历史端到端科研运行中的返工记录、审稿打回意见与代码溯源核查中，针对性提炼多岗位交接协议、图表自检脚本与数值防伪规程。" : "Extracts targeted handoff protocols, figure self-checks, and numerical verification scripts from historical research trajectories and review rejections."}</p>
          </div>
          <div class="cl-gen">
            <div class="cl-gen-top"><span>SOURCE A+B → 5 ROLES</span><span>139 CARDS</span></div>
            <b>${zhMode ? "双源联合合成并挂载至 5 个核心岗位" : "Joint Synthesis Mounted onto 5 Core Roles"}</b>
            <p>${zhMode ? `将 70 道基准样本与 59 条科研轨迹融合为 139 张结构化经验卡，定向装配至 5 个岗位：${fiveRolesList}。` : `Fuses 70 benchmark items and 59 trajectories into 139 experience cards targeting 5 named roles: ${fiveRolesList}.`}</p>
          </div>
        </div>

        <div class="dist-grid-2">
          <div class="dist-card">
            <h3>${zhMode ? "单智能体挂载五岗位技能包后的端到端增益" : "Single-Agent Gains from Mounted 5-Role Skillpacks"}</h3>
            <p class="dist-sub">${zhMode ? "对比挂载技能包后的单智能体与同模型原生无技能包基线（全 10 道端到端研究题双序盲审）。" : "Compares skillpack-equipped single agents against their native unpacked baseline across all 10 E2E tasks."}</p>
            <div class="dist-kpis">
              <div class="dist-kpi k-ok">
                <small>${zhMode ? "双源技能包 Pi vs 原生 Pi (GPT-6.2)" : "Dual-Source Pi vs Base Pi (GPT-6.2)"}</small>
                <b>${esc(wtlText(piJoint.overall))}</b>
                <em>${fmtPct(piJoint.overall?.win_rate, 0)} win · ${fmtPct(piJoint.overall?.non_loss_rate, 0)} non-loss</em>
              </div>
              <div class="dist-kpi k-std">
                <small>${zhMode ? "轨迹技能包 CC vs 原生 CC (Sonnet 5.5)" : "Trajectory CC vs Base CC (Sonnet 5.5)"}</small>
                <b>${esc(wtlText(ccTraj.overall))}</b>
                <em>${fmtPct(ccTraj.overall?.win_rate, 0)} win · ${fmtPct(ccTraj.overall?.non_loss_rate, 0)} non-loss</em>
              </div>
              <div class="dist-kpi k-priv">
                <small>${zhMode ? "双源技能包 · 方法严谨度胜率" : "Dual-Source · Soundness Non-Loss"}</small>
                <b>${esc(wtlText(piJoint.dimensions?.soundness))}</b>
                <em>${fmtPct(piJoint.dimensions?.soundness?.non_loss_rate, 0)} non-loss</em>
              </div>
            </div>
            <div class="dist-rows">
              ${renderPairRow(
                zhMode ? "单智能体 Pi + 基准与轨迹双源技能包 vs 原生无包 Pi" : "Single-Agent Pi + Dual-Source Skillpacks vs Unpacked Pi",
                zhMode ? "GPT-6.2 Sol · 70 基准样本 + 59 科研轨迹合成 139 张经验卡" : "GPT-6.2 Sol · 70 benchmark items + 59 trajectories → 139 cards",
                piJoint
              )}
              ${renderPairRow(
                zhMode ? "方法严谨度：双源技能包 Pi vs 原生无包 Pi" : "Methodological Soundness: Dual-Source Pi vs Unpacked Pi",
                zhMode ? "GPT-6.2 Sol · 显著补齐单智能体实验设计与检验短板" : "GPT-6.2 Sol · Closes single-agent experimental rigor gaps",
                piJoint.dimensions?.soundness
              )}
              ${renderPairRow(
                zhMode ? "实验结果维度：双源技能包 Pi vs 原生无包 Pi" : "Empirical Results: Dual-Source Pi vs Unpacked Pi",
                zhMode ? "GPT-6.2 Sol · 全 10 道端到端研究题" : "GPT-6.2 Sol · All 10 E2E research tasks",
                piJoint.dimensions?.results || piJoint
              )}
              ${renderPairRow(
                zhMode ? "单智能体 Claude Code + 轨迹提炼技能包 vs 原生无包 CC" : "Single-Agent Claude Code + Trajectory Packs vs Unpacked CC",
                zhMode ? "Claude Sonnet 5.5 · 历史世界轨迹提炼技能迁移至单智能体" : "Claude Sonnet 5.5 · World-trajectory skills transferred to single agent",
                ccTraj
              )}
            </div>
          </div>

          <div class="dist-card">
            <h3>${zhMode ? "8 岗位 ResearchWorld 上的三类技能来源对比" : "Skill Provenance Comparison on 8-Role ResearchWorld"}</h3>
            <p class="dist-sub">${zhMode ? "在相同 8 岗位协作架构上，对比注入不同来源五岗技能包与无技能包 8 岗位基线。" : "Compares 8-role ResearchWorld equipped with benchmark, trajectory, or dual-source 5-role skillpacks against unpacked 8-role RW."}</p>
            <div class="dist-rows">
              ${renderPairRow(
                zhMode ? "8 岗 RW + 外部基准提炼技能包 vs 无包 8 岗 RW" : "8-Role RW + Benchmark-Derived Packs vs Unpacked 8-Role RW",
                zhMode ? "Claude Sonnet 5.5 · 源自 8 套外部单岗位基准 · 5 岗挂载" : "Claude Sonnet 5.5 · Distilled from 8 external benchmarks · 5 roles",
                rwClaudeBench
              )}
              ${renderPairRow(
                zhMode ? "8 岗 RW + 历史轨迹提炼技能包 vs 无包 8 岗 RW" : "8-Role RW + Trajectory-Derived Packs vs Unpacked 8-Role RW",
                zhMode ? "Claude Sonnet 5.5 · 源自历史科研世界运行轨迹 · 5 岗挂载" : "Claude Sonnet 5.5 · Distilled from historical world trajectories · 5 roles",
                rwClaudeTraj
              )}
              ${renderPairRow(
                zhMode ? "历史轨迹技能包 · 方法严谨度 vs 无包 8 岗 RW" : "Trajectory Packs · Soundness vs Unpacked 8-Role RW",
                zhMode ? "Claude Sonnet 5.5 · 针对性修复跨岗实验验证薄弱点" : "Claude Sonnet 5.5 · Targets cross-role verification failure modes",
                rwClaudeTraj.dimensions?.soundness
              )}
              ${renderPairRow(
                zhMode ? "8 岗 RW + 双源五岗技能包 · 一致性 vs 无包 8 岗 RW" : "8-Role RW + Dual-Source Packs · Consistency vs Unpacked RW",
                zhMode ? "GPT-6.2 Sol · 全 10 题 0/604 数值零差错 · 一致性 100% 不败" : "GPT-6.2 Sol · 0/604 numerical discrepancies · 100% consistency non-loss",
                rwGptJoint.dimensions?.consistency || rwGptJoint
              )}
              ${renderPairRow(
                zhMode ? "8 岗 RW + 双源五岗技能包 · 方法严谨度 vs 无包 8 岗 RW" : "8-Role RW + Dual-Source Packs · Soundness vs Unpacked RW",
                zhMode ? "GPT-6.2 Sol · 严谨度与结果维度均保持 80% 不败率" : "GPT-6.2 Sol · 80% non-loss on soundness and empirical results",
                rwGptJoint.dimensions?.soundness || rwGptJoint
              )}
            </div>
            <div class="dist-callout">
              <b>${zhMode ? "不同来源技能的互补机制：" : "How the Two Sources Complement Each Other:"}</b>
              ${zhMode
                ? "外部单岗位基准提供跨领域通用实验与统计规范（使 Claude 8 岗位取得 7W–1T–2L 净胜）；历史科研轨迹提供贴合多岗位协作流程的门禁自检协议；两者联合合成的五岗技能包既把单智能体胜率拉升至 6W–0T–4L，又在 GPT-6.2 8 岗位系统上达成全 10 题 0/604 数值零差错。"
                : "External benchmarks contribute cross-domain statistical and experimental standards (7W–1T–2L on Claude 8-Role), while world trajectories contribute workflow-specific gate checks; combining both lifts Single-Agent to 6W–0T–4L and achieves 0/604 numerical discrepancies on 8-Role GPT-6.2."}
            </div>
          </div>
        </div>
        <figcaption class="chart-caption">
          ${
            zhMode
              ? `图注：五岗技能包统一挂载于 ${fiveRolesList}。每行 W–T–L 均相对于同底座模型无外挂技能包的对照系统计算。`
              : `Caption: Five-role skillpacks equip ${fiveRolesList}. Every W–T–L row is measured against the corresponding unpacked baseline on the same foundation model.`
          }
        </figcaption>
      </section>`
    : "";

  const clHeadSpec = renderRwHeadSpec(zhMode ? "三大实证发现速查" : "EMPIRICAL AXES", [
    { label: zhMode ? "维度一 · 组织分工" : "AXIS 01 · DIVISION", value: zhMode ? "8 → 4 → 2 → 1 同题岗位消融" : "8 → 4 → 2 → 1 Role Ablation", href: "#/claims?tab=claim1" },
    { label: zhMode ? "维度二 · 快照分叉" : "AXIS 02 · FORKING", value: zhMode ? `${fmtInt(c2.continuations_count || 58)} 条快照分叉因果传导` : `${fmtInt(c2.continuations_count || 58)} Snapshot Fork Branches`, href: "#/claims?tab=claim2" },
    { label: zhMode ? "维度三 · 技能演化" : "AXIS 03 · SKILLS", value: zhMode ? "基准 + 轨迹双源五岗迁移" : "5-Role Dual-Source Transfer", href: "#/claims?tab=claim3" },
  ]);

  return `
  <header class="page-head">
    <p class="kicker">${esc(t("cl.kicker"))}</p>
    <h1>${esc(t("cl.title"))}</h1>
    <p class="lead">${esc(t("cl.lead"))}</p>
    <div style="margin-top:16px">
      <div class="seg">
        ${[
          ["all", t("cl.tab_all")],
          ["claim1", t("cl.tab_c1")],
          ["claim2", t("cl.tab_c2")],
          ["claim3", t("cl.tab_c3")],
        ]
          .map(
            ([k, lbl]) =>
              `<button type="button" class="${tab === k ? "on" : ""}" data-claim-tab="${k}">${esc(lbl)}</button>`
          )
          .join("")}
      </div>
    </div>
    ${clHeadSpec}
  </header>
  ${tab === "all" ? `<section class="section tight">${renderClosedLoopFlywheel(sc)}</section>` : ""}
  ${c1Html}
  ${c2Html}
  ${c3Html}`;
}

export function renderTasksPage(sc, state = {}) {
  const tab = state.taskKindTab || "e2e";
  const q = String(state.taskQuery || "").trim().toLowerCase();

  const tasks = (sc.e2e_tasks || []).filter((tk) => {
    if (!q) return true;
    const hay = `${tk.id} ${taskShortName(sc, tk.id)} ${tk.title} ${tk.title_en} ${L(tk.domain)} ${tk.excerpt || ""} ${tk.original_title || ""}`.toLowerCase();
    return hay.includes(q);
  });

  const benches = (sc.benchmarks || []).filter((b) => {
    if (!q) return true;
    return `${b.id} ${b.title} ${L(b.short_name)} ${L(b.summary)} ${b.role_target} ${b.venue || ""} ${b.paper_title || ""}`.toLowerCase().includes(q);
  });

  const tkSpec = getRwSiteSpec(sc);
  const zhTk = CFG.lang === "zh";
  const tkHeadSpec = renderRwHeadSpec(zhTk ? "题库与双平面隔离" : "SUITE & ISOLATION", [
    { label: zhTk ? "端到端课题" : "E2E RESEARCH", value: zhTk ? `${tkSpec.e2eTasksCount} 道 NeurIPS 2026 时间屏蔽题` : `${tkSpec.e2eTasksCount} NeurIPS 2026 Tasks`, href: "#/compare" },
    { label: zhTk ? "单岗位基准" : "ROLE BENCHMARKS", value: zhTk ? `${tkSpec.benchmarksCount} 套外部公开单岗位基准` : `${tkSpec.benchmarksCount} External Role Suites` },
    { label: zhTk ? "防泄漏网关" : "TIME SHIELD", value: zhTk ? "候选侧与评测侧物理分离 →" : "Candidate / Evaluator Split →", href: "#/guide" },
  ]);

  return `
  <header class="page-head">
    <p class="kicker">${esc(t("tk.kicker"))}</p>
    <h1>${esc(t("tk.title"))}</h1>
    <p class="lead">${esc(t("tk.lead"))}</p>
    ${tkHeadSpec}
  </header>
  <section class="section tight tasks-wide-sec">
    <div class="filters">
      <div class="seg">
        <button type="button" class="${tab === "e2e" ? "on" : ""}" data-task-tab="e2e">${esc(t("tk.tab_e2e"))} (${(sc.e2e_tasks || []).length})</button>
        <button type="button" class="${tab === "bench" ? "on" : ""}" data-task-tab="bench">${esc(t("tk.tab_bench"))} (${(sc.benchmarks || []).length})</button>
      </div>
      <input type="search" id="tasks-filter-input" value="${esc(state.taskQuery || "")}" placeholder="${esc(t("tk.search_ph"))}">
      <span class="count">${tab === "e2e" ? tasks.length : benches.length} shown</span>
    </div>

    ${
      tab === "e2e"
        ? `<div class="task-grid e2e-paper-grid">${tasks.map((tk) => renderTaskCard(sc, tk)).join("")}</div>`
        : `<div class="bench-grid">${benches.map((b) => renderBenchmarkCard(b)).join("")}</div>`
    }
  </section>`;
}

export function renderTaskDetailContent(taskSummary, taskDoc, sc, state = {}) {
  const plane = state.taskPlane || "candidate";
  const candFiles = (taskDoc && taskDoc.candidate) || [];
  const evalFiles = (taskDoc && taskDoc.evaluator) || [];
  const activeList = plane === "evaluator" ? evalFiles : candFiles;
  const selFile = state.taskFile && activeList.some((f) => f.name === state.taskFile)
    ? state.taskFile
    : activeList[0]?.name || "";
  const fileObj = activeList.find((f) => f.name === selFile) || activeList[0];

  const taskRuns = (sc.runs_catalog || []).filter((r) => r.task === taskSummary.id);
  const feat = taskSummary.featured_run_id || taskRuns.find((r) => r.paper_pdf)?.run_id;
  const shortLbl = taskShortName(sc, taskSummary.id);

  return `
  <div>
    <div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:8px">
      <span class="pill s"><b>${esc(shortLbl)}</b></span>
      <span class="pill">${esc(L(taskSummary.domain))}</span>
      ${taskSummary.time_cutoff ? `<span class="pill p">${esc(t("tk.cutoff"))}: ${esc(taskSummary.time_cutoff)}</span>` : ""}
    </div>
    <h2 style="margin:0;font:750 26px/1.18 var(--display)">${esc(
      stripTags(CFG.lang === "zh" ? taskSummary.title : taskSummary.title_en || taskSummary.title)
    )}</h2>
    ${
      taskSummary.original_title
        ? `<p class="muted" style="margin:6px 0 0;font-size:13.5px">NeurIPS 2026 Anchor: “${esc(stripTags(taskSummary.original_title))}”</p>`
        : ""
    }
    <div style="display:flex;flex-wrap:wrap;gap:10px;margin-top:14px">
      <a class="btn small primary" href="#/compare/${encodeURIComponent(taskSummary.id)}" data-close-drawer="1">⚖ ${esc(t("cp.open_compare"))} →</a>
      ${
        feat
          ? `<a class="btn small" href="#/run/${encodeURIComponent(feat)}" data-close-drawer="1">▶ ${esc(t("hero.cta_replay"))}</a>`
          : ""
      }
    </div>

    <dl class="spec-strip">
      <div><dt>${esc(t("tk.cutoff"))}</dt><dd>${esc(taskSummary.time_cutoff || "–")}</dd></div>
      <div><dt>${CFG.lang === "zh" ? "来源会议" : "SOURCE VENUE"}</dt><dd>${esc(cleanVenueName(taskSummary.original_venue, taskSummary.original_year))}</dd></div>
      <div><dt>${CFG.lang === "zh" ? "研究领域" : "DOMAIN"}</dt><dd>${esc(L(taskSummary.domain))}</dd></div>
      <div><dt>${CFG.lang === "zh" ? "公开论文" : "MANUSCRIPTS"}</dt><dd>${fmtInt(taskSummary.papers_count || 0)}</dd></div>
    </dl>

    <div style="margin-top:20px" class="pkg-shell">
      <div class="pkg-head">
        <div class="seg">
          <button type="button" class="${plane === "candidate" ? "on" : ""}" data-task-plane="candidate">${esc(t("tk.cand_side"))}</button>
          <button type="button" class="${plane === "evaluator" ? "on" : ""}" data-task-plane="evaluator">${esc(t("tk.eval_side"))}</button>
          <button type="button" class="${plane === "runs" ? "on" : ""}" data-task-plane="runs">${esc(t("tk.sys_runs"))} (${taskRuns.filter((r) => r.paper_pdf).length || taskRuns.length})</button>
        </div>
      </div>

      ${
        plane === "runs"
          ? `<div class="pkg-body">
              <div style="padding:10px 14px;border-bottom:1px solid var(--line);display:flex;align-items:center;justify-content:flex-end;gap:10px;background:var(--bg)">
                <a class="btn small primary" href="#/compare/${encodeURIComponent(taskSummary.id)}" data-close-drawer="1">⚖ ${esc(t("cp.open_compare"))} →</a>
              </div>
              <table class="runs-table" style="min-width:0">
                <thead>
                  <tr>
                    <th>System</th>
                    <th>Status</th>
                    <th>${esc(t("rn.col_metrics"))}</th>
                    <th>Replay</th>
                  </tr>
                </thead>
                <tbody>
                  ${taskRuns
                    .slice(0, 30)
                    .map((r) => {
                      const bs = r.blind_summary || r.v7_summary;
                      const disp = r.condition_display ? L(r.condition_display) : r.condition || r.system;
                      return `<tr>
                        <td><b>${esc(disp)}</b><div class="muted mono" style="font-size:11px">${esc(r.run_id)}</div></td>
                        <td><span class="pill ${r.status === "completed" ? "ok" : ""}">${esc(r.live ? "live" : r.status)}</span></td>
                        <td class="mono">${bs?.total ? `${bs.w}W-${bs.t}T-${bs.l}L` : "–"}</td>
                        <td><a class="pill s" href="#/run/${encodeURIComponent(r.run_id)}" data-close-drawer="1">▶ ${esc(t("tk.watch"))}</a></td>
                      </tr>`;
                    })
                    .join("")}
                </tbody>
              </table>
            </div>`
          : `<div class="pkg-subbar">
              <span>${esc(plane === "candidate" ? t("tk.cand_notice") : t("tk.eval_notice"))}</span>
              <div class="pkg-tabs">
                ${activeList
                  .map(
                    (f) =>
                      `<button type="button" class="pkg-tab ${f.name === (fileObj && fileObj.name) ? "on" : ""}" data-task-file="${esc(
                        f.name
                      )}">${esc(f.name)}</button>`
                  )
                  .join("")}
              </div>
            </div>
            <div class="pkg-body">
              ${
                !taskDoc
                  ? `<div class="run-loading"><span class="spin"></span><span>Loading package…</span></div>`
                  : fileObj && fileObj.text != null
                  ? `<pre class="pkg-code">${esc(fileObj.text)}</pre>`
                  : `<div class="empty-state">${esc((fileObj && fileObj.unshown) || "–")}</div>`
              }
            </div>`
      }
    </div>
  </div>`;
}

export function renderRunsPage(sc, state = {}) {
  const sysFilter = state.runsSys || "all";
  const taskFilter = state.runsTask || "all";
  const onlyPdf = state.runsOnlyPdf !== false;
  const q = String(state.runsQuery || "").trim().toLowerCase();

  const all = (sc.runs_catalog || []).filter((r) => r.task_kind === "e2e");
  const filtered = all.filter((r) => {
    if (sysFilter === "rw" && r.system !== "researchworld") return false;
    if (sysFilter === "solo" && r.system === "researchworld") return false;
    if (taskFilter !== "all" && r.task !== taskFilter) return false;
    if (onlyPdf && !r.paper_pdf && !r.live) return false;
    if (q) {
      const disp = r.condition_display ? L(r.condition_display) : "";
      const tShort = taskShortName(sc, r.task);
      const hay = `${r.run_id} ${r.task} ${tShort} ${disp} ${r.condition || ""} ${r.series || ""} ${r.system} ${r.model || ""}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  const rnSpec = getRwSiteSpec(sc);
  const zhRn = CFG.lang === "zh";
  const curTaskLabel =
    taskFilter === "all"
      ? zhRn
        ? `全部 ${(sc.e2e_tasks || []).length || 10} 道课题`
        : `All ${(sc.e2e_tasks || []).length || 10} Tasks`
      : `${taskShortName(sc, taskFilter)}`;
  const rnHeadSpec = renderRwHeadSpec(zhRn ? "公开回放与成稿规模" : "REPLAY ARCHIVE", [
    { label: zhRn ? "端到端运行总数" : "PUBLIC E2E RUNS", value: `${rnSpec.runsFormatted} runs` },
    { label: zhRn ? "覆盖执行架构" : "ARCHITECTURES", value: zhRn ? "8 岗组织 · 单智能体 · 流水线 · 主从" : "8-Role · Solo · Pipeline · Hub" },
    { label: zhRn ? "分屏审阅能力" : "SPLIT STAGE", value: zhRn ? "PDF 画布 + 拓扑 + 代码溯源 →" : "PDF + Topology + Code Trace →", href: "#/compare" },
  ]);

  return `
  <header class="page-head">
    <p class="kicker">${esc(t("rn.kicker"))}</p>
    <h1>${esc(t("rn.title"))}</h1>
    <p class="lead">${esc(t("rn.lead"))}</p>
    ${rnHeadSpec}
  </header>
  <section class="section tight">
    <div class="filters rw-runs-filters">
      <div class="seg">
        <button type="button" class="${sysFilter === "all" ? "on" : ""}" data-runs-sys="all">${esc(t("rn.filter_all_sys"))}</button>
        <button type="button" class="${sysFilter === "rw" ? "on" : ""}" data-runs-sys="rw">${esc(t("rn.filter_rw"))}</button>
        <button type="button" class="${sysFilter === "solo" ? "on" : ""}" data-runs-sys="solo">${esc(t("rn.filter_solo"))}</button>
      </div>
      <div class="rw-cselect" id="runs-task-cselect">
        <button type="button" class="rw-cselect-btn" data-rw-cselect-toggle="1">
          <span>${esc(curTaskLabel)}</span>
          <span class="mono muted">▾</span>
        </button>
        <div class="rw-cselect-menu" id="runs-task-cselect-menu" hidden>
          <button type="button" class="rw-cselect-opt ${taskFilter === "all" ? "on" : ""}" data-runs-task="all">${zhRn ? `全部 ${(sc.e2e_tasks || []).length || 10} 道研究课题` : `All ${(sc.e2e_tasks || []).length || 10} Research Tasks`}</button>
          ${(sc.e2e_tasks || [])
            .map(
              (tk) =>
                `<button type="button" class="rw-cselect-opt ${taskFilter === tk.id ? "on" : ""}" data-runs-task="${esc(tk.id)}">${esc(taskShortName(sc, tk.id))} · ${esc(stripTags(zhRn ? tk.title : tk.title_en || tk.title))}</button>`
            )
            .join("")}
        </div>
      </div>
      <button type="button" class="chip ${onlyPdf ? "on" : ""}" data-runs-pdf-toggle="1">📄 ${esc(t("rn.only_pdf"))}</button>
      <input type="search" id="runs-search-input" value="${esc(state.runsQuery || "")}" placeholder="${esc(t("rn.search_ph"))}">
      <span class="count">${filtered.length} / ${all.length}</span>
    </div>

    <div class="runs-table-wrap">
      <table class="runs-table">
        <thead>
          <tr>
            <th>${esc(t("rn.col_run"))}</th>
            <th>${esc(t("rn.col_task"))}</th>
            <th>${esc(t("rn.col_metrics"))}</th>
            <th>${esc(t("rn.col_cost"))}</th>
            <th>${esc(t("rn.col_action"))}</th>
          </tr>
        </thead>
        <tbody>
          ${filtered
            .slice(0, 120)
            .map((r) => {
              const bs = r.blind_summary || r.v7_summary;
              const bsTxt = bs?.total ? `${bs.w}W-${bs.t}T-${bs.l}L` : "–";
              const disp = r.condition_display ? L(r.condition_display) : r.condition || r.system;
              const archLbl = archBadgeLabel(inferArchKind(r), r.system === "researchworld" ? 8 : 1);
              return `<tr>
                <td>
                  <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
                    <b>${esc(disp)}</b>
                    <span class="pill ${r.system === "researchworld" ? "s" : "p"}">${esc(archLbl)}</span>
                    ${r.live ? `<span class="pill warn">LIVE</span>` : ""}
                  </div>
                  <div class="muted mono" style="font-size:11.5px;margin-top:3px">${esc(r.run_id)}${r.model ? ` · ${esc(r.model)}` : ""}</div>
                </td>
                <td><a class="pill s" href="#/compare/${encodeURIComponent(r.task || "")}">${esc(taskShortName(sc, r.task))}</a></td>
                <td class="mono">
                  <span>Blind: <b>${esc(bsTxt)}</b></span>
                </td>
                <td class="mono">${fmtHours(r.wall_s)} wall · ${fmtHours(r.model_s)} model</td>
                <td>
                  <a class="btn small primary" href="#/run/${encodeURIComponent(r.run_id)}">▶ ${esc(t("rn.enter_stage"))}</a>
                </td>
              </tr>`;
            })
            .join("")}
        </tbody>
      </table>
    </div>
  </section>`;
}

export function renderRunRightColumn(replay, state = {}) {
  const rawRight = state.stageRight || "steps";
  const rightTab = rawRight === "v7" ? "blind" : rawRight;
  const roleFilter = state.stageRole || "all";
  const kindFilter = state.stageKind || "all";
  const archKind = inferArchKind(replay);
  const isMultiUnit = archKind === "round_table" || archKind === "staged_pipeline" || archKind === "hub_subagents";

  const allSteps = replay.timeline || [];
  const filteredSteps = allSteps.filter((s) => {
    if (isMultiUnit && roleFilter !== "all" && s.role !== roleFilter) return false;
    if (kindFilter !== "all" && s.kind !== kindFilter) return false;
    return true;
  });
  const curIdx = Math.max(0, Math.min(filteredSteps.length - 1, Number(state.stageStepIdx || 0)));
  const blindList = replay.blind_reviews || replay.v7_reviews || [];

  const allUnitLabel =
    archKind === "staged_pipeline"
      ? t("rs.all_phases")
      : archKind === "hub_subagents"
      ? t("rs.all_subagents")
      : t("rs.all_roles");
  const collabChipLabel = archKind === "round_table" ? t("rs.kind_collaborate") : t("rs.kind_delegate");
  const actionKinds = isMultiUnit
    ? [
        ["all", t("rs.kind_all")],
        ["collaborate", collabChipLabel],
        ["research", t("rs.kind_research")],
        ["experiment", t("rs.kind_experiment")],
        ["code", t("rs.kind_code")],
        ["write", t("rs.kind_write")],
      ]
    : [
        ["all", t("rs.kind_all")],
        ["research", t("rs.kind_research")],
        ["experiment", t("rs.kind_experiment")],
        ["code", t("rs.kind_code")],
        ["write", t("rs.kind_write")],
      ];

  let rightBody = "";
  if (rightTab === "blind") {
    rightBody = `<div class="run-log-scroll">
      ${
        blindList.length
          ? blindList
              .map((rv) => {
                const vd = rv.verdicts || {};
                const pillFor = (x) =>
                  x === "win" ? "ok" : x === "tie" ? "warn" : x === "loss" ? "bad" : "";
                const oppLabel = rv.opponent_display ? L(rv.opponent_display) : rv.opponent_condition || rv.opponent_paper;
                return `<div class="blind-card">
                  <div style="display:flex;flex-wrap:wrap;gap:6px;align-items:center;justify-content:space-between">
                    <b>vs ${esc(oppLabel)}</b>
                    <div style="display:flex;gap:5px;flex-wrap:wrap">
                      ${["overall", "novelty", "soundness", "results", "consistency"]
                        .filter((d) => vd[d])
                        .map((d) => `<span class="pill ${pillFor(vd[d])}">${esc(d)}: ${esc(vd[d].toUpperCase())}</span>`)
                        .join("")}
                    </div>
                  </div>
                  ${(rv.sessions || [])
                    .map(
                      (ss) => `<div style="display:grid;gap:6px">
                        <div class="mono muted" style="font-size:11px">Order ${esc(ss.order || "AB")} (${esc(ss.A)} vs ${esc(ss.B)})</div>
                        ${
                          ss.parts?.overall?.reasons
                            ? `<div style="font-size:12.8px;line-height:1.55;color:var(--ink-2)">${esc(ss.parts.overall.reasons)}</div>`
                            : ""
                        }
                        ${(ss.traced || [])
                          .slice(0, 4)
                          .map(
                            (tr) => `<div class="blind-traced">
                              <div class="mono"><b>${esc(tr.number || "")}</b> ${tr.as_stated === true ? `<span class="pill ok">${CFG.lang === "zh" ? "与代码一致" : "Verified in Code"}</span>` : tr.as_stated === false ? `<span class="pill bad">${CFG.lang === "zh" ? "数值不符" : "Mismatch"}</span>` : ""}</div>
                              ${tr.computes ? `<div class="muted">${esc(tr.computes)}</div>` : ""}
                              <div class="chips">
                                ${(tr.places || [])
                                  .map(
                                    (pl) =>
                                      `<span class="pill ${pl.verified ? "ok" : ""}">${esc(pl.kind || "file")}: ${esc(pl.path || "")}</span>`
                                  )
                                  .join("")}
                              </div>
                            </div>`
                          )
                          .join("")}
                      </div>`
                    )
                    .join("")}
                </div>`;
              })
              .join("")
          : `<div class="empty-state">No paired blind-review records for this run ID yet.</div>`
      }
    </div>`;
  } else {
    const singleSlug = (replay.roles_graph?.nodes || [])[0]?.slug || replay.system || "agent";
    rightBody = `
      <div class="rl-player">
        <button type="button" class="btn small ${state.stagePlaying ? "primary" : ""}" data-stage-play="1">${
          state.stagePlaying ? `⏸ ${esc(t("rs.pause"))}` : `▶ ${esc(t("rs.play"))}`
        }</button>
        <button type="button" class="btn small" data-stage-prev="1">◀</button>
        <button type="button" class="btn small" data-stage-next="1">▶</button>
        <input type="range" id="stage-scrubber" min="0" max="${Math.max(0, filteredSteps.length - 1)}" value="${curIdx}">
        <span>${filteredSteps.length ? curIdx + 1 : 0}/${filteredSteps.length}</span>
      </div>
      <div class="rl-bar">
        ${
          isMultiUnit
            ? `<select id="stage-role-select" style="height:30px;border-radius:999px;padding:0 10px;border:1px solid var(--line-2);background:var(--surface);font-size:12px">
                <option value="all">${esc(allUnitLabel)}</option>
                ${(replay.roles_graph?.nodes || [])
                  .map((n) => `<option value="${esc(n.id)}" ${roleFilter === n.id ? "selected" : ""}>${esc(n.slug || n.short || n.id)} (${n.commands || n.turns || 0})</option>`)
                  .join("")}
              </select>`
            : ""
        }
        ${actionKinds
          .map(
            ([k, lbl]) =>
              `<button type="button" class="chip ${kindFilter === k ? "on" : ""}" style="padding:4px 10px;font-size:11.5px" data-stage-kind="${k}">${esc(lbl)}</button>`
          )
          .join("")}
      </div>
      <div class="run-log-scroll" id="stage-log-scroll">
        ${
          filteredSteps.length
            ? filteredSteps
                .map((st, idx) => {
                  const unitTag = isMultiUnit ? RW_DEFAULT_SLUGS[st.role] || st.role || "agent" : singleSlug;
                  return `<div class="rstep k-${esc(st.kind || "research")} ${idx === curIdx ? "current" : ""}" data-step-idx="${idx}">
                    <div class="rstep-h">
                      <span class="st-idx">#${idx + 1}</span>
                      <span class="st-role">${esc(unitTag)}</span>
                      <span class="pill">${esc(st.kind || "step")} · ${esc(st.tool || "")}</span>
                      <span class="st-time">${fmtElapsed(st.elapsed_s)}</span>
                    </div>
                    <div class="rstep-title">${esc(st.title || "")}</div>
                    ${
                      idx === curIdx && st.detail && st.detail !== st.title
                        ? `<pre class="rstep-detail">${esc(st.detail)}</pre>`
                        : ""
                    }
                    ${st.output ? `<div class="rstep-out">${esc(st.output)}</div>` : ""}
                  </div>`;
                })
                .join("")
            : `<div class="empty-state">–</div>`
        }
      </div>`;
  }

  return `<div class="rv-head">
      <div class="seg">
        <button type="button" class="${rightTab === "steps" ? "on" : ""}" data-stage-right="steps">▶ ${esc(t("rs.right_steps"))} (${allSteps.length})</button>
        <button type="button" class="${rightTab === "blind" ? "on" : ""}" data-stage-right="blind">⚖ ${esc(t("rs.right_blind"))} (${blindList.length})</button>
      </div>
    </div>
    ${rightBody}`;
}

export function renderRunStagePage(replay, runMeta, sc, state = {}) {
  const art = replay.artifacts || {};
  const defaultLeft = art.paper_pdf ? "pdf" : "topo";
  const leftTab = state.stageLeft || defaultLeft;
  const roleFilter = state.stageRole || "all";
  const kindFilter = state.stageKind || "all";
  const theater = Boolean(state.stageTheater);
  const archKind = inferArchKind(replay);
  const isMultiUnit = archKind === "round_table" || archKind === "staged_pipeline" || archKind === "hub_subagents";

  const allSteps = replay.timeline || [];
  const filteredSteps = allSteps.filter((s) => {
    if (isMultiUnit && roleFilter !== "all" && s.role !== roleFilter) return false;
    if (kindFilter !== "all" && s.kind !== kindFilter) return false;
    return true;
  });
  const curIdx = Math.max(0, Math.min(filteredSteps.length - 1, Number(state.stageStepIdx || 0)));
  const activeStep = filteredSteps[curIdx] || allSteps[0] || null;
  const zoomPct = Math.round(Number(state.pdfZoom || 1) * 100);

  let leftBody = "";
  if (leftTab === "pdf") {
    leftBody = art.paper_pdf
      ? `<div class="pdf-stage" id="pdf-stage-host" data-pdf-rel="${esc(art.paper_pdf)}" data-pdf-run="${esc(replay.run_id)}">
          <div class="pdf-toolbar">
            <span id="pdf-page-badge">${esc(replay.run_id)}.pdf</span>
            <div class="pdf-toolbar-ctrls">
              <button type="button" class="pdf-zbtn" data-pdf-zoom="-0.15" aria-label="Zoom out">−</button>
              <button type="button" class="pdf-zbtn" data-pdf-zoom="fit">${zoomPct === 100 ? esc(t("rs.pdf_fit")) : `${zoomPct}%`}</button>
              <button type="button" class="pdf-zbtn" data-pdf-zoom="0.15" aria-label="Zoom in">+</button>
            </div>
          </div>
          <div class="pdf-pages" id="pdf-pages-host">
            <div class="run-loading" style="min-height:320px"><span class="spin"></span><span>${esc(t("rs.pdf_loading"))}</span></div>
          </div>
        </div>`
      : `<div class="art-pane"><div class="dist-callout">${esc(t("rs.no_pdf"))}</div></div>`;
  } else if (leftTab === "topo") {
    leftBody = renderSystemArchitectureView(replay, runMeta, activeStep, {
      selectedRole: roleFilter,
      kindFilter,
    });
  } else if (leftTab === "art") {
    const vecFigs = art.pdf_figures || [];
    leftBody = `<div class="art-pane">
      ${
        (art.figures && art.figures.length) || vecFigs.length
          ? `<div>
              <h4 style="margin:0 0 8px;font:700 14px/1.2 var(--display)">Figures (${(art.figures?.length || 0) + vecFigs.length})</h4>
              <div class="fig-grid">
                ${(art.figures || [])
                  .map(
                    (f) => `<div class="fig-card" data-zoom-src="${esc(dataUrl(f.url))}">
                      <img src="${esc(dataUrl(f.url))}" alt="${esc(f.path)}" loading="lazy">
                      <span title="${esc(f.path)}">${esc(f.path.split("/").pop())}</span>
                    </div>`
                  )
                  .join("")}
                ${vecFigs
                  .map(
                    (f) => `<div class="fig-card" data-open-pdf="${esc(f.url)}">
                      <div style="aspect-ratio:4/3;background:#fff;display:grid;place-items:center"><canvas data-cmp-fig-pdf="${esc(f.url)}" style="max-width:100%;max-height:100%"></canvas></div>
                      <span title="${esc(f.path)}">${esc(f.path.split("/").pop())} ↗</span>
                    </div>`
                  )
                  .join("")}
              </div>
            </div>`
          : ""
      }
      <div>
        <h4 style="margin:0 0 8px;font:700 14px/1.2 var(--display)">LaTeX & Delivered Code (${(art.tex_files?.length || 0) + (art.code_files?.length || 0)})</h4>
        <div class="chips">
          ${[...(art.tex_files || []), ...(art.code_files || [])]
            .slice(0, 28)
            .map(
              (f) =>
                `<a class="pill" href="${esc(dataUrl(f.url))}" target="_blank" rel="noopener">${esc(f.path)} ↗</a>`
            )
            .join("")}
        </div>
      </div>
    </div>`;
  } else {
    const w = replay.world || {};
    leftBody = w.world_url
      ? `<iframe class="rv-out-frame" src="${esc(w.world_url)}" title="HuTian World"></iframe>`
      : `<div class="art-pane">
          <div class="dist-callout">${esc(t("rs.world_unpub", { wid: w.world_id || replay.run_id }))}</div>
        </div>`;
  }

  const sp = replay.spend || {};
  const nc = runMeta?.number_check;
  const prov =
    nc && nc.total
      ? `${nc.source_match || 0}/${nc.total} (${Math.round(((nc.source_match || 0) / nc.total) * 100)}%)`
      : "–";
  const blindList = replay.blind_reviews || replay.v7_reviews || [];
  const bs = runMeta?.blind_summary || runMeta?.v7_summary;
  const blindSummaryTxt = bs?.total ? `${bs.w}W–${bs.t}T–${bs.l}L` : String(blindList.length);
  const condLabel = replay.condition_display
    ? L(replay.condition_display)
    : runMeta?.condition_display
    ? L(runMeta.condition_display)
    : replay.condition || replay.system;

  return `<section class="section run-wrap">
    <div class="breadcrumb">
      <a href="#/runs">← ${esc(t("rs.back"))}</a>
      <span>/</span>
      <a href="#/compare/${encodeURIComponent(replay.task || "")}">${esc(taskShortName(sc, replay.task))}</a>
      <span>/</span>
      <span>${esc(replay.run_id)}</span>
    </div>

    <div class="run-top-head">
      <div>
        <div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center">
          <span class="pill s"><b>${esc(taskShortName(sc, replay.task))}</b></span>
          <span class="pill ${replay.status === "completed" ? "ok" : ""}">${esc(replay.live ? "LIVE" : replay.status)}</span>
          ${replay.audit?.tier ? `<span class="pill ok">${esc(formatLeakageStatus(replay.audit.tier))}</span>` : ""}
        </div>
        <h1>${esc(taskShortName(sc, replay.task))} · ${esc(condLabel)}</h1>
        <div class="muted mono" style="font-size:12px;margin-top:4px">${esc(replay.run_id)}</div>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap">
        <a class="btn small" href="#/compare/${encodeURIComponent(replay.task || "")}">⚖ ${esc(t("nav.compare"))}</a>
        ${
          art.paper_pdf
            ? `<button type="button" class="btn small primary" data-open-pdf="${esc(art.paper_pdf)}">📄 ${esc(t("rs.open_pdf"))} ↗</button>
               <button type="button" class="btn small" data-download-pdf="${esc(art.paper_pdf)}" data-download-name="${esc(replay.run_id)}.pdf">⬇ ${esc(t("rs.download_pdf"))}</button>`
            : ""
        }
        <button type="button" class="btn small" data-stage-theater="1">⇔ ${esc(t("rs.theater"))}</button>
      </div>
    </div>

    <div class="run-strip">
      <div><small>ARCHITECTURE</small><b>${esc(archBadgeLabel(archKind, (replay.roles_graph?.nodes || []).length || 8))}</b></div>
      <div><small>WALL / MODEL</small><b>${fmtHours(sp.wall_s)} / ${fmtHours(sp.model_s)}</b></div>
      <div><small>PROVENANCE</small><b>${esc(prov)}</b></div>
      <div><small>TRAJECTORY STEPS</small><b>${fmtInt(replay.timeline_meta?.total_steps || allSteps.length)}</b></div>
      <div><small>BLIND REVIEWS</small><b>${esc(blindSummaryTxt)}</b></div>
    </div>

    <div class="run-body ${theater ? "theater" : ""}" id="run-split-body">
      <div class="run-side">
        <div class="rv-card">
          <div class="rv-head">
            <div class="seg">
              <button type="button" class="${leftTab === "pdf" ? "on" : ""}" data-stage-left="pdf">📄 ${esc(t("rs.left_pdf"))}</button>
              <button type="button" class="${leftTab === "topo" ? "on" : ""}" data-stage-left="topo">🕸 ${esc(leftTopoTabLabel(replay))}</button>
              <button type="button" class="${leftTab === "art" ? "on" : ""}" data-stage-left="art">📊 ${esc(t("rs.left_art"))}</button>
              ${
                isMultiUnit && replay.world?.world_id
                  ? `<button type="button" class="${leftTab === "world" ? "on" : ""}" data-stage-left="world">🌐 ${esc(t("rs.left_world"))}</button>`
                  : ""
              }
            </div>
          </div>
          <div class="rv-out-viewport" id="run-left-viewport">${leftBody}</div>
          <div class="rv-vresize" id="run-vresize"></div>
        </div>
      </div>

      <div class="run-splitter" id="run-hsplitter"></div>

      <div class="run-log-col" id="run-right-col">
        ${renderRunRightColumn(replay, state)}
      </div>
    </div>
  </section>`;
}

const PY_TOKEN_RE = /(#[^\n]*)|("""[\s\S]*?"""|'''[\s\S]*?'''|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|\b(def|class|return|if|elif|else|for|while|in|not|and|or|is|None|True|False|import|from|as|try|except|finally|raise|with|yield|lambda|pass|break|continue|assert)\b|\b([A-Za-z_][A-Za-z0-9_]*)(?=\s*\()|\b(\d+(?:\.\d+)?)\b/g;

function highlightPythonHtml(src) {
  const text = String(src || "");
  let out = "";
  let last = 0;
  PY_TOKEN_RE.lastIndex = 0;
  let m;
  while ((m = PY_TOKEN_RE.exec(text)) !== null) {
    if (m.index > last) out += esc(text.slice(last, m.index));
    if (m[1]) out += `<span class="tok-cm">${esc(m[1])}</span>`;
    else if (m[2]) out += `<span class="tok-str">${esc(m[2])}</span>`;
    else if (m[3]) out += `<span class="tok-kw">${esc(m[3])}</span>`;
    else if (m[4]) out += `<span class="tok-fn">${esc(m[4])}</span>`;
    else if (m[5]) out += `<span class="tok-num">${esc(m[5])}</span>`;
    last = m.index + m[0].length;
  }
  if (last < text.length) out += esc(text.slice(last));
  return out;
}

const DEFAULT_EVALUATOR_EXPLORER = {
  folders: [
    {
      id: "evaluators/dossier",
      name: "evaluators/dossier/",
      title: { zh: "成对与单岗位卷宗盲审", en: "Pairwise & Single-Role Dossier Judges" },
    },
    {
      id: "evaluators/number_check",
      name: "evaluators/number_check/",
      title: { zh: "定量数字原始文件溯源核对", en: "Paper-to-Artifact Numerical Provenance" },
    },
    {
      id: "evaluators/completeness_counts",
      name: "evaluators/completeness_counts/",
      title: { zh: "独立重复种子与消融计数", en: "Independent Seeds & Ablation Counter" },
    },
    {
      id: "shield",
      name: "shield/",
      title: { zh: "时间截止屏蔽与零泄漏审计", en: "Time-Cutoff Shield & Post-Run Auditor" },
    },
  ],
  files: [
    {
      path: "evaluators/dossier/direct_graded_prompt.md",
      folder: "evaluators/dossier",
      kind: "llm_prompt",
      lang: "markdown",
      lines: 232,
      title: { zh: "双序成对卷宗盲审指令", en: "Dual-Order Pairwise Dossier Judge Prompt" },
      summary: {
        zh: "审稿智能体同时打开两份匿名研究卷宗（论文 PDF、代码、原始结果与轨迹），执行定量数字代码溯源、14 项结构化核查与四维度锚定裁决。",
        en: "Full blind-review instructions requiring code-to-paper numerical tracing, 14 fixed checks, and anchored 4-criterion verdicts.",
      },
    },
    {
      path: "evaluators/dossier/local_graded_prompt.md",
      folder: "evaluators/dossier",
      kind: "llm_prompt",
      lang: "markdown",
      lines: 124,
      title: { zh: "单岗位近端与终态盲审指令", en: "Single-Role Proximal & Final Blind Judge Prompt" },
      summary: {
        zh: "针对快照分叉实验中特定岗位在首次交接时刻与世界收束终态两个切片的独立盲审指令与各岗四项判据。",
        en: "Evaluates a single role at first handoff and final convergence across role-specific criteria.",
      },
    },
    {
      path: "evaluators/number_check/prompt.md",
      folder: "evaluators/number_check",
      kind: "llm_prompt",
      lang: "markdown",
      lines: 56,
      title: { zh: "论文定量数字提取与源文件核对指令", en: "Paper-to-Artifact Numerical Audit Prompt" },
      summary: {
        zh: "提取论文正文与表格中的定量实验数字，逐一在原始交付结果文件中定位并核对一致性。",
        en: "Instructions for extracting reported quantitative results and matching each against raw delivered output files.",
      },
    },
    {
      path: "evaluators/completeness_counts/prompt.md",
      folder: "evaluators/completeness_counts",
      kind: "llm_prompt",
      lang: "markdown",
      lines: 34,
      title: { zh: "独立重复种子与消融实验计数指令", en: "Independent Seeds & Ablations Counting Prompt" },
      summary: {
        zh: "客观清点主结果背后的独立重复种子数与附有实测数字的独立消融分析项数。",
        en: "Counts independent experimental repetitions behind primary results and distinct ablation analyses.",
      },
    },
    {
      path: "evaluators/dossier/verify.py",
      folder: "evaluators/dossier",
      kind: "deterministic_python",
      lang: "python",
      lines: 245,
      title: { zh: "盲审引文路径与原文机械核验器", en: "Deterministic Citation & Quote Verifier" },
      summary: {
        zh: "无大模型参与：逐条核验审稿输出引用的文件路径、行号与原文片段是否真实存在于交付包中。",
        en: "No-LLM verifier checking every file path, line number, and character-exact quote cited by a judge.",
      },
    },
    {
      path: "evaluators/dossier/scale.py",
      folder: "evaluators/dossier",
      kind: "deterministic_python",
      lang: "python",
      lines: 186,
      title: { zh: "双序去偏合并与成对统计尺度拟合", en: "AB/BA Order Debiasing & Paired Scale Fitting" },
      summary: {
        zh: "无大模型参与：执行 AB / BA 正反双序裁决合并与成对统计强度拟合。",
        en: "No-LLM AB/BA verdict merging alongside paired comparison scaling.",
      },
    },
    {
      path: "evaluators/number_check/check.py",
      folder: "evaluators/number_check",
      kind: "deterministic_python",
      lang: "python",
      lines: 210,
      title: { zh: "定量数字溯源核对封装与统计器", en: "Deterministic Numerical Audit Runner" },
      summary: {
        zh: "无大模型参与：校验结构化核对记录并汇总精确匹配、数值矛盾与无来源数字计数。",
        en: "No-LLM runner validating structured audit records and tallying matched vs. flagged numbers.",
      },
    },
    {
      path: "shield/rules.py",
      folder: "shield",
      kind: "deterministic_python",
      lang: "python",
      lines: 230,
      title: { zh: "知识截止日与学术网关确定性过滤规则", en: "Time-Cutoff Shield & Academic Gateway Rules" },
      summary: {
        zh: "无大模型参与：对学术检索接口实施严格早于知识截止日的请求改写与黑名单阻断。",
        en: "No-LLM fail-closed date-bounding and blocklist rules across academic APIs.",
      },
    },
    {
      path: "shield/audit.py",
      folder: "shield",
      kind: "deterministic_python",
      lang: "python",
      lines: 192,
      title: { zh: "全运行轨迹事后零泄漏确定性审计器", en: "Post-Run Full-Trajectory Leakage Auditor" },
      summary: {
        zh: "无大模型参与：运行结束后扫描代理日志、工具输出与最终交付物，验证时间屏蔽零穿透。",
        en: "No-LLM post-run auditor scanning proxy logs, tool traces, and delivered files.",
      },
    },
  ],
};

export function renderRoleModalContent(rm) {
  const zhMode = CFG.lang === "zh";
  const cleanId = rm.clean_id || rm.slug || String(rm.id || "").replace(/-repo$/, "");
  const fnPrompt = rm.instruction?.function || {};
  const posPrompt = rm.instruction?.position || {};
  const fnBody = zhMode ? fnPrompt.zh || fnPrompt.en : fnPrompt.en || fnPrompt.zh;
  const posBody = zhMode ? posPrompt.zh || posPrompt.en : posPrompt.en || posPrompt.zh;
  const inputs = (rm.inputs || []).map((x) => roleCleanDisplay(x));
  const consumers = (rm.consumers || []).map((x) => roleCleanDisplay(x));

  return `
    <div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center">
      <span class="pill s"><b>${esc(cleanId)}</b></span>
      <span class="pill">${zhMode ? "协作阶段" : "Stage"}: ${esc(rm.stage || "core")}</span>
      ${
        rm.skillpack_target
          ? `<span class="pill ok">★ ${zhMode ? "五岗技能包目标岗位" : "5-Role Skillpack Target"} (${esc(rm.pack_role || cleanId)})</span>`
          : ""
      }
      <span class="pill">${zhMode ? "岗位系统指令" : "System Instruction"}</span>
    </div>
    <h3 style="margin-top:10px">${esc(L(rm.name))} <span class="mono muted" style="font-size:15px">(${esc(cleanId)})</span></h3>
    <p class="ol-sub">${esc(L(rm.duty))}</p>

    ${
      inputs.length || consumers.length
        ? `<div class="role-io-strip">
            <div><small>${zhMode ? "上游输入" : "Upstream Inputs"}</small><b>${esc(inputs.join(" · ") || "TASK.md")}</b></div>
            <div><small>${zhMode ? "下游接收岗位" : "Downstream Consumers"}</small><b>${esc(consumers.join(" · ") || (zhMode ? "终稿发布" : "Final Release"))}</b></div>
          </div>`
        : ""
    }

    ${
      fnBody
        ? `<div class="role-prompt-section">
            <div class="role-prompt-head">
              <b>${zhMode ? "岗位核心职能系统指令" : "Role Function System Instruction"}</b>
              <button type="button" class="pill" data-copy-text="${esc(fnBody)}">${esc(t("gd.copy_file"))}</button>
            </div>
            <div class="role-prompt-box">${esc(fnBody)}</div>
          </div>`
        : ""
    }

    ${
      posBody
        ? `<div class="role-prompt-section">
            <div class="role-prompt-head">
              <b>${zhMode ? "组织边界与独立站位指令" : "Organizational Position Instruction"}</b>
            </div>
            <div class="role-prompt-box">${esc(posBody)}</div>
          </div>`
        : ""
    }
  `;
}

export function renderGuidePage(sc, indexDoc = {}, checksDoc = {}, state = {}, evalTreeDoc = null) {
  const zhMode = CFG.lang === "zh";

  const explorerMeta =
    evalTreeDoc && Array.isArray(evalTreeDoc.files) && evalTreeDoc.files.length
      ? evalTreeDoc
      : sc?.evaluator_explorer && Array.isArray(sc.evaluator_explorer.files) && sc.evaluator_explorer.files.length
      ? sc.evaluator_explorer
      : DEFAULT_EVALUATOR_EXPLORER;

  const files = explorerMeta.files || DEFAULT_EVALUATOR_EXPLORER.files;
  const fullByPath = new Map(((evalTreeDoc && evalTreeDoc.files) || []).map((f) => [f.path, f]));

  const isPyFile = (f) => f.kind === "deterministic_python" || String(f.lang) === "python" || String(f.path || "").endsWith(".py");
  const promptFiles = files.filter((f) => !isPyFile(f));
  const pyFiles = files.filter((f) => isPyFile(f));

  const activePath = state.evFile && files.some((f) => f.path === state.evFile) ? state.evFile : files[0]?.path || "";
  const activeMeta = files.find((f) => f.path === activePath) || files[0] || {};
  const fullFile = fullByPath.get(activeMeta.path) || activeMeta;
  const activeIsPy = isPyFile(activeMeta);

  const displayBody = activeIsPy
    ? typeof fullFile.content === "string"
      ? fullFile.content
      : null
    : zhMode
    ? typeof fullFile.content_zh === "string"
      ? fullFile.content_zh
      : typeof fullFile.content === "string"
      ? fullFile.content
      : null
    : typeof fullFile.content === "string"
    ? fullFile.content
    : null;

  const renderGroupList = (groupTitle, groupBadge, list, isPython) => {
    if (!list.length) return "";
    return `<div class="ev-folder">
      <div class="ev-folder-head">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:6px">
          <b>${esc(groupTitle)}</b>
          <span class="pill ${isPython ? "s" : "ok"}" style="font-size:10px;padding:2px 7px">${esc(groupBadge)}</span>
        </div>
      </div>
      <div class="ev-folder-files">
        ${list
          .map((f) => {
            const isOn = f.path === activeMeta.path;
            return `<button type="button" class="ev-file-btn ${isOn ? "on" : ""}" data-ev-file="${esc(f.path)}">
              <span class="mono">${esc(f.path)}</span>
              <small>${esc(L(f.title))}</small>
            </button>`;
          })
          .join("")}
      </div>
    </div>`;
  };

  const gdSpec = getRwSiteSpec(sc);
  const gdHeadSpec = renderRwHeadSpec(zhMode ? "评测与核验协议" : "VERIFIER PROTOCOL", [
    { label: zhMode ? "审稿提示词" : "LLM PROMPTS", value: `${promptFiles.length} ${zhMode ? "份双语公开提示词" : "Public Judge Prompts"}` },
    { label: zhMode ? "确定性核验源码" : "PYTHON VERIFIERS", value: `${pyFiles.length} ${zhMode ? "份无 LLM 核验脚本" : "Zero-LLM Python Scripts"}` },
    { label: zhMode ? "累计引文核验" : "VERIFIED PLACES", value: `${gdSpec.verifiedPlacesFormatted} ${zhMode ? "处代码与结果吻合" : "Verified Citations"}`, href: "#/leaderboard" },
  ]);

  return `
  <header class="page-head">
    <p class="kicker">${esc(t("gd.kicker"))}</p>
    <h1>${esc(t("gd.title"))}</h1>
    <p class="lead">${esc(t("gd.lead"))}</p>
    ${gdHeadSpec}
  </header>

  <section class="section tight">
    <div class="sec-head" style="margin-bottom:14px">
      <div>
        <h2>${esc(t("gd.explorer_title"))}</h2>
        <p>${esc(t("gd.explorer_sub"))}</p>
      </div>
    </div>

    <div class="ev-explorer">
      <aside class="ev-tree" aria-label="Evaluation Components">
        ${renderGroupList(
          zhMode ? "审稿与核查智能体提示词" : "LLM Evaluator Prompts",
          "LLM Prompt",
          promptFiles,
          false
        )}
        ${renderGroupList(
          zhMode ? "确定性核验与时间屏蔽代码" : "Deterministic Python Verifiers",
          zhMode ? "无 LLM · Python" : "No-LLM · Python",
          pyFiles,
          true
        )}
      </aside>

      <div class="ev-viewer">
        <div class="ev-viewer-head">
          <div>
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
              <code class="ev-path">${esc(activeMeta.path || "")}</code>
              ${
                activeIsPy
                  ? `<span class="pill s">${zhMode ? "无大模型 · 确定性 Python 核验代码" : "No-LLM · Deterministic Python Verifier"}</span>`
                  : `<span class="pill ok">${
                      zhMode
                        ? "LLM 审稿智能体提示词"
                        : "LLM Evaluator Prompt"
                    }</span>`
              }
              ${!activeIsPy || !fullFile.lines ? "" : `<span class="pill">${fmtInt(fullFile.lines)} lines</span>`}
            </div>
            <h3>${esc(L(activeMeta.title) || activeMeta.path || "")}</h3>
            ${activeMeta.summary ? `<p>${esc(L(activeMeta.summary))}</p>` : ""}
          </div>
          ${
            displayBody
              ? `<button type="button" class="btn small" data-copy-text="${esc(displayBody)}">📋 ${esc(t("gd.copy_file"))}</button>`
              : ""
          }
        </div>
        <div class="ev-viewer-body">
          ${
            displayBody != null
              ? activeIsPy
                ? `<pre class="ev-code is-py">${highlightPythonHtml(displayBody)}</pre>`
                : `<pre class="ev-code is-prompt">${esc(displayBody)}</pre>`
              : `<div class="ev-preview-placeholder">
                  <div class="mono" style="font-size:12.5px;color:var(--ink)">${esc(activeMeta.path || "")}</div>
                  <p style="margin:8px 0 0;color:var(--ink-2);font-size:13.5px;line-height:1.6">${esc(
                    L(activeMeta.summary) || ""
                  )}</p>
                </div>`
          }
        </div>
      </div>
    </div>
  </section>`;
}

function parseRoute(hashStr) {
  const raw = (hashStr || "#/").replace(/^#/, "") || "/";
  const [pathPart, queryPart] = raw.split("?");
  const params = new URLSearchParams(queryPart || "");
  const segs = pathPart.split("/").filter(Boolean);
  if (!segs.length) return { name: "overview", params };
  const head = segs[0];
  if (head === "leaderboard" || head === "standings" || head === "ranking" || head === "aggregates") {
    return { name: "leaderboard", params };
  }
  if (head === "compare" || head === "arena") {
    return { name: "compare", id: segs[1] ? decodeURIComponent(segs[1]) : "", params };
  }
  if (head === "claims" || head === "optimizer" || head === "plan") {
    return { name: "claims", tab: params.get("tab") || "all", params };
  }
  if (head === "tasks" || head === "items") return { name: "tasks", params };
  if (head === "task" && segs[1]) return { name: "task", id: decodeURIComponent(segs[1]), params };
  if (head === "system" && segs[1]) return { name: "system", id: decodeURIComponent(segs[1]), params };
  if (head === "runs") return { name: "runs", params };
  if (head === "run" && segs[1]) return { name: "run", id: decodeURIComponent(segs[1]), params };
  if (head === "guide" || head === "glossary" || head === "checks" || head === "method" || head === "evaluator") {
    return { name: "guide", params };
  }
  return { name: "overview", params };
}

const PDFJS_CDN = "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.min.js";
const PDFJS_WORKER_CDN = "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js";
let pdfJsPromise = null;

function loadPdfJs() {
  if (typeof window !== "undefined" && window.pdfjsLib) return Promise.resolve(window.pdfjsLib);
  if (pdfJsPromise) return pdfJsPromise;
  pdfJsPromise = new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = PDFJS_CDN;
    script.async = true;
    script.onload = () => {
      if (window.pdfjsLib) {
        window.pdfjsLib.GlobalWorkerOptions.workerSrc = PDFJS_WORKER_CDN;
        resolve(window.pdfjsLib);
      } else {
        reject(new Error("PDF.js unavailable"));
      }
    };
    script.onerror = () => {
      pdfJsPromise = null;
      reject(new Error("Failed to load PDF.js"));
    };
    document.head.appendChild(script);
  });
  return pdfJsPromise;
}

function boot() {
  const STATE = {
    lbStack: "all",
    lbGroup: "core",
    lbMetric: "blind_win",
    expandedSeries: "",
    cmpTask: "t10",
    cmpPreset: "claude",
    cmpCustomSeries: null,
    cmpPage: 1,
    cmpColPages: {},
    cmpPageCounts: {},
    claimTab: "all",
    taskKindTab: "e2e",
    taskQuery: "",
    taskPlane: "candidate",
    taskFile: "",
    drawerTaskId: "",
    runsSys: "all",
    runsTask: "all",
    runsOnlyPdf: true,
    runsQuery: "",
    stageRunId: "",
    stageLeft: "",
    stageRight: "steps",
    stageRole: "all",
    stageKind: "all",
    stageStepIdx: 0,
    stagePlaying: false,
    stageTheater: false,
    pdfZoom: 1.0,
    forkFilter: "all",
    forkIdx: 0,
    evFile: "",
    cliCond: "RW-pi-sol62-4c16g",
    cliTask: "a06",
  };

  let SHOWCASE = null;
  let INDEX_DOC = null;
  let CHECKS_DOC = null;
  let EVAL_TREE_DOC = null;
  const TASK_CACHE = new Map();
  const REPLAY_CACHE = new Map();
  const PDF_CACHE = new Map();
  const PDF_DOC_CACHE = new Map();
  let playTimer = null;
  let pdfRenderToken = 0;
  const pageToc = createPageToc({
    storageKey: "rwe-toc-collapsed",
    minHeadings: 2,
    selector: "section > .sec-head h2, section > .head h2, .dossier-panel h4",
  });
  const sysDossierDrawer = createDossierDrawer();

  async function fetchJson(rel) {
    const r = await fetch(dataUrl(rel));
    if (!r.ok) throw new Error(`${rel}: HTTP ${r.status}`);
    return r.json();
  }

  async function ensurePdfData(pdfRel) {
    const fullUrl = dataUrl(pdfRel);
    if (PDF_CACHE.has(fullUrl)) return PDF_CACHE.get(fullUrl);
    const p = (async () => {
      const resp = await fetch(fullUrl, { mode: "cors" });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const buf = await resp.arrayBuffer();
      const bytes = new Uint8Array(buf);
      const blob = new Blob([bytes], { type: "application/pdf" });
      const blobUrl = URL.createObjectURL(blob);
      return { bytes, blobUrl };
    })();
    PDF_CACHE.set(fullUrl, p);
    try {
      return await p;
    } catch (err) {
      PDF_CACHE.delete(fullUrl);
      throw err;
    }
  }

  async function ensurePdfJsDoc(pdfRel) {
    const fullUrl = dataUrl(pdfRel);
    if (PDF_DOC_CACHE.has(fullUrl)) return PDF_DOC_CACHE.get(fullUrl);
    const p = (async () => {
      const [{ bytes }, pdfLib] = await Promise.all([ensurePdfData(pdfRel), loadPdfJs()]);
      return pdfLib.getDocument({ data: bytes.slice(0) }).promise;
    })();
    PDF_DOC_CACHE.set(fullUrl, p);
    try {
      return await p;
    } catch (err) {
      PDF_DOC_CACHE.delete(fullUrl);
      throw err;
    }
  }

  async function hydrateCompareCanvases() {
    const pdfHosts = [...document.querySelectorAll("[data-cmp-pdf]")];
    const figCanvases = [...document.querySelectorAll("canvas[data-cmp-fig-pdf]")];
    if (!pdfHosts.length && !figCanvases.length) return;

    await Promise.all(
      pdfHosts.map(async (host) => {
        const pdfRel = host.getAttribute("data-cmp-pdf");
        const runId = host.getAttribute("data-cmp-run") || "";
        const reqPage = Math.max(1, Number(host.getAttribute("data-cmp-page") || 1));
        const key = `${pdfRel}::${reqPage}`;
        if (host.getAttribute("data-rendered-key") === key) return;
        try {
          const doc = await ensurePdfJsDoc(pdfRel);
          if (!document.body.contains(host)) return;
          STATE.cmpPageCounts[runId] = doc.numPages;
          const pNum = Math.min(doc.numPages, reqPage);
          const infoEl = document.querySelector(`[data-cmp-page-info="${CSS.escape(runId)}"]`);
          if (infoEl) infoEl.textContent = `${pNum} / ${doc.numPages}`;

          const page = await doc.getPage(pNum);
          if (!document.body.contains(host)) return;
          const availW = Math.max(250, host.clientWidth - 18);
          const dpr = Math.min(2.0, window.devicePixelRatio || 1);
          const baseVp = page.getViewport({ scale: 1 });
          const cssScale = availW / baseVp.width;
          const cssVp = page.getViewport({ scale: cssScale });
          const hiVp = page.getViewport({ scale: cssScale * dpr });

          const canvas = document.createElement("canvas");
          canvas.width = Math.floor(hiVp.width);
          canvas.height = Math.floor(hiVp.height);
          canvas.style.width = `${Math.floor(cssVp.width)}px`;
          canvas.style.height = `${Math.floor(cssVp.height)}px`;
          host.innerHTML = "";
          host.appendChild(canvas);
          host.setAttribute("data-rendered-key", key);
          const ctx = canvas.getContext("2d", { alpha: false });
          await page.render({ canvasContext: ctx, viewport: hiVp }).promise;
        } catch (err) {
          if (document.body.contains(host)) {
            try {
              const { blobUrl } = await ensurePdfData(pdfRel);
              host.innerHTML = `<embed src="${esc(blobUrl)}#page=${reqPage}&view=FitH" type="application/pdf" style="width:100%;height:360px">`;
            } catch (e2) {
              host.innerHTML = `<div class="empty-state">PDF preview unavailable</div>`;
            }
          }
        }
      })
    );

    await Promise.all(
      figCanvases.map(async (canvas) => {
        const pdfRel = canvas.getAttribute("data-cmp-fig-pdf");
        if (!pdfRel || canvas.getAttribute("data-rendered") === "1") return;
        try {
          const doc = await ensurePdfJsDoc(pdfRel);
          if (!document.body.contains(canvas)) return;
          const page = await doc.getPage(1);
          const baseVp = page.getViewport({ scale: 1 });
          const scale = 280 / Math.max(1, baseVp.width);
          const vp = page.getViewport({ scale });
          canvas.width = Math.floor(vp.width);
          canvas.height = Math.floor(vp.height);
          canvas.setAttribute("data-rendered", "1");
          const ctx = canvas.getContext("2d", { alpha: false });
          await page.render({ canvasContext: ctx, viewport: vp }).promise;
        } catch (err) {}
      })
    );
  }

  async function hydratePdfStage() {
    hydrateCompareCanvases();
    const host = document.getElementById("pdf-stage-host");
    const pagesHost = document.getElementById("pdf-pages-host");
    if (!host || !pagesHost) return;
    const pdfRel = host.getAttribute("data-pdf-rel");
    if (!pdfRel) return;
    const zoomKey = `${pdfRel}::${STATE.pdfZoom.toFixed(2)}`;
    if (host.getAttribute("data-rendered-key") === zoomKey) return;

    const myToken = ++pdfRenderToken;
    try {
      const { blobUrl } = await ensurePdfData(pdfRel);
      if (myToken !== pdfRenderToken || !document.body.contains(pagesHost)) return;
      let doc = null;
      try {
        doc = await ensurePdfJsDoc(pdfRel);
      } catch (e) {
        doc = null;
      }
      if (myToken !== pdfRenderToken || !document.body.contains(pagesHost)) return;

      if (!doc) {
        pagesHost.style.padding = "0";
        pagesHost.innerHTML = `<embed class="rv-out-frame" src="${esc(blobUrl)}#view=FitH" type="application/pdf">`;
        host.setAttribute("data-rendered-key", zoomKey);
        return;
      }

      const badge = document.getElementById("pdf-page-badge");
      if (badge) badge.textContent = t("rs.pdf_pages", { n: doc.numPages });

      const availW = Math.max(300, pagesHost.clientWidth - 28);
      const dpr = Math.min(2.2, window.devicePixelRatio || 1);
      pagesHost.innerHTML = "";
      host.setAttribute("data-rendered-key", zoomKey);

      for (let pageNum = 1; pageNum <= doc.numPages; pageNum++) {
        if (myToken !== pdfRenderToken || !document.body.contains(pagesHost)) return;
        const page = await doc.getPage(pageNum);
        const baseVp = page.getViewport({ scale: 1 });
        const cssScale = (availW / baseVp.width) * STATE.pdfZoom;
        const cssVp = page.getViewport({ scale: cssScale });
        const hiVp = page.getViewport({ scale: cssScale * dpr });

        const wrap = document.createElement("div");
        wrap.className = "pdf-page-wrap";
        const canvas = document.createElement("canvas");
        canvas.width = Math.floor(hiVp.width);
        canvas.height = Math.floor(hiVp.height);
        canvas.style.width = `${Math.floor(cssVp.width)}px`;
        canvas.style.height = `${Math.floor(cssVp.height)}px`;

        const tag = document.createElement("span");
        tag.className = "pdf-page-num";
        tag.textContent = `${pageNum} / ${doc.numPages}`;

        wrap.appendChild(canvas);
        wrap.appendChild(tag);
        pagesHost.appendChild(wrap);

        const ctx = canvas.getContext("2d", { alpha: false });
        await page.render({ canvasContext: ctx, viewport: hiVp }).promise;
      }
    } catch (err) {
      if (myToken !== pdfRenderToken || !document.body.contains(pagesHost)) return;
      pagesHost.innerHTML = `<div class="empty-state">${esc(String(err?.message || "PDF load error"))}</div>`;
    }
  }

  async function openPdfInNewTab(pdfRel) {
    const popup = window.open("about:blank", "_blank");
    if (popup && popup.document) {
      popup.document.title = t("rs.pdf_loading");
      popup.document.body.style.cssText = "margin:0;display:grid;place-items:center;height:100vh;font:500 14px system-ui,sans-serif;background:#11161d;color:#e6eaef";
      popup.document.body.textContent = t("rs.pdf_loading");
    }
    try {
      const { blobUrl } = await ensurePdfData(pdfRel);
      if (popup && !popup.closed) {
        popup.location.replace(`${blobUrl}#view=FitH`);
      } else {
        window.open(`${blobUrl}#view=FitH`, "_blank");
      }
    } catch (err) {
      if (popup && !popup.closed) popup.close();
    }
  }

  async function downloadPdfFile(pdfRel, filename) {
    try {
      const { blobUrl } = await ensurePdfData(pdfRel);
      const a = document.createElement("a");
      a.href = blobUrl;
      a.download = filename || "paper.pdf";
      document.body.appendChild(a);
      a.click();
      a.remove();
    } catch (err) {}
  }

  function applyOrgHover(canvas, focusMember) {
    const activeRole = focusMember || canvas.getAttribute("data-selected-role") || "";
    if (!activeRole) {
      canvas.querySelectorAll(".faded").forEach((el) => el.classList.remove("faded"));
      return;
    }
    const focusNode = canvas.querySelector(`[data-org-member="${CSS.escape(activeRole)}"]`);
    if (!focusNode) return;
    const neighSet = new Set(
      (focusNode.getAttribute("data-neighbors") || activeRole).split(",").filter(Boolean)
    );
    canvas.querySelectorAll("[data-org-member]").forEach((el) => {
      const m = el.getAttribute("data-org-member");
      el.classList.toggle("faded", !neighSet.has(m));
    });
    canvas.querySelectorAll("[data-edge-a]").forEach((el) => {
      const a = el.getAttribute("data-edge-a");
      const b = el.getAttribute("data-edge-b");
      el.classList.toggle("faded", a !== activeRole && b !== activeRole);
    });
  }

  function syncStaticText() {
    document.documentElement.lang = CFG.lang === "zh" ? "zh-CN" : "en";
    document.title = t("site.title");
    const lp = document.getElementById("lang-toggle");
    if (lp) lp.textContent = CFG.lang === "zh" ? "EN" : "中文";
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const k = el.getAttribute("data-i18n");
      if (k) el.textContent = t(k);
    });
    const metaEl = document.getElementById("rw-footer-meta");
    if (metaEl && SHOWCASE) {
      const spec = getRwSiteSpec(SHOWCASE);
      metaEl.textContent = `${spec.e2eTasksCount} time-shielded E2E tasks · ${spec.rolesCount} scientific roles · ${spec.benchmarksCount} external benchmarks · ${spec.runsFormatted} public runs · ${spec.verifiedPlacesFormatted} verified code citations`;
    }
  }

  function stopPlayback() {
    STATE.stagePlaying = false;
    if (playTimer) {
      clearInterval(playTimer);
      playTimer = null;
    }
  }

  function openModalHtml(html) {
    const host = document.getElementById("global-modal");
    const card = document.getElementById("global-modal-card");
    if (!host || !card) return;
    card.innerHTML = `<button type="button" class="ol-x" data-close-modal="1" aria-label="Close"><svg viewBox="0 0 24 24"><path d="M18 6 6 18M6 6l12 12"/></svg></button>${html}`;
    host.hidden = false;
    document.body.classList.add("ol-lock");
  }

  let activeRoleModalId = "";
  let activeFlyModalId = "";

  function closeModal() {
    activeRoleModalId = "";
    activeFlyModalId = "";
    const host = document.getElementById("global-modal");
    if (host) host.hidden = true;
    document.body.classList.remove("ol-lock");
  }

  function renderRoleModal(roleId) {
    const rm = (SHOWCASE?.roles_meta || []).find((r) => r.id === roleId || r.clean_id === roleId);
    if (!rm) return;
    activeFlyModalId = "";
    activeRoleModalId = roleId;
    openModalHtml(renderRoleModalContent(rm));
  }

  function renderFlyModal(nodeKey) {
    const zhMode = CFG.lang === "zh";
    const map = {
      n1: {
        title: zhMode ? "8 岗位专业分工组织与同题配对消融" : "8-Role Specialized Organization & Paired Ablation",
        sub: t("cl.c1_sub"),
        href: "#/claims?tab=claim1",
      },
      n2: {
        title: zhMode ? "双序盲审智能体与确定性代码核验" : "Dual-Order Blind Judge & Deterministic Code Verification",
        sub: t("gd.lead"),
        href: "#/guide",
      },
      n3: {
        title: zhMode ? "世界快照分叉树与近端/终稿差异对照" : "World-Snapshot Forking & Proximal/Downstream Propagation",
        sub: t("cl.c2_sub"),
        href: "#/claims?tab=claim2",
      },
      n4: {
        title: zhMode ? "三类技能来源与五个核心岗位迁移" : "Multi-Source Skill Synthesis Across Five Core Roles",
        sub: t("cl.c3_sub"),
        href: "#/claims?tab=claim3",
      },
    };
    const item = map[nodeKey];
    if (!item) return;
    activeRoleModalId = "";
    activeFlyModalId = nodeKey;
    openModalHtml(`
      <h3>${esc(item.title)}</h3>
      <p class="ol-sub">${esc(item.sub)}</p>
      <a class="btn primary" href="${item.href}" data-close-modal="1">${zhMode ? "查看实证数据详情 →" : "Explore Empirical Evidence →"}</a>
    `);
  }

  async function openTaskDrawer(taskId) {
    if (!SHOWCASE) return;
    const summary = (SHOWCASE.e2e_tasks || []).find((x) => x.id === taskId);
    if (!summary) return;
    STATE.drawerTaskId = taskId;
    const host = document.getElementById("task-drawer-host");
    const drawer = document.getElementById("task-drawer");
    if (!host || !drawer) return;
    host.hidden = false;
    document.body.classList.add("ol-lock");

    const paint = (doc) => {
      const fullTaskUrl = `#/task/${encodeURIComponent(taskId)}`;
      drawer.classList.add("wide-dossier-drawer");
      drawer.innerHTML = `
        <div class="drawer-top">
          <div style="display:flex;align-items:center;gap:8px">
            <span class="hutian-seal">TASK PACKAGE</span>
            <span class="mono muted" style="font-size:12px">${esc(taskId.toUpperCase())}</span>
          </div>
          <div style="display:flex;align-items:center;gap:6px">
            <button type="button" class="btn small" data-copy-dossier="${esc(fullTaskUrl)}">🔗 ${CFG.lang === "zh" ? "复制链接" : "Copy Link"}</button>
            <a class="btn primary small" href="${esc(fullTaskUrl)}" data-close-drawer="1">${CFG.lang === "zh" ? "独立页面打开 ↗" : "Full Page ↗"}</a>
            <button type="button" class="icon-btn" data-close-drawer="1" aria-label="Close">✕</button>
          </div>
        </div>
        ${renderTaskDetailContent(summary, doc, SHOWCASE, STATE)}
      `;
    };

    paint(TASK_CACHE.get(taskId) || null);
    if (!TASK_CACHE.has(taskId)) {
      try {
        const doc = await fetchJson(`tasks/${taskId}.json`);
        TASK_CACHE.set(taskId, doc);
        if (STATE.drawerTaskId === taskId) paint(doc);
      } catch (e) {
        if (STATE.drawerTaskId === taskId) paint({ candidate: [], evaluator: [] });
      }
    }
  }

  function closeTaskDrawer() {
    STATE.drawerTaskId = "";
    const host = document.getElementById("task-drawer-host");
    if (host) host.hidden = true;
    document.body.classList.remove("ol-lock");
  }

  function bindSplitResizers() {
    const hSplit = document.getElementById("run-hsplitter");
    const body = document.getElementById("run-split-body");
    if (hSplit && body) {
      hSplit.onpointerdown = (ev) => {
        ev.preventDefault();
        hSplit.classList.add("dragging");
        document.body.classList.add("is-resizing");
        const move = (e2) => {
          const rect = body.getBoundingClientRect();
          const pct = Math.max(30, Math.min(68, ((e2.clientX - rect.left) / rect.width) * 100));
          body.style.setProperty("--left-pct", `${pct.toFixed(1)}%`);
        };
        const up = () => {
          hSplit.classList.remove("dragging");
          document.body.classList.remove("is-resizing");
          window.removeEventListener("pointermove", move);
          window.removeEventListener("pointerup", up);
        };
        window.addEventListener("pointermove", move);
        window.addEventListener("pointerup", up);
      };
    }

    const vSplit = document.getElementById("run-vresize");
    const vp = document.getElementById("run-left-viewport");
    if (vSplit && vp) {
      vSplit.onpointerdown = (ev) => {
        ev.preventDefault();
        vSplit.classList.add("dragging");
        document.body.classList.add("is-resizing");
        const startY = ev.clientY;
        const startH = vp.getBoundingClientRect().height;
        const move = (e2) => {
          const nextH = Math.max(340, Math.min(980, startH + (e2.clientY - startY)));
          vp.style.setProperty("--rv-h", `${Math.round(nextH)}px`);
        };
        const up = () => {
          vSplit.classList.remove("dragging");
          document.body.classList.remove("is-resizing");
          window.removeEventListener("pointermove", move);
          window.removeEventListener("pointerup", up);
        };
        window.addEventListener("pointermove", move);
        window.addEventListener("pointerup", up);
      };
    }
  }

  function updateStageRightOnly() {
    const rep = REPLAY_CACHE.get(STATE.stageRunId);
    const rightCol = document.getElementById("run-right-col");
    if (!rep || !rightCol) {
      renderCurrentRoute(false);
      return;
    }
    rightCol.innerHTML = renderRunRightColumn(rep, STATE);
    const activeLeft = STATE.stageLeft || (rep.artifacts?.paper_pdf ? "pdf" : "topo");
    if (activeLeft === "topo") {
      const vp = document.getElementById("run-left-viewport");
      const meta = (SHOWCASE?.runs_catalog || []).find((r) => r.run_id === STATE.stageRunId) || null;
      const archKind = inferArchKind(rep);
      const isMultiUnit = archKind === "round_table" || archKind === "staged_pipeline" || archKind === "hub_subagents";
      if (vp) {
        const allSteps = rep.timeline || [];
        const filteredSteps = allSteps.filter((s) => {
          if (isMultiUnit && STATE.stageRole !== "all" && s.role !== STATE.stageRole) return false;
          if (STATE.stageKind !== "all" && s.kind !== STATE.stageKind) return false;
          return true;
        });
        const curIdx = Math.max(0, Math.min(filteredSteps.length - 1, Number(STATE.stageStepIdx || 0)));
        const activeStep = filteredSteps[curIdx] || allSteps[0] || null;
        vp.innerHTML = renderSystemArchitectureView(rep, meta, activeStep, {
          selectedRole: STATE.stageRole,
          kindFilter: STATE.stageKind,
        });
      }
    }
    bindLiveInputs();
  }

  function bindLiveInputs() {
    const hs = document.getElementById("hero-task-search");
    const hres = document.getElementById("hero-search-results");
    if (hs && hres) {
      hs.oninput = () => {
        const q = hs.value.trim().toLowerCase();
        if (!q) {
          hres.hidden = true;
          return;
        }
        const matches = (SHOWCASE?.e2e_tasks || []).filter((tk) =>
          `${tk.id} ${taskShortName(SHOWCASE, tk.id)} ${tk.title} ${tk.title_en} ${L(tk.domain)} ${tk.excerpt || ""}`.toLowerCase().includes(q)
        );
        hres.innerHTML = matches.length
          ? matches
              .map(
                (tk) => `<a class="hs-item" href="#/compare/${encodeURIComponent(tk.id)}">
                  <span class="pill s">${esc(taskShortName(SHOWCASE, tk.id))}</span>
                  <span>${esc(stripTags(CFG.lang === "zh" ? tk.title : tk.title_en))}</span>
                  <small>${esc(tk.time_cutoff || "")}</small>
                </a>`
              )
              .join("")
          : `<div class="hs-item muted">No matching tasks</div>`;
        hres.hidden = false;
      };
    }

    const tf = document.getElementById("tasks-filter-input");
    if (tf) {
      tf.oninput = () => {
        STATE.taskQuery = tf.value;
        const pos = tf.selectionStart;
        renderCurrentRoute(false);
        const tf2 = document.getElementById("tasks-filter-input");
        if (tf2) {
          tf2.focus();
          tf2.setSelectionRange(pos, pos);
        }
      };
    }

    const rf = document.getElementById("runs-search-input");
    if (rf) {
      rf.oninput = () => {
        STATE.runsQuery = rf.value;
        const pos = rf.selectionStart;
        renderCurrentRoute(false);
        const rf2 = document.getElementById("runs-search-input");
        if (rf2) {
          rf2.focus();
          rf2.setSelectionRange(pos, pos);
        }
      };
    }

    const rtSel = document.getElementById("runs-task-select");
    if (rtSel) {
      rtSel.onchange = () => {
        STATE.runsTask = rtSel.value;
        renderCurrentRoute(false);
      };
    }

    const scrub = document.getElementById("stage-scrubber");
    if (scrub) {
      scrub.oninput = () => {
        stopPlayback();
        STATE.stageStepIdx = Number(scrub.value || 0);
        updateStageRightOnly();
      };
    }

    const roleSel = document.getElementById("stage-role-select");
    if (roleSel) {
      roleSel.onchange = () => {
        stopPlayback();
        STATE.stageRole = roleSel.value;
        STATE.stageStepIdx = 0;
        updateStageRightOnly();
      };
    }
  }

  async function renderCurrentRoute(scrollTop = true) {
    const root = document.getElementById("app-root");
    if (!root || !SHOWCASE) return;
    const route = parseRoute(window.location.hash);

    if (route.name !== "run") stopPlayback();

    const activeNav =
      route.name === "task"
        ? "tasks"
        : route.name === "run"
        ? "runs"
        : route.name === "system"
        ? "leaderboard"
        : route.name;
    document.querySelectorAll("#nav-links a").forEach((a) => {
      a.classList.toggle("active", a.getAttribute("data-route") === activeNav);
    });

    if (route.name === "overview") {
      root.innerHTML = renderOverviewPage(SHOWCASE, STATE);
    } else if (route.name === "leaderboard") {
      root.innerHTML = renderLeaderboardPage(SHOWCASE, STATE);
    } else if (route.name === "compare") {
      if (route.id && STATE.cmpTask !== route.id) {
        STATE.cmpTask = route.id;
        STATE.cmpPage = 1;
        STATE.cmpColPages = {};
      }
      root.innerHTML = renderComparePage(SHOWCASE, STATE);
      hydrateCompareCanvases();
    } else if (route.name === "claims") {
      if (route.params.get("tab")) STATE.claimTab = route.params.get("tab");
      root.innerHTML = renderClaimsPage(SHOWCASE, STATE);
    } else if (route.name === "tasks") {
      if (route.params.get("tab")) STATE.taskKindTab = route.params.get("tab");
      root.innerHTML = renderTasksPage(SHOWCASE, STATE);
    } else if (route.name === "system") {
      root.innerHTML = renderSystemDossierHtml(SHOWCASE, route.id, { lang: CFG.lang, inDrawer: false });
    } else if (route.name === "task") {
      const summary = (SHOWCASE.e2e_tasks || []).find((x) => x.id === route.id) || { id: route.id, title: route.id, domain: {} };
      let doc = TASK_CACHE.get(route.id) || null;
      root.innerHTML = `<section class="section" style="padding-top:106px">
        <div class="breadcrumb"><a href="#/tasks">← ${esc(t("nav.tasks"))}</a><span>/</span><span>${esc(taskShortName(SHOWCASE, route.id))}</span></div>
        ${renderTaskDetailContent(summary, doc, SHOWCASE, STATE)}
      </section>`;
      if (!doc) {
        try {
          doc = await fetchJson(`tasks/${route.id}.json`);
          TASK_CACHE.set(route.id, doc);
          if (parseRoute(window.location.hash).id === route.id) {
            renderCurrentRoute(false);
            return;
          }
        } catch (e) {}
      }
    } else if (route.name === "runs") {
      root.innerHTML = renderRunsPage(SHOWCASE, STATE);
    } else if (route.name === "run") {
      if (STATE.stageRunId !== route.id) {
        STATE.stageRunId = route.id;
        STATE.stageLeft = "";
        STATE.stageRight = "steps";
        STATE.stageRole = "all";
        STATE.stageKind = "all";
        STATE.stageStepIdx = 0;
        STATE.pdfZoom = 1.0;
        stopPlayback();
      }
      const meta = (SHOWCASE.runs_catalog || []).find((r) => r.run_id === route.id) || null;
      let rep = REPLAY_CACHE.get(route.id) || null;
      if (!rep) {
        root.innerHTML = `<div class="run-loading"><span class="spin"></span><span>Loading replay ${esc(route.id)}…</span></div>`;
        try {
          rep = await fetchJson(`replays/${route.id}.json`);
        } catch (e) {
          rep = {
            run_id: route.id,
            task: meta?.task || "",
            system: meta?.system || "",
            arch_kind: meta?.arch_kind || inferArchKind(meta),
            condition: meta?.condition || "",
            status: meta?.status || "unknown",
            spend: { wall_s: meta?.wall_s, model_s: meta?.model_s },
            artifacts: { paper_pdf: meta?.paper_pdf, figures: [], pdf_figures: [], tex_files: [], code_files: [] },
            roles_graph: { nodes: [], edges: [] },
            timeline_meta: { total_steps: 0 },
            timeline: [],
            blind_reviews: [],
          };
        }
        REPLAY_CACHE.set(route.id, rep);
      }
      root.innerHTML = renderRunStagePage(rep, meta, SHOWCASE, STATE);
      bindSplitResizers();
      hydratePdfStage();
    } else if (route.name === "guide") {
      if (!EVAL_TREE_DOC) {
        fetchJson("evaluator_tree.json")
          .then((et) => {
            EVAL_TREE_DOC = et;
            if (parseRoute(window.location.hash).name === "guide") renderCurrentRoute(false);
          })
          .catch(() => {});
      }
      if (!CHECKS_DOC) {
        fetchJson("checks.json")
          .then((c) => {
            CHECKS_DOC = c;
            if (parseRoute(window.location.hash).name === "guide") renderCurrentRoute(false);
          })
          .catch(() => {});
      }
      root.innerHTML = renderGuidePage(SHOWCASE, INDEX_DOC || {}, CHECKS_DOC || {}, STATE, EVAL_TREE_DOC);
    }

    root.querySelectorAll("img").forEach((imgEl) => {
      if (imgEl.complete && imgEl.naturalWidth === 0) {
        imgEl.classList.add("is-broken");
      }
    });
    bindLiveInputs();
    pageToc.refresh(CFG.lang);
    if (scrollTop) window.scrollTo({ top: 0, behavior: "instant" });
  }

  document.addEventListener(
    "error",
    (ev) => {
      const tEl = ev.target;
      if (tEl && tEl.tagName === "IMG") {
        tEl.classList.add("is-broken");
      }
    },
    true
  );

  document.addEventListener("pointerdown", (ev) => {
    if (!ev.target.closest("#runs-task-cselect")) {
      const menu = document.getElementById("runs-task-cselect-menu");
      if (menu) menu.hidden = true;
    }
  });

  document.addEventListener("pointerover", (ev) => {
    const node = ev.target.closest("[data-org-member]");
    if (!node) return;
    const canvas = node.closest(".org-canvas");
    if (canvas) applyOrgHover(canvas, node.getAttribute("data-org-member"));
  });

  document.addEventListener("pointerout", (ev) => {
    const node = ev.target.closest("[data-org-member]");
    if (!node) return;
    if (ev.relatedTarget && node.contains(ev.relatedTarget)) return;
    const canvas = node.closest(".org-canvas");
    if (canvas) applyOrgHover(canvas, "");
  });

  document.addEventListener("click", (ev) => {
    const target = ev.target.closest(
      "[data-open-rw-seal],[data-open-sys-dossier],[data-copy-dossier],[data-rw-cselect-toggle],[data-runs-task],[data-lb-stack],[data-lb-group],[data-lb-metric],[data-toggle-series],[data-cmp-task],[data-cmp-preset],[data-cmp-toggle-series],[data-cmp-sync-page],[data-cmp-sync-delta],[data-cmp-col-prev],[data-cmp-col-next],[data-claim-tab],[data-fork-filter],[data-fork-idx],[data-ev-file],[data-task-tab],[data-open-task],[data-stop-drawer],[data-close-drawer],[data-task-plane],[data-task-file],[data-runs-sys],[data-runs-pdf-toggle],[data-stage-left],[data-stage-right],[data-stage-role],[data-filter-role],[data-stage-kind],[data-step-idx],[data-stage-prev],[data-stage-next],[data-stage-play],[data-stage-theater],[data-open-pdf],[data-download-pdf],[data-pdf-zoom],[data-open-modal],[data-close-modal],[data-cli-cond],[data-cli-task],[data-role-modal],[data-fly-modal],[data-copy-text],[data-zoom-src]"
    );
    if (!target) return;

    if (target.hasAttribute("data-open-rw-seal")) {
      ev.preventDefault();
      activeRoleModalId = "";
      activeFlyModalId = "";
      openModalHtml(buildRwSealModalHtml(CFG.lang, getRwSiteSpec(SHOWCASE)));
      return;
    }
    if (target.hasAttribute("data-open-sys-dossier")) {
      ev.preventDefault();
      ev.stopPropagation();
      const sid = target.getAttribute("data-open-sys-dossier");
      if (sid && SHOWCASE) {
        STATE.drawerTaskId = "";
        sysDossierDrawer.open(renderSystemDossierHtml(SHOWCASE, sid, { lang: CFG.lang, inDrawer: true }));
      }
      return;
    }
    if (target.hasAttribute("data-copy-dossier")) {
      ev.preventDefault();
      copyDeepLink(target.getAttribute("data-copy-dossier") || "", target);
      return;
    }
    if (target.hasAttribute("data-rw-cselect-toggle")) {
      const menu = document.getElementById("runs-task-cselect-menu");
      if (menu) menu.hidden = !menu.hidden;
      return;
    }
    if (target.hasAttribute("data-runs-task")) {
      STATE.runsTask = target.getAttribute("data-runs-task") || "all";
      const menu = document.getElementById("runs-task-cselect-menu");
      if (menu) menu.hidden = true;
      renderCurrentRoute(false);
      return;
    }

    if (target.hasAttribute("data-stop-drawer")) return;

    if (target.hasAttribute("data-open-pdf")) {
      ev.preventDefault();
      openPdfInNewTab(target.getAttribute("data-open-pdf"));
      return;
    }
    if (target.hasAttribute("data-download-pdf")) {
      ev.preventDefault();
      downloadPdfFile(target.getAttribute("data-download-pdf"), target.getAttribute("data-download-name"));
      return;
    }
    if (target.hasAttribute("data-pdf-zoom")) {
      const val = target.getAttribute("data-pdf-zoom");
      if (val === "fit") {
        STATE.pdfZoom = 1.0;
      } else {
        STATE.pdfZoom = Math.max(0.6, Math.min(2.4, Math.round((STATE.pdfZoom + Number(val || 0)) * 100) / 100));
      }
      const fitBtn = document.querySelector('[data-pdf-zoom="fit"]');
      if (fitBtn) {
        const pct = Math.round(STATE.pdfZoom * 100);
        fitBtn.textContent = pct === 100 ? t("rs.pdf_fit") : `${pct}%`;
      }
      hydratePdfStage();
      return;
    }

    if (target.hasAttribute("data-cmp-task")) {
      const tid = target.getAttribute("data-cmp-task");
      STATE.cmpTask = tid;
      STATE.cmpPage = 1;
      STATE.cmpColPages = {};
      if (window.location.hash.startsWith("#/compare/")) {
        window.history.replaceState(null, "", `#/compare/${encodeURIComponent(tid)}`);
      }
      renderCurrentRoute(false);
      return;
    }
    if (target.hasAttribute("data-cmp-preset")) {
      STATE.cmpPreset = target.getAttribute("data-cmp-preset");
      STATE.cmpCustomSeries = null;
      STATE.cmpPage = 1;
      STATE.cmpColPages = {};
      renderCurrentRoute(false);
      return;
    }
    if (target.hasAttribute("data-cmp-toggle-series")) {
      const ser = target.getAttribute("data-cmp-toggle-series");
      const allEntries = buildFallbackTaskComparisons(SHOWCASE, STATE.cmpTask);
      const current = pickCompareEntries(allEntries, STATE.cmpPreset, STATE.cmpCustomSeries).map((e) => e.series);
      let next = current.includes(ser) ? current.filter((s) => s !== ser) : [...current, ser];
      if (!next.length) next = [ser];
      if (next.length > 5) next = next.slice(next.length - 5);
      STATE.cmpCustomSeries = next;
      renderCurrentRoute(false);
      return;
    }
    if (target.hasAttribute("data-cmp-sync-page")) {
      STATE.cmpPage = Math.max(1, Number(target.getAttribute("data-cmp-sync-page") || 1));
      STATE.cmpColPages = {};
      renderCurrentRoute(false);
      return;
    }
    if (target.hasAttribute("data-cmp-sync-delta")) {
      const d = Number(target.getAttribute("data-cmp-sync-delta") || 0);
      STATE.cmpPage = Math.max(1, STATE.cmpPage + d);
      STATE.cmpColPages = {};
      renderCurrentRoute(false);
      return;
    }
    if (target.hasAttribute("data-cmp-col-prev") || target.hasAttribute("data-cmp-col-next")) {
      const rid = target.getAttribute("data-cmp-col-prev") || target.getAttribute("data-cmp-col-next");
      const delta = target.hasAttribute("data-cmp-col-prev") ? -1 : 1;
      const curP = Number(STATE.cmpColPages[rid] || STATE.cmpPage || 1);
      const maxP = Number(STATE.cmpPageCounts[rid] || 99);
      const nextP = Math.max(1, Math.min(maxP, curP + delta));
      STATE.cmpColPages[rid] = nextP;
      const host = document.querySelector(`[data-cmp-run="${CSS.escape(rid)}"]`);
      if (host) {
        host.setAttribute("data-cmp-page", String(nextP));
        hydrateCompareCanvases();
      } else {
        renderCurrentRoute(false);
      }
      return;
    }

    if (target.hasAttribute("data-zoom-src")) {
      const z = document.getElementById("zoom-overlay");
      const zi = document.getElementById("zoom-img");
      if (z && zi) {
        zi.src = target.getAttribute("data-zoom-src");
        z.hidden = false;
      }
      return;
    }

    if (target.hasAttribute("data-copy-text")) {
      const txt = target.getAttribute("data-copy-text") || "";
      if (navigator.clipboard) navigator.clipboard.writeText(txt).catch(() => {});
      target.classList.add("ok");
      setTimeout(() => target.classList.remove("ok"), 1200);
      return;
    }

    if (target.hasAttribute("data-close-modal")) {
      closeModal();
      return;
    }
    if (target.hasAttribute("data-role-modal")) {
      renderRoleModal(target.getAttribute("data-role-modal"));
      return;
    }
    if (target.hasAttribute("data-fly-modal")) {
      renderFlyModal(target.getAttribute("data-fly-modal"));
      return;
    }

    if (target.hasAttribute("data-open-task")) {
      ev.preventDefault();
      STATE.taskPlane = "candidate";
      STATE.taskFile = "";
      openTaskDrawer(target.getAttribute("data-open-task"));
      return;
    }
    if (target.hasAttribute("data-close-drawer")) {
      closeTaskDrawer();
    }
    if (target.hasAttribute("data-task-plane")) {
      STATE.taskPlane = target.getAttribute("data-task-plane");
      STATE.taskFile = "";
      if (STATE.drawerTaskId) openTaskDrawer(STATE.drawerTaskId);
      else renderCurrentRoute(false);
      return;
    }
    if (target.hasAttribute("data-task-file")) {
      STATE.taskFile = target.getAttribute("data-task-file");
      if (STATE.drawerTaskId) openTaskDrawer(STATE.drawerTaskId);
      else renderCurrentRoute(false);
      return;
    }

    if (target.hasAttribute("data-lb-stack")) {
      STATE.lbStack = target.getAttribute("data-lb-stack");
      renderCurrentRoute(false);
      return;
    }
    if (target.hasAttribute("data-lb-group")) {
      STATE.lbGroup = target.getAttribute("data-lb-group");
      renderCurrentRoute(false);
      return;
    }
    if (target.hasAttribute("data-lb-metric")) {
      STATE.lbMetric = target.getAttribute("data-lb-metric");
      renderCurrentRoute(false);
      return;
    }
    if (target.hasAttribute("data-toggle-series")) {
      const id = target.getAttribute("data-toggle-series");
      STATE.expandedSeries = STATE.expandedSeries === id ? "" : id;
      renderCurrentRoute(false);
      return;
    }
    if (target.hasAttribute("data-claim-tab")) {
      STATE.claimTab = target.getAttribute("data-claim-tab");
      renderCurrentRoute(false);
      return;
    }
    if (target.hasAttribute("data-fork-filter")) {
      STATE.forkFilter = target.getAttribute("data-fork-filter");
      STATE.forkIdx = 0;
      renderCurrentRoute(false);
      return;
    }
    if (target.hasAttribute("data-fork-idx")) {
      STATE.forkIdx = Number(target.getAttribute("data-fork-idx") || 0);
      renderCurrentRoute(false);
      return;
    }
    if (target.hasAttribute("data-ev-file")) {
      STATE.evFile = target.getAttribute("data-ev-file");
      renderCurrentRoute(false);
      return;
    }
    if (target.hasAttribute("data-task-tab")) {
      STATE.taskKindTab = target.getAttribute("data-task-tab");
      renderCurrentRoute(false);
      return;
    }
    if (target.hasAttribute("data-runs-sys")) {
      STATE.runsSys = target.getAttribute("data-runs-sys");
      renderCurrentRoute(false);
      return;
    }
    if (target.hasAttribute("data-runs-pdf-toggle")) {
      STATE.runsOnlyPdf = !STATE.runsOnlyPdf;
      renderCurrentRoute(false);
      return;
    }

    if (target.hasAttribute("data-stage-left")) {
      STATE.stageLeft = target.getAttribute("data-stage-left");
      renderCurrentRoute(false);
      return;
    }
    if (target.hasAttribute("data-stage-right")) {
      STATE.stageRight = target.getAttribute("data-stage-right");
      updateStageRightOnly();
      return;
    }
    if (target.hasAttribute("data-stage-role") || target.hasAttribute("data-filter-role")) {
      stopPlayback();
      const r = target.getAttribute("data-stage-role") || target.getAttribute("data-filter-role");
      STATE.stageRole = STATE.stageRole === r ? "all" : r;
      STATE.stageStepIdx = 0;
      updateStageRightOnly();
      return;
    }
    if (target.hasAttribute("data-stage-kind")) {
      stopPlayback();
      STATE.stageKind = target.getAttribute("data-stage-kind");
      STATE.stageStepIdx = 0;
      updateStageRightOnly();
      return;
    }
    if (target.hasAttribute("data-step-idx")) {
      stopPlayback();
      STATE.stageStepIdx = Number(target.getAttribute("data-step-idx") || 0);
      updateStageRightOnly();
      return;
    }
    if (target.hasAttribute("data-stage-prev")) {
      stopPlayback();
      STATE.stageStepIdx = Math.max(0, STATE.stageStepIdx - 1);
      updateStageRightOnly();
      return;
    }
    if (target.hasAttribute("data-stage-next")) {
      stopPlayback();
      STATE.stageStepIdx = STATE.stageStepIdx + 1;
      updateStageRightOnly();
      return;
    }
    if (target.hasAttribute("data-stage-theater")) {
      STATE.stageTheater = !STATE.stageTheater;
      renderCurrentRoute(false);
      return;
    }
    if (target.hasAttribute("data-stage-play")) {
      if (STATE.stagePlaying) {
        stopPlayback();
        updateStageRightOnly();
      } else {
        STATE.stagePlaying = true;
        updateStageRightOnly();
        playTimer = setInterval(() => {
          const rep = REPLAY_CACHE.get(STATE.stageRunId);
          const archKind = inferArchKind(rep);
          const isMultiUnit = archKind === "round_table" || archKind === "staged_pipeline" || archKind === "hub_subagents";
          const total = (rep?.timeline || []).filter((s) => {
            if (isMultiUnit && STATE.stageRole !== "all" && s.role !== STATE.stageRole) return false;
            if (STATE.stageKind !== "all" && s.kind !== STATE.stageKind) return false;
            return true;
          }).length;
          if (!total || STATE.stageStepIdx >= total - 1) {
            stopPlayback();
            updateStageRightOnly();
            return;
          }
          STATE.stageStepIdx += 1;
          updateStageRightOnly();
          const curEl = document.querySelector("#stage-log-scroll .rstep.current");
          if (curEl) curEl.scrollIntoView({ block: "nearest", behavior: "smooth" });
        }, 1400);
      }
      return;
    }
  });

  const zoomHost = document.getElementById("zoom-overlay");
  if (zoomHost) {
    zoomHost.onclick = () => {
      zoomHost.hidden = true;
    };
  }
  const modalFog = document.getElementById("global-modal-fog");
  if (modalFog) modalFog.onclick = closeModal;
  const drawerScrim = document.getElementById("task-drawer-scrim");
  if (drawerScrim) drawerScrim.onclick = closeTaskDrawer;

  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") {
      closeModal();
      closeTaskDrawer();
      if (zoomHost) zoomHost.hidden = true;
    }
  });

  const langBtn = document.getElementById("lang-toggle");
  if (langBtn) {
    langBtn.onclick = () => {
      CFG.lang = CFG.lang === "zh" ? "en" : "zh";
      try {
        localStorage.setItem("rwe-lang", CFG.lang);
      } catch (e) {}
      syncStaticText();
      renderCurrentRoute(false);
      if (activeRoleModalId) renderRoleModal(activeRoleModalId);
      else if (activeFlyModalId) renderFlyModal(activeFlyModalId);
      else if (STATE.drawerTaskId) openTaskDrawer(STATE.drawerTaskId);
    };
  }

  const themeBtn = document.getElementById("theme-toggle");
  if (themeBtn) {
    themeBtn.onclick = () => {
      const cur = document.documentElement.dataset.theme === "dark" ? "dark" : "light";
      const next = cur === "dark" ? "light" : "dark";
      document.documentElement.dataset.theme = next;
      try {
        localStorage.setItem("rwe-theme", next);
      } catch (e) {}
    };
  }

  const menuBtn = document.getElementById("menu-toggle");
  const topNav = document.getElementById("top-nav");
  if (menuBtn && topNav) {
    menuBtn.onclick = () => topNav.classList.toggle("open");
    topNav.querySelectorAll("#nav-links a").forEach((a) => {
      a.addEventListener("click", () => topNav.classList.remove("open"));
    });
  }

  window.addEventListener("hashchange", () => renderCurrentRoute(true));

  (async () => {
    try {
      const urlParams = new URLSearchParams(window.location.search);
      const savedLang = (() => {
        try {
          return localStorage.getItem("rwe-lang");
        } catch (e) {
          return null;
        }
      })();
      const lang = pickLang(savedLang, navigator.language, urlParams.get("lang"));

      let siteCfg = { data: "data/" };
      try {
        const sr = await fetch("site.json");
        if (sr.ok) siteCfg = await sr.json();
      } catch (e) {}

      const strResp = await fetch("strings.json");
      const stringsDoc = strResp.ok ? await strResp.json() : { zh: {}, en: {} };
      configure({ lang, strings: stringsDoc, dataBase: siteCfg.data || "data/" });
      syncStaticText();

      SHOWCASE = await fetchJson("showcase.json");
      syncStaticText();
      await renderCurrentRoute(false);
    } catch (err) {
      const root = document.getElementById("app-root");
      if (root) {
        root.innerHTML = `<div class="empty-state">Failed to load showcase data: ${esc(err?.message || err)}</div>`;
      }
    }
  })();
}

if (typeof window !== "undefined" && typeof document !== "undefined" && document.getElementById("app-root")) {
  boot();
}
