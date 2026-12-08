"""Batterion server.  Run:  python app.py   then open http://127.0.0.1:5000
- Devices (ESP32 / BMS gateway / simulator) POST readings to /api/ingest
- The 3D app reads /api/latest/<vehicle_id>
"""
import json, os, random, threading, time
from flask import Flask, jsonify, request, send_from_directory

import battery, db

HERE = os.path.dirname(os.path.abspath(__file__))
TWIN = os.path.join(HERE, "..", "twin")
app = Flask(__name__)
VEHICLES = {v["vehicle_id"]: v for v in json.load(open(os.path.join(HERE, "vehicles.json")))}
CUSTOM = os.path.join(HERE, "vehicles_registered.json")      # vehicles added from the "Register vehicle" form
if os.path.exists(CUSTOM):
    VEHICLES.update({v["vehicle_id"]: v for v in json.load(open(CUSTOM))})
GENERIC = {"vehicle_id": "MANUAL", "name": "Generic 48V Li-ion", "chemistry": "li-ion", "series_cells": 13,
           "capacity_ah": 30, "max_current_a": 60}
OFFLINE_AFTER = 15            # seconds without data -> device offline
manual_hist = {}
REAL_TS = {}                  # last time a REAL device sent data for each vehicle
WATCH = {}                    # last time the page asked for each vehicle
DEMO = {}                     # built-in demo feed state per vehicle: {"mode","temp"}
DEMO_ON = os.environ.get("BATTERION_DEMO", "1") != "0"     # set BATTERION_DEMO=0 to switch the demo feed off


@app.after_request
def cors(resp):
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type, X-Device-Key"
    return resp


@app.get("/")
def home():
    return send_from_directory(TWIN, "index.html")


@app.get("/api/vehicles")
def vehicles():
    keep = ("manufacturer", "model", "battery_serial", "bms_serial", "capacity_kwh", "capacity_ah", "series_cells")
    return jsonify([{"vehicle_id": k, "name": v["name"], "chemistry": v["chemistry"], "limits": battery.limits(v),
                     **{f: v[f] for f in keep if f in v}} for k, v in VEHICLES.items()])


@app.route("/api/register", methods=["POST", "OPTIONS"])
def register():
    """Register a customer's vehicle from the form (manufacturer, model, registration no., battery + BMS serial, type, kWh)."""
    if request.method == "OPTIONS":
        return "", 204
    d = request.get_json(silent=True) or {}
    vid = "".join(str(d.get("vehicle_id", "")).upper().split())
    try:
        kwh = float(d.get("capacity_kwh"))
    except (TypeError, ValueError):
        kwh = 0
    chem = "lifepo4" if "fe" in str(d.get("chemistry", "")).lower() else "li-ion"
    manu, model = str(d.get("manufacturer", "")).strip(), str(d.get("model", "")).strip()
    if not vid or not manu or not model or not (0.1 <= kwh <= 200):
        return jsonify(error="Fill manufacturer, model, registration number and a battery capacity in kWh (0.1 - 200)"), 400
    # pack size is not asked in the form, so it is estimated from the capacity (bigger battery -> higher voltage pack)
    series = 13 if kwh <= 5 else (20 if kwh <= 10 else 24)
    if chem == "lifepo4":
        series = {13: 16, 20: 24, 24: 30}[series]
    nominal_v = series * (3.2 if chem == "lifepo4" else 3.6)
    cap_ah = round(kwh * 1000 / nominal_v, 1)
    old = VEHICLES.get(vid, {})
    veh = {"vehicle_id": vid, "name": f"{manu} {model} ({kwh:g} kWh {'LiFePO4' if chem == 'lifepo4' else 'Li-ion'})",
           "chemistry": chem, "series_cells": series, "capacity_ah": cap_ah, "max_current_a": round(cap_ah * 2, 1),
           "device_key": old.get("device_key") or "key-" + vid.lower(),
           "manufacturer": manu, "model": model, "capacity_kwh": kwh,
           "battery_serial": str(d.get("battery_serial", "")).strip(), "bms_serial": str(d.get("bms_serial", "")).strip()}
    VEHICLES[vid] = veh
    saved = [v for v in VEHICLES.values() if v.get("manufacturer")]
    json.dump(saved, open(CUSTOM, "w"), indent=1)
    return jsonify(ok=True, vehicle_id=vid, device_key=veh["device_key"], name=veh["name"], series_cells=series, capacity_ah=cap_ah)


@app.route("/api/ingest", methods=["POST", "OPTIONS"])
def ingest():
    """Device sends: {"vehicle_id","voltage","current","temperature", optional "soc", "cells":[...]}"""
    if request.method == "OPTIONS":
        return "", 204
    d = request.get_json(silent=True) or {}
    vid = d.get("vehicle_id")
    veh = VEHICLES.get(vid)
    if not veh:
        return jsonify(error="unknown vehicle_id"), 404
    if request.headers.get("X-Device-Key") != veh["device_key"]:
        return jsonify(error="wrong device key"), 401
    try:
        v, i, t = float(d["voltage"]), float(d["current"]), float(d["temperature"])
        soc = float(d["soc"]) if d.get("soc") is not None else None
        cells = [float(c) for c in d["cells"]] if d.get("cells") else None
    except (KeyError, TypeError, ValueError):
        return jsonify(error="send numeric voltage, current, temperature"), 400
    if not (0 <= v <= 200 and -500 <= i <= 500 and -50 <= t <= 200):
        return jsonify(error="values out of possible range (sensor fault?)"), 400
    REAL_TS[vid] = time.time()
    db.insert(vid, v, i, t, soc, cells)
    return jsonify(battery.analyse(veh, db.last_n(vid, 50)))


