/**
 * app.js - Gộp controller + renderer, gọi API Flask (/api/*)
 * Giữ nguyên trải nghiệm giao diện dark mode từ bản JS gốc và thêm 3 dropdown chọn thuật toán + Preset.
 */

class WarehouseUI {
  constructor() {
    this.state = null;
    this.catalog = null;
    this.selectedAgentId = "agent_1";
    this.autoTimer = null;
    this.speedKey = "1x";

    this.elRound = document.getElementById("hud-round");
    this.elPhase = document.getElementById("hud-phase");
    this.elSeed = document.getElementById("seed-input");
    this.elPreset = document.getElementById("preset-select");
    this.elAgentSelects = [
      document.getElementById("agent1-select"),
      document.getElementById("agent2-select"),
      document.getElementById("agent3-select"),
    ];

    this.elAgents = document.getElementById("agents-list");
    this.elLeaderboard = document.getElementById("leaderboard");
    this.elEventLog = document.getElementById("event-log");

    this.elRefRange = document.getElementById("ref-range-text");
    this.elPerspName = document.getElementById("perspective-name");
    this.elGridModeBadge = document.getElementById("grid-mode-badge");
    this.elGrid = document.getElementById("warehouse-grid");
    this.elPublicInfo = document.getElementById("public-info");
    this.elReveal = document.getElementById("warehouse-reveal");

    this.elInvestName = document.getElementById("invest-agent-name");
    this.elInvestAmt = document.getElementById("invest-amount");
    this.elAuctionTitle = document.getElementById("auction-item-title");
    this.elAuctionPrice = document.getElementById("auction-current-price");
    this.elLeader = document.getElementById("auction-leader");
    this.elTurn = document.getElementById("auction-turn");
    this.elCluesStack = document.getElementById("clues-stack");
    this.elOwnedCount = document.getElementById("owned-clues-count");
    this.elPrivateClues = document.getElementById("private-clues-box");

    this.btnStart = document.getElementById("btn-start");
    this.btnNextAction = document.getElementById("btn-next-action");
    this.btnNextPhase = document.getElementById("btn-next-phase");
    this.btnAuto = document.getElementById("btn-auto");
    this.btnPause = document.getElementById("btn-pause");
    this.btnReset = document.getElementById("btn-reset");
    this.speedSelect = document.getElementById("speed-select");
    this.btnExport = document.getElementById("btn-export");

    this.btnTrace = document.getElementById("btn-trace");
    this.elTraceModal = document.getElementById("trace-modal");
    this.elTraceSubtitle = document.getElementById("trace-subtitle");
    this.elTraceSummary = document.getElementById("trace-summary-strip");
    this.elTraceWrap = document.getElementById("trace-table-wrap");
    this.btnCloseTrace = document.getElementById("btn-close-trace");
    this.tabByRound = document.getElementById("tab-by-round");
    this.tabByStep = document.getElementById("tab-by-step");
    this.roundFilterBtns = Array.from(document.querySelectorAll(".filter-btn"));
    this.traceMode = "round";
    this.traceRoundFilter = "all";
  }

  async init() {
    this.catalog = await this._getJson("/api/catalog");
    this._populateSelectors();
    this._bindEvents();
    this.state = await this._getJson("/api/state");
    this.render();
  }

  _populateSelectors() {
    this.elPreset.innerHTML = this.catalog.presets
      .map((p) => `<option value="${p.id}">${p.label}</option>`)
      .join("");

    // Nhóm options theo group cho dễ chọn
    const byGroup = {};
    for (const a of this.catalog.algorithms) {
      if (!byGroup[a.group]) byGroup[a.group] = [];
      byGroup[a.group].push(a);
    }
    const optsHtml = Object.entries(byGroup)
      .map(
        ([g, arr]) =>
          `<optgroup label="${g}">` +
          arr.map((a) => `<option value="${a.id}">${a.name}</option>`).join("") +
          `</optgroup>`
      )
      .join("");

    this.elAgentSelects.forEach((sel, idx) => {
      sel.innerHTML = optsHtml;
      sel.value = this.catalog.defaultAgents[idx] || "random";
    });
    this.elPreset.value = "group_6";
  }

