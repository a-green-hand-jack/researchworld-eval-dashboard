import { buildProvenanceSealModalHtml, esc } from "./hutian-showcase.js";

function pct(v, d = 1) {
  if (v == null || Number.isNaN(Number(v))) return "–";
  return `${(Number(v) * 100).toFixed(d)}%`;
}

function wtlStr(tally) {
  if (!tally || !tally.total) return "–";
  return `${tally.w}W–${tally.t}T–${tally.l}L`;
}

export function buildRwSealModalHtml(lang = "zh", spec = {}) {
  const zh = lang !== "en";
  return buildProvenanceSealModalHtml({
    seal: "HT · RW",
    subtitle: "HUTIAN REPO-GRAPH WORLD SYSTEM · SCIENTIFIC RESEARCH DOMAIN",
    title: zh ? "ResearchWorld（科研世界）组织边界与代码溯源评测机制" : "ResearchWorld Organization & Code-Traced Evaluation",
    lead: zh
      ? "ResearchWorld 遵循 HuTian 常设岗位协作契约：评测与判分留在世界之外，世界内八个专业科研岗位在时间屏蔽网关下独立推进立意、实验、制图、撰稿与终审放行。"
      : "ResearchWorld follows HuTian's persistent role contract: evaluation lives outside the world while 8 specialized scientific roles collaborate under pre-cutoff time shielding.",
    pillars: [
      {
        title: zh ? "八个专业科研岗位" : "8 Specialized Research Roles",
        items: [
          zh ? "上游立意与质询：研究立意岗（idea）、立意审校岗（idea-review）、论证大纲岗（story）" : "Upstream ideation: Idea (idea), Idea Review (idea-review), Narrative & Outline (story)",
          zh ? "实证与终审门禁：实验执行岗（experiment）、图表生成岗（figtab）、学术体例岗（venue）、论文撰写岗（paper）与拥有发布否决权的终审门禁岗（internal-review）" : "Execution & release gate: Experiment, Figures & Tables, Venue, Manuscript, and veto-empowered Internal Release Gate"
        ]
      },
      {
        title: zh ? "时间屏蔽与双平面隔离" : "Time-Shielded Dual Planes",
        items: [
          zh ? `${spec.e2eTasksCount || 10} 道源自 NeurIPS 2026 的时间屏蔽课题，网关硬性拦截截止日后的文献与原论文泄漏` : `${spec.e2eTasksCount || 10} time-shielded NeurIPS 2026 tasks blocking post-cutoff literature and original paper leakage`,
          zh ? `候选侧仅提供研究问题与数据契约；另设 ${spec.benchmarksCount || 8} 套外部单岗位基准检验跨课题技能迁移` : `Candidate side sees only problem & data contract; ${spec.benchmarksCount || 8} external single-role benchmarks test skill transfer`
        ]
      },
      {
        title: zh ? "世界外双序代码溯源盲审" : "Dual-Order Code-Traced Judge",
        items: [
          zh ? "AB / BA 正反双序匿名卷宗成对盲审（论文 PDF + 实验代码 + 原始结果 + 执行轨迹），消除位置偏置" : "Order-debiased AB / BA pairwise blind review over anonymized manuscript, code, outputs, and trajectory",
          zh ? `确定性 Python 核验器逐条核对引文文件行号与定量结果文件（累计核验 ${spec.verifiedPlacesFormatted || "13,241"} 处）` : `Deterministic Python verifier checks every cited file/line and numerical result (${spec.verifiedPlacesFormatted || "13,241"} verified citations)`
        ]
      }
    ],
    footerNote: zh ? "属于壶天（HuTian）九大常设领域之一" : "Part of the 9-domain HuTian World System",
    actions: [
      { label: zh ? "四栏论文同台对比 →" : "Side-by-Side Arena →", href: "#/compare", primary: false },
      { label: zh ? "审阅公开提示词与核验源码 →" : "Inspect Prompts & Verifiers →", href: "#/guide", primary: true }
    ]
  });
}

