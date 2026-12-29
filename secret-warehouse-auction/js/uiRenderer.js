/**
 * UI Renderer: Renders the 6x8 Warehouse Grid (per selected Agent's knowledge),
 * the 3 Clue Auction Cards stack, Agents list, Leaderboard, and Event Log.
 */
import { AuctionEngine } from "./auctionEngine.js";
import { GAME_CONFIG } from "./config.js";
import { GAME_PHASES } from "./state.js";

export class UIRenderer {
  constructor() {
    this.selectedAgentId = null;

    this.elRound = document.getElementById("hud-round");
    this.elPhase = document.getElementById("hud-phase");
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
  }

  setSelectedAgent(agentId) {
    this.selectedAgentId = agentId;
  }

  render(engine, onSelectAgent) {
    const state = engine.state;
    if (!this.selectedAgentId && state.players.length > 0) {
      this.selectedAgentId = state.players[0].id;
    }

    const auc = state.currentAuction;
    const currentTurnId = auc && auc.status === "IN_PROGRESS" ? AuctionEngine.getCurrentBidderId(auc) : null;
    const selectedAgent = state.getPlayer(this.selectedAgentId) || state.players[0];

    // Header
    this.elRound.textContent = `${state.currentRound} / ${state.totalRounds}`;
    this.elPhase.textContent = state.phase;

    // 1. Clickable Agents List
    this.elAgents.innerHTML = "";
    for (const p of state.players) {
      const isTurn = currentTurnId === p.id;
      const isSelected = p.id === selectedAgent.id;
      const isLeader = auc && auc.highestBidderId === p.id;
      const hasPassed = auc && auc.passedIds.includes(p.id);

      let statusHtml = `<span class="status-tag tag-active">Sẵn sàng</span>`;
      if (isLeader) statusHtml = `<span class="status-tag tag-leader">Dẫn đầu</span>`;
      else if (hasPassed) statusHtml = `<span class="status-tag tag-pass">Bỏ cuộc</span>`;

      const card = document.createElement("div");
      card.className = `agent-card ${isSelected ? "selected-agent" : ""} ${isTurn ? "active-turn" : ""}`;
      card.style.borderLeftColor = p.color;
      const allCluesCount = Object.values(p.privateCluesByRound).reduce((s, arr) => s + arr.length, 0);
      card.innerHTML = `
        <div class="agent-top">
          <span class="agent-name" style="color:${p.color}">${p.name}</span>
          ${statusHtml}
        </div>
        <div class="agent-stats">
          <span>Xu: <strong>${p.budget}</strong></span>
          <span>Kho: <strong>${p.wonWarehouses.length}</strong></span>
          <span>Clue: <strong>${allCluesCount}</strong></span>
        </div>
      `;
      card.addEventListener("click", () => {
        this.selectedAgentId = p.id;
        if (onSelectAgent) onSelectAgent(p.id);
      });
      this.elAgents.appendChild(card);
    }

    // 2. Leaderboard
    const standings = state.computeStandings();
    this.elLeaderboard.innerHTML = standings
      .map(
        (s, idx) => `
        <div class="rank-row">
          <div>
            <span class="rank-num">#${idx + 1}</span>
            <strong style="color:${s.color}">${s.name}</strong>
            <div class="muted">Xu: ${s.budget} | Kho: ${s.totalWarehouseValue}</div>
          </div>
          <strong>${s.totalWealth} xu</strong>
        </div>`
      )
      .join("");

    // 3. Warehouse Grid Console (6x8)
    this.elPerspName.textContent = selectedAgent.name;
    this.elPerspName.style.color = selectedAgent.color;
    this.elRefRange.textContent = state.publicRefRange
      ? `🪙 ${state.publicRefRange.low} – ${state.publicRefRange.high} xu`
      : "🪙 — – — xu";

    const isRevealed =
      state.phase === GAME_PHASES.ROUND_RESULT || state.phase === GAME_PHASES.GAME_OVER;
    this.elGridModeBadge.textContent = isRevealed ? "CÔNG KHAI KHO" : `GÓC NHÌN ${selectedAgent.name.toUpperCase()}`;

    this._renderWarehouseGrid(state, selectedAgent, isRevealed);

    // 4. Public Info
    if (state.publicInfo.length === 0) {
      this.elPublicInfo.innerHTML = `<div class="empty-msg">Nhấn <strong>Start Game</strong> để sinh kho hàng Vòng 1.</div>`;
    } else {
      this.elPublicInfo.innerHTML = state.publicInfo
        .map(
          (info) => `
          <div class="info-chip">
            <span class="chip-lbl">${info.label}</span>
            <span>${info.text}</span>
          </div>`
        )
        .join("");
    }

    // 5. Round Profit Strip (shown when round ends)
    const lastRes = state.roundHistory[state.roundHistory.length - 1];
    if (isRevealed && lastRes && lastRes.round === state.currentRound) {
      this.elReveal.innerHTML =
        `<div class="profit-pill"><strong>Tổng giá trị Kho #${lastRes.warehouse.round}:</strong> <strong class="gold">${lastRes.warehouse.totalValue} xu</strong></div>` +
        lastRes.playerSummaries
          .map(
            (ps) => `
            <div class="profit-pill">
              <strong>${ps.name}</strong>:
              <strong style="color:${ps.roundProfit >= 0 ? "#34d399" : "#f87171"}">
                ${ps.roundProfit >= 0 ? "+" : ""}${ps.roundProfit} xu
              </strong>
              <span class="muted">(Kho:${ps.gainedValue} - Mua:${ps.warehouseCost} - Clue:${ps.clueCost})</span>
            </div>`
          )
          .join("");
    } else {
      this.elReveal.innerHTML = "";
    }

    // 6. Right Console: Investment & Active Auction Bar
    const totalCluesSpent = selectedAgent.totalClueSpent;
    this.elInvestName.textContent = selectedAgent.name;
    this.elInvestAmt.textContent = `🪙 ${totalCluesSpent} xu`;

    if (!auc) {
      this.elAuctionTitle.textContent = "Chờ phiên đấu giá";
      this.elAuctionPrice.textContent = "0 xu";
      this.elLeader.textContent = "—";
      this.elTurn.textContent = "—";
    } else {
      this.elAuctionTitle.textContent = auc.itemLabel;
      this.elAuctionPrice.textContent = `${auc.currentPrice} xu`;
      const leaderObj = auc.highestBidderId ? state.getPlayer(auc.highestBidderId) : null;
      this.elLeader.textContent = leaderObj ? leaderObj.name : "Chưa có";
      const turnObj = currentTurnId ? state.getPlayer(currentTurnId) : null;
      this.elTurn.textContent = turnObj ? turnObj.name : auc.status;
    }

    // 7. 3 Clue Cards Stack (matching reference 1 / 2 / 3 red BID cards)
    this._renderCluesStack(state, selectedAgent, auc);

    // 8. Selected Agent's Cumulative Private Clues (across Rounds 1..4)
    const allAgentClues = [];
    for (const r of Object.keys(selectedAgent.privateCluesByRound).sort((a, b) => Number(a) - Number(b))) {
      for (const c of selectedAgent.privateCluesByRound[r]) {
        allAgentClues.push({ ...c, roundNum: r });
      }
    }
    this.elOwnedCount.textContent = String(allAgentClues.length);
    if (allAgentClues.length === 0) {
      this.elPrivateClues.innerHTML = `<div class="empty-msg">${selectedAgent.name} chưa sở hữu manh mối nào.</div>`;
    } else {
      this.elPrivateClues.innerHTML = allAgentClues
        .map(
          (c) => `
          <div class="private-clue-item">
            <span class="muted">[Vòng ${c.roundNum} • ${c.paid} xu]</span> ${c.text}
          </div>`
        )
        .join("");
    }

    // 9. Event Log
    const logs = engine.eventLog.getAll();
    this.elEventLog.innerHTML = logs
      .map(
        (l) => `
        <div class="log-entry">
          <span class="log-round">[R${l.round}]</span> ${l.message}
        </div>`
      )
      .join("");
    this.elEventLog.scrollTop = this.elEventLog.scrollHeight;
  }