def demo_step(vid):
    """One reading of the built-in demo battery (same behaviour as device_simulator.py) - works for EVERY vehicle."""
    veh = VEHICLES[vid]
    lim = battery.limits(veh)
    st = DEMO.setdefault(vid, {"mode": "normal", "temp": 32.0})
    mode = st["mode"]
    series = veh["series_cells"]
    v = lim["v_min"] + 0.7 * (lim["v_max"] - lim["v_min"]) + random.gauss(0, 0.004 * series * 2)
    i = 0.3 * lim["i_max"] + random.gauss(0, 0.05 * lim["i_max"])
    st["temp"] += (33 - st["temp"]) * 0.05 + random.gauss(0, 0.1)
    if mode == "overheat": st["temp"] += 0.35
    if mode == "voltage":  v = lim["v_min"] * 0.9
    if mode == "current":  i = lim["i_max"] * 1.4
    cells = [round(v / series + random.gauss(0, 0.004), 3) for _ in range(series)]
    if mode == "imbalance": cells[0] -= 0.3
    db.insert(vid, round(v, 2), round(i, 2), round(st["temp"], 2), None, cells)
    st["ts"] = time.time()


def demo_needed(vid):
    return DEMO_ON and time.time() - REAL_TS.get(vid, 0) > OFFLINE_AFTER and time.time() - WATCH.get(vid, 0) < 30


def demo_loop():
    while True:
        for vid in list(VEHICLES):
            try:
                if demo_needed(vid): demo_step(vid)
            except Exception as e:
                print("demo feed error:", e)
        time.sleep(1)


@app.get("/api/demo/<vid>")
def demo_mode(vid):
    """Pick the demo scenario: normal | overheat | voltage | current | imbalance"""
    m = request.args.get("mode", "normal")
    if vid not in VEHICLES or m not in ("normal", "overheat", "voltage", "current", "imbalance"):
        return jsonify(error="bad vehicle or mode"), 400
    DEMO.setdefault(vid, {"mode": "normal", "temp": 32.0})["mode"] = m
    return jsonify(ok=True, mode=m)


@app.get("/api/latest/<vid>")
def latest(vid):
    veh = VEHICLES.get(vid)
    if not veh:
        return jsonify(status="UNKNOWN_VEHICLE", reasons=["Vehicle number not found"]), 404
    WATCH[vid] = time.time()
    rows = db.last_n(vid, 50)
    if (not rows or time.time() - rows[-1]["ts"] > 2) and demo_needed(vid):     # no real device -> demo feed starts at once
        demo_step(vid); rows = db.last_n(vid, 50)
    if not rows:
        return jsonify(status="NO_DATA", reasons=["No readings yet - run device_simulator.py (or use Manual check)"], limits=battery.limits(veh), name=veh["name"])
    r = battery.analyse(veh, rows)
    r["name"] = veh["name"]
    r["age_s"] = round(time.time() - r["ts"], 1)
    r["demo"] = time.time() - REAL_TS.get(vid, 0) > OFFLINE_AFTER and r["age_s"] < OFFLINE_AFTER
    if r["demo"]: r["demo_mode"] = DEMO.get(vid, {}).get("mode", "normal")
    if r["age_s"] > OFFLINE_AFTER:
        r["last_status"] = r["status"]
        r["status"] = "OFFLINE"
        r["reasons"] = [f"Device offline - last reading {int(r['age_s'])} s ago (run device_simulator.py)"]
    return jsonify(r)


@app.get("/api/history/<vid>")
def history(vid):
    n = min(int(request.args.get("n", 60)), 500)
    return jsonify(db.last_n(vid, n))


@app.get("/api/manual")
def manual():
    """Type values by hand. ?vehicle_id=..&voltage=..&current=..&temperature=.."""
    veh = VEHICLES.get(request.args.get("vehicle_id"), GENERIC)
    try:
        v, i, t = (float(request.args[k]) for k in ("voltage", "current", "temperature"))
    except (KeyError, ValueError):
        return jsonify(error="send voltage, current, temperature as numbers"), 400
    # each manual check is judged on its OWN values only (no old history), so a previous
    # abnormal entry can never make the next normal entry look abnormal
    r = battery.analyse(veh, [{"ts": time.time(), "voltage": v, "current": i, "temperature": t, "soc": None, "cells": None}])
    r["age_s"] = 0
    r["name"] = veh["name"]
    return jsonify(r)


threading.Thread(target=demo_loop, daemon=True).start()

if __name__ == "__main__":
    print("Batterion running -> http://127.0.0.1:5000  (AI model trains in the background)")
    app.run(host="0.0.0.0", port=5000)
