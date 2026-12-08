"""Stores every reading that devices send (SQLite file: batterion.db)."""
import json, os, sqlite3, threading, time

_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "batterion.db")
_lock = threading.Lock()
_con = sqlite3.connect(_PATH, check_same_thread=False)
_con.execute("""CREATE TABLE IF NOT EXISTS readings(
    id INTEGER PRIMARY KEY AUTOINCREMENT, vehicle_id TEXT, ts REAL,
    voltage REAL, current REAL, temperature REAL, soc REAL, cells TEXT)""")
_con.execute("CREATE INDEX IF NOT EXISTS idx_v_ts ON readings(vehicle_id, ts)")
_con.commit()


def insert(vehicle_id, voltage, current, temperature, soc=None, cells=None):
    with _lock:
        _con.execute("INSERT INTO readings(vehicle_id,ts,voltage,current,temperature,soc,cells) VALUES(?,?,?,?,?,?,?)",
                     (vehicle_id, time.time(), voltage, current, temperature, soc, json.dumps(cells) if cells else None))
        _con.commit()


def last_n(vehicle_id, n=50):
    """Newest n readings, oldest first."""
    with _lock:
        rows = _con.execute("SELECT ts,voltage,current,temperature,soc,cells FROM readings "
                            "WHERE vehicle_id=? ORDER BY ts DESC LIMIT ?", (vehicle_id, n)).fetchall()
    return [{"ts": r[0], "voltage": r[1], "current": r[2], "temperature": r[3], "soc": r[4],
             "cells": json.loads(r[5]) if r[5] else None} for r in reversed(rows)]
