"""Batterion brain: limits for each battery + AI check -> NORMAL / ABNORMAL."""
import threading
import numpy as np
import pandas as pd

# Safe voltage per cell and temperature, by battery type
CHEM = {
    "li-ion":  {"cell_min": 3.0, "cell_max": 4.25, "temp_max": 55},
    "lifepo4": {"cell_min": 2.5, "cell_max": 3.70, "temp_max": 60},
}


def limits(p):
    """Safe limits worked out from the battery's own details."""
    c = CHEM[p["chemistry"]]
    s = p["series_cells"]
    return {
        "v_min": round(s * c["cell_min"], 2), "v_max": round(s * c["cell_max"], 2),
        "i_max": float(p["max_current_a"]),               # discharge
        "i_charge_max": round(0.5 * p["capacity_ah"], 2),  # 0.5C charging
        "t_max": c["temp_max"], "t_min": -10,
        "cell_min": c["cell_min"], "cell_max": c["cell_max"], "cell_gap": 0.10,
        "rate_max": 4.0,                                  # deg C per minute
    }


# ---------- AI part ----------
_rng = np.random.default_rng(7)
AI = {"engine": "history-statistics", "model": None, "cut": None}   # starts instantly


def _features(vp, ip, t, rate):
    return np.column_stack([vp, ip, t, rate])


def _train():
    """Teach an Isolation Forest what NORMAL looks like (runs in the background)."""
    try:
        from sklearn.ensemble import IsolationForest
        n = 4000
        vp = _rng.uniform(0.2, 0.98, n)                    # where in the voltage range
        ip = np.where(_rng.random(n) < 0.8, _rng.normal(0.35, 0.15, n), -np.abs(_rng.normal(0.2, 0.08, n)))
        t = _rng.uniform(22, 44, n)
        rate = np.clip(np.abs(_rng.normal(0.3, 0.5, n)), 0, 3)
        X = _features(vp, ip, t, rate)
        model = IsolationForest(contamination=0.001, random_state=7).fit(X)
        AI["cut"] = model.decision_function(X).min() - 0.02
        AI["model"] = model
        AI["engine"] = "isolation-forest"
    except Exception as e:                                   # sklearn missing? keep using statistics
        AI["engine"] = f"history-statistics (sklearn not available: {e.__class__.__name__})"


threading.Thread(target=_train, daemon=True).start()


# ---------- main check ----------
def analyse(profile, rows):
    """rows = recent readings (oldest first). Judges the newest one."""
    lim = limits(profile)
    df = pd.DataFrame(rows)
    last = df.iloc[-1]
    v, i, t = float(last.voltage), float(last.current), float(last.temperature)
    # heating speed over about the last 20 s (one-second jitter from the sensor is ignored)
    ts, temps = df["ts"].to_numpy(), df["temperature"].to_numpy()
    k = max(int(np.searchsorted(ts, ts[-1] - 20, side="right")) - 1, 0)
    span = ts[-1] - ts[k]
    rate = max(0.0, (t - temps[k]) / span * 60) if 5 <= span <= 600 else 0.0
    cells = rows[-1].get("cells")
    reasons = []

    if v < lim["v_min"]:   reasons.append(f"Voltage too low ({v:.1f} V, minimum {lim['v_min']} V)")
    if v > lim["v_max"]:   reasons.append(f"Voltage too high ({v:.1f} V, maximum {lim['v_max']} V)")
    if i > lim["i_max"]:   reasons.append(f"Discharge current too high ({i:.1f} A, limit {lim['i_max']} A)")
    if i < -lim["i_charge_max"]: reasons.append(f"Charging current too high ({abs(i):.1f} A, limit {lim['i_charge_max']} A)")
    if t > lim["t_max"]:   reasons.append(f"Temperature too high ({t:.1f} C, limit {lim['t_max']} C)")
    if t < lim["t_min"]:   reasons.append(f"Temperature too low ({t:.1f} C)")
    if rate > lim["rate_max"]: reasons.append(f"Heating too fast (+{rate:.1f} C per minute)")
    if cells:
        gap = max(cells) - min(cells)
        if gap > lim["cell_gap"]: reasons.append(f"Cells unbalanced (gap {gap:.2f} V)")
        if min(cells) < lim["cell_min"]: reasons.append(f"A cell is too low ({min(cells):.2f} V)")
        if max(cells) > lim["cell_max"]: reasons.append(f"A cell is too high ({max(cells):.2f} V)")

    # AI check (only adds a reason when the limits found nothing)
    ai_flag = False
    if AI["model"] is not None:
        vp = (v - lim["v_min"]) / (lim["v_max"] - lim["v_min"])
        x = _features([vp], [i / lim["i_max"]], [t], [min(rate, 10)])
        ai_flag = bool(AI["model"].decision_function(x)[0] < AI["cut"])
    elif len(df) > 12:                                       # fallback: compare with this battery's own recent past
        h = df.iloc[:-1].tail(40)
        for val, col, floor in ((v, "voltage", 0.03 * (lim["v_max"] - lim["v_min"])), (i, "current", 0.15 * lim["i_max"])):
            if abs(val - h[col].mean()) > max(4 * h[col].std(), floor):
                ai_flag = True
    if ai_flag and not reasons:
        reasons.append("AI sees an unusual pattern in the readings")

    return {"status": "ABNORMAL" if reasons else "NORMAL", "reasons": reasons, "ai_flag": ai_flag,
            "ai_engine": AI["engine"], "voltage": v, "current": i, "temperature": t,
            "soc": rows[-1].get("soc"), "cells": cells, "limits": lim, "ts": float(last.ts)}
