"""
Smart Parking Dashboard Server
Reads serial data from Arduino on COM5 and streams updates to the web dashboard.

Install dependencies:
    pip install flask pyserial

Run:
    python server.py
Then open: http://localhost:5000

Hosting:
    ngrok 5000
    link will be generated 
"""

import threading
import time
import json
import re
from datetime import datetime
from flask import Flask, Response, render_template_string, jsonify
import serial
import serial.tools.list_ports

app = Flask(__name__)

# Config 
COM_PORT   = "COM5"
BAUD_RATE  = 9600
TOTAL_SLOTS = 4          


# Shared state
state = {
    "slots_left":  TOTAL_SLOTS,
    "total_slots": TOTAL_SLOTS,
    "last_event":  "System Starting…",
    "status":      "OPEN",   # OPEN | FULL | OFFLINE
    "log":         [],       # list of {time, msg}
    "connected":   False,
}
state_lock = threading.Lock()
clients    = []             # SSE response queues
clients_lock = threading.Lock()

def add_log(msg: str):
    ts  = datetime.now().strftime("%H:%M:%S")
    entry = {"time": ts, "msg": msg}
    with state_lock:
        state["log"].insert(0, entry)
        if len(state["log"]) > 50:
            state["log"].pop()
    return entry


def broadcast(event_type: str, data: dict):
    payload = f"event: {event_type}\ndata: {json.dumps(data)}\n\n"
    dead = []
    with clients_lock:
        for q in clients:
            try:
                q.append(payload)
            except Exception:
                dead.append(q)
        for q in dead:
            clients.remove(q)


def push_state():
    """Send full state to all SSE clients."""
    with state_lock:
        snap = dict(state)
    broadcast("state", snap)


def serial_reader():
    """Background thread: reads Arduino serial and updates state."""
    while True:
        ser = None
        try:
            ser = serial.Serial(COM_PORT, BAUD_RATE, timeout=2)
            with state_lock:
                state["connected"] = True
            add_log(f"Connected to {COM_PORT}")
            push_state()

            while True:
                raw = ser.readline().decode("utf-8", errors="ignore").strip()
                if not raw:
                    continue

                changed = False

                if raw.startswith("INIT:"):
                    total = int(raw.split(":")[1])
                    with state_lock:
                        state["total_slots"] = total
                        state["slots_left"]  = total
                        state["status"]      = "OPEN"
                    add_log("Arduino initialised")
                    changed = True

                elif raw.startswith("SLOTS:"):
                    left = int(raw.split(":")[1])
                    with state_lock:
                        state["slots_left"] = left
                        state["status"] = "FULL" if left == 0 else "OPEN"
                    changed = True

                elif raw == "EVENT:ENTER":
                    msg = "🚗 Car entered the parking"
                    with state_lock:
                        state["last_event"] = msg
                    add_log(msg)
                    changed = True

                elif raw == "EVENT:EXIT":
                    msg = "🚙 Car exited the parking"
                    with state_lock:
                        state["last_event"] = msg
                    add_log(msg)
                    changed = True

                elif raw == "EVENT:FULL":
                    msg = "🚫 Parking full — vehicle turned away"
                    with state_lock:
                        state["last_event"] = msg
                        state["status"]     = "FULL"
                    add_log(msg)
                    changed = True

                if changed:
                    push_state()

        except serial.SerialException as e:
            with state_lock:
                state["connected"] = False
                state["status"]    = "OFFLINE"
            add_log(f"Serial error: {e}")
            push_state()
            if ser:
                try:
                    ser.close()
                except Exception:
                    pass
            time.sleep(3)   # retry after 3 s


# ── Flask routes ─────────────────────────────────────────

@app.route("/")
def index():
    with open("dashboard.html", "r", encoding="utf-8") as f:
        return f.read()


@app.route("/api/state")
def api_state():
    with state_lock:
        return jsonify(dict(state))


@app.route("/stream")
def stream():
    q = []
    with clients_lock:
        clients.append(q)

    def generate():
        # Send current state immediately on connect
        with state_lock:
            snap = dict(state)
        yield f"event: state\ndata: {json.dumps(snap)}\n\n"

        while True:
            while q:
                yield q.pop(0)
            time.sleep(0.1)

    return Response(
        generate(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control":  "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


# ── Entry point ──────────────────────────────────────────

if __name__ == "__main__":
    t = threading.Thread(target=serial_reader, daemon=True)
    t.start()
    print("=" * 50)
    print("  Smart Parking Dashboard")
    print(f"  Serial: {COM_PORT} @ {BAUD_RATE} baud")
    print("  Web:    http://localhost:5000")
    print("=" * 50)
    app.run(host="0.0.0.0", port=5000, threaded=True)
