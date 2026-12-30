"""
app.py - Máy chủ Flask kết nối giao diện Web với core game & 18 thuật toán AI.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import time
import webbrowser

from flask import Flask, jsonify, render_template, request

from core.agent import create_agent_from_registry, load_algorithm_registry
from core.config import GAME_CONFIG
from core.game import GameEngine

app = Flask(__name__, template_folder="web", static_folder="web", static_url_path="/static")
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0

REGISTRY, PRESETS = load_algorithm_registry()
CURRENT_AGENT_IDS = ["minimax", "expectimax", "alpha_beta"]


def _build_engine(agent_ids: list[str], seed: int) -> GameEngine:
    safe_ids = [(aid if aid in REGISTRY else "random") for aid in agent_ids[:3]]
    while len(safe_ids) < 3:
        safe_ids.append("random")
    agents = [create_agent_from_registry(idx, aid, REGISTRY) for idx, aid in enumerate(safe_ids)]
    return GameEngine(agents, seed=seed)


ENGINE = _build_engine(CURRENT_AGENT_IDS, GAME_CONFIG["default_seed"])


@app.after_request
def disable_cache(response):
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/catalog", methods=["GET"])
def api_catalog():
    items = [
        {
            "id": aid,
            "name": meta["name"],
            "group": meta["group"],
            "owner": meta["owner"],
            "kind": meta["kind"],
        }
        for aid, meta in REGISTRY.items()
    ]
    return jsonify({
        "algorithms": items,
        "presets": PRESETS,
        "defaultAgents": CURRENT_AGENT_IDS,
        "defaultSeed": GAME_CONFIG["default_seed"],
        "speedsMs": GAME_CONFIG["speeds_ms"],
    })


@app.route("/api/state", methods=["GET"])
def api_state():
    return jsonify(ENGINE.to_ui_dict())


@app.route("/api/start", methods=["POST"])
def api_start():
    global ENGINE, CURRENT_AGENT_IDS
    data = request.get_json(silent=True) or {}
    seed = int(data.get("seed", GAME_CONFIG["default_seed"]))
    agent_ids = data.get("agents") or CURRENT_AGENT_IDS
    CURRENT_AGENT_IDS = list(agent_ids[:3])
    ENGINE = _build_engine(CURRENT_AGENT_IDS, seed)
    ENGINE.start_game()
    return jsonify(ENGINE.to_ui_dict())


@app.route("/api/reset", methods=["POST"])
def api_reset():
    global ENGINE, CURRENT_AGENT_IDS
    data = request.get_json(silent=True) or {}
    seed = int(data.get("seed", ENGINE.seed))
    agent_ids = data.get("agents") or CURRENT_AGENT_IDS
    CURRENT_AGENT_IDS = list(agent_ids[:3])
    ENGINE = _build_engine(CURRENT_AGENT_IDS, seed)
    ENGINE.event_log.add(0, ENGINE.state.phase, "SYSTEM", f"Khởi tạo trận đấu mới (Seed: {seed}).")
    return jsonify(ENGINE.to_ui_dict())


@app.route("/api/step_action", methods=["POST"])
def api_step_action():
    ENGINE.step_action()
    return jsonify(ENGINE.to_ui_dict())


@app.route("/api/step_phase", methods=["POST"])
def api_step_phase():
    ENGINE.step_phase()
    return jsonify(ENGINE.to_ui_dict())


@app.route("/api/export", methods=["GET"])
def api_export():
    return jsonify(ENGINE.export_match_json())


def _launch_desktop_window(url: str) -> None:
    """Mở giao diện như một Desktop App cá nhân (Edge/Chrome --app mode, không thanh địa chỉ)."""
    candidates = [
        shutil.which("msedge"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        shutil.which("chrome"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    ]
    for exe in candidates:
        if exe and os.path.exists(exe):
            subprocess.Popen(
                [exe, f"--app={url}", "--window-size=1480,900"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return
    webbrowser.open(url)


if __name__ == "__main__":
    url = "http://127.0.0.1:5000"
    if "--server-only" in sys.argv:
        print(f"Secret Warehouse Auction đang chạy tại {url}")
        app.run(host="127.0.0.1", port=5000, debug=False)
    else:
        print(f"Đang khởi động Secret Warehouse Auction (Desktop App) tại {url} ...")
        threading.Timer(0.8, _launch_desktop_window, args=(url,)).start()
        app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)