export function renderSystemDossierHtml(sc, seriesId, opts = {}) {
  const zh = (opts.lang || "zh") !== "en";
  const L = (val) => (val == null ? "" : typeof val === "string" ? val : val[zh ? "zh" : "en"] ?? val.zh ?? val.en ?? "");
  const row = (sc?.leaderboard || []).find((r) => r.id === seriesId);
  if (!row) {
    return `<div class="empty-state">${zh ? "未找到该系统的诊断报告" : "System diagnostic dossier not found"} (${esc(seriesId)})</div>`;
  }

  const tasks = sc?.e2e_tasks || [];
  const vsCtrl = row.vs_control?.overall || row.vs_solo?.overall || null;
  const vsSolo = row.vs_solo?.overall || null;
  const vsRw = row.vs_rw?.overall || null;
  const nc = row.number_check || {};
  const faith = row.faithfulness || {};
  const cost = row.cost || {};
  const winRate = vsCtrl?.win_rate != null ? pct(vsCtrl.win_rate) : row.is_solo_baseline ? "50.0%" : "–";
  const nonLossRate = vsCtrl?.non_loss_rate != null ? pct(vsCtrl.non_loss_rate) : row.is_solo_baseline ? "50.0%" : "–";
  const provRate = nc.provenance_rate != null ? pct(nc.provenance_rate) : "–";
  const faithStr = faith.total ? `${faith.verified}/${faith.total} (${pct(faith.rate, 0)})` : "–";
  const wallStr = cost.wall_h_mean != null ? `${cost.wall_h_mean}h` : "–";
  const usdStr = cost.list_usd_mean != null ? `$${Number(cost.list_usd_mean).toFixed(1)}` : "–";
  const dispName = L(row.display) || row.id;
  const subName = L(row.subtitle) || row.model || row.stack || "";
  const fullUrl = `#/system/${encodeURIComponent(row.id)}`;

  const synthesisText = zh
    ? `${dispName}（${subName}）在全部 ${row.tasks_total || 10} 道时间屏蔽课题上交付 ${row.papers_delivered || 0} 篇编译论文 PDF。双序成对盲审中取得 ${row.is_solo_baseline ? "50.0% 同栈参照基准线" : `${winRate} 净胜率与 ${nonLossRate} 不败率（${wtlStr(vsCtrl)}）`}；论文定量陈述与原始实验结果文件的代码溯源一致率为 ${provRate}（${nc.source_match ?? 0}/${nc.total ?? 0} 处吻合，${nc.flagged ?? 0} 处存疑），盲审引文机械核验通过率为 ${faithStr}，单题平均墙钟耗时 ${wallStr}（列表等价成本 ${usdStr}）。`
    : `${dispName} (${subName}) delivered ${row.papers_delivered || 0} compiled manuscript PDFs across ${row.tasks_total || 10} time-shielded research tasks. In AB/BA dual-order blind review it achieved ${row.is_solo_baseline ? "the 50.0% stack reference baseline" : `${winRate} win rate and ${nonLossRate} non-loss rate (${wtlStr(vsCtrl)})`}, with ${provRate} code-to-paper numerical provenance (${nc.source_match ?? 0}/${nc.total ?? 0} matched, ${nc.flagged ?? 0} flagged), ${faithStr} verified review citations, and ${wallStr} mean wall time (${usdStr} list-equivalent USD).`;

  const taskRowsHtml = tasks.map((tk) => {
    const cell = (row.per_task || {})[tk.id] || {};
    const tName = L(tk.short_name) || (zh ? tk.title : tk.title_en || tk.title) || tk.id;
    const cleanName = String(tName).replace(/<[^>]*>/g, "");
    const v = row.is_solo_baseline ? "REF" : row.control_kind === "rw" ? (cell.vs_rw || cell.vs_solo || "") : (cell.vs_solo || cell.vs_rw || "");
    const badge = v === "W"
      ? `<span class="pill ok">W · ${zh ? "盲审胜出" : "Win"}</span>`
      : v === "T"
      ? `<span class="pill warn">T · ${zh ? "双序持平" : "Tie"}</span>`
      : v === "L"
      ? `<span class="pill bad">L · ${zh ? "盲审落败" : "Loss"}</span>`
      : v === "REF"
      ? `<span class="pill">${zh ? "同栈基准" : "Baseline"}</span>`
      : `<span class="pill">${esc(cell.state || "–")}</span>`;
    const cellProv = cell.provenance_rate != null ? pct(cell.provenance_rate, 0) : "–";
    return `
      <tr>
        <td><b>${esc(cleanName)}</b><div class="mono muted" style="font-size:11px">${esc(L(tk.domain) || "")}</div></td>
        <td>${badge}</td>
        <td class="mono">${esc(cellProv)}</td>
        <td style="display:flex;gap:6px;flex-wrap:wrap">
          <a class="btn small dossier-nav" href="#/compare/${encodeURIComponent(tk.id)}">⚖ ${zh ? "横向对比" : "Compare"}</a>
          ${cell.run_id ? `<a class="btn primary small dossier-nav" href="#/run/${encodeURIComponent(cell.run_id)}">▶ ${zh ? "论文与回放" : "Replay"}</a>` : ""}
        </td>
      </tr>
    `;
  }).join("");

  return `
    <div class="dossier-wrap" data-dossier-series="${esc(row.id)}">
      ${opts.inDrawer ? `
        <div class="drawer-top" style="border-bottom:1px solid var(--line);padding-bottom:12px;margin-bottom:16px;display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
            <span class="hutian-seal">SYSTEM DOSSIER</span>
            <span class="mono muted" style="font-size:12px">${esc(row.model || row.stack || "")} · ${row.roles_count || 1}R</span>
          </div>
          <div style="display:flex;gap:6px;align-items:center">
            <button type="button" class="btn small" data-copy-dossier="${esc(fullUrl)}">🔗 ${zh ? "复制报告链接" : "Copy Link"}</button>
            <a class="btn primary small dossier-nav" href="${esc(fullUrl)}">${zh ? "独立全屏报告页 ↗" : "Full Report Page ↗"}</a>
            <button type="button" class="icon-btn" id="drawer-close-btn" aria-label="Close">✕</button>
          </div>
        </div>
        <h2 style="margin:0 0 12px;font:600 23px/1.25 var(--display)">${esc(dispName)}</h2>
      ` : `
        <header class="page-head" style="padding-top:32px">
          <nav class="breadcrumb">
            <a href="#/leaderboard">${zh ? "系统榜单" : "Leaderboard"}</a><span>/</span>
            <span>${esc(dispName)}</span>
          </nav>
          <div style="display:flex;justify-content:space-between;align-items:flex-end;gap:16px;flex-wrap:wrap">
            <div>
              <p class="kicker">SYSTEM DIAGNOSTIC DOSSIER · ${esc((row.model || row.stack || "").toUpperCase())}</p>
              <h1>${esc(dispName)}</h1>
            </div>
            <div style="display:flex;gap:8px">
              <button type="button" class="btn small" data-copy-dossier="${esc(fullUrl)}">🔗 ${zh ? "复制本页永久链接" : "Copy Permalink"}</button>
              <a class="btn primary small" href="#/compare">⚖ ${zh ? "进入四栏论文同台对比 →" : "Open Side-by-Side Arena →"}</a>
            </div>
          </div>
        </header>
      `}

      <div class="${opts.inDrawer ? "" : "section tight"}">
        <div class="dossier-summary-box">${esc(synthesisText)}</div>

        <div class="dist-kpis" style="margin:16px 0;grid-template-columns:repeat(4,minmax(0,1fr))">
          <div class="dist-kpi k-ok"><small>${zh ? "双序盲审净胜率" : "Blind-Review Win Rate"}</small><b>${esc(winRate)}</b><em>${esc(wtlStr(vsCtrl))}</em></div>
          <div class="dist-kpi k-std"><small>${zh ? "双序不败率 (胜+平)" : "Blind Non-Loss Rate"}</small><b>${esc(nonLossRate)}</b><em>${zh ? `对单智能体 ${wtlStr(vsSolo)}` : `vs Solo ${wtlStr(vsSolo)}`}</em></div>
          <div class="dist-kpi k-priv"><small>${zh ? "数值代码溯源一致率" : "Code Provenance Match"}</small><b>${esc(provRate)}</b><em>${nc.source_match ?? 0}/${nc.total ?? 0} · ${nc.flagged ?? 0} ${zh ? "存疑" : "flagged"}</em></div>
          <div class="dist-kpi"><small>${zh ? "单题均耗 / 等价成本" : "Mean Wall / List Cost"}</small><b>${esc(wallStr)}</b><em>${esc(usdStr)} · ${zh ? `对8岗RW ${wtlStr(vsRw)}` : `vs 8R RW ${wtlStr(vsRw)}`}</em></div>
        </div>

        <div class="dossier-panel" style="margin-top:14px">
          <h4 style="margin:0 0 10px">${zh ? "10 道时间屏蔽课题逐题成稿与盲审明细" : "Per-Task Manuscripts & Dual-Order Verdicts"}</h4>
          <div class="runs-table-wrap">
            <table class="runs-table" style="min-width:0">
              <thead>
                <tr>
                  <th>${zh ? "研究课题" : "Research Task"}</th>
                  <th>${zh ? "盲审裁决" : "Blind Verdict"}</th>
                  <th>${zh ? "代码溯源率" : "Provenance"}</th>
                  <th>${zh ? "下钻审阅" : "Inspect"}</th>
                </tr>
              </thead>
              <tbody>${taskRowsHtml}</tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  `;
}
