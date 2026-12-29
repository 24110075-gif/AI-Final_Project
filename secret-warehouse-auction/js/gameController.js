/**
 * Game Controller: binds UI buttons, Agent perspective selection, Auto Play, Speed & Export.
 */
import { GAME_CONFIG } from "./config.js";
import { GameEngine } from "./gameEngine.js";
import { GAME_PHASES } from "./state.js";
import { UIRenderer } from "./uiRenderer.js";
import { RandomAgent } from "./agents/randomAgent.js";
import { PassiveAgent } from "./agents/passiveAgent.js";
import { TestAgent } from "./agents/testAgent.js";

class GameController {
  constructor() {
    this.agents = [
      new RandomAgent("agent_1", { name: "Agent 1 (Random)", color: "#38bdf8" }),
      new PassiveAgent("agent_2", { name: "Agent 2 (Passive)", color: "#c084fc" }),
      new TestAgent("agent_3", { name: "Agent 3 (Test)", color: "#34d399" })
    ];

    this.seedInput = document.getElementById("seed-input");
    this.engine = new GameEngine(this.agents, Number(this.seedInput.value) || GAME_CONFIG.defaultSeed);
    this.renderer = new UIRenderer();
    this.renderer.setSelectedAgent(this.agents[0].id);

    this.autoTimer = null;
    this.speedKey = "1x";

    this._bindEvents();
    this._render();
  }

  _render() {
    this.renderer.render(this.engine, () => this._render());
  }

  _bindEvents() {
    this.btnStart = document.getElementById("btn-start");
    this.btnNextAction = document.getElementById("btn-next-action");
    this.btnNextPhase = document.getElementById("btn-next-phase");
    this.btnAuto = document.getElementById("btn-auto");
    this.btnPause = document.getElementById("btn-pause");
    this.btnReset = document.getElementById("btn-reset");
    this.speedSelect = document.getElementById("speed-select");
    this.btnExport = document.getElementById("btn-export");

    this.btnStart.addEventListener("click", () => {
      this._stopAuto();
      const seed = Number(this.seedInput.value) || GAME_CONFIG.defaultSeed;
      this.engine.reset(seed);
      this.engine.startGame();
      this._render();
    });

    this.btnNextAction.addEventListener("click", () => {
      this._stopAuto();
      this.engine.stepAction();
      this._render();
    });

    this.btnNextPhase.addEventListener("click", () => {
      this._stopAuto();
      this.engine.stepPhase();
      this._render();
    });

    this.btnAuto.addEventListener("click", () => this._startAuto());
    this.btnPause.addEventListener("click", () => this._stopAuto());

    this.btnReset.addEventListener("click", () => {
      this._stopAuto();
      const seed = Number(this.seedInput.value) || GAME_CONFIG.defaultSeed;
      this.engine.reset(seed);
      this._render();
    });

    this.speedSelect.addEventListener("change", (e) => {
      this.speedKey = e.target.value;
      if (this.autoTimer !== null) {
        this._stopAuto();
        this._startAuto();
      }
    });

    this.btnExport.addEventListener("click", () => {
      const data = JSON.stringify(this.engine.exportMatchJSON(), null, 2);
      const blob = new Blob([data], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `warehouse_match_seed_${this.engine.seed}.json`;
      a.click();
      URL.revokeObjectURL(url);
    });
  }

  _startAuto() {
    if (this.engine.state.phase === GAME_PHASES.IDLE) {
      this.engine.startGame();
    }
    if (this.autoTimer !== null) return;

    this.btnAuto.disabled = true;
    this.btnPause.disabled = false;

    const intervalMs = GAME_CONFIG.speedsMs[this.speedKey] || 800;
    this.autoTimer = setInterval(() => {
      if (this.engine.state.phase === GAME_PHASES.GAME_OVER) {
        this._stopAuto();
        this._render();
        return;
      }
      this.engine.stepAction();
      this._render();
    }, intervalMs);
  }

  _stopAuto() {
    if (this.autoTimer !== null) {
      clearInterval(this.autoTimer);
      this.autoTimer = null;
    }
    this.btnAuto.disabled = false;
    this.btnPause.disabled = true;
  }
}

window.addEventListener("DOMContentLoaded", () => {
  new GameController();
});
