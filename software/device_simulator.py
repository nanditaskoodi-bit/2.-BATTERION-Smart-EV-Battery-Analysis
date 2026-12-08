"""Pretends to be the battery device (like the ESP32) so you can test without hardware.
Run:  python device_simulator.py                       (vehicle KA09AB1234, normal)
      python device_simulator.py --vehicle KA09CD5678 --key demo-key-2
While it runs, TYPE a mode and press Enter:  normal | overheat | voltage | current | imbalance
"""
import argparse, json, random, threading, time, urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("--url", default="http://127.0.0.1:5000")
ap.add_argument("--vehicle", default="KA09AB1234")
ap.add_argument("--key", default="demo-key-1")
ap.add_argument("--mode", default="normal")
a = ap.parse_args()

veh = next(v for v in json.load(urllib.request.urlopen(a.url + "/api/vehicles")) if v["vehicle_id"] == a.vehicle)
lim = veh["limits"]
series = round(lim["v_max"] / lim["cell_max"])
mode, temp = a.mode, 32.0


def listen():
    global mode
    while True:
        try:
            m = input().strip().lower()
        except EOFError:
            return

        if m in ("normal", "overheat", "voltage", "current", "imbalance"):
            mode = m
            print("-> mode:", mode)


threading.Thread(target=listen, daemon=True).start()
print(f"Sending as {a.vehicle}. Type: normal | overheat | voltage | current | imbalance")
while True:
    v = lim["v_min"] + 0.7 * (lim["v_max"] - lim["v_min"]) + random.gauss(0, 0.3)
    i = 0.3 * lim["i_max"] + random.gauss(0, 0.05 * lim["i_max"])
    temp += (33 - temp) * 0.05 + random.gauss(0, 0.1)
    if mode == "overheat": temp += 0.35
    if mode == "voltage":  v = lim["v_min"] * 0.9
    if mode == "current":  i = lim["i_max"] * 1.4
    cells = [round(v / series + random.gauss(0, 0.004), 3) for _ in range(series)]
    if mode == "imbalance": cells[0] -= 0.3
    body = json.dumps({"vehicle_id": a.vehicle, "voltage": round(v, 2), "current": round(i, 2),
                       "temperature": round(temp, 2), "cells": cells}).encode()
    req = urllib.request.Request(a.url + "/api/ingest", body, {"Content-Type": "application/json", "X-Device-Key": a.key})
    try:
        r = json.load(urllib.request.urlopen(req))
        print(f"{mode:9} {v:6.1f} V {i:6.1f} A {temp:5.1f} C -> {r['status']} {r['reasons']}")
    except Exception as e:
        print("send failed:", e)
    time.sleep(1)