  _renderWarehouseGrid(state, selectedAgent, isRevealed) {
    const rows = GAME_CONFIG.warehouseGridRows;
    const cols = GAME_CONFIG.warehouseGridCols;
    this.elGrid.innerHTML = "";

    // Base 6x8 cells
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        const cell = document.createElement("div");
        cell.className = "grid-bg-cell";
        cell.style.gridRow = String(r + 1);
        cell.style.gridColumn = String(c + 1);
        cell.textContent = isRevealed ? "" : "?";
        this.elGrid.appendChild(cell);
      }
    }

    const wh = state.secretWarehouse;
    if (!wh) return;

    if (isRevealed) {
      // Show all actual warehouse items on the grid
      for (const item of wh.items) {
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
    } else {
      // Show ALL items revealed by selectedAgent's won private clues across Rounds 1..4!
      const allClues = Object.values(selectedAgent.privateCluesByRound).flat();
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
  }

  _renderCluesStack(state, selectedAgent, auc) {
    if (state.roundClues.length === 0) {
      this.elCluesStack.innerHTML = `<div class="empty-msg">Chưa có manh mối nào được phát hành.</div>`;
      return;
    }

    const myRoundClues = selectedAgent.privateCluesByRound[state.currentRound] || [];
    this.elCluesStack.innerHTML = state.roundClues
      .map((clue, idx) => {
        const isCurrent = state.phase === GAME_PHASES.CLUE_AUCTION && idx === state.currentClueIndex;
        const doneRes = state.clueResultsThisRound.find((r) => r.clueId === clue.id);
        const ownedBySelected = myRoundClues.some((c) => c.id === clue.id);

        let descText = ownedBySelected ? `<strong>[ĐÃ MỞ]</strong> ${clue.text}` : clue.offerText;
        let priceTxt = `${GAME_CONFIG.clueAuction.startingPrice} xu`;
        let statePill = "Chờ đấu giá";

        if (isCurrent && auc) {
          priceTxt = `${auc.currentPrice || auc.startingPrice} xu`;
          const leader = auc.highestBidderId ? state.getPlayer(auc.highestBidderId)?.name : "Chưa có";
          statePill = `Đang đấu (${leader})`;
        } else if (doneRes) {
          priceTxt = doneRes.winnerName ? `${doneRes.paid} xu` : "0 xu";
          statePill = doneRes.winnerName ? `Thắng: ${doneRes.winnerName}` : "Không ai mua";
        }

        return `
          <div class="clue-card ${isCurrent ? "active-clue" : ""} ${ownedBySelected ? "owned-clue" : ""}">
            <div class="bid-ticket">
              <span class="num">${idx + 1}</span>
              <span class="txt">BID</span>
            </div>
            <div class="clue-body">
              <div class="clue-desc">${descText}</div>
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