  _selectedAgents() {
    return this.elAgentSelects.map((s) => s.value);
  }

  async _getJson(url) {
    const res = await fetch(url);
    return res.json();
  }

  async _postJson(url, payload = {}) {
    const res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    return res.json();
  }

  _bindEvents() {
    this.elPreset.addEventListener("change", () => {
      const preset = this.catalog.presets.find((p) => p.id === this.elPreset.value);
      if (preset) {
        preset.agents.forEach((aid, idx) => {
          this.elAgentSelects[idx].value = aid;
        });
      }
    });

    this.btnStart.addEventListener("click", async () => {
      this._stopAuto();
      const seed = Number(this.elSeed.value) || this.catalog.defaultSeed;
      this.state = await this._postJson("/api/start", { seed, agents: this._selectedAgents() });
      this.render();
    });

    this.btnNextAction.addEventListener("click", async () => {
      this._stopAuto();
      this.state = await this._postJson("/api/step_action");
      this.render();
    });

    this.btnNextPhase.addEventListener("click", async () => {
      this._stopAuto();
      this.state = await this._postJson("/api/step_phase");
      this.render();
    });

    this.btnAuto.addEventListener("click", () => this._startAuto());
    this.btnPause.addEventListener("click", () => this._stopAuto());

    this.btnReset.addEventListener("click", async () => {
      this._stopAuto();
      const seed = Number(this.elSeed.value) || this.catalog.defaultSeed;
      this.state = await this._postJson("/api/reset", { seed, agents: this._selectedAgents() });
      this.render();
    });

    this.speedSelect.addEventListener("change", (e) => {
      this.speedKey = e.target.value;
      if (this.autoTimer !== null) {
        this._stopAuto();
        this._startAuto();
      }
    });

    this.btnExport.addEventListener("click", async () => {
      const data = await this._getJson("/api/export");
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `warehouse_match_seed_${data.seed}.json`;
      a.click();
      URL.revokeObjectURL(url);
    });

    this.btnTrace.addEventListener("click", () => {
      this._renderTraceModal();
      this.elTraceModal.classList.remove("hidden");
    });

    this.btnCloseTrace.addEventListener("click", () => {
      this.elTraceModal.classList.add("hidden");
    });

    this.elTraceModal.addEventListener("click", (e) => {
      if (e.target === this.elTraceModal) this.elTraceModal.classList.add("hidden");
    });

    window.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !this.elTraceModal.classList.contains("hidden")) {
        this.elTraceModal.classList.add("hidden");
      }
    });

    this.tabByRound.addEventListener("click", () => {
      this.traceMode = "round";
      this.tabByRound.classList.add("active");
      this.tabByStep.classList.remove("active");
      this._renderTraceModal();
    });

    this.tabByStep.addEventListener("click", () => {
      this.traceMode = "step";
      this.tabByStep.classList.add("active");
      this.tabByRound.classList.remove("active");
      this._renderTraceModal();
    });

    this.roundFilterBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        this.traceRoundFilter = btn.dataset.round;
        this.roundFilterBtns.forEach((b) => b.classList.toggle("active", b === btn));
        this._renderTraceModal();
      });
    });
  }

  async _startAuto() {
    if (this.state && this.state.phase === "IDLE") {
      const seed = Number(this.elSeed.value) || this.catalog.defaultSeed;
      this.state = await this._postJson("/api/start", { seed, agents: this._selectedAgents() });
      this.render();
    }
    if (this.autoTimer !== null) return;

    this.btnAuto.disabled = true;
    this.btnPause.disabled = false;
    const ms = (this.catalog.speedsMs && this.catalog.speedsMs[this.speedKey]) || 800;
    this.autoTimer = setInterval(async () => {
      if (this.state && this.state.phase === "GAME_OVER") {
        this._stopAuto();
        return;
      }
      this.state = await this._postJson("/api/step_action");
      this.render();
      if (this.state.phase === "GAME_OVER") this._stopAuto();
    }, ms);
  }

  _stopAuto() {
    if (this.autoTimer !== null) {
      clearInterval(this.autoTimer);
      this.autoTimer = null;
    }
    this.btnAuto.disabled = false;
    this.btnPause.disabled = true;
  }

  _getPlayer(id) {
    return this.state.players.find((p) => p.id === id) || null;
  }

  render() {
    const s = this.state;
    if (!s) return;

    const selected = this._getPlayer(this.selectedAgentId) || s.players[0];
    this.selectedAgentId = selected.id;
    const auc = s.currentAuction;
    const currentTurnId = s.currentTurnId;

    this.elRound.textContent = `${s.currentRound} / ${s.totalRounds}`;
    this.elPhase.textContent = s.phase;

    // 1. Agents List
    this.elAgents.innerHTML = "";
    for (const p of s.players) {
      const isTurn = currentTurnId === p.id;
      const isSelected = p.id === selected.id;
      const isLeader = auc && auc.highestBidderId === p.id;
      const hasPassed = auc && auc.passedIds.includes(p.id);

      let tag = `<span class="status-tag tag-active">Sẵn sàng</span>`;
      if (isLeader) tag = `<span class="status-tag tag-leader">Dẫn đầu</span>`;
      else if (hasPassed) tag = `<span class="status-tag tag-pass">Bỏ cuộc</span>`;

      const clueCount = Object.values(p.privateCluesByRound).reduce((sum, arr) => sum + arr.length, 0);
      const m = p.lastMetrics;
      const metricsHtml = m
        ? `<div class="agent-metrics">${m.reason || ""}${m.decisionTimeMs != null ? ` • ${m.decisionTimeMs}ms` : ""}${m.nodesExpanded ? ` • ${m.nodesExpanded} nodes` : ""}</div>`
        : "";

      const card = document.createElement("div");
      card.className = `agent-card ${isSelected ? "selected-agent" : ""} ${isTurn ? "active-turn" : ""}`;
      card.style.borderLeftColor = p.color;
      card.innerHTML = `
        <div class="agent-top">
          <span class="agent-name" style="color:${p.color}">${p.name}</span>
          ${tag}
        </div>
        <div class="agent-stats">
          <span>Xu: <strong>${p.budget}</strong></span>
          <span>Kho: <strong>${p.wonWarehouses.length}</strong></span>
          <span>Clue: <strong>${clueCount}</strong></span>
        </div>
        ${metricsHtml}
      `;
      card.addEventListener("click", () => {
        this.selectedAgentId = p.id;
        this.render();
      });
      this.elAgents.appendChild(card);
    }

    // 2. Leaderboard
    this.elLeaderboard.innerHTML = s.standings
      .map(
        (st, idx) => `
        <div class="rank-row">
          <div>
            <span class="rank-num">#${idx + 1}</span>
            <strong style="color:${st.color}">${st.name}</strong>
            <div class="muted">Xu: ${st.budget} | Kho: ${st.totalWarehouseValue}</div>
          </div>
          <strong>${st.totalWealth} xu</strong>
        </div>`
      )
      .join("");

    // 3. Warehouse Grid
    this.elPerspName.textContent = selected.name;
    this.elPerspName.style.color = selected.color;
    this.elRefRange.textContent = s.publicRefRange
      ? `🪙 ${s.publicRefRange.low} – ${s.publicRefRange.high} xu`
      : "🪙 — – — xu";
    this.elGridModeBadge.textContent = s.isRevealed
      ? "CÔNG KHAI KHO"
      : `GÓC NHÌN ${selected.name.toUpperCase()}`;

    this._renderGrid(s, selected);

    // 4. Public Info
    this.elPublicInfo.innerHTML =
      s.publicInfo.length === 0
        ? `<div class="empty-msg">Nhấn <strong>Start Game</strong> để sinh kho hàng.</div>`
        : s.publicInfo
            .map(
              (info) => `
              <div class="info-chip">
                <span class="chip-lbl">${info.label}</span>
                <span>${info.text}</span>
              </div>`
            )
            .join("");

    // 5. Round Profit Strip
    const lastRes = s.roundHistory[s.roundHistory.length - 1];
    if (s.isRevealed && lastRes) {
      this.elReveal.innerHTML =
        `<div class="profit-pill"><strong>Tổng giá trị Kho:</strong> <strong class="gold">${lastRes.warehouse.totalValue} xu</strong></div>` +
        lastRes.playerSummaries
          .map(
            (ps) => `
            <div class="profit-pill">
              <strong>${ps.name}</strong>:
              <strong style="color:${ps.roundProfit >= 0 ? "#34d399" : "#f87171"}">
                ${ps.roundProfit >= 0 ? "+" : ""}${ps.roundProfit} xu
              </strong>
              <span class="muted">(Kho:${ps.gainedValue} - Mua:${ps.warehouseCost} - Clue:${ps.clueCost}${ps.refund ? ` + Hoàn:${ps.refund}` : ""}${ps.penalty ? ` - Phạt:${ps.penalty}` : ""})</span>
            </div>`
          )
          .join("");
    } else {
      this.elReveal.innerHTML = "";
    }

    // 6. Right Console
    this.elInvestName.textContent = selected.name;
    this.elInvestAmt.textContent = `🪙 ${selected.totalClueSpent} xu`;

    if (!auc) {
      this.elAuctionTitle.textContent = "Chờ phiên đấu giá";
      this.elAuctionPrice.textContent = "0 xu";
      this.elLeader.textContent = "—";
      this.elTurn.textContent = "—";
    } else {
      this.elAuctionTitle.textContent = auc.itemLabel;
      this.elAuctionPrice.textContent = `${auc.currentPrice} xu`;
      const leaderObj = auc.highestBidderId ? this._getPlayer(auc.highestBidderId) : null;
      this.elLeader.textContent = leaderObj ? leaderObj.name : "Chưa có";
      const turnObj = currentTurnId ? this._getPlayer(currentTurnId) : null;
      this.elTurn.textContent = turnObj ? turnObj.name : auc.status;
    }

    // 7. Clues Stack
    this._renderClues(s, selected, auc);

    // 8. Private Clues Owned
    const owned = [];
    for (const r of Object.keys(selected.privateCluesByRound).sort((a, b) => Number(a) - Number(b))) {
      for (const c of selected.privateCluesByRound[r]) {
        owned.push({ ...c, roundNum: r });
      }
    }
    this.elOwnedCount.textContent = String(owned.length);
    this.elPrivateClues.innerHTML =
      owned.length === 0
        ? `<div class="empty-msg">${selected.name} chưa sở hữu manh mối nào.</div>`
        : owned
            .map(
              (c) => `
              <div class="private-clue-item">
                <span class="muted">[Vòng ${c.roundNum} • ${c.paid} xu]</span> ${c.text}
              </div>`
            )
            .join("");

    // 9. Event Log
    this.elEventLog.innerHTML = s.eventLog
      .map(
        (l) => `
        <div class="log-entry">
          <span class="log-round">[R${l.round}]</span> ${l.message}
        </div>`
      )
      .join("");
    this.elEventLog.scrollTop = this.elEventLog.scrollHeight;

    // Cập nhật trực tiếp bảng so sánh nếu đang mở
    if (this.elTraceModal && !this.elTraceModal.classList.contains("hidden")) {
      this._renderTraceModal();
    }
  }

  _renderTraceModal() {
    const s = this.state;
    if (!s) return;

    const trace = s.decisionTrace || [];
    const summaries = s.auctionSummaries || [];
    this.elTraceSubtitle.textContent = `Seed: ${s.seed} • Giai đoạn: ${s.phase} • Tổng số bước đã ghi: ${trace.length}`;

    // Thanh tóm tắt 3 Agent
    this.elTraceSummary.innerHTML = s.players
      .map((p) => {
        const mySteps = trace.filter((t) => t.agentId === p.id);
        const bidCount = mySteps.filter((t) => t.actionType === "BID").length;
        const passCount = mySteps.filter((t) => t.actionType === "PASS").length;
        const totalNodes = mySteps.reduce((sum, t) => sum + (Number(t.nodesExpanded) || 0), 0);
        const totalMs = mySteps.reduce((sum, t) => sum + (Number(t.decisionTimeMs) || 0), 0).toFixed(2);
        const clueWon = Object.values(p.privateCluesByRound).reduce((sum, arr) => sum + arr.length, 0);
        return `
          <div class="trace-agent-sum" style="border-top-color:${p.color}">
            <div class="trace-sum-name" style="color:${p.color}">${p.name}</div>
            <div class="trace-sum-row"><span>Xu còn: <strong>${p.budget}</strong></span><span>Chi clue: <strong>${p.totalClueSpent} xu (${clueWon} clue)</strong></span></div>
            <div class="trace-sum-row"><span>BID/PASS: <strong>${bidCount} / ${passCount}</strong></span><span>Nodes: <strong>${totalNodes}</strong> • ${totalMs}ms</span></div>
          </div>`;
      })
      .join("");

    // Lọc theo vòng
    const matchFilter = (row) => {
      if (this.traceRoundFilter === "all") return true;
      if (this.traceRoundFilter === "warehouse") return row.phase === "WAREHOUSE_AUCTION";
      return row.phase === "CLUE_AUCTION" && String(row.round) === this.traceRoundFilter;
    };

    if (trace.length === 0) {
      this.elTraceWrap.innerHTML = `<div style="padding:18px" class="empty-msg">Chưa có dữ liệu chạy tay. Hãy bấm <strong>Start Game</strong> rồi bấm <strong>Next Action / Next Phase / Auto Play</strong>.</div>`;
      return;
    }

    if (this.traceMode === "step") {
      const rows = trace.filter(matchFilter);
      if (rows.length === 0) {
        this.elTraceWrap.innerHTML = `<div style="padding:18px" class="empty-msg">Chưa có bước nào ở mục đang lọc.</div>`;
        return;
      }
      this.elTraceWrap.innerHTML = `
        <table class="trace-table">
          <thead>
            <tr>
              <th>#</th>
              <th>Vòng / Phiên</th>
              <th>Agent (Thuật toán)</th>
              <th>Giá min</th>
              <th>Xu trước</th>
              <th>Hành động</th>
              <th>Nodes / ms</th>
              <th>Ghi chú</th>
            </tr>
          </thead>
          <tbody>
            ${rows
              .map((t) => {
                const p = this._getPlayer(t.agentId);
                const color = p ? p.color : "#e2e8f0";
                const phaseTxt = t.phase === "WAREHOUSE_AUCTION" ? "Kho cuối" : `V${t.round} • Clue`;
                const actHtml =
                  t.actionType === "BID"
                    ? `<span class="act-pill act-bid">BID ${t.bidAmount} xu</span>`
                    : `<span class="act-pill act-pass">PASS</span>`;
                const nodeTxt = `${t.nodesExpanded || 0} / ${t.decisionTimeMs != null ? t.decisionTimeMs + "ms" : "—"}`;
                return `
                  <tr class="${t.phase === "WAREHOUSE_AUCTION" ? "row-warehouse" : ""}">
                    <td>${t.step}</td>
                    <td><strong>${phaseTxt}</strong><div class="cell-meta">${t.itemLabel}</div></td>
                    <td><strong style="color:${color}">${t.agentName}</strong><div class="cell-meta">${t.algorithm}</div></td>
                    <td>${t.minRequiredBid} xu</td>
                    <td>${t.budgetBefore} xu</td>
                    <td>${actHtml}</td>
                    <td>${nodeTxt}</td>
                    <td class="cell-meta">${t.reason || "—"}</td>
                  </tr>`;
              })
              .join("")}
          </tbody>
        </table>`;
      return;
    }

    // Chế độ mặc định: Theo vòng (3 cột cạnh nhau giống chạy tay trên giấy)
    const groupsMap = new Map();
    for (const t of trace) {
      if (!matchFilter(t)) continue;
      const key = `${t.round}|${t.phase}|${t.itemId}`;
      if (!groupsMap.has(key)) {
        groupsMap.set(key, {
          round: t.round,
          phase: t.phase,
          itemId: t.itemId,
          itemLabel: t.itemLabel,
          byAgent: {},
        });
      }
      const g = groupsMap.get(key);
      if (!g.byAgent[t.agentId]) g.byAgent[t.agentId] = [];
      g.byAgent[t.agentId].push(t);
    }

    const groups = Array.from(groupsMap.values());
    if (groups.length === 0) {
      this.elTraceWrap.innerHTML = `<div style="padding:18px" class="empty-msg">Chưa có phiên nào ở mục đang lọc.</div>`;
      return;
    }

    const finalRow =
      s.isRevealed && s.roundHistory && s.roundHistory.length > 0 && (this.traceRoundFilter === "all" || this.traceRoundFilter === "warehouse")
        ? (() => {
            const last = s.roundHistory[s.roundHistory.length - 1];
            const cells = s.players
              .map((p) => {
                const ps = last.playerSummaries.find((x) => x.id === p.id);
                const st = s.standings.find((x) => x.id === p.id);
                if (!ps || !st) return `<td>—</td>`;
                const profitColor = ps.roundProfit >= 0 ? "#34d399" : "#f87171";
                return `
                  <td>
                    <div>Tài sản: <strong>${st.totalWealth} xu</strong></div>
                    <div style="color:${profitColor}">Lời/lỗ: ${ps.roundProfit >= 0 ? "+" : ""}${ps.roundProfit} xu</div>
                    <div class="cell-meta">Còn ${ps.remainingBudget} xu | Clue -${ps.clueCost} | Mua -${ps.warehouseCost}</div>
                  </td>`;
              })
              .join("");
            return `
              <tr class="row-final">
                <td><strong>Tổng kết</strong><div class="cell-meta">Giá trị thật kho</div></td>
                ${cells}
                <td><strong class="gold">${last.warehouse.totalValue} xu</strong><div class="cell-meta">#1 ${s.standings[0].name}</div></td>
              </tr>`;
          })()
        : "";

    this.elTraceWrap.innerHTML = `
      <table class="trace-table">
        <thead>
          <tr>
            <th style="width:20%">Vòng / Phiên đấu giá</th>
            ${s.players.map((p) => `<th style="color:${p.color};width:22%">${p.name}</th>`).join("")}
            <th style="width:14%">Kết quả</th>
          </tr>
        </thead>
        <tbody>
          ${groups
            .map((g) => {
              const sum = summaries.find((x) => x.itemId === g.itemId && x.round === g.round && x.phase === g.phase);
              const badge = g.phase === "WAREHOUSE_AUCTION" ? "Kho cuối" : `Vòng ${g.round}`;
              const agentCells = s.players
                .map((p) => {
                  const actions = g.byAgent[p.id] || [];
                  if (actions.length === 0) return `<td class="muted">—</td>`;
                  const pills = actions
                    .map((a) =>
                      a.actionType === "BID"
                        ? `<span class="act-pill act-bid">BID ${a.bidAmount}</span>`
                        : `<span class="act-pill act-pass">PASS</span>`
                    )
                    .join(" → ");
                  const winTag = sum && sum.winnerId === p.id ? `<span class="act-pill act-win">THẮNG ${sum.finalPrice}</span>` : "";
                  const nodes = actions.reduce((acc, a) => acc + (Number(a.nodesExpanded) || 0), 0);
                  const lastReason = actions[actions.length - 1].reason || "";
                  return `
                    <td>
                      <div>${pills} ${winTag}</div>
                      <div class="cell-meta">${nodes ? `${nodes} nodes • ` : ""}${lastReason}</div>
                    </td>`;
                })
                .join("");

              const resHtml = !sum
                ? `<span class="muted">Đang đấu...</span>`
                : sum.winnerName
                  ? `<strong>${sum.winnerName}</strong><div class="cell-meta">${sum.finalPrice} xu</div>`
                  : `<span class="muted">Không ai mua</span>`;

              return `
                <tr class="${g.phase === "WAREHOUSE_AUCTION" ? "row-warehouse" : ""}">
                  <td><strong>${badge}</strong><div class="cell-meta">${g.itemLabel}</div></td>
                  ${agentCells}
                  <td>${resHtml}</td>
                </tr>`;
            })
            .join("")}
          ${finalRow}
        </tbody>
      </table>`;
  }

  _renderGrid(s, selected) {
    this.elGrid.innerHTML = "";
    for (let r = 0; r < s.gridRows; r++) {
      for (let c = 0; c < s.gridCols; c++) {
        const cell = document.createElement("div");
        cell.className = "grid-bg-cell";
        cell.style.gridRow = String(r + 1);
        cell.style.gridColumn = String(c + 1);
        cell.textContent = s.isRevealed ? "" : "?";
        this.elGrid.appendChild(cell);
      }
    }

    if (s.isRevealed && s.revealedWarehouse) {
      for (const item of s.revealedWarehouse.items) {
        const block = document.createElement("div");
        block.className = `grid-item-block rarity-${item.rarityId}`;
        block.style.gridRow = `${item.row + 1} / span ${item.h}`;
        block.style.gridColumn = `${item.col + 1} / span ${item.w}`;
        block.innerHTML = `
          <div class="item-icon">${item.categoryIcon}</div>
          <div class="item-mini-name">${item.name}</div>
          <div class="item-mini-meta">${item.rarityName} • ${item.value}xu</div>
        `;
        this.elGrid.appendChild(block);
      }
      return;
    }

    const allClues = Object.values(selected.privateCluesByRound).flat();
    for (const clue of allClues) {
      if (clue.type === "reveal_item" && clue.meta) {
        const m = clue.meta;
        const block = document.createElement("div");
        block.className = `grid-item-block rarity-${m.rarityId}`;
        block.style.gridRow = `${m.row + 1} / span ${m.h}`;
        block.style.gridColumn = `${m.col + 1} / span ${m.w}`;
        block.innerHTML = `
          <div class="item-icon">${m.categoryIcon}</div>
          <div class="item-mini-name">${m.rarityName}</div>
        `;
        this.elGrid.appendChild(block);
      }
    }
  }

  _renderClues(s, selected, auc) {
    if (!s.roundClues.length) {
      this.elCluesStack.innerHTML = `<div class="empty-msg">Chưa có manh mối nào được phát hành.</div>`;
      return;
    }
    const myRoundClues = selected.privateCluesByRound[String(s.currentRound)] || [];
    this.elCluesStack.innerHTML = s.roundClues
      .map((clue, idx) => {
        const isCurrent = s.phase === "CLUE_AUCTION" && idx === s.currentClueIndex;
        const doneRes = s.clueResultsThisRound.find((r) => r.clueId === clue.id);
        const owned = myRoundClues.find((c) => c.id === clue.id);

        const desc = owned ? `<strong>[ĐÃ MỞ]</strong> ${owned.text}` : clue.offerText;
        let priceTxt = `${s.clueStartingPrice} xu`;
        let statePill = "Chờ đấu giá";

        if (isCurrent && auc) {
          priceTxt = `${auc.currentPrice || auc.startingPrice} xu`;
          const leader = auc.highestBidderId ? this._getPlayer(auc.highestBidderId)?.name : "Chưa có";
          statePill = `Đang đấu (${leader})`;
        } else if (doneRes) {
          priceTxt = doneRes.winnerName ? `${doneRes.paid} xu` : "0 xu";
          statePill = doneRes.winnerName ? `Thắng: ${doneRes.winnerName}` : "Không ai mua";
        }

        return `
          <div class="clue-card ${isCurrent ? "active-clue" : ""} ${owned ? "owned-clue" : ""}">
            <div class="bid-ticket">
              <span class="num">${idx + 1}</span>
              <span class="txt">BID</span>
            </div>
            <div class="clue-body">
              <div class="clue-desc">${desc}</div>
              <div class="clue-footer">
                <span>Giá: <strong class="gold">🪙 ${priceTxt}</strong></span>
                <span class="clue-state-pill">${statePill}</span>
              </div>
            </div>
          </div>`;
      })
      .join("");
  }
}

window.addEventListener("DOMContentLoaded", () => {
  const ui = new WarehouseUI();
  ui.init();
});
