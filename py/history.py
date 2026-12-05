"""
Rolling 24 hour history of clover readings, used by the playback page (templates/history.html).

collector.py calls append(weather_data) after store(), once per hour. The file holds the station list once,
and per reading one value per station aligned to that list (None where the station had no active value), so 24
readings of about 1000 stations is roughly 200 kB (50 kB gzipped).

    {"version": 1,
     "stations": [{"id": "smhi-188790", "station": "Abisko Aut", "lon": 18.8164, "lat": 68.3538, "source": "SMHI"}, ...],
     "frames":   [{"date": "2026-11-28T21:05:00", "vals": [-4.9, null, ...]}, ...]}      oldest first
"""

import json
import os

MAX_FRAMES = 24
VERSION = 1


def _load(path):
    try:
        with open(path) as f:
            h = json.load(f)
        if h.get("version") == VERSION:
            return h
    except (OSError, ValueError):
        pass
    return {"version": VERSION, "stations": [], "frames": []}


def append(weather_data, path, max_frames=MAX_FRAMES):
    """Add one collector reading ({date, temp: [...]}) and keep the newest max_frames readings."""
    h = _load(path)

    # Back to one {id: value} per reading, the station list is rebuilt below
    meta = {s["id"]: s for s in h["stations"]}
    frames = [{"date": f["date"], "vals": {s["id"]: v for s, v in zip(h["stations"], f["vals"]) if v is not None}}
              for f in h["frames"]]

    vals = {}
    for s in weather_data["temp"]:
        if not s.get("active") or "id" not in s:
            continue
        vals[s["id"]] = s["val"]
        meta[s["id"]] = {"id": s["id"], "station": s["station"], "lon": s["lon"], "lat": s["lat"],
                         "source": s.get("source", "SMHI")}

    # The same hour twice (a rerun of the timer) replaces the earlier reading
    if frames and frames[-1]["date"][:13] == weather_data["date"][:13]:
        frames.pop()
    frames.append({"date": weather_data["date"], "vals": vals})
    frames = frames[-max_frames:]

    # Stations not seen in any remaining reading are dropped
    ids = [i for i in meta if any(i in f["vals"] for f in frames)]
    out = {"version": VERSION,
           "stations": [meta[i] for i in ids],
           "frames": [{"date": f["date"], "vals": [f["vals"].get(i) for i in ids]} for f in frames]}

    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, path)  # Readers never see a half written file
    return out
