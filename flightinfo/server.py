#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""ZenithBoard FlightInfo server.

Tiny, dependency-free (Python standard library only) web server that:
  * reads the decoder's aircraft.json (readsb or dump1090-fa),
  * keeps the aircraft that are inside the configured radius around the antenna,
  * adds airline name, model-matched silhouette class and (optionally) a Planespotters photo,
  * serves the dot-matrix wall (static/) and a small JSON API.

Configuration is read from /etc/zenithboard/config.env on every request (cached
by file modification time), so `zenithboard config ...` takes effect without a
restart.
"""
import json
import math
import os
import queue
import re
import shutil
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

VERSION = "1.6.0"
CONFIG_FILE = os.environ.get("ZENITHBOARD_CONFIG", "/etc/zenithboard/config.env")
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
STATS_DIR = os.environ.get("ZENITHBOARD_STATS_DIR", "/var/lib/zenithboard/stats")   # written by the stats timer
SOCIAL_DIR = os.environ.get("ZENITHBOARD_SOCIAL_DIR", "/var/lib/zenithboard/social")   # `zenithboard social test` leaves preview.png or preview.jpg here


def social_preview_name():
    """preview.png (the dot-matrix look) or preview.jpg (split-flap with a map): the newer, if both are there."""
    got = []
    for n in ("preview.png", "preview.jpg"):
        try:
            got.append((os.path.getmtime(os.path.join(SOCIAL_DIR, n)), n))
        except OSError:
            pass                                 # that look was never drawn
    return max(got)[1] if got else "preview.png"
DEMO_DIR = os.path.join(BASE_DIR, "demo")
DATA_DIR = os.path.join(BASE_DIR, "data")
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
import aircraft  # noqa: E402  (silhouette class per aircraft type)
import console  # noqa: E402  (the web console, 0.39.0: off unless CONSOLE=1)

SERVER_ID = str(int(time.time()))  # changes on restart -> browsers reload themselves

import units as unit_table          # the one table of units for the Python side (lot 0 after 1.0)
KM_PER_MI, KM_PER_NM = unit_table.KM_PER_MI, unit_table.KM_PER_NM
UNITS = unit_table.SYSTEMS                           # 0.55.0: aviation = nautical miles, knots, feet
RADIUS_PRESETS = [1, 2, 5, 10, 15, 30, 50]
import rules as rule_table        # lib/rules.tsv, the settings' one table of rules (lot 0 after 1.0)
THEMES = rule_table.choices("THEME")          # blue was taken out in 0.23.0
MAX_POSITION_AGE_S = 30  # ignore aircraft whose position is older than this

DEFAULTS = {
    "UNITS": "metric",          # metric | imperial | aviation (0.55.0: NM, kt, ft)
    "THEME": "amber",           # amber | green | red | white | turquoise
    "LAT": "0",
    "LON": "0",
    "DECODER": "readsb",        # readsb | dump1090-fa
    "RADIUS": "10",             # in km (metric), miles (imperial) or nautical miles (aviation)
    "CYCLE_SECONDS": "14",
    "SHOW_PHOTOS": "1",
    "FLAGS": "1",               # the registration and maker flags on the dot-matrix wall
    "SQUAWK_BANNER": "0",       # 1.2: the wall says an emergency squawk heard anywhere in range, for thirty seconds
    "STATS": "0",               # the 15-minute statistics timer; /stats and /api/stats say so when it is off
    "DISPLAY_MODE": "dots",     # dots (dot matrix) | flap (split-flap airport board)
    "SHOW_ROUTES": "1",         # where the flight comes from / goes to (looked up by callsign on adsbdb.com)
    "AIRLINE_LOOKUP": "0",      # 1.1: name the airline of a callsign that has no route (its three letters asked of adsbdb.com)
    "ROUTE_VRS": "0",           # 1.3: a third opinion on routes, Virtual Radar Server's files on GitHub (CC0)
    "LOCAL_DB": "0",            # 0.26.0: read registrations and models from tar1090's aircraft database on this Pi
    "LOCAL_DB_DIR": "/usr/local/share/tar1090/git-db/db",
    "PORT": "8080",
    "BIND_ADDRESS": "0.0.0.0",  # the interface the wall listens on; 127.0.0.1 keeps it to this Pi (a reverse proxy, say)
    "ALLOW_FROM": "private",    # who may read the wall: private (home networks only), any, or networks like 10.8.0.0/24,192.168.1.0/24
    "AIRCRAFT_JSON": "",        # optional explicit path override
    "UAT978": "0",              # merge the 978 MHz UAT aircraft (United States, dump978-fa + skyaware978)
    "AIRCRAFT_JSON_978": "",    # optional explicit path override for the UAT list
    "DEMO": "0",                # 1 = fictional demo airlines and mock photos
    "USER_DATA_DIR": "/var/lib/zenithboard",   # data/types.json (monthly refresh) lives here
}

_cfg_cache = {"mtime": None, "data": dict(DEFAULTS)}


# --------------------------------------------------------------------------- config
def parse_env_text(text):
    """Parse KEY=VALUE lines (comments and blank lines ignored, quotes stripped)."""
    out = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        out[key.strip()] = value
    return out


def load_config():
    try:
        mtime = os.stat(CONFIG_FILE).st_mtime
    except OSError:
        return dict(DEFAULTS)
    if _cfg_cache["mtime"] != mtime:
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as fh:
                data = dict(DEFAULTS)
                data.update(parse_env_text(fh.read()))
            _cfg_cache.update(mtime=mtime, data=data)
        except OSError:
            return dict(DEFAULTS)
    return _cfg_cache["data"]


PRESET_KEYS = ("units", "radius", "cycle", "theme", "mode", "flags", "squawk")


# --------------------------------------------------------------------------- emergency squawks (0.99.6; here since 1.2)
# The detection the Telegram service has used since 0.99.6, moved here in 1.2 so that the wall's banner believes a
# code by the same rule: heard on two reads CONFIRM_S apart, or at once when the aircraft's own emergency status says
# the same. One reply decoded wrongly once never raises anything.
SQUAWK_CODES = ("7500", "7600", "7700")
SQUAWK_STATUS = {"unlawful": "7500", "nordo": "7600", "general": "7700"}       # readsb's "emergency" field
SQUAWK_CONFIRM_S = 4


class SquawkWatch(object):
    """The emergency codes heard at each read of aircraft.json: look() gives [(aircraft, code)] for those believed."""
    def __init__(self):
        self.heard = {}                            # "hex:code" -> [first, last]

    def look(self, aircraft, now):
        out = []
        for ac in aircraft or []:
            if not isinstance(ac, dict):
                continue
            h = str(ac.get("hex", "")).lower().strip()
            try:
                old = float(ac.get("seen", 0) or 0) > 60
            except (TypeError, ValueError):
                old = True
            if not re.match(r"^[0-9a-f]{6}$", h) or old:
                continue
            own = SQUAWK_STATUS.get(str(ac.get("emergency") or "").lower())
            sq = str(ac.get("squawk") or "").strip()
            code = sq if sq in SQUAWK_CODES else own
            if not code:
                continue
            v = self.heard.setdefault(h + ":" + code, [now, now])
            v[1] = now
            if own == code or v[1] - v[0] >= SQUAWK_CONFIRM_S:
                out.append((ac, code))
        for k in [k for k, v in self.heard.items() if now - v[1] > 120]:
            del self.heard[k]
        return out


_wall_squawks = {"watch": SquawkWatch(), "lock": threading.Lock()}


SQUAWK_NEAR_KM = 15               # the town nearest the aircraft within this, as the Telegram message says it
_squawk_where = {}                # hex -> (when, answer): the places list is read at most once a minute per aircraft


def squawk_where(ac, now):
    """Where a squawking aircraft is, from its own position, for the wall's banner: {"near": town} (5 000 inhabitants
    or more, within 15 km), else {"city": name, "km": n} (the city of 100 000 or more nearest it), else None. A place
    near the aircraft, never the antenna's, and never the position itself. Reading the places takes a few tenths of a
    second on a Pi 3 and the wall asks every two seconds: kept a minute per aircraft."""
    h = str(ac.get("hex", "")).lower().strip()
    lat, lon = ac.get("lat"), ac.get("lon")
    if isinstance(lat, bool) or isinstance(lon, bool) or not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
        return None
    kept = _squawk_where.get(h)
    if kept and now - kept[0] < 60:
        return kept[1]
    out = None
    try:
        towns = _towns_near(lat, lon, SQUAWK_NEAR_KM)
        if towns:
            out = {"near": tidy_place(min(towns, key=towns.get))}
        else:
            city = nearest_city(lat, lon)
            if city:
                out = {"city": city["name"], "km": city["km"]}
    except Exception:                               # a place that cannot be worked out never stops the wall's answer
        out = None
    if len(_squawk_where) > 200:
        _squawk_where.clear()
    _squawk_where[h] = (now, out)
    return out


def squawks_for_wall(data, now=None, describe=None):
    """What /api/planes says of the emergencies heard anywhere in range (1.2, the wall's banner): the code, the
    callsign, the address, the town or city nearest the aircraft, and, when `describe` is given, the aircraft as the
    wall shows any other (model, registration, airline, route, photo), so the banner says which aircraft and where
    (the owner, 14 November 2026). Never a position. Each wall decides whether it shows them (its gear, SQUAWK_BANNER)."""
    now = time.time() if now is None else now
    with _wall_squawks["lock"]:
        got = _wall_squawks["watch"].look((data or {}).get("aircraft"), now)
    out = []
    for ac, code in got:
        h = str(ac.get("hex", "")).lower().strip()
        row = {"hex": h, "code": code, "flight": re.sub(r"[^A-Z0-9-]", "", str(ac.get("flight") or "").strip().upper())[:8],
               "where": squawk_where(ac, now), "plane": None}
        if describe is not None:
            try:
                row["plane"] = describe(h)
            except Exception:                       # the banner falls back to the code and the callsign
                row["plane"] = None
        out.append(row)
    return sorted(out, key=lambda s: (s["code"], s["hex"]))[:5]


def presets_of(cfg):
    """The per-tablet presets (0.21.0): PRESET_KITCHEN="theme=green mode=flap" -> {"kitchen": {"theme": "green", ...}}.
    Only the tablet's own keys, so a preset can never set anything of the server's."""
    out = {}
    for k, v in cfg.items():
        if not k.startswith("PRESET_") or not re.match(r"^PRESET_[A-Z][A-Z0-9]{0,15}$", k):
            continue
        pairs = {}
        for pair in str(v).split():
            name, _, val = pair.partition("=")
            if name in PRESET_KEYS and val:
                pairs[name] = val[:32]
        if pairs:
            out[k[7:].lower()] = pairs
    return out


def cfg_float(cfg, key, default):
    # float() reads "nan" and "inf" as numbers (0.99.14, review B6): RADIUS=nan made every distance test false, so
    # every aircraft was in range and the answer carried NaN, which is not JSON. A value that is not finite is no value.
    try:
        val = float(cfg.get(key, default))
    except (TypeError, ValueError):
        return float(default)
    return val if math.isfinite(val) else float(default)


def cfg_bool(cfg, key, default="0"):
    # A Pi installed before a setting existed has no line for it, so a setting that should start life switched
    # on passes its own default here rather than inheriting "off" from an older config file.
    return str(cfg.get(key, default)).lower() in ("1", "true", "yes", "on")


# --------------------------------------------------------------------------- statistics
# The stats timer (lib/stats.sh) writes one CSV line every fifteen minutes and one file of aircraft seen per day.
# This turns them into what the /stats page and the terminal show: the last 24 hours by hour, thirty days by day,
# and today's headline numbers. It reads; it never writes.
import csv
import datetime


def _count_lines(path, default):
    """Non-empty lines of a file, or `default` when it cannot be read."""
    try:
        with open(path, encoding="utf-8") as fh:
            return sum(1 for line in fh if line.strip())
    except OSError:
        return default


def read_stats(stats_dir=None, now=None, rng="30d"):
    stats_dir = stats_dir or STATS_DIR
    now = now or datetime.datetime.now()
    path = os.path.join(stats_dir, "stats.csv")
    rows = []
    try:
        with open(path, newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                try:
                    when = datetime.datetime.strptime(r["when"], "%Y-%m-%d %H:%M")
                    rows.append((when, int(float(r["messages"] or 0)), int(float(r["farthest_km"] or 0)),
                                 int(float(r["aircraft_pos"] or 0)), int(float(r["aircraft_seen"] or 0))))
                except (KeyError, ValueError, TypeError):
                    continue
    except OSError:
        return None
    rows.sort()
    # the last 24 hours, by hour of the day: the hour a row's messages were decoded in (its quarter hour, 0.99.22)
    since = now - datetime.timedelta(hours=24)
    hours = [{"hour": h, "messages": 0, "samples": 0} for h in range(24)]
    for when, msgs, far, pos, seen in rows:
        m = _measured(when)
        if since < m and when <= now:
            hours[m.hour]["messages"] += msgs
            hours[m.hour]["samples"] += 1
    # thirty days, by day: the messages and the farthest in the day they were measured in, the running count of
    # aircraft in the day the sampler counted it for (its own day, at the moment of the sample)
    days = {}

    def day_entry(d):
        return days.setdefault(d, {"day": d, "messages": 0, "farthest_km": 0, "aircraft": 0, "samples": 0})
    for when, msgs, far, pos, seen in rows:
        e = day_entry(_measured(when).strftime("%Y-%m-%d"))
        e["messages"] += msgs
        e["farthest_km"] = max(e["farthest_km"], far)
        e["samples"] += 1
        a = day_entry(when.strftime("%Y-%m-%d"))
        a["aircraft"] = max(a["aircraft"], seen)
    # the day's aircraft count is the day file's length, which is exact for that day; the CSV only carries the running
    # count, which stands when the day file is missing (removed after thirty days, or the sampler was off that day)
    for d, e in days.items():
        e["aircraft"] = _count_lines(os.path.join(stats_dir, "seen-" + d), e["aircraft"])
    day_list = [days[d] for d in sorted(days)][-30:]
    today = now.strftime("%Y-%m-%d")
    t = days.get(today) or {"day": today, "messages": 0, "farthest_km": 0, "aircraft": 0, "samples": 0}
    busiest = max(hours, key=lambda h: h["messages"]) if rows else None
    # 0.31.0: the sky by hour, the last HEAT_DAYS days: the aircraft with a position, on average over the hour's samples
    heat_days = [k.isoformat() for k in StatsWindow(now, "30d").keys]
    cells = {}
    for when, msgs, far_, pos, seen in rows:
        d = when.strftime("%Y-%m-%d")
        if d in heat_days:
            c = cells.setdefault((d, when.hour), [0, 0])
            c[0] += pos
            c[1] += 1
    heat = [{"day": d, "hours": [round(cells[(d, h)][0] / float(cells[(d, h)][1]), 1) if (d, h) in cells else None
                                 for h in range(24)]} for d in heat_days]
    far = read_farthest(stats_dir, now, rng)
    recs = far.pop("_all", [])
    window = _with_farthest(stats_window(rows, stats_dir, now, rng), recs, now)
    # 0.99.4: the day's farthest is the larger of the two measures: the decoder's quarter-hour figure (the CSV) and
    # the wall's five-second watch (the farthest-DAY file), which sees aircraft the quarter hour misses
    for r in recs:
        e = days.get(r["day"])
        if e is not None and int(round(r["km"])) > e["farthest_km"]:
            e["farthest_km"] = int(round(r["km"]))
    best = max(day_list, key=lambda d: d["farthest_km"]) if day_list else None
    if best:                              # the box's best day: were its details written down? (not before 0.22.0)
        far["best_box_detailed"] = os.path.exists(os.path.join(stats_dir, "farthest-" + best["day"]))
    return {
        "enabled": True,
        "samples": len(rows),
        "since": rows[0][0].strftime("%Y-%m-%d %H:%M") if rows else None,
        "today": {"day": today, "aircraft": t["aircraft"], "messages": t["messages"], "farthest_km": t["farthest_km"],
                  "busiest_hour": busiest["hour"] if busiest and busiest["messages"] else None,
                  "busiest_messages": busiest["messages"] if busiest else 0},
        "best": {"day": best["day"], "farthest_km": best["farthest_km"]} if best else None,
        "hours": hours,
        "days": day_list,
        "farthest": far,
        "heat": heat,
        "window": _with_heat(window, heat),
    }


QUARTER = datetime.timedelta(minutes=15)


def _measured(when):
    """0.99.22 (review of 0.99.8, S5, the owner's choice of 31 October 2026): where a stats row's messages and farthest
    belong. The sampler stamps a row with the time it runs, and the decoder's last15min it reads is the quarter hour
    before: the row stamped 00:00 measured 23:45 to 24:00 the day before. Counted at its stamp, each day took the day
    before's last quarter hour and lost its own, and each hour the quarter hour before it. Its aircraft with a
    position, a look at that moment, and the day's running count stay at the stamp."""
    return when - QUARTER


# 0.37.0: the page's toggle. Each range: its totals and one series for the three charts, by hour for 24 hours and by
# day for 7 or 30. The sky by hour keeps its thirty days whatever the toggle says.
RANGES = {"24h": (1, "the last 24 hours"), "7d": (7, "the last 7 days"), "30d": (30, "the last 30 days")}


def range_of(value):
    return value if value in RANGES else "30d"


class StatsWindow:
    """The one place that says which slot of the page's period a moment falls in (lot 0 after 1.0; the review of
    0.99.8, S5). The chart's bars, the boxes over them and the farthest aircraft's line each worked their window out,
    and drifted apart twice: 0.99.4 (the box and the line disagreed on the week's farthest) and 0.99.15 (a record in
    the line and not in the box, the last 24 hours not starting at the same minute). Now they all ask here.

    24 hours: the 24 hourly slots that end with the current hour (0.99.15), so the window starts at the top of the hour
    23 hours back. 7 and 30 days: that many calendar days ending today. Nothing later than now is in any window."""

    def __init__(self, now, rng):
        self.now, self.range = now, range_of(rng)
        self.hourly = self.range == "24h"
        if self.hourly:
            self.start = (now - datetime.timedelta(hours=23)).replace(minute=0, second=0, microsecond=0)
            self.keys = [self.start + datetime.timedelta(hours=i) for i in range(24)]
            self.labels = ["%02dh" % k.hour for k in self.keys]
        else:
            n = RANGES[self.range][0]
            self.keys = [(now - datetime.timedelta(days=i)).date() for i in range(n - 1, -1, -1)]
            self.start = datetime.datetime.combine(self.keys[0], datetime.time.min)
            self.labels = ["%02d/%02d" % (k.day, k.month) for k in self.keys]
        self._index = {k: i for i, k in enumerate(self.keys)}

    def slot(self, when):
        """The index of the slot `when` falls in, or None when it is outside the window or later than now."""
        if when is None or when > self.now:
            return None
        return self._index.get(when.replace(minute=0, second=0, microsecond=0) if self.hourly else when.date())

    @property
    def first_day(self):
        """The first calendar day the window touches, as the day files are named."""
        return self.start.strftime("%Y-%m-%d")


def _record_when(rec):
    """When a farthest-DAY record was seen (its day and its time, midnight when the time was not written down), or
    None when it cannot be read: then it is in no window, for the box and for the line alike."""
    try:
        return datetime.datetime.strptime("%s %s" % (rec["day"], rec.get("time") or "00:00"), "%Y-%m-%d %H:%M")
    except (KeyError, ValueError, TypeError):
        return None


def _with_farthest(w, recs, now):
    """0.99.4 (the owner's /stats#7d, 30 October 2026): the box said *183 NM, on 30/10 at 00:30* while the line under it
    gave the week's farthest as SQ308 at 262 NM on 25/10. The box and the chart read the decoder's farthest once a
    quarter hour; the line reads the wall's watch, every five seconds, written down once a day. Each slot of the
    window, and the box, now take the larger of the two, so the box and the line agree."""
    tot, series = w.get("totals") or {}, list(w.get("farthest") or [])
    win = StatsWindow(now, w.get("range"))
    for r in recs:
        when = _record_when(r)
        i = win.slot(when)
        if i is None or not i < len(series):
            continue
        km = int(round(r["km"]))
        if series[i] is None or km > series[i]:
            series[i] = km
        if km > (tot.get("farthest_km") or 0):
            tot["farthest_km"], tot["farthest_when"] = km, when.strftime("%Y-%m-%d %H:%M")
    w["farthest"] = series
    return w


def _with_heat(w, heat):
    """0.43.0: the sky by hour follows the toggle too (the owner: every chart and list): the 24 hours as one row of the
    window's own hours, 7 or 30 days as that many rows of the thirty kept. And the busiest slot, for the fourth box."""
    if w.get("range") == "24h":
        hours = [v if c else None for v, c in zip(w["aircraft"], w.pop("_counts"))]
        w["heat"] = [{"day": None, "hours": hours, "labels": w["labels"]}]
    else:
        w.pop("_counts", None)
        w["heat"] = heat[-RANGES[w["range"]][0]:]
    series = w.get("aircraft") or []
    if series and max(series) > 0:
        i = max(range(len(series)), key=lambda k: (series[k], k))
        w["busiest"] = {"label": w["labels"][i], "aircraft": series[i], "per": "hour" if w["range"] == "24h" else "day"}
    else:
        w["busiest"] = None
    return w


def stats_window(rows, stats_dir, now, rng):
    win = StatsWindow(now, rng)
    rng, keys, labels = win.range, win.keys, win.labels
    # mcnt: the rows whose quarter hour falls in a slot (their messages and farthest, 0.99.22); cnt: the rows stamped
    # in it (their aircraft with a position, a look at that moment)
    msgs, far, pos, cnt, mcnt = ([0] * len(keys) for _ in range(5))
    by_hour = [0] * 24
    hour_days = [set() for _ in range(24)]
    best_when = None
    for when, m, fk, p, seen in rows:
        if when > now:
            continue
        i = win.slot(when)
        if i is not None:
            cnt[i] += 1
            pos[i] += p
        q = _measured(when)
        i = win.slot(q)
        if i is None:
            continue
        msgs[i] += m
        mcnt[i] += 1
        by_hour[q.hour] += m
        hour_days[q.hour].add(q.date())
        if fk > far[i]:
            far[i] = fk
            if fk >= max(far):
                best_when = q
    if rng == "24h":
        aircraft = [round(pos[i] / float(cnt[i]), 1) if cnt[i] else 0 for i in range(len(keys))]
        note = "aircraft with a position, on average"
        total = len(_fleet_lines(stats_dir, now, "24h")) or _count_lines(os.path.join(stats_dir, "seen-" + now.strftime("%Y-%m-%d")), 0)
    else:
        seen_all = set()
        aircraft = []
        for k in keys:
            day = k.isoformat()
            try:
                with open(os.path.join(stats_dir, "seen-" + day), encoding="utf-8") as fh:
                    s_ = set(x.strip() for x in fh if x.strip())
            except OSError:
                s_ = set()
            seen_all |= s_
            aircraft.append(len(s_))
        note = "distinct aircraft per day, a floor"
        total = len(seen_all)
    # 0.99.24 (the owner, 10 November 2026: "2 000 a day times 7 is never 6 600"): the 7 and 30 days count each
    # aircraft once, the networks' rankings add the days up; both figures, so neither reads as the other
    aircraft_days = sum(aircraft) if rng != "24h" else None
    # 0.99.4 (the owner's /stats#7d, 30 October 2026: "busiest hour 18:00, 19 587 531" read as one hour's messages,
    # and was the seven days' 18:00 added up): an hour of one day, on average over the days it was sampled
    by_hour = [round(by_hour[h] / float(len(hour_days[h]))) if hour_days[h] else 0 for h in range(24)]
    bh = max(range(24), key=lambda h: by_hour[h]) if any(by_hour) else None
    # a slot with no sample (the hour not yet reached, the receiver off) has no farthest: a gap in the line, not a 0
    far_series = [far[i] if mcnt[i] else None for i in range(len(keys))]
    return {"range": rng, "label": RANGES[rng][1], "labels": labels, "messages": msgs, "farthest": far_series,
            "aircraft": aircraft, "aircraft_note": note, "_counts": cnt,
            "totals": {"aircraft": total, "aircraft_days": aircraft_days, "messages": sum(msgs), "farthest_km": max(far) if far else 0,
                       "farthest_when": best_when.strftime("%Y-%m-%d %H:%M") if best_when else None,
                       "busiest_hour": bh, "busiest_messages": by_hour[bh] if bh is not None else 0,
                       "samples": sum(mcnt)}}


def _fleet_lines(stats_dir, now, rng):
    """The addresses of the fleet files inside the range: whole days for 7 and 30, and for 24 hours today's and
    yesterday's from the same time on (the last-seen column, 0.37.0)."""
    out = set()
    for name, keep in _fleet_names(stats_dir, now, rng):
        try:
            with open(os.path.join(stats_dir, name), encoding="utf-8") as fh:
                for line in fh:
                    f = line.rstrip("\n").split("\t")
                    if f and f[0] and keep(f):
                        out.add(f[0])
        except OSError:
            continue
    return out


def _fleet_names(stats_dir, now, rng):
    """[(file name, keep(fields))] of the fleet files a range reads."""
    try:
        names = sorted(n for n in os.listdir(stats_dir) if n.startswith("fleet-"))
    except OSError:
        return []
    rng = range_of(rng)
    if rng == "24h":
        today, yday = now.strftime("%Y-%m-%d"), (now - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
        cut = now.strftime("%H%M")
        out = []
        for n in names:
            if n[6:] == today:
                out.append((n, lambda f: True))
            elif n[6:] == yday:
                out.append((n, lambda f, cut=cut: len(f) > 6 and f[6] >= cut))
        return out
    first = StatsWindow(now, rng).first_day
    return [(n, lambda f: True) for n in names if n[6:] >= first]


HEAT_DAYS = 30
FLEET_TOP = 10
NOT_AIRCRAFT = {"GND", "TWR", "GRND", "SERV", "EMER"}
CALLSIGN_PREFIX = re.compile(r"^([A-Z]{3})\d")
# 0.36.0, the weekly posts: what is neither an airliner, a business jet nor military, by group
MISC_GROUPS = ("heli", "light", "glider", "balloon", "drone")
MISC_UNKNOWN = {"heli": "Helicopter, type unknown", "light": "Light aircraft, type unknown", "glider": "Glider, type unknown",
                "balloon": "Balloon or airship", "drone": "Drone"}
_icao_blocks, _icao_starts, _mil_ranges = [], [], []


def _top(counts, n=FLEET_TOP):
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:n]


def misc_group(shape, category):
    """The group of an aircraft that is not an airliner: by the wall's class, else by the emitter category it sends
    (DO-260: A7 rotorcraft, A1 light, B1 glider, B2 lighter than air, B4 ultralight, B6 unmanned)."""
    cat = (category or "").upper()
    if shape == "heli" or cat == "A7":
        return "heli"
    if shape == "glider" or cat == "B1":
        return "glider"
    if shape == "balloon" or cat == "B2":
        return "balloon"
    if cat == "B6":
        return "drone"
    if shape in ("light", "twinprop") or cat in ("A1", "B4"):
        return "light"
    return None


def _load_blocks():
    if not _icao_blocks:
        try:
            with open(os.path.join(DATA_DIR, "icao_countries.json"), encoding="utf-8") as fh:
                rows = json.load(fh)["blocks"]
            # the table nests: Bermuda's blocks lie inside the United Kingdom's, which is listed after them as a
            # catch-all. The first block listed that holds an address is its country, as in tar1090. Flattened once
            # into intervals that do not overlap, then searched (0.36.1: a search over the nested blocks as they came
            # gave the UK's military block to nobody)
            listed = [(int(a, 16), int(b, 16), cc, name) for a, b, cc, name in rows]
            cuts = sorted({a for a, _, _, _ in listed} | {b + 1 for _, b, _, _ in listed})
            for lo, hi in zip(cuts, cuts[1:]):
                hit = next((blk for blk in listed if blk[0] <= lo and hi - 1 <= blk[1]), None)
                if not hit:
                    continue
                if _icao_blocks and _icao_blocks[-1][2:] == hit[2:] and _icao_blocks[-1][1] == lo - 1:
                    _icao_blocks[-1] = (_icao_blocks[-1][0], hi - 1) + hit[2:]
                else:
                    _icao_blocks.append((lo, hi - 1) + hit[2:])
            _icao_starts.extend(blk[0] for blk in _icao_blocks)
        except (OSError, ValueError, KeyError, TypeError):
            pass                                 # no table: countries are left unknown, the lists go on without them
        try:
            with open(os.path.join(DATA_DIR, "military_ranges.json"), encoding="utf-8") as fh:
                _mil_ranges.extend((int(a, 16), int(b, 16)) for a, b in json.load(fh)["military"])
        except (OSError, ValueError, KeyError, TypeError):
            pass                                 # no table: only the decoder's own mark says military


def icao_country(hex_code):
    """The ISO code of the state an ICAO address is allocated to ("" when unknown): the country of registration."""
    _load_blocks()
    try:
        n = int(str(hex_code), 16)
    except ValueError:
        return ""
    import bisect                                 # thirty days of aircraft at each page load: a search, not a scan
    i = bisect.bisect_right(_icao_starts, n) - 1
    if i >= 0 and _icao_blocks[i][0] <= n <= _icao_blocks[i][1]:
        return _icao_blocks[i][2]
    return ""


def country_name(cc):
    _load_blocks()
    for _, _, c, name in _icao_blocks:
        if c == cc and cc:
            return name
    return "Unknown country"


def in_military_range(hex_code):
    """An address in a block allocated to military aircraft (tar1090-db's ranges, as tar1090 marks them)."""
    _load_blocks()
    try:
        n = int(str(hex_code), 16)
    except ValueError:
        return False
    return any(a <= n <= b for a, b in _mil_ranges)
_cargo = {}


def nice_name(name):
    """A model as the posts and the page write it (0.37.0, from social.nice_type): "AIRBUS A-320neo" is "Airbus
    A320neo", "BOEING 737-800" is "Boeing 737-800"; makers in capitals become words, model codes keep their letters."""
    name = re.sub(r"\bA-(\d)", r"A\1", str(name or ""))
    out = []
    for w in name.split():
        if w == "DE":                             # "DE HAVILLAND" is De Havilland, not DE Havilland
            out.append("De")
        elif w.isupper() and w.isalpha() and len(w) > 3:
            out.append(w.capitalize())
        else:
            out.append(w)
    return " ".join(out)


def load_cargo():
    """{ICAO prefix: name} of the dedicated cargo airlines (0.35.0, flightinfo/data/cargo_airlines.json, each code
    checked against a published source). Airlines that fly cargo under their passenger prefix (Turkish, Qatar,
    Emirates) cannot be told apart by callsign and are not in it."""
    if not _cargo:
        try:
            with open(os.path.join(DATA_DIR, "cargo_airlines.json"), encoding="utf-8") as fh:
                got = {k: v for k, v in json.load(fh).items() if not k.startswith("_")}
            _cargo.update({k: v["name"] for k, v in got.items()})
            _cargo_cc.update({k: v["cc"] for k, v in got.items() if re.match(r"^[A-Z]{2}$", str(v.get("cc") or ""))})
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass                                 # no list, or a broken one: no airline is called cargo, nothing fails
    return _cargo


_cargo_cc = {}


def airline_cc(icao, info=None):
    """0.43.0: the country an airline is based in, for its flag: the cargo list's, then the airline list's (both checked
    against a source, flightinfo/data), then what adsbdb said when it named it (a learned airline). None otherwise."""
    load_cargo()
    cc = _cargo_cc.get(icao) or (info or {}).get("cc")
    return cc if re.match(r"^[A-Z]{2}$", str(cc or "")) else None
_fleet_cache = {}                     # key -> answer of read_fleet (0.37.0: one per range)


def local_types(hexes, d):
    """0.31.0: {hex: type code} for many addresses at once (see local_info)."""
    return {h: v["t"] for h, v in local_info(hexes, d).items() if v.get("t")}


def local_info(hexes, d):
    """{hex: {"t": type code, "mil": military}} for many addresses at once, from tar1090's database in folder d, for
    the statistics' fleet files (lib/stats.sh). The addresses are walked in order and only the files on the current
    path are kept, so each file is read once, and the wall's own caches (local_aircraft) are neither used nor emptied.
    0.36.0: the military mark, the first character of the entry's flags ("10": military; "0010": the address is
    private), as tar1090 reads it (planeObject.js: data[2][0] == '1')."""
    out, path = {}, {}
    if not d:
        return out
    for h in sorted({str(x or "").strip().upper() for x in hexes}):
        if not HEX_RE.match(h):
            continue
        n = 1
        while n <= len(h):
            p = h[:n]
            if p not in path:
                for k in [k for k in path if not p.startswith(k)]:
                    del path[k]
                path[p] = _read_shard(d, p)
            shard = path[p]
            if not shard:
                break
            entry = shard.get(h[n:])
            if isinstance(entry, list) and entry:
                code = str(entry[1] or "").strip().upper() if len(entry) > 1 else ""
                flags = str(entry[2] or "") if len(entry) > 2 else ""
                if code or flags.startswith("1"):
                    out[h.lower()] = {"t": code, "mil": flags.startswith("1"), "r": str(entry[0] or "").strip().upper()}
                break
            if h[:n + 1] not in (shard.get("children") or []):
                break
            n += 1
    return out


# 1.6.0: the watch list's page names the business jets the list does not hold.
def us_registration(hex_code):
    """The N-number a United States address stands for (a00001 is N1, adf7c7 is N99999), or "": the FAA gives the one
    from the other by a fixed rule, so no database is needed. Checked on 29 December 2026 against plane-alert-db's
    American rows: 3 333 of 3 361 the same, the others privacy addresses, state aircraft or slips of the list."""
    try:
        n = int(str(hex_code or ""), 16) - 0xA00001
    except ValueError:
        return ""
    # a0fdf0 to a0feff: where the FAA's privacy addresses seen so far are, lent to an aircraft for a while; the rule
    # would name a stranger, so nothing is said
    if not 0 <= n < 915399 or 0xA0FDF0 <= n + 0xA00001 <= 0xA0FEFF:
        return ""
    letters = "ABCDEFGHJKLMNPQRSTUVWXYZ"
    def suffix(k):                              # 0: none, then A, AA..AZ, B, BA..: 601 in all
        if k == 0:
            return ""
        first, rest = divmod(k - 1, 25)
        return letters[first] + (letters[rest - 1] if rest else "")
    digit, n = divmod(n, 101711)
    out = "N" + str(digit + 1)
    for size in (10111, 951, 35):
        if n < 601:
            return out + suffix(n)
        digit, n = divmod(n - 601, size)
        out += str(digit)
    if n == 0:
        return out
    return out + (letters + "0123456789")[n - 1]


_reg_cache = {}


def registrations_of(hexes):
    """{address: registration} for the jets of that page: tar1090's database when it is on the Pi (data localdb on),
    each address looked up once until the wall restarts; the rule above for an American one."""
    cfg = load_config()
    todo = [h for h in hexes if h not in _reg_cache]
    if todo:
        d = local_db_dir(cfg)
        info = local_info(todo, d) if d else {}
        if len(_reg_cache) > 5000:
            _reg_cache.clear()
        for h in todo:
            _reg_cache[h] = (info.get(h) or {}).get("r") or us_registration(h)
    return {h: _reg_cache.get(h, "") for h in hexes}


def is_business_jet(code, category=""):
    """The wall's own classes, as /stats counts its business jets."""
    return describe_type({"t": code, "category": category}, load_types(load_config())).get("shape") == "bizjet"


def flown_by(callsign):
    """The operator a callsign names (NJE: NetJets Europe), from the Pi's own list: nothing is asked of anybody."""
    icao, info = airline_for(callsign, load_airlines(load_config()))
    return (info or {}).get("name") or ""


def read_fleet(cfg, stats_dir=None, now=None, since=None, rng=None):
    """0.31.0: who flew over in thirty days, from the fleet-DAY files the timer writes: the airlines and the types
    most seen (distinct aircraft each), and how high they were. An airline is named from its callsign's prefix, as the
    wall does; the type is the one the sample wrote: the decoder's, or tar1090's when `data localdb on` (looked up by
    the sample, never here: thirty days of addresses would take the wall's Pi 3B minutes). Cached until a fleet
    file changes."""
    stats_dir = stats_dir or STATS_DIR
    now = now or datetime.datetime.now()
    if rng:                                       # 0.37.0: the page's toggle, 24 hours to the quarter hour
        picked = _fleet_names(stats_dir, now, rng)
    else:
        # since: the first day counted, YYYY-MM-DD (0.33.0, the weekly post); thirty days otherwise
        cut = since or (now - datetime.timedelta(days=30)).strftime("%Y-%m-%d")
        try:
            picked = [(n, None) for n in sorted(n for n in os.listdir(stats_dir) if n.startswith("fleet-") and n[6:] >= cut)]
        except OSError:
            picked = []
    names = [n for n, _ in picked]
    key = (tuple((n, os.path.getmtime(os.path.join(stats_dir, n))) for n in names), cfg.get("UNITS"), stats_dir,
           range_of(rng) if rng else None, now.strftime("%Y-%m-%d %H") if rng == "24h" else None)
    hit = _fleet_cache.get(key)
    if hit is not None:
        return hit
    fleet = {}
    for n, keep in picked:                        # oldest first: a later day's values replace an earlier one's
        try:
            with open(os.path.join(stats_dir, n), encoding="utf-8") as fh:
                for line in fh:
                    f = line.rstrip("\n").split("\t")
                    if len(f) < 4 or not HEX_RE.match(f[0].upper()) or (keep and not keep(f)):
                        continue
                    # flight, altitude, type; since 0.36.0 the category and the military mark (older lines: blank)
                    v = (f[1:] + [""] * 5)[:5]
                    old = fleet.get(f[0], [""] * 5)
                    fleet[f[0]] = [v[k] or old[k] for k in range(5)]
        except OSError:
            continue
    airlines, types, cargo = load_airlines(cfg), load_types(cfg), load_cargo()
    by_airline, by_type, by_cargo, by_biz, alts, typed = {}, {}, {}, {}, [], 0
    cargo_models, biz_countries, mil, misc = {}, {}, {}, {g: {} for g in MISC_GROUPS}
    misc_cc, mil_unknown, airline_ccs = {g: {} for g in MISC_GROUPS}, {}, {}
    for h in sorted(fleet):
        flight, alt, code, cat, milmark = fleet[h]
        icao, info = airline_for(flight, airlines)
        if icao:
            # 0.36.1: a cargo airline the airline list does not name gets its cargo list name (TAY was shown bare)
            name = (info or {}).get("name") or cargo.get(icao) or icao
            by_airline[name] = by_airline.get(name, 0) + 1
            # 0.43.0: an airline's flag: the country it is based in (airline_cc), else the one its aircraft are
            # registered in (their address). A name made of several prefixes (DHL, easyJet) takes the most heard
            cc_ = airline_cc(icao, info) or icao_country(h)
            if cc_:
                ac = airline_ccs.setdefault(name, {})
                ac[cc_] = ac.get(cc_, 0) + 1
        if code in NOT_AIRCRAFT:                  # tar1090's database lists airport vehicles and towers too: not counted
            continue
        d = describe_type({"t": code, "category": cat}, types) if (code or cat) else {}
        label = nice_name(d.get("type_name") or code) if code else ""
        shape = d.get("shape")
        m = CALLSIGN_PREFIX.match(flight.upper())
        if m and m.group(1) in cargo:             # 0.35.0: the cargo airlines, by their own callsign prefix
            name = cargo[m.group(1)]
            by_cargo[name] = by_cargo.get(name, 0) + 1
            cc_ = airline_cc(m.group(1)) or icao_country(h)
            if cc_:
                ac = airline_ccs.setdefault(name, {})
                ac[cc_] = ac.get(cc_, 0) + 1
            if label:                             # 0.36.0: and the model each flies most
                cm = cargo_models.setdefault(name, {})
                cm[label] = cm.get(label, 0) + 1
        if code:
            typed += 1
            by_type[label] = by_type.get(label, 0) + 1
        military = milmark == "1" or in_military_range(h) or aircraft.is_military(shape)
        cc = icao_country(h)
        if military:                              # 0.36.0: by the country its address belongs to, then the model
            e = mil.setdefault(cc, {})
            k = label or "Unknown type"
            e[k] = e.get(k, 0) + 1
            if not label:                         # 0.40.5: kept, so the summary can ask what they are
                mil_unknown.setdefault(cc, []).append(h)
        elif shape == "bizjet" and code:          # 0.35.0: the business jets, by make and model (the wall's own classes)
            by_biz[label] = by_biz.get(label, 0) + 1
            biz_countries[cc] = biz_countries.get(cc, 0) + 1          # 0.36.0: and the country they are registered in
        else:
            g = misc_group(shape, cat)
            if g:                                 # 0.36.0: helicopters, light aircraft, gliders, balloons, drones
                k = label or MISC_UNKNOWN[g]
                misc[g][k] = misc[g].get(k, 0) + 1
                misc_cc[g][(k, cc)] = misc_cc[g].get((k, cc), 0) + 1      # 0.40.5: and where each is registered
        try:
            if int(alt) > 0:
                alts.append(int(alt))
        except ValueError:
            pass                                 # "ground" or garbled: not a height, not counted
    imperial = unit_table.feet_and_knots(public_config(cfg)["units"])          # 0.55.0: aviation counts in feet too
    step = 5000 if imperial else 1000 / unit_table.M_PER_FT                   # bands of 5 000 ft, or of 1 km
    top_band = 9 if imperial else 13
    bands = [0] * (top_band + 1)
    for a in alts:
        bands[min(int(a // step), top_band)] += 1
    labels = [("%d–%d" % (i * 5, i * 5 + 5)) if imperial else ("%d–%d" % (i, i + 1)) for i in range(top_band)]
    labels.append("%d+" % (top_band * 5 if imperial else top_band))
    data = {"alt_unit": "thousand ft" if imperial else "km", "aircraft": len(fleet), "days": len(names), "typed": typed,
            "airlines": sorted(by_airline.items(), key=lambda kv: (-kv[1], kv[0]))[:FLEET_TOP],
            "types": sorted(by_type.items(), key=lambda kv: (-kv[1], kv[0]))[:FLEET_TOP],
            "cargo": sorted(by_cargo.items(), key=lambda kv: (-kv[1], kv[0]))[:FLEET_TOP], "cargo_total": sum(by_cargo.values()),
            "bizjets": sorted(by_biz.items(), key=lambda kv: (-kv[1], kv[0]))[:FLEET_TOP], "bizjet_total": sum(by_biz.values()),
            "cargo_models": {n: max(v.items(), key=lambda kv: (kv[1], kv[0])) for n, v in cargo_models.items()},
            "bizjet_countries": _top({c: k for c, k in biz_countries.items() if c}),
            "country_names": {c: country_name(c) for c in list(biz_countries) + list(mil) if c},
            "bizjet_country_total": len([c for c in biz_countries if c]),
            "military": sorted(({"cc": c, "country": country_name(c), "total": sum(v.values()), "models": _top(v)}
                                for c, v in mil.items()), key=lambda e: (-e["total"], e["country"]))[:FLEET_TOP],
            "military_total": sum(sum(v.values()) for v in mil.values()),
            "military_unknown": {c: v[:10] for c, v in mil_unknown.items()},
            "misc": {g: {"total": sum(v.values()), "models": _top(v),
                         "rows": [(n, c, k) for (n, c), k in sorted(misc_cc[g].items(), key=lambda kv: (-kv[1], kv[0][0], kv[0][1] or ""))[:FLEET_TOP]]}
                     for g, v in misc.items()},
            "altitudes": {"labels": labels, "counts": bands},
            "airline_cc": {n: max(v.items(), key=lambda kv: (kv[1], kv[0]))[0] for n, v in airline_ccs.items()}}
    for n in list(data["airline_cc"]):           # the listed ones only: the page and the cards need no more
        if n not in dict(data["airlines"]) and n not in dict(data["cargo"]):
            del data["airline_cc"][n]
    data["country_names"].update({c: country_name(c) for c in data["airline_cc"].values()})
    if len(_fleet_cache) >= 6:                    # three ranges and the weekly posts: a few answers, never a pile
        _fleet_cache.clear()
    _fleet_cache[key] = data
    return data


FARTHEST_SHOWN = ("day", "time", "hex", "flight", "flight_iata", "airline", "registration", "type", "type_name",
                  "alt_ft", "km", "route", "near")


def read_farthest(stats_dir, now, rng=None):
    """{"today": record or None, "best": the farthest record of the thirty days or None, "period": the farthest of the
    page's period (0.43.0), or None}, from the farthest-DAY files the timer writes (0.22.0), one record a day: the
    day's farthest. For 24 hours, yesterday's counts only when it was seen inside the window. Only the fields the page
    shows are passed on, whatever else a file holds."""
    cut = (now - datetime.timedelta(days=30)).strftime("%Y-%m-%d")
    recs = []
    try:
        names = os.listdir(stats_dir)
    except OSError:
        names = []
    for name in names:
        day = name[len("farthest-"):]
        if not name.startswith("farthest-") or not re.match(r"^\d{4}-\d{2}-\d{2}$", day) or day < cut:
            continue
        rec = _read_json(os.path.join(stats_dir, name))
        try:
            rec["km"] = float(rec.get("km"))
        except (TypeError, ValueError):
            continue
        rec["day"] = day
        r = {k: rec.get(k) for k in FARTHEST_SHOWN}
        # 0.43.0: the flag the page puts first: the airline's country, else where the aircraft is registered
        m = CALLSIGN_PREFIX.match(str(r.get("flight") or "").upper())
        r["cc"] = (airline_cc(m.group(1), load_airlines({}).get(m.group(1))) if m else None) or icao_country(str(r.get("hex") or ""))
        recs.append(r)
    today = now.strftime("%Y-%m-%d")
    # the same window as the box and the chart, slot for slot (StatsWindow): a record is in the line when it is in a bar
    win = StatsWindow(now, rng)
    inside = [r for r in recs if win.slot(_record_when(r)) is not None]
    return {"today": next((r for r in recs if r["day"] == today), None),
            "best": max(recs, key=lambda r: (r["km"], r["day"])) if recs else None,
            "period": max(inside, key=lambda r: (r["km"], r["day"])) if inside else None,
            "_all": recs}


# --------------------------------------------------------------------------- who may read the wall
# The wall has no login: it is a sign on a wall. So the question of who may read it is answered by where they
# come from. "private" means the ranges home networks use (10/8, 172.16/12, 192.168/16, the Pi itself, link-local
# and their IPv6 equivalents) — which is every tablet and television in the house, and nobody on the internet,
# even when a router forwards the port by mistake or on purpose. "any" opens it, and a list of networks in CIDR
# form allows exactly those (a VPN's range, say). Anything unreadable in the setting falls back to "private".
import ipaddress


def _as_ip(addr):
    try:
        ip = ipaddress.ip_address(str(addr).split("%")[0])        # drop a scope id like %eth0
    except ValueError:
        return None
    mapped = getattr(ip, "ipv4_mapped", None)                     # ::ffff:192.168.1.5 is 192.168.1.5
    return mapped or ip


def allowed_networks(policy):
    """-> list of networks, or None for "any". Unreadable input means private only, never open. 0.45.0: a list may
    name "private" among its networks (Tailscale's range is added to it as "private,100.64.0.0/10")."""
    policy = str(policy or "private").strip().lower()
    nets = []
    for part in policy.split(","):
        part = part.strip()
        if not part:
            continue
        if part == "any":
            return None
        if part == "private":
            nets.extend(PRIVATE_NETWORKS)
            continue
        try:
            nets.append(ipaddress.ip_network(part, strict=False))
        except ValueError:
            return list(PRIVATE_NETWORKS)
    return nets or list(PRIVATE_NETWORKS)


PRIVATE_NETWORKS = tuple(ipaddress.ip_network(n) for n in (
    "127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16",
    "::1/128", "fc00::/7", "fe80::/10"))


def client_allowed(addr, policy):
    nets = allowed_networks(policy)
    if nets is None:
        return True
    ip = _as_ip(addr)
    if ip is None:
        return False
    return any(ip in n for n in nets)


def wall_host_ok(cfg, host):
    """0.54.0: the wall's data answers only to a name that is the Pi's own (the console's rule, console.host_ok). A page
    on another site that points its own name at the Pi (DNS rebinding) reaches it from a home browser, passes the
    address check above, and could read /api/planes: the aircraft's positions and distances, from which the antenna's
    position follows. A browser always sends the Host header; none sent is not a browser. Not asked when the owner
    opened the wall to everyone (ALLOW_FROM=any): then any name is meant to reach it."""
    if allowed_networks(cfg.get("ALLOW_FROM", "private")) is None or not str(host or "").strip():
        return True
    extra = ",".join(x for x in (cfg.get("CONSOLE_HOSTS", ""), cfg.get("DDNS_HOST", "")) if x and x != "none")
    return console.host_ok(host, extra, console.tailscale_ok(cfg))


def radius_to_km(radius, units):
    return unit_table.to_km(radius, units)


def aircraft_json_path(cfg):
    if cfg.get("AIRCRAFT_JSON"):
        return cfg["AIRCRAFT_JSON"]
    preferred = "/run/%s/aircraft.json" % cfg.get("DECODER", "readsb")
    if os.path.exists(preferred):
        return preferred
    for alt in ("/run/readsb/aircraft.json", "/run/dump1090-fa/aircraft.json"):
        if os.path.exists(alt):
            return alt
    return preferred


def uat_json_path(cfg):
    """The 978 MHz UAT aircraft list, or None when UAT is not enabled."""
    if not cfg_bool(cfg, "UAT978"):
        return None
    return cfg.get("AIRCRAFT_JSON_978") or "/run/skyaware978/aircraft.json"


def merge_aircraft(primary, uat):
    """1090 MHz list + 978 MHz list -> one list. An aircraft heard on both keeps the more recent entry."""
    out = dict(primary) if isinstance(primary, dict) else {}
    merged, index = [], {}
    for source in (primary, uat):
        for ac in (source.get("aircraft") or []) if isinstance(source, dict) else []:
            if not isinstance(ac, dict):
                continue
            hx = str(ac.get("hex") or "").lower()
            if hx and hx in index:
                old = merged[index[hx]]
                if ac.get("seen_pos", ac.get("seen", 1e9)) < old.get("seen_pos", old.get("seen", 1e9)):
                    merged[index[hx]] = ac
                continue
            if hx:
                index[hx] = len(merged)
            merged.append(ac)
    out["aircraft"] = merged
    return out


def read_json(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def read_aircraft(cfg):
    """-> (the decoder's aircraft.json with the 978 MHz UAT aircraft merged in, or None; the path read)."""
    path = aircraft_json_path(cfg)
    data = read_json(path)
    upath = uat_json_path(cfg)
    if upath:                                   # 978 MHz UAT: optional, never a reason to show an error
        udata = read_json(upath)
        if udata is not None:
            data = merge_aircraft(data or {}, udata)
    return data, path


# --------------------------------------------------------------------------- geometry
def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0088
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2
         + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2)
    return r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def bearing_deg(lat1, lon1, lat2, lon2):
    """Initial bearing from point 1 to point 2, 0..360 (0 = north)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


# --------------------------------------------------------------------------- airlines + silhouettes
_airlines = {"key": None, "data": {}}
_CALLSIGN_RE = re.compile(r"^([A-Z]{3})(\d[A-Z0-9]{0,3}|[A-Z0-9]{1,4})$")   # ICAO airline callsign: 3 letters + flight id


def _read_json(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def airline_sources(cfg):
    files = [os.path.join(DATA_DIR, "airlines_builtin.json")]
    if cfg_bool(cfg, "DEMO"):
        files.append(os.path.join(DEMO_DIR, "airlines.json"))
    return files


def load_airlines(cfg):
    """Merge curated built-in list < demo list. Cached by file mtimes."""
    files = airline_sources(cfg)
    key = tuple((f, os.path.getmtime(f) if os.path.exists(f) else 0) for f in files)
    if _airlines["key"] != key:
        merged = {}
        for f in files:
            merged.update(_read_json(f))
        _airlines.update(key=key, data=merged)
    return _airlines["data"]


def airline_for(callsign, airlines, lookup=None):
    """('AFR', {'name': 'Air France', 'iata': 'AF'}) for 'AFR1234', or (None, None). The built-in list first, then
    the name a route answer gave, then (1.1) the name asked for the three letters alone: `lookup` queues that
    question when it is given (AIRLINE_LOOKUP on); without it only a name already in memory is used."""
    cs = (callsign or "").strip().upper()
    m = _CALLSIGN_RE.match(cs)
    if not m:
        return None, None
    icao = m.group(1)
    info = airlines.get(icao) or learned_airline(icao)
    if not info and CALLSIGN_RE.match(cs) and icao not in AIRLINE_NOT_NAMED:
        # an airline's callsign only (three letters then a digit), as for the routes: a registration flown as a
        # callsign (GABCD) also starts with three letters, and its "prefix" would be named after a stranger
        info = lookup(icao) if lookup is not None else _airline_names.peek(icao)
    return (icao, info) if info else (icao, None)


# Airlines learned from the route answers. adsbdb's answer for a callsign names the airline, so the wall keeps that
# name for the callsign's three-letter prefix: a callsign of an airline outside the built-in list is then shown with
# its name instead of bare. Kept in memory only (the server writes nowhere), for the life of the process; a route
# lookup repeats every 12 hours anyway. The built-in list wins when it knows the prefix (its names are the short ones).
_learned = {"data": {}, "lock": threading.Lock()}
# 1.4.6 (the owner's measure, 28 December 2026): "[\s,]+...$" tried again from every comma of a long run, and a name of
# 20,000 commas held the wall 17 seconds. The look-behind starts a match at the first of a run only, and the name is cut
# first: an airline's name is never near 80 characters ("Compagnie Nationale Royal Air Maroc" is 35).
_CORP_RE = re.compile(r"(?<![\s,])[\s,]+(INC\.?|LTD\.?|LIMITED|LLC|PLC|S\.?A\.?|GMBH|AG|CO\.?|CORP\.?|CORPORATION|COMPANY)$", re.I)
NAME_MAX = 80
AIRPORT_NAME_MAX = 120          # "Aeropuerto Internacional de la Ciudad de México Licenciado Benito Juárez" is 72
JSON_MAX = 256 * 1024           # a service's answer: adsbdb's and hexdb's are a few kB


def clean_airline_name(name):
    """'American Airlines Inc.' -> 'American Airlines'. The dot font has no accents (format.js drops them)."""
    name = re.sub(r"\s+", " ", str(name or "")[:NAME_MAX]).strip()
    while True:
        short = _CORP_RE.sub("", name).strip()
        if short == name or not short:
            break
        name = short
    return name


def parse_airline(data):
    """adsbdb answer -> {'icao': 'EZY', 'name': 'easyJet', 'iata': 'U2'} or None."""
    resp = data.get("response") if isinstance(data, dict) else None
    fr = resp.get("flightroute") if isinstance(resp, dict) else None
    al = fr.get("airline") if isinstance(fr, dict) else None
    if not isinstance(al, dict):
        return None
    icao, name = str(al.get("icao") or "").strip().upper(), clean_airline_name(al.get("name"))
    if not re.match(r"^[A-Z]{3}$", icao) or not name:
        return None
    cc = str(al.get("country_iso") or "").strip().upper()
    return {"icao": icao, "name": name, "iata": str(al.get("iata") or "").strip().upper() or None,
            "cc": cc if re.match(r"^[A-Z]{2}$", cc) else None}


def learn_airline(data):
    """Remember the airline an adsbdb answer names. Returns what was learned, or None."""
    info = parse_airline(data)
    if info:
        with _learned["lock"]:
            if len(_learned["data"]) > 2000:
                _learned["data"].clear()
            _learned["data"][info["icao"]] = {"name": info["name"], "iata": info["iata"], "cc": info.get("cc"), "learned": True}
    return info


def learned_airline(icao):
    with _learned["lock"]:
        return _learned["data"].get(icao)


# 1.1 (lot 1): the airline of a callsign that has no route. The route answer names the airline of a flight it knows
# (above); business and charter operators and airlines' second certificates fly without a published route, so their
# callsigns stayed bare (the owner's `stats gaps` of 14 November 2026: forty prefixes, JFA on 31 aircraft). adsbdb
# also answers by designator: api.adsbdb.com/v0/airline/JFA -> {"response": [{"name": "Jetfly Aviation", "icao":
# "JFA", "iata": null, "country": "Luxembourg", "country_iso": "LU", "callsign": null}]} (read on 14 November 2026).
# One question per three letters, kept for thirty days in memory like the routes (the server writes nowhere).
# Only the name is taken: the country it gives is the designator's, not always the operator's (Canada for VJT,
# VistaJet's Maltese certificate), so the flag stays the registration's. Its names can be old or another company's
# (JAF "Jetairfly", PTN a Brazilian airline, both read that day): the built-in list wins, and holds the
# right name for those found wrong. Off by default (AIRLINE_LOOKUP).
# 1.1.1: the owner's forty prefixes read one by one (14 November 2026). Thirty-one names right; three wrong and now in
# the built-in list (JAF, PTN, OCN: "O Air" where the aircraft are Discover Airlines'); four unknown to adsbdb (KMM,
# LUA, HBJ, FJD), which stay bare; and two it names after airlines that are not the ones heard over Moselle today
# (OOM "Zoom Airlines", ECA "Eurocypria Airlines"), whose right name was not found: never asked, left bare, rather
# than a wrong name shown with confidence.
AIRLINE_NOT_NAMED = frozenset(("OOM", "ECA"))
AIRLINE_GAP_S = 1.5                 # as the routes: at most one request every 1.5 s
AIRLINE_RETRY_S = 600               # no answer: nothing is lost by waiting ten minutes for a name
AIRLINE_MISS_RETRY_S = 7 * 86400    # a designator adsbdb does not know
AIRLINE_TTL_S = 30 * 86400          # a name is asked again after thirty days


def parse_airline_name(data, icao):
    """adsbdb /airline answer -> {'name': 'Jetfly Aviation', 'iata': None, 'cc': None, 'learned': True} or None.
    Several different names under one designator, or a designator that is not the one asked: no name at all."""
    rows = data.get("response") if isinstance(data, dict) else None
    if isinstance(rows, dict):
        rows = [rows]
    if not isinstance(rows, list):
        return None
    mine = [x for x in rows if isinstance(x, dict) and str(x.get("icao") or "").strip().upper() == icao]
    names = {clean_airline_name(x.get("name")) for x in mine} - {""}
    if len(names) != 1:
        return None
    name = names.pop()
    if len(name) > 60 or not re.match(r"^[^\x00-\x1f<>]+$", name):
        return None
    iata = str(mine[0].get("iata") or "").strip().upper()
    return {"name": name, "iata": iata if re.match(r"^[A-Z0-9]{2}$", iata) else None, "cc": None, "learned": True}


def _json_answer(resp):
    """1.4.6: a service's answer read up to JSON_MAX and no further: an answer of a hundred megabytes, by mistake or
    not, would otherwise be read whole into the wall's memory."""
    raw = resp.read(JSON_MAX + 1)
    if len(raw) > JSON_MAX:
        raise ValueError("answer larger than %d bytes" % JSON_MAX)
    return json.loads(raw.decode("utf-8"))


def _airline_api(icao):
    """-> (info|None, ok). ok is False when there was no answer."""
    url = "https://api.adsbdb.com/v0/airline/%s" % icao
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = _json_answer(resp)
        return parse_airline_name(data, icao), True
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            print("airline lookup %s: HTTP %s, retrying in %d s" % (icao, exc.code, AIRLINE_RETRY_S), file=sys.stderr, flush=True)
        return None, exc.code == 404            # 404: a designator it does not know, a real answer
    except Exception as exc:
        print("airline lookup %s failed (%s), retrying in %d s" % (icao, exc, AIRLINE_RETRY_S), file=sys.stderr, flush=True)
        return None, False


def lookup_airline(icao):
    """Non-blocking: the name already known for these three letters; a request is queued when it is missing."""
    icao = (icao or "").strip().upper()
    return _airline_names.get(icao) if re.match(r"^[A-Z]{3}\Z", icao) else None


_types = {"key": None, "data": {}, "updated": None}


def types_file(cfg):
    return os.path.join(cfg.get("USER_DATA_DIR", DEFAULTS["USER_DATA_DIR"]), "data", "types.json")


def load_types(cfg):
    """Optional downloaded type list ({"types": {"A320": [long name, "L2J", "M"], ...}}), cached by mtime."""
    path = types_file(cfg)
    try:
        key = (path, os.path.getmtime(path))
    except OSError:
        key = (path, 0)
    if _types["key"] != key:
        raw = _read_json(path) if key[1] else {}
        data = raw.get("types") if isinstance(raw.get("types"), dict) else {}
        _types.update(key=key, data=data, updated=raw.get("updated"))
    return _types["data"]


def describe_type(ac, types=None):
    """Silhouette class + variant, military flag and a model name for one aircraft.json entry."""
    code = (ac.get("t") or "").upper()
    entry = (types or {}).get(code)
    long_name, desc, wtc = (entry + [None, None, None])[:3] if isinstance(entry, list) else (None, None, None)
    shape, variant = aircraft.classify(code, ac.get("category"), long_name, desc, wtc)
    return {
        "shape": shape,
        "variant": variant,
        "military": aircraft.is_military(shape, ac.get("dbFlags")),
        "type_name": aircraft.type_name(code, {code: long_name} if long_name else None),
    }


# --------------------------------------------------------------------------- planes
def _leg_of_stopover(route, legs, lat, lon, track, gs):
    """1.4.5 (the owner's Telegram message of LY841, 20 December 2026, 22:42: an El Al A300-600 northbound over
    Trémery shown Tel Aviv -> New York, where the VRS files have LLBG-EBLG-KJFK, a stop at Liège): adsbdb and hexdb
    give a flight's two ends only. When the VRS files know the same two ends with stops between, the leg the aircraft
    is really flying replaces them. Anything else, or no leg the aircraft can be on, keeps the route as it was."""
    if not legs or len(legs) < 2 or not (route.get("from") and route.get("to")):
        return route
    if not (_same_airport(route["from"], legs[0]["from"]) and _same_airport(route["to"], legs[-1]["to"])):
        return route
    for leg in legs:
        kept = route_plausible(leg, lat, lon, track, gs, strict=True)
        if kept:
            out = dict(kept)
            if route.get("flight_iata"):
                out["flight_iata"] = route["flight_iata"]
            return out
    return route


def checked_route(flight, lat, lon, track, gs, route_lookup, route_fallback, route_third=None):
    """-> (route the aircraft can really be on, or None; True while an answer is still on its way; why there is no
    route, in words for the log, or None). adsbdb first; hexdb's second opinion when adsbdb's answer cannot be this
    flight, and since 0.99.3 when adsbdb does not know the callsign at all (the owner's posts of 29 October 2026:
    EZY41AY and RYR26XQ went out with no route, unknown to adsbdb, while hexdb had Luton -> Zurich and Stansted ->
    Perugia). 1.3: the VRS files' third opinion, asked with hexdb's, when ROUTE_VRS is on (route_third)."""
    route = route_lookup(flight) if route_lookup is not None else None
    waiting = bool(route is None and route_lookup is not None and getattr(route_lookup, "pending", None) and route_lookup.pending(flight))
    first = getattr(route_lookup, "state", None)
    first = first(flight) if first else None
    checked = route_plausible(route, lat, lon, track, gs)
    asked_second = asked_third = False
    still = []                                         # the opinions still on their way, in the order they are asked
    for name, other in (("hexdb", route_fallback), ("VRS", route_third)):
        if checked or other is None or not (route or first == "unknown"):
            continue
        if name == "hexdb":
            asked_second = True
        else:
            asked_third = True
        for leg in other(flight) or ():
            checked = route_plausible(leg, lat, lon, track, gs, strict=True)
            if checked:
                break
        if not checked and getattr(other, "pending", None) and other.pending(flight):
            waiting = True
            still.append((name, other))
    if checked and route_third is not None and not asked_third:
        checked = _leg_of_stopover(checked, route_third(flight), lat, lon, track, gs)
    why = None
    if not checked and route_lookup is not None and waiting:
        # 0.99.4 (the owner's post of EJU81FR, 29 October 2026, 21:27): the service posts after two minutes even
        # when an answer is still on its way, and that post said nothing in the log (hexdb had Brussels -> Nice)
        which, lk = still[0] if still else ("adsbdb", route_lookup)
        n = getattr(lk, "backlog", None)
        n = n() if n else None
        why = ("adsbdb did not know the callsign, " if still and not route else "adsbdb gave a route this aircraft cannot be on, " if still else "") + \
              "%s's answer still on its way" % which + (" (%d lookups queued)" % n if isinstance(n, int) else "")
    elif not checked and route_lookup is not None:
        # 0.99.3 (the owner's post of RYR73JA, 29 October 2026, Charleroi -> Turin known to adsbdb half an hour later,
        # and nothing in the journal to say why): a post without a route says why in the social log
        second = getattr(route_fallback, "state", None)
        second = second(flight) if (second and asked_second) else None
        words = {"unknown": "did not know the callsign", "failed": "did not answer", "queue full": "was not asked (too many lookups at once)",
                 "found": "gave a route this aircraft cannot be on", None: "was not asked"}
        if first in ("no callsign", "not an airline callsign"):
            why = first + ", routes are looked up for airline callsigns only"
        elif route:
            why = "adsbdb " + words["found"]
        else:
            why = "adsbdb " + words.get(first, first or "was not asked")
        if asked_second:
            why += ", hexdb " + words.get(second, second or "was not asked")
        if asked_third:
            third = getattr(route_third, "state", None)
            third = third(flight) if third else None
            why += ", VRS " + words.get(third, third or "was not asked")
    return checked, waiting, why


# 1.2.3: no helicopter flies this high or this fast. The AS350 holds the altitude record (29,000 ft over Everest, a
# stunt) and cruises near 25,000 ft at the very best; the fastest helicopters in service cruise under 170 kt, and a
# tailwind does not add 80 kt at the heights they fly. Past either figure the database's type is the wrong airframe.
# Tilt-rotors (V-22, V-280, AW609) cruise near 270 kt and are not judged by it.
HELI_MAX_ALT_FT = 25000
HELI_MAX_GS_KT = 250


def beyond_helicopter(kind, alt, gs):
    """True when the database says helicopter but the aircraft flies higher or faster than any helicopter does."""
    if kind.get("shape") != "heli" or kind.get("variant") == "tilt":
        return False
    high = isinstance(alt, (int, float)) and not isinstance(alt, bool) and math.isfinite(alt) and alt > HELI_MAX_ALT_FT
    fast = isinstance(gs, (int, float)) and not isinstance(gs, bool) and math.isfinite(gs) and gs > HELI_MAX_GS_KT
    return high or fast


def build_planes(data, lat, lon, radius_km, airlines=None, photo_lookup=None, demo=False, types=None, route_lookup=None,
                 aircraft_lookup=None, route_fallback=None, only_hex=None, local_db=None, airline_lookup=None,
                 route_third=None):
    """Return (planes_in_radius_sorted_by_distance, total_with_position). only_hex: that aircraft alone, so asking
    about one far aircraft (social sharing's range record) does not set off lookups for everything in between."""
    airlines = airlines or {}
    planes, total = [], 0
    for ac in data.get("aircraft", []):
        if "lat" not in ac or "lon" not in ac:
            continue
        if ac.get("seen_pos", 0) > MAX_POSITION_AGE_S:
            continue
        total += 1
        if only_hex and str(ac.get("hex", "")).lower() != only_hex:
            continue
        dist = haversine_km(lat, lon, ac["lat"], ac["lon"])
        if dist > radius_km:
            continue
        alt = ac.get("alt_baro", ac.get("alt_geom"))
        on_ground = alt == "ground"
        flight = (ac.get("flight") or "").strip()
        icao, info = airline_for(flight, airlines, airline_lookup)
        photo, credit, link = None, None, None
        if demo and ac.get("demo_photo"):
            photo, credit = ac["demo_photo"], "DEMO ILLUSTRATION"
        elif photo_lookup is not None:
            found = photo_lookup(ac.get("hex"))
            if found:
                # the address Planespotters gave, unchanged: the tablet fetches the picture itself (0.24.5)
                photo, credit, link = found.get("url"), found.get("photographer"), found.get("link")
        # What is still on its way for this aircraft: the wall ignores it (it shows the rows when they come); social
        # sharing waits for it rather than post a board with empty rows. 0.19.5: adsbdb's first answer, after KLM24V
        # went out with no registration, model or route. 0.19.9: hexdb's second opinion too, after RYR8526 and EWG6ZP
        # went out with no route — adsbdb had another flight under those callsigns (Berlin-Stansted, Salzburg-
        # Aalborg), rightly refused, while hexdb had the right one (Charleroi-Reggio Calabria, Menorca-Cologne) on its
        # way a few seconds later
        pending, route_why = [], None
        if demo and ac.get("demo_route"):
            route = ac["demo_route"]
        else:
            route, waiting, route_why = checked_route(flight, ac["lat"], ac["lon"], ac.get("track"), ac.get("gs"), route_lookup, route_fallback,
                                                      route_third)
            if waiting:
                pending.append("route")
        # The decoder only knows the type and the registration when its aircraft database has the airframe. When it
        # does not, ask adsbdb.com (by the aircraft's hex code) so the model is still shown and the silhouette fits.
        reg, code, found = ac.get("r"), ac.get("t"), None
        if local_db and not (reg and code) and not demo:
            found = local_aircraft(ac.get("hex"), local_db)
            if found:
                reg = reg or found.get("registration")
                code = code or found.get("icao_type")
        if aircraft_lookup is not None and not (reg and code) and not (demo and ac.get("t")):
            found = aircraft_lookup(ac.get("hex"))
            if found:
                reg = reg or found.get("registration")
                code = code or found.get("icao_type")
            elif getattr(aircraft_lookup, "pending", None) and aircraft_lookup.pending(ac.get("hex")):
                pending.append("model")
        kind = describe_type(dict(ac, t=code) if code != ac.get("t") else ac, types)
        doubt = None
        if not demo and beyond_helicopter(kind, alt, ac.get("gs")):
            # 1.2.3: the database's airframe is not the one flying. Seen on the owner's Bluesky, 9 December 2026:
            # easyJet Europe's EJU5435 at 36,000 ft and 355 kt posted as "Helicopter", OE-XPE, AS-350, because the
            # address it transmitted was filed under an Austrian helicopter. The registration, the model and the
            # photo all come from that one entry, so all three go; the shape falls back on what the transponder
            # itself says (its emitter category), as for an aircraft no database knows.
            doubt = " ".join(x for x in (reg, code) if x)
            reg, code, found, photo, credit, link = None, None, None, None, None, None
            kind = describe_type(dict(ac, t=""), types)
        if not kind["type_name"] and found and found.get("type"):
            kind["type_name"] = " ".join(x for x in (found.get("manufacturer"), found.get("type")) if x)
        planes.append({
            "hex": ac.get("hex", ""),
            "flight": flight,
            "registration": reg,
            # 1.4.2 (the owner's post of IAM9002, 17 December 2026): a military serial (MM62243, 54+19, CT-04) has
            # no prefix to read a country from, so the REG row had no flag; the state the address is allocated to
            # stands in, as the Telegram message already did.
            "reg_cc": icao_country(ac.get("hex", "")) or None,
            "type": code,
            "type_name": kind["type_name"],
            "shape": kind["shape"],
            "variant": kind["variant"],
            "military": kind["military"],
            "airline_icao": icao if info else None,
            "airline": info.get("name") if info else ("MILITARY" if kind["military"] else None),
            "alt_ft": 0 if on_ground else alt,
            "on_ground": on_ground,
            "gs_kt": ac.get("gs"),
            "track": ac.get("track"),
            "vrate_fpm": ac.get("baro_rate", ac.get("geom_rate")),
            "squawk": ac.get("squawk"),                     # 0.51.0: the {squawk} of the owner's post templates
            "distance_km": round(dist, 2),
            "bearing": round(bearing_deg(lat, lon, ac["lat"], ac["lon"])),
            "photo": photo,
            "photo_credit": credit,
            "photo_link": link,
            "route": route,
            "route_why": route_why,                          # 0.99.3: why there is no route, for the social log
            "type_doubt": doubt,                             # 1.2.3: the registration and model set aside, for the logs
            "pending": pending,
        })
    planes.sort(key=lambda p: p["distance_km"])
    return planes, total


def _finite(obj):
    """The same answer with every NaN or infinity replaced by None (null in JSON), for _send."""
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if isinstance(obj, dict):
        return {k: _finite(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_finite(v) for v in obj]
    return obj


# --------------------------------------------------------------------------- slow lookups (photos, routes)
def _ago(seconds):
    """45 s, 11 min: how long, for a line of the log (1.4.4)."""
    return "%d s" % seconds if seconds < 120 else "%d min" % round(seconds / 60.0)


class ThrottledLookup(object):
    """Non-blocking cache in front of a slow, rate-limited web service.

    get(key) answers at once from the cache and queues a request when the key is unknown or stale. One worker
    thread makes at most one request every `gap` seconds, which is what services such as Planespotters need
    (they answer 403 to bursts). fetch(key) returns (value, ok):
      ok True,  value       -> found:        kept for `found_ttl` seconds (None = until restart)
      ok True,  value None  -> not found:    asked again after `miss_retry`
      ok False              -> no answer (403, timeout, no internet): asked again after `retry`, and never
                               stored as "not found".
    """

    def __init__(self, fetch, gap, retry, miss_retry, found_ttl=None, max_queue=60, max_entries=1000, name=None):
        self.fetch, self.gap, self.retry, self.miss_retry, self.found_ttl = fetch, gap, retry, miss_retry, found_ttl
        self.max_entries = max_entries
        # 1.4.4: a lookup with a name says in the log when a key it had answered "unknown" is found on a later asking
        self.name = name
        self.cache = {}                     # key -> {"value", "retry_at" (monotonic, None = settled), "queued"}
        self.lock = threading.Lock()
        self.queue = queue.Queue(maxsize=max_queue)
        self.worker = None

    def peek(self, key):
        with self.lock:
            e = self.cache.get(key)
            return e["value"] if e else None

    def get(self, key):
        if not key:
            return None
        now = time.monotonic()
        with self.lock:
            e = self.cache.get(key)
            if e and (e["queued"] or e["retry_at"] is None or now < e["retry_at"]):
                return e["value"]
            value = e["value"] if e else None
            self.cache[key] = {"value": value, "retry_at": now + self.retry, "queued": True,
                               "state": e.get("state") if e else None, "missed": e.get("missed") if e else None}
            if self.worker is None:
                self.worker = threading.Thread(target=self._loop, daemon=True)
                self.worker.start()
        try:
            self.queue.put_nowait(key)
        except queue.Full:                  # a very busy sky: asked for again once the queue has room
            with self.lock:
                if key in self.cache:
                    # 0.99.14 (review B6, W3): the entry above was given retry_at = now + retry, as if the service
                    # had been asked and failed, so a key that never left the Pi waited a whole retry period (a
                    # minute for routes) before being asked at all. One gap is when the queue may have room again.
                    self.cache[key]["queued"] = False
                    self.cache[key]["retry_at"] = now + self.gap
                    self.cache[key]["state"] = "queue full"
        return value

    def pending(self, key):
        """True while the first answer for this key is on its way (asked, not yet answered). A key answered once,
        found or not, or whose request failed, is not pending: there is nothing to wait for."""
        with self.lock:
            e = self.cache.get(key)
            return bool(e and e["queued"] and e["value"] is None)

    def backlog(self):
        """How many lookups wait their turn (0.99.4: said when a post goes out before its answer came)."""
        return self.queue.qsize()

    def state(self, key):
        """What the service last said about this key, for a log line (0.99.3): "found", "unknown" (it answered that
        it does not know), "failed" (no answer: timeout, refusal), "queue full" (never asked: too many at once),
        "waiting" (asked, no answer yet) or None (never asked)."""
        with self.lock:
            e = self.cache.get(key)
            if not e:
                return None
            if e["value"] is not None:
                return "found"
            if e["queued"]:
                return "waiting"
            return e.get("state")

    def _loop(self):
        last = 0.0
        while True:
            key = self.queue.get()
            wait = self.gap - (time.monotonic() - last)
            if wait > 0:
                time.sleep(wait)
            try:
                value, ok = self.fetch(key)
            except Exception:               # never let a bad answer kill the worker
                value, ok = None, False
            last = time.monotonic()
            now = last
            if ok and value is not None:
                retry_at, state = (None if self.found_ttl is None else now + self.found_ttl), "found"
            elif ok:
                retry_at, state = now + self.miss_retry, "unknown"
            else:
                value, retry_at, state = None, now + self.retry, "failed"
            late = None
            with self.lock:
                # 1.4.4: when the key was first answered "unknown", kept until it is found, so that a route arriving on
                # a later asking (1.4.3 asks again after ten minutes) can be counted in the log
                old = self.cache.get(key)
                missed = old.get("missed") if old else None
                if state == "unknown":
                    missed = missed or now
                elif state == "found":
                    if missed is not None and self.name:
                        late = "%s %s: found on a later asking, %s after it was first unknown" % (self.name, key, _ago(now - missed))
                    missed = None
                # Stored last, so the dict's order is the order of the answers and the oldest come first.
                self.cache.pop(key, None)
                self.cache[key] = {"value": value, "retry_at": retry_at, "queued": False, "state": state, "missed": missed}
                if len(self.cache) > self.max_entries:
                    self._evict(key)
            if late:
                print(late, file=sys.stderr, flush=True)

    def _evict(self, keep):
        """Drop the oldest settled entries down to 90% of the cap (0.99.14, review B6, W4). The cache used to be
        wiped whole: every answer was lost at once, and a key still in the queue lost its entry, so pending() said
        False while its answer was on its way and the next get() queued it a second time. A queued key is never
        dropped, nor the answer just stored."""
        target = int(self.max_entries * 0.9)
        for k in [k for k, e in self.cache.items() if not e["queued"] and k != keep]:
            if len(self.cache) <= target:
                break
            del self.cache[k]


# --------------------------------------------------------------------------- photos (Planespotters, optional)
# 0.24.5, from Planespotters' photo API terms (read 19 October 2026): the picture must be fetched straight from the
# address the API gives, by the screen that shows it, and never stored, proxied or passed on; the API's answer may
# be kept 24 hours at most. Until then the Pi fetched each picture and served it to the tablet from a cache of 200.
# Now the wall hands the tablet Planespotters' own address, with the credit and the link back the terms ask for.
# Every request this server makes to somebody else carries this. Planespotters refuses a plain library or
# product name and asks for one that names the application and a contact address, so all five requests send the
# same descriptive line rather than each inventing its own.
USER_AGENT = "ZenithBoard/%s (+https://github.com/regis57/ZenithBoard)" % VERSION

PHOTO_TTL_S = 24 * 3600             # an answer is asked again after a day, as the terms require
PHOTO_GAP_S = 2.0                   # Planespotters answers 403 to bursts: at most one request every 2 s
PHOTO_RETRY_S = 600                 # refused / failed: try again after 10 min
PHOTO_NOPHOTO_RETRY_S = 86400       # no photo published today: look again tomorrow


# The photo address comes from somebody else's answer, and the tablet then fetches it. So it is checked before it
# is passed on: https only, and a host inside one of the domains below. Without this, an answer that was tampered
# with could send the tablet to any address, your own router included. Planespotters serves its pictures from
# plnspttrs.net, a different domain from the one its API answers on: leaving it out silently refused every photo,
# which is what 0.12.4 fixes.
PHOTO_HOSTS = ("planespotters.net", "plnspttrs.net")
# Every header value the wall sends comes out of these tables, never from a request or from somebody else's
# answer: the lookup returns OUR string, so whatever arrives cannot end up in a header (no line break, no
# second header smuggled in). Files are typed by their extension here too, rather than by the system's MIME list.
FILE_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".ico": "image/x-icon",
    ".webmanifest": "application/manifest+json",     # 0.53.0: the console as an app
    ".txt": "text/plain; charset=utf-8",
}
HEADER_TYPES = {t: t for t in set(FILE_TYPES.values()) | {"text/plain", "application/octet-stream"}}
CACHE_RULES = {"no-store": "no-store", "max-age=3600": "max-age=3600"}

def photo_url_allowed(url):
    try:
        u = urlparse(url or "")
    except Exception:
        return False
    host = (u.hostname or "").lower()
    if u.scheme != "https":
        return False
    return any(host == d or host.endswith("." + d) for d in PHOTO_HOSTS)


def parse_photo_answer(data):
    """-> (meta|None, ok). Split out of the request so the checks can be tested without the network."""
    photos = (data or {}).get("photos") or []
    if not photos:
        return None, True
    p = photos[0]
    url = (p.get("thumbnail_large") or {}).get("src")
    if not url or not photo_url_allowed(url):
        return None, True
    # the audit of 22-23 October 2026: the link became the credit's href unchecked (a javascript: or another site would
    # have been followed from the wall); it is kept only on Planespotters itself, over https
    link = p.get("link")
    return {"url": url, "photographer": p.get("photographer"), "link": link if photo_url_allowed(link) else None}, True


def _photo_api(hex_code):
    """-> (meta|None, ok). ok is False when we could not get an answer (403, timeout, no internet)."""
    url = "https://api.planespotters.net/pub/photos/hex/%s" % hex_code
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=6) as resp:
            data = _json_answer(resp)
    except Exception:       # network is optional: never break the wall because of photos
        return None, False
    return parse_photo_answer(data)


_photos = ThrottledLookup(_photo_api, PHOTO_GAP_S, PHOTO_RETRY_S, PHOTO_NOPHOTO_RETRY_S, found_ttl=PHOTO_TTL_S)


def lookup_photo(hex_code):
    """Non-blocking: the photo metadata we already have; a request is queued when it is missing."""
    return _photos.get(hex_code)



# --------------------------------------------------------------------------- routes (adsbdb.com, optional)
# ADS-B itself never carries the origin or destination, so the route is looked up from the callsign on the free
# community database adsbdb.com. It is only an indication: a callsign can be reused for another route, and
# some flights are missing.
ROUTE_GAP_S = 1.5                   # at most one request every 1.5 s
ROUTE_RETRY_S = 60                  # no answer (error, timeout, no internet): try again after 1 min (a flight lasts minutes)
# 1.4.3 (the owner's post of PAL5003, 19 December 2026, and RYR73JA, 0.99.3, whose route adsbdb had half an hour after
# the post): a callsign no source knows was asked again only after two hours, longer than any passage over the
# antenna, so a route added a few minutes later never reached the wall. Ten minutes: the same sky costs a handful of
# requests more, spaced as before, and only for an aircraft still in view (nothing asks for a callsign out of range).
ROUTE_MISS_RETRY_S = 600            # callsign not in the database
# Virtual Radar Server's files are read from memory for a day (VRS_FILE_TTL_S): asking again sooner reads the same file.
VRS_MISS_RETRY_S = 2 * 3600
ROUTE_TTL_S = 12 * 3600             # a known route is looked up again after 12 h (callsigns get reused)
CALLSIGN_RE = re.compile(r"^[A-Z]{3}[0-9][0-9A-Z]{0,3}$")      # airline callsigns like DLH4YK; skips registrations and GA


def _airport(a):
    if not isinstance(a, dict):
        return None
    out = {"iata": str(a.get("iata_code") or ""), "icao": str(a.get("icao_code") or ""),
           "name": str(a.get("name") or ""), "city": tidy_place(a.get("municipality") or ""),
           "country": str(a.get("country_iso_name") or "")}
    for key, src in (("lat", "latitude"), ("lon", "longitude")):     # kept only to check the route is plausible, never shown
        v = a.get(src)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            out[key] = float(v)
    return out if (out["name"] or out["city"] or out["iata"] or out["icao"]) else None


def parse_route(data):
    """adsbdb answer -> {"from": {...}, "to": {...}} or None."""
    resp = data.get("response") if isinstance(data, dict) else None
    fr = resp.get("flightroute") if isinstance(resp, dict) else None
    if not isinstance(fr, dict):
        return None
    origin, dest = _airport(fr.get("origin")), _airport(fr.get("destination"))
    if not (origin or dest):
        return None
    out = {"from": origin, "to": dest}
    iata = str(fr.get("callsign_iata") or "").strip().upper()     # FR8526 for RYR8526: the number on the ticket (0.22.0)
    if re.match(r"^[A-Z0-9]{2}[0-9]{1,4}[A-Z]?$", iata):
        out["flight_iata"] = iata
    return out


def _same_airport(a, b):
    for k in ("icao", "iata"):
        if a.get(k) and a.get(k) == b.get(k):
            return True
    return bool(a.get("name")) and a.get("name") == b.get("name") and a.get("city") == b.get("city")


def _leg_distance_km(plat, plon, a, b):
    """Distance from the point to the great-circle segment a-b (both (lat, lon))."""
    r = 6371.0088
    length = haversine_km(a[0], a[1], b[0], b[1])
    d13 = haversine_km(a[0], a[1], plat, plon) / r
    diff = math.radians(bearing_deg(a[0], a[1], plat, plon) - bearing_deg(a[0], a[1], b[0], b[1]))
    xt = math.asin(max(-1.0, min(1.0, math.sin(d13) * math.sin(diff)))) * r
    along = r * math.atan2(math.sin(d13) * math.cos(diff), math.cos(d13))
    if along < 0:
        return haversine_km(plat, plon, a[0], a[1])
    if along > length:
        return haversine_km(plat, plon, b[0], b[1])
    return abs(xt)


ROUTE_CORRIDOR_MIN_KM = 120         # a real flight may leave the straight line by this much (weather, air traffic control)...
ROUTE_CORRIDOR_FRACTION = 0.2       # ...or by this share of the route length when that is more
ROUTE_HEADING_MAX_DEG = 100         # flying more than this away from the destination: probably the other direction of the callsign


def route_plausible(route, plat, plon, track=None, gs=None, strict=False):
    """The database knows callsigns, not flights: a callsign can be reused for another route. Drop an answer that cannot
    be this flight: same airport twice, an aircraft far from the line between the two airports, or one flying away from
    the destination. When it cannot be checked (no airport position) the route is kept, unless strict."""
    if not route:
        return route
    a, b = route.get("from"), route.get("to")
    if a and b and _same_airport(a, b):
        return None
    if not (a and b and "lat" in a and "lon" in a and "lat" in b and "lon" in b):
        return None if strict else route          # strict (a second opinion): only a route that could be checked is believed
    pa, pb = (a["lat"], a["lon"]), (b["lat"], b["lon"])
    length = haversine_km(pa[0], pa[1], pb[0], pb[1])
    if length < 30:
        return None
    if _leg_distance_km(plat, plon, pa, pb) > max(ROUTE_CORRIDOR_MIN_KM, ROUTE_CORRIDOR_FRACTION * length):
        return None
    # 0.99.2 (the owner's post of 28 October 2026): CCA897 over the Moselle was posted "Madrid → São Paulo", the second
    # leg of a callsign flown Beijing → Madrid → São Paulo, while the aircraft was still on the first. The corridor of a
    # long route (a fifth of 8 400 km) took in a point 1 240 km short of Madrid. An aircraft on a leg is never farther
    # from the destination than the origin is, nor farther from the origin than the destination is, beyond a detour.
    slack = ROUTE_CORRIDOR_MIN_KM
    if haversine_km(plat, plon, pb[0], pb[1]) > length + slack or haversine_km(plat, plon, pa[0], pa[1]) > length + slack:
        return None
    far = min(haversine_km(plat, plon, pa[0], pa[1]), haversine_km(plat, plon, pb[0], pb[1])) > 50
    if far and isinstance(track, (int, float)) and isinstance(gs, (int, float)) and gs >= 100:
        off = abs((track - bearing_deg(plat, plon, pb[0], pb[1]) + 180) % 360 - 180)
        if off > ROUTE_HEADING_MAX_DEG:
            return None
    return route


def _route_api(callsign):
    """-> (route|None, ok). ok is False when we could not get an answer."""
    url = "https://api.adsbdb.com/v0/callsign/%s" % callsign
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = _json_answer(resp)
        learn_airline(data)                 # the answer names the airline too: keep it for callsigns of that prefix
        return parse_route(data), True
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            print("route lookup %s: HTTP %s, retrying in %d s" % (callsign, exc.code, ROUTE_RETRY_S), file=sys.stderr, flush=True)
        return None, exc.code == 404            # 404 = unknown callsign (a real answer); anything else = try later
    except Exception as exc:
        print("route lookup %s failed (%s), retrying in %d s" % (callsign, exc, ROUTE_RETRY_S), file=sys.stderr, flush=True)
        return None, False


_routes = ThrottledLookup(_route_api, ROUTE_GAP_S, ROUTE_RETRY_S, ROUTE_MISS_RETRY_S, found_ttl=ROUTE_TTL_S, name="route (adsbdb)")
_airline_names = ThrottledLookup(_airline_api, AIRLINE_GAP_S, AIRLINE_RETRY_S, AIRLINE_MISS_RETRY_S, found_ttl=AIRLINE_TTL_S)


def lookup_route(callsign):
    """Non-blocking: the route we already know for this callsign; a request is queued when it is missing."""
    cs = (callsign or "").strip().upper()
    return _routes.get(cs) if CALLSIGN_RE.match(cs) else None


lookup_route.pending = lambda callsign: _routes.pending((callsign or "").strip().upper())
def _route_state(callsign):
    """0.99.4: a registration or a missing callsign is never looked up, and the log said "adsbdb was not asked"
    (T7NYD, PHVER, 399127... on 29 October 2026), which read like a fault."""
    cs = (callsign or "").strip().upper()
    if not cs:
        return "no callsign"
    if not CALLSIGN_RE.match(cs):
        return "not an airline callsign"
    return _routes.state(cs)


lookup_route.state = _route_state
lookup_route.backlog = lambda: _routes.backlog()


# --------------------------------------------------------------------------- routes, second opinion (hexdb.io, optional)
# Asked ONLY when adsbdb gave a route that cannot be this flight, once per callsign (answers kept for hours). hexdb gives
# airport codes only, so the position of each airport is asked once and kept for good. Several legs ("EGNX-ELLX-EGNX")
# are all offered; the wall takes the first one the aircraft can really be on.
HEXDB_URL = "https://hexdb.io/api/v1"
ICAO_AIRPORT_RE = re.compile(r"^[A-Z0-9]{4}$")
_airport_cache = {}                 # ICAO code -> airport dict (with lat/lon) or None; small and kept until restart
_airport_lock = threading.Lock()


def _hexdb_json(path):
    req = urllib.request.Request(HEXDB_URL + path, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=10) as resp:
        return _json_answer(resp)


def _hexdb_airport(code):
    """-> airport dict with lat/lon, or None. Raises when hexdb cannot be reached (so nothing wrong is remembered)."""
    with _airport_lock:
        if code in _airport_cache:
            return _airport_cache[code]
    try:
        d = _hexdb_json("/airport/icao/%s" % code)
        lat, lon = d.get("latitude"), d.get("longitude")
        ok = isinstance(lat, (int, float)) and isinstance(lon, (int, float))
        a = {"iata": str(d.get("iata") or ""), "icao": code, "name": str(d.get("airport") or ""),
             "city": tidy_place(str(d.get("location") or "")), "country": str(d.get("country_code") or ""),
             "lat": float(lat), "lon": float(lon)} if ok else None
        if a and not a["city"]:          # hexdb gives no town (seen on the real posts, 0.25.3): taken from the name
            a["city"] = city_of_airport(a["name"], a["lat"], a["lon"])
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            raise
        a = None
    with _airport_lock:
        if len(_airport_cache) > 2000:
            _airport_cache.clear()
        _airport_cache[code] = a
    return a


# 0.25.3: the posts said "Brussels South Charleroi Airport -> Turin Airport (Caselle Airport)" where adsbdb's routes
# say "Milan" or "Weeze": hexdb's airports carry a name and no town. The town is made from the name: what is in
# brackets and the words that only say "airport" go; and when the name opens on a city that is not by the airport
# ("Brussels" South Charleroi, 45 km away) while a later word is a town by it ("Charleroi", 5 km), that town is kept.
PLACES_FILE = os.path.join(DATA_DIR, "places5000.tsv.gz")
AIRPORT_TOWN_KM = 30
AIRPORT_WORDS_RE = re.compile(r"\b(International|Intl|Regional|Airport|Airfield|Aerodrome|Air Base|Airbase)\b", re.I)
PLACE_PARTICLES = {"de", "del", "della", "di", "da", "do", "dos", "das", "du", "des", "la", "las", "le", "les", "los",
                   "am", "an", "im", "sur", "en", "y", "on"}


def tidy_place(name):
    """'Palma De Mallorca' -> 'Palma de Mallorca', 'Frankfurt Am Main' -> 'Frankfurt am Main': the small words inside a
    town's name in lower case, as the town writes it (adsbdb capitalises every word). The first word is left as it is."""
    words = str(name or "").split(" ")
    return " ".join(w.lower() if i and w.lower() in PLACE_PARTICLES else w for i, w in enumerate(words)).strip()


def _towns_near(lat, lon, km=AIRPORT_TOWN_KM):
    """{name: distance_km} of the GeoNames places of 5 000 or more within km of the point; {} without the list."""
    out, dlat = {}, km / 111.0
    dlon = km / (111.0 * max(0.1, math.cos(math.radians(lat))))
    try:
        import gzip
        with gzip.open(PLACES_FILE, "rt", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("#"):
                    continue
                n, la, lo, _pop = line.rstrip("\n").split("\t")
                la, lo = float(la), float(lo)
                if abs(la - lat) <= dlat and abs(lo - lon) <= dlon:
                    d = haversine_km(lat, lon, la, lo)
                    if d <= km and d < out.get(n, 1e9):
                        out[n] = d
    except (OSError, ValueError):
        return {}
    return out


def city_of_airport(name, lat=None, lon=None):
    """The town an airport's name stands for: 'Turin Airport (Caselle Airport)' -> 'Turin',
    'Brussels South Charleroi Airport' -> 'Charleroi' (with its position), 'Amsterdam Airport Schiphol' -> 'Amsterdam',
    'Frankfurt-Hahn Airport' -> 'Frankfurt-Hahn'."""
    # 1.4.6: cut first, as the airline's name is (a long run of "(" made the line below slow); a bracket left open by
    # the cut goes with what it held
    name = str(name or "")[:AIRPORT_NAME_MAX]
    n = re.sub(r"\s*\([^)]*\)", "", name)
    n = re.sub(r"\s*\([^)]*$", "", n)
    n = re.sub(r"\s{2,}", " ", AIRPORT_WORDS_RE.sub("", n)).strip(" -,")
    if not n:
        return str(name or "")
    words = [w for w in re.split(r"[ -]", n) if w]
    if len(words) > 1 and isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
        near = _towns_near(lat, lon)
        if near and words[0] not in near:
            for w in words[1:]:
                if w in near:
                    return w
        # 0.25.4: "Amsterdam Airport Schiphol" gave "Amsterdam Schiphol" on a real post. A name that opens on the town
        # by the airport is that town, unless the rest is part of the town's own name ("Palma de Mallorca")
        if near and words[0] in near and not any(w.lower() in PLACE_PARTICLES for w in words[1:]):
            return words[0]
    return tidy_place(n)


def parse_hexdb_route(text):
    """'EGNX-ELLX-EGNX' -> [('EGNX','ELLX'), ('ELLX','EGNX')]; anything odd -> []."""
    codes = [c.strip().upper() for c in str(text or "").split("-")]
    if not 2 <= len(codes) <= 6 or not all(ICAO_AIRPORT_RE.match(c) for c in codes):
        return []
    return [(codes[i], codes[i + 1]) for i in range(len(codes) - 1) if codes[i] != codes[i + 1]]


def _route2_api(callsign):
    """-> (list of routes|None, ok)."""
    try:
        legs = parse_hexdb_route(_hexdb_json("/route/icao/%s" % callsign).get("route"))
        out = []
        for a, b in legs[:4]:
            pa, pb = _hexdb_airport(a), _hexdb_airport(b)
            if pa and pb:
                out.append({"from": pa, "to": pb})
            time.sleep(0.3)
        return (out or None), True
    except urllib.error.HTTPError as exc:
        return None, exc.code == 404
    except Exception as exc:
        print("route (hexdb) %s failed (%s), retrying in %d s" % (callsign, exc, ROUTE_RETRY_S), file=sys.stderr, flush=True)
        return None, False


_routes2 = ThrottledLookup(_route2_api, ROUTE_GAP_S, ROUTE_RETRY_S, ROUTE_MISS_RETRY_S, found_ttl=ROUTE_TTL_S, max_queue=20, name="route (hexdb)")


def lookup_route_fallback(callsign):
    """Non-blocking: the routes hexdb knows for this callsign (a list), or None while unknown / not asked yet."""
    cs = (callsign or "").strip().upper()
    return _routes2.get(cs) if CALLSIGN_RE.match(cs) else None


lookup_route_fallback.pending = lambda callsign: _routes2.pending((callsign or "").strip().upper())
lookup_route_fallback.state = lambda callsign: _routes2.state((callsign or "").strip().upper())
lookup_route_fallback.backlog = lambda: _routes2.backlog()


# --------------------------------------------------------------------------- routes, third opinion (VRS, optional)
# 1.3 (the owner's post of FIN9RL, 14 December 2026: adsbdb had Berlin-Tegel -> Helsinki, closed since 2020, hexdb did not
# know it; Virtual Radar Server's standing data had Geneva -> Helsinki, a ski charter, which the check keeps over Metz).
# The routes users of Virtual Radar Server send in, published on GitHub under CC0 (public domain): no account, no key.
# adsb.lol serves the same files, but its API is to need a key from its feeders one day; GitHub is asked directly.
# Asked only when adsbdb's answer cannot be this flight or adsbdb does not know the callsign, as hexdb is, and off by
# default (ROUTE_VRS). One file per airline (90 kB for Finnair, 250 kB at most), kept as text for a day, a few at once.
VRS_URL = "https://raw.githubusercontent.com/vradarserver/standing-data/main"
VRS_FILE_TTL_S = 24 * 3600
# 1.4.5: the files are read for every airline route when ROUTE_VRS is on (a stop between the two ends adsbdb gives),
# no longer only when adsbdb has nothing, so more of them are kept, and a total size bounds them, not their number alone
VRS_FILES_KEPT = 24
VRS_BYTES_KEPT = 4 << 20
VRS_NUMBER_RE = re.compile(r"^([A-Z]{3})(\d[A-Z0-9]*)$")
VRS_AIRPORT_RE = re.compile(r"^[A-Z0-9]{3,4}$")
_vrs_files = {}                     # path -> (fetched at, text, or None when GitHub has no such file)
_vrs_lock = threading.Lock()


def vrs_callsign(callsign):
    """The callsign as the VRS files write it: leading zeros of the number dropped, a 0 put back when nothing but
    letters would be left (their README: EZY0001 -> EZY1, EZY00AB -> EZY0AB). None for what is not an airline's."""
    m = VRS_NUMBER_RE.match(str(callsign or "").strip().upper())
    if not m:
        return None
    num = m.group(2).lstrip("0")
    if not num or not num[0].isdigit():
        num = "0" + num
    return m.group(1) + num if len(num) <= 4 else None


def _vrs_text(path):
    """The file's text, None when GitHub has no such file (404, remembered for the day too); raises when GitHub cannot
    be reached, so that nothing wrong is remembered."""
    now = time.time()
    with _vrs_lock:
        hit = _vrs_files.get(path)
        if hit and now - hit[0] < VRS_FILE_TTL_S:
            return hit[1]
    try:
        req = urllib.request.Request(VRS_URL + "/" + path, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=15) as resp:
            text = resp.read(1 << 20).decode("utf-8-sig", "replace")
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            raise
        text = None
    with _vrs_lock:
        _vrs_files.pop(path, None)
        size = len(text or "")
        while _vrs_files and (len(_vrs_files) >= VRS_FILES_KEPT or
                              sum(len(t or "") for _, t in _vrs_files.values()) + size > VRS_BYTES_KEPT):
            del _vrs_files[min(_vrs_files, key=lambda k: _vrs_files[k][0])]
        _vrs_files[path] = (now, text)
    return text


def _vrs_row(text, key):
    """The row of the CSV text whose first column is key, as a list of columns, or None. No quoted commas in the
    columns read here (codes only), so a plain split is enough."""
    if not text:
        return None
    at = text.find("\n" + key + ",")
    if at < 0:
        return None
    end = text.find("\n", at + 1)
    return text[at + 1:end if end >= 0 else len(text)].rstrip("\r").split(",")


def parse_vrs_route(row):
    """A route row -> [(code, code), ...] for each leg; anything odd -> []. 'EBLG-LSGG-EDDM' gives two legs."""
    if not row or len(row) < 5:
        return []
    codes = [c.strip().upper() for c in row[4].split("-")]
    if not 2 <= len(codes) <= 6 or not all(VRS_AIRPORT_RE.match(c) for c in codes):
        return []
    return [(codes[i], codes[i + 1]) for i in range(len(codes) - 1) if codes[i] != codes[i + 1]]


def _vrs_airport(code):
    """-> airport dict with lat/lon, from the airport files (airports/schema-01/L/LS.csv for LSGG), or None."""
    key = "vrs:" + code
    with _airport_lock:
        if key in _airport_cache:
            return _airport_cache[key]
    row = _vrs_row(_vrs_text("airports/schema-01/%s/%s.csv" % (code[0], code[:2])), code)
    a = None
    if row and len(row) >= 8:
        try:
            pos = float(row[6]), float(row[7])
        except ValueError:
            pos = None
        if pos is not None and math.isfinite(pos[0]) and math.isfinite(pos[1]):
            lat, lon = pos
            # Code,Name,ICAO,IATA,Location,CountryISO2,Latitude,Longitude: names with a comma are quoted; the airport
            # is then left out rather than read wrong (none of the European ones checked on 14 December 2026)
            if not any(c.startswith('"') for c in row[:8]):
                a = {"iata": row[3].strip(), "icao": (row[2].strip() or code), "name": row[1].strip(),
                     "city": tidy_place(row[4].strip()), "country": row[5].strip(), "lat": lat, "lon": lon}
                if not a["city"]:
                    a["city"] = city_of_airport(a["name"], lat, lon)
    with _airport_lock:
        if len(_airport_cache) > 2000:
            _airport_cache.clear()
        _airport_cache[key] = a
    return a


def _route3_api(callsign):
    """-> (list of routes|None, ok). A code with more than 10 000 routes (RYR, EZY) is split by the number's first
    digit (RYR-2.csv); the others are in one file (FIN-all.csv)."""
    cs = vrs_callsign(callsign)
    if not cs:
        return None, True
    code, num = cs[:3], cs[3:]
    try:
        text = _vrs_text("routes/schema-01/%s/%s-all.csv" % (code[0], code))
        if text is None:
            text = _vrs_text("routes/schema-01/%s/%s-%s.csv" % (code[0], code, num[0]))
        out = []
        for a, b in parse_vrs_route(_vrs_row(text, cs))[:4]:
            pa, pb = _vrs_airport(a), _vrs_airport(b)
            if pa and pb:
                out.append({"from": pa, "to": pb})
        return (out or None), True
    except Exception as exc:
        print("route (VRS) %s failed (%s), retrying in %d s" % (callsign, exc, ROUTE_RETRY_S), file=sys.stderr, flush=True)
        return None, False


_routes3 = ThrottledLookup(_route3_api, ROUTE_GAP_S, ROUTE_RETRY_S, VRS_MISS_RETRY_S, found_ttl=ROUTE_TTL_S, max_queue=20, name="route (VRS)")


def lookup_route_vrs(callsign):
    """Non-blocking: the routes the VRS files hold for this callsign (a list), or None while unknown / not asked yet."""
    cs = (callsign or "").strip().upper()
    return _routes3.get(cs) if CALLSIGN_RE.match(cs) else None


lookup_route_vrs.pending = lambda callsign: _routes3.pending((callsign or "").strip().upper())
lookup_route_vrs.state = lambda callsign: _routes3.state((callsign or "").strip().upper())
lookup_route_vrs.backlog = lambda: _routes3.backlog()


# --------------------------------------------------------------------------- aircraft model (adsbdb.com, optional)
# Fallback for aircraft whose type / registration the decoder does not know: adsbdb.com is asked by hex code.
AIRCRAFT_GAP_S = 2.0
AIRCRAFT_RETRY_S = 60
AIRCRAFT_MISS_RETRY_S = 24 * 3600
AIRCRAFT_TTL_S = 7 * 24 * 3600
HEX_RE = re.compile(r"^[0-9A-F]{6}$")


def parse_aircraft(data):
    """adsbdb /aircraft answer -> {"icao_type", "type", "manufacturer", "registration"} or None."""
    resp = data.get("response") if isinstance(data, dict) else None
    ac = resp.get("aircraft") if isinstance(resp, dict) else None
    if not isinstance(ac, dict):
        return None
    out = {"icao_type": str(ac.get("icao_type") or "").upper(), "type": str(ac.get("type") or ""),
           "manufacturer": str(ac.get("manufacturer") or ""), "registration": str(ac.get("registration") or "")}
    return out if (out["icao_type"] or out["type"] or out["registration"]) else None


def parse_hexdb_aircraft(data):
    """hexdb /aircraft answer -> the same dict as parse_aircraft, or None. Its keys: Registration, ICAOTypeCode,
    Manufacturer, Type (and owner and flag fields, not used)."""
    if not isinstance(data, dict):
        return None
    out = {"icao_type": str(data.get("ICAOTypeCode") or "").upper(), "type": str(data.get("Type") or ""),
           "manufacturer": str(data.get("Manufacturer") or ""), "registration": str(data.get("Registration") or "")}
    return out if (out["icao_type"] or out["type"] or out["registration"]) else None


def _hexdb_aircraft(hex_code):
    """hexdb's second opinion on an airframe adsbdb does not know. 0.25.1: TF-AKE, an Air Atlanta cargo 747, went out
    with blank registration and model rows; adsbdb answered "unknown aircraft", hexdb knew it."""
    try:
        return parse_hexdb_aircraft(_hexdb_json("/aircraft/%s" % hex_code))
    except Exception:
        return None                              # not known there either, or unreachable: the rows stay as they were


def _aircraft_api(hex_code):
    """-> (info|None, ok). ok is False when we could not get an answer. adsbdb first; hexdb only when adsbdb does
    not know the airframe."""
    url = "https://api.adsbdb.com/v0/aircraft/%s" % hex_code
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=10) as resp:
            found = parse_aircraft(_json_answer(resp))
        return (found or _hexdb_aircraft(hex_code)), True
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            print("aircraft lookup %s: HTTP %s, retrying in %d s" % (hex_code, exc.code, AIRCRAFT_RETRY_S), file=sys.stderr, flush=True)
            return None, False
        return _hexdb_aircraft(hex_code), True
    except Exception as exc:
        print("aircraft lookup %s failed (%s), retrying in %d s" % (hex_code, exc, AIRCRAFT_RETRY_S), file=sys.stderr, flush=True)
        return None, False


_aircraft = ThrottledLookup(_aircraft_api, AIRCRAFT_GAP_S, AIRCRAFT_RETRY_S, AIRCRAFT_MISS_RETRY_S, found_ttl=AIRCRAFT_TTL_S)


def lookup_aircraft(hex_code):
    """Non-blocking: what we already know about this airframe; a request is queued when it is missing."""
    h = (hex_code or "").strip().upper()
    return _aircraft.get(h) if HEX_RE.match(h) else None


lookup_aircraft.pending = lambda hex_code: _aircraft.pending((hex_code or "").strip().upper())


# --------------------------------------------------------------------------- aircraft, offline (tar1090's database)
# 0.26.0, from a real post: EWG8QR (4D2087, 9H-EWG) went out with no registration and no model. adsbdb answered
# "unknown aircraft", hexdb "n/a"; tar1090's database, which the receiver map's installer keeps on the Pi and updates
# itself, knew it. Read from the card, nothing asked of the internet. Its layout (wiedehopf/tar1090-db, db/*.js):
# gzip'd JSON files named by the first characters of the hex code; in each, the rest of the code -> [registration,
# ICAO type, flags, description], and "children": the longer prefixes that have a file of their own.
LOCAL_DB_SHARDS = 4                 # parsed files kept in memory (one is about a megabyte of JSON)
LOCAL_DB_HEXES = 4000               # answers kept, found or not
_localdb_shards = {}                # (dir, prefix) -> dict, in the order they were read
_localdb_hexes = {}                 # (dir, hex) -> answer or None
_localdb_lock = threading.Lock()


def _read_shard(d, prefix):
    """One file of tar1090's database, parsed: a dict, or None when it is missing or unreadable."""
    try:
        import gzip
        with open(os.path.join(d, prefix + ".js"), "rb") as fh:
            raw = fh.read()
        try:
            raw = gzip.decompress(raw)
        except OSError:
            pass                                 # a plain JSON file is read as it is
        data = json.loads(raw.decode("utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return None


def _localdb_shard(d, prefix):
    key = (d, prefix)
    with _localdb_lock:
        if key in _localdb_shards:
            return _localdb_shards[key]
    data = _read_shard(d, prefix)
    with _localdb_lock:
        while len(_localdb_shards) >= LOCAL_DB_SHARDS:
            _localdb_shards.pop(next(iter(_localdb_shards)))
        _localdb_shards[key] = data
    return data


def local_db_dir(cfg):
    """The folder of tar1090's database when LOCAL_DB is on and the folder is there; None otherwise."""
    if not cfg_bool(cfg, "LOCAL_DB"):
        return None
    d = str(cfg.get("LOCAL_DB_DIR") or DEFAULTS["LOCAL_DB_DIR"]).strip()
    return d if os.path.isdir(d) else None


def local_aircraft(hex_code, d):
    """-> {"registration", "icao_type", "type", "manufacturer"} from tar1090's database in folder d, or None."""
    h = (hex_code or "").strip().upper()
    if not d or not HEX_RE.match(h):
        return None
    with _localdb_lock:
        if (d, h) in _localdb_hexes:
            return _localdb_hexes[(d, h)]
    found, n = None, 1
    while n <= len(h):
        shard = _localdb_shard(d, h[:n])
        if not shard:
            break
        entry = shard.get(h[n:])
        if isinstance(entry, list) and entry:
            reg = str(entry[0] or "").strip()
            code = str(entry[1] or "").strip().upper() if len(entry) > 1 else ""
            desc = str(entry[3] or "").strip() if len(entry) > 3 else ""
            if reg or code:
                found = {"registration": reg, "icao_type": code, "type": desc, "manufacturer": ""}
            break
        children = shard.get("children") or []
        if h[:n + 1] not in children:
            break
        n += 1
    with _localdb_lock:
        if len(_localdb_hexes) >= LOCAL_DB_HEXES:
            _localdb_hexes.clear()
        _localdb_hexes[(d, h)] = found
    return found


# --------------------------------------------------------------------------- the farthest aircraft of the day (0.22.0)
# The decoder's stats.json says how far the farthest aircraft was, never which one. So, with statistics on, the server
# looks at aircraft.json every few seconds and keeps, for today and yesterday, the aircraft whose position was the
# farthest from the antenna: its callsign, registration, type, altitude, and when. It keeps them in memory only (the
# server writes nowhere); the statistics timer asks for them on the loopback every quarter hour and writes them down
# (lib/stats.sh), with the airline, the route and the large city nearest the aircraft, which the /stats page shows.
FARTHEST_EVERY_S = 5                # aircraft.json is rewritten every second; a position stays in it for a minute
FARTHEST_MAX_KM = 600               # readsb's own range limit is 300 NM (556 km): a position beyond is a decoding error
CALLSIGN_KEEP_S = 3600              # a callsign is remembered an hour after it was last heard: one pass across the range
CITIES_FILE = os.path.join(DATA_DIR, "cities100k.tsv")


class FarthestTracker(object):
    """The farthest aircraft position seen, per day (local time), for the last two days."""

    def __init__(self):
        self.lock = threading.Lock()
        self.days = {}                      # "YYYY-MM-DD" -> record
        # hex -> (callsign, when last seen). At the edge of range the decoder often has an aircraft's positions before
        # its callsign: the day's farthest was then written with no flight, airline or route (TF-ICE at 322 km, seen
        # on the real Pi, 0.23.0). The callsign heard before or after fills it in.
        self.calls = {}

    def observe(self, data, lat, lon, now=None):
        now = time.time() if now is None else now
        for ac in (data or {}).get("aircraft") or []:
            if not isinstance(ac, dict) or not isinstance(ac.get("lat"), (int, float)) or not isinstance(ac.get("lon"), (int, float)):
                continue
            age = ac.get("seen_pos", 0)
            if not isinstance(age, (int, float)) or age > MAX_POSITION_AGE_S:
                continue
            hx = str(ac.get("hex") or "").lower()
            alt = ac.get("alt_baro", ac.get("alt_geom"))
            if not re.match(r"^[0-9a-f]{6}$", hx) or alt == "ground":      # ~ marks a made-up address: nothing to name
                continue
            call = str(ac.get("flight") or "").strip()
            if call:
                with self.lock:
                    self.calls[hx] = (call, now)
                    for rec in self.days.values():
                        if rec["hex"] == hx and not rec["flight"]:
                            rec["flight"] = call
            km = haversine_km(lat, lon, ac["lat"], ac["lon"])
            if km > FARTHEST_MAX_KM:
                continue
            when = datetime.datetime.fromtimestamp(now - age)
            day = when.strftime("%Y-%m-%d")
            with self.lock:
                cur = self.days.get(day)
                if cur and cur["km"] >= round(km, 1):
                    continue
                self.days[day] = {
                    "day": day, "time": when.strftime("%H:%M"), "hex": hx, "flight": call or self.calls.get(hx, ("", 0))[0],
                    "registration": ac.get("r"), "type": ac.get("t"), "category": ac.get("category"), "dbFlags": ac.get("dbFlags"),
                    "alt_ft": alt if isinstance(alt, (int, float)) else None, "km": round(km, 1),
                    "lat": ac["lat"], "lon": ac["lon"], "track": ac.get("track"), "gs": ac.get("gs")}
        with self.lock:
            for d in sorted(self.days)[:-2]:
                del self.days[d]
            for hx in [h for h, (_, t) in self.calls.items() if now - t > CALLSIGN_KEEP_S]:
                del self.calls[hx]

    def snapshot(self):
        with self.lock:
            return [dict(self.days[d]) for d in sorted(self.days)]


_farthest = FarthestTracker()


# --------------------------------------------------------------------------- every aircraft of the day (0.54.18)
# The statistics timer used to count the day's aircraft from one look at aircraft.json every quarter hour. An aircraft
# that crossed the range between two looks was never counted: the owner's FlightAware page gave 2 878 aircraft on
# 23 October 2026 where /stats gave 2 554 (11% fewer), every day of the week alike. The same five-second look as the
# farthest aircraft now notes every address of the day, in memory, with what the fleet file keeps (callsign, altitude,
# type, category, military mark, time last seen); the timer asks for it on the loopback and adds it to its files.
class SeenTracker(object):
    """Every ICAO address seen, per day (local time), for the last two days: hex -> [callsign, altitude in ft, type,
    emitter category, military mark, HHMM last seen], the columns of the fleet file (lib/stats.sh)."""

    def __init__(self):
        self.lock = threading.Lock()
        self.days = {}

    def observe(self, data, now=None):
        now = time.time() if now is None else now
        rows = []
        for ac in (data or {}).get("aircraft") or []:
            if not isinstance(ac, dict):
                continue
            hx = str(ac.get("hex") or "").lower().strip()
            if not re.match(r"^[0-9a-f]{6}$", hx):          # ~ marks a made-up address, as the timer always counted
                continue
            seen = ac.get("seen", 0)
            when = datetime.datetime.fromtimestamp(now - (seen if isinstance(seen, (int, float)) and 0 <= seen < 300 else 0))
            alt = ac.get("alt_baro")
            try:
                mil = "1" if int(ac.get("dbFlags") or 0) & 1 else ""
            except (TypeError, ValueError):
                mil = ""
            rows.append((when.strftime("%Y-%m-%d"), hx, [
                str(ac.get("flight") or "").strip().upper(), str(int(alt)) if isinstance(alt, (int, float)) else "",
                str(ac.get("t") or "").strip().upper(), str(ac.get("category") or "").strip().upper()[:2], mil,
                when.strftime("%H%M")]))
        with self.lock:
            for day, hx, v in rows:
                d = self.days.setdefault(day, {})
                old = d.get(hx)
                # a blank never replaces what was known (the callsign often comes after the first position); the
                # altitude and the time are the latest
                d[hx] = v if old is None else [v[k] or old[k] for k in range(len(v))]
            for day in sorted(self.days)[:-2]:
                del self.days[day]

    def snapshot(self):
        with self.lock:
            return {day: {hx: list(v) for hx, v in d.items()} for day, d in self.days.items()}


_seen = SeenTracker()


def farthest_watch():
    """The trackers' loop, a thread of its own. Does nothing while statistics are off; the farthest aircraft also
    needs the position."""
    while True:
        try:
            cfg = load_config()
            lat, lon = cfg_float(cfg, "LAT", 0), cfg_float(cfg, "LON", 0)
            if cfg_bool(cfg, "STATS"):
                data, _ = read_aircraft(cfg)
                if data is not None:
                    _seen.observe(data)
                    if lat or lon:
                        _farthest.observe(data, lat, lon)
        except Exception as exc:            # a bad file now and then must not end the watch for good
            print("farthest aircraft: %s" % exc, file=sys.stderr, flush=True)
        time.sleep(FARTHEST_EVERY_S)


_cities = {"rows": None, "lock": threading.Lock()}


def load_cities(path=None):
    """[(name, country, lat, lon, population)] from the GeoNames list shipped in data/ (read once)."""
    with _cities["lock"]:
        if _cities["rows"] is None or path:
            rows = []
            try:
                with open(path or CITIES_FILE, encoding="utf-8") as fh:
                    for line in fh:
                        if line.startswith("#"):
                            continue
                        f = line.rstrip("\n").split("\t")
                        try:
                            rows.append((f[0], f[1], float(f[2]), float(f[3]), int(f[4])))
                        except (IndexError, ValueError):
                            continue
            except OSError:
                rows = []
            if path:
                return rows
            _cities["rows"] = rows
        return _cities["rows"]


def nearest_city(lat, lon, cities=None):
    """{"name", "country", "km"} of the city of 100 000 inhabitants or more nearest the point, or None."""
    best, best_km = None, None
    cos = max(0.1, math.cos(math.radians(lat)))
    for c in (cities if cities is not None else load_cities()):
        if best_km is not None and (abs(c[2] - lat) * 111.2 > best_km or abs(c[3] - lon) * 111.2 * cos > best_km):
            continue                        # cheaper than the great circle, and enough to rule a city out
        km = haversine_km(lat, lon, c[2], c[3])
        if best_km is None or km < best_km:
            best, best_km = c, km
    return {"name": best[0], "country": best[1], "km": round(best_km)} if best else None


def _shown_airport(a):
    """An airport as the page shows it: what it is called, without the position that served only to check the route."""
    return {k: a.get(k) for k in ("city", "name", "iata", "icao", "country")} if isinstance(a, dict) else None


def describe_farthest(rec, cfg, route_lookup=None, route_fallback=None, aircraft_lookup=None, airlines=None, types=None,
                      airline_lookup=None, route_third=None):
    """One of the tracker's records, as the statistics timer writes it down: the airline, the route and the model when
    they are known, the nearest large city; neither the aircraft's position nor the antenna's. "pending" lists what is
    still being looked up, so the timer can wait a few seconds for it."""
    flight, pending = rec.get("flight") or "", []
    route, waiting, _ = checked_route(flight, rec["lat"], rec["lon"], rec.get("track"), rec.get("gs"), route_lookup, route_fallback,
                                   route_third)
    if waiting:
        pending.append("route")
    reg, code, found = rec.get("registration"), rec.get("type"), None
    local_db = local_db_dir(cfg)
    if local_db and not (reg and code):
        found = local_aircraft(rec.get("hex"), local_db)
        if found:
            reg, code = reg or found.get("registration"), code or found.get("icao_type")
    if aircraft_lookup is not None and not (reg and code):
        found = aircraft_lookup(rec.get("hex"))
        if found:
            reg, code = reg or found.get("registration"), code or found.get("icao_type")
        elif getattr(aircraft_lookup, "pending", None) and aircraft_lookup.pending(rec.get("hex")):
            pending.append("model")
    icao, info = airline_for(flight, airlines if airlines is not None else load_airlines(cfg), airline_lookup)   # after the route: it teaches airline names
    kind = describe_type({"t": code, "category": rec.get("category"), "dbFlags": rec.get("dbFlags")},
                         types if types is not None else load_types(cfg))
    if not kind["type_name"] and found and found.get("type"):
        kind["type_name"] = " ".join(x for x in (found.get("manufacturer"), found.get("type")) if x)
    return {
        "day": rec["day"], "time": rec["time"], "hex": rec["hex"], "flight": flight,
        "flight_iata": (route or {}).get("flight_iata"),
        "airline": info.get("name") if info else ("MILITARY" if kind["military"] else None),
        "registration": reg or None, "type": code or None, "type_name": kind["type_name"] or None,
        "alt_ft": rec.get("alt_ft"), "km": rec["km"],
        "route": {"from": _shown_airport(route.get("from")), "to": _shown_airport(route.get("to"))} if route else None,
        "near": nearest_city(rec["lat"], rec["lon"]),
        "pending": pending,
    }


def farthest_answer(cfg):
    """What /api/farthest says: the records of today and yesterday, described. Lookups only with routes on."""
    if not cfg_bool(cfg, "STATS"):
        return {"enabled": False}
    real = not cfg_bool(cfg, "DEMO")
    routes = cfg_bool(cfg, "SHOW_ROUTES") and real
    rl = lookup_route if routes else None
    return {"enabled": True, "days": [describe_farthest(r, cfg, rl, lookup_route_fallback if rl else None,
                                                        lookup_aircraft if routes else None,
                                                        airline_lookup=lookup_airline if real and cfg_bool(cfg, "AIRLINE_LOOKUP") else None,
                                                        route_third=lookup_route_vrs if rl and cfg_bool(cfg, "ROUTE_VRS") else None)
                             for r in _farthest.snapshot()]}


# --------------------------------------------------------------------------- HTTP
I18N_DIR = os.path.join(STATIC_DIR, "i18n")


def web_langs():
    """0.47.0: the languages the web pages can be shown in: English, and those this copy carries a catalogue for."""
    # in the order of the one list (console_actions.LANGS, the same as lib/common.sh and i18n.js). 0.48.0: a language
    # whose folder holds a file named "draft.txt" is complete but waits for a native speaker's review: not offered
    return ["en"] + [c for c in console.actions.LANGS
                     if c != "en" and os.path.isfile(os.path.join(I18N_DIR, c, "console.json"))
                     and not os.path.exists(os.path.join(I18N_DIR, c, "draft.txt"))]


def public_config(cfg):
    units = cfg.get("UNITS", "metric")
    if units not in UNITS:
        units = "metric"
    theme = cfg.get("THEME", "amber")
    langs, lang = web_langs(), str(cfg.get("CONSOLE_LANG", ""))
    return {
        "version": VERSION,
        "server_id": SERVER_ID,
        "units": units,
        "theme": theme if theme in THEMES else "amber",
        "radius": cfg_float(cfg, "RADIUS", 10),
        "radius_presets": RADIUS_PRESETS,
        "cycle_seconds": max(2, cfg_float(cfg, "CYCLE_SECONDS", 14)),
        "show_photos": cfg_bool(cfg, "SHOW_PHOTOS"),
        "flags": cfg_bool(cfg, "FLAGS", "1"),
        "squawk_banner": cfg_bool(cfg, "SQUAWK_BANNER", "0"),     # 1.2: the default of the gear's "Emergency squawks"
        "stats": cfg_bool(cfg, "STATS"),           # the gear panel offers the /stats page only when there is one
        "display_mode": "flap" if str(cfg.get("DISPLAY_MODE", "dots")).lower() == "flap" else "dots",
        "demo": cfg_bool(cfg, "DEMO"),
        "presets": presets_of(cfg),                # ?p=NAME on a tablet applies one (0.21.0)
        "lang": lang if lang in langs else "",      # 0.47.0: the web pages' default language (CONSOLE_LANG), "" = not chosen
        "langs": langs,
    }


# 1.4.6 (the owner's check against a list of web attacks, 28 December 2026): a connection that sent nothing, or never
# finished its headers, held a thread for ever; 300 of them held 300 threads, and nothing capped them. The address
# check ran only once the whole request was in, so a port forwarded by mistake let the internet do the same.
REQUEST_TIMEOUT_S = 20          # each read or write on a connection; a request comes in well under a second at home
MAX_CONNECTIONS = 64            # at once, for everyone: tablets, the console, the statistics timer
MAX_PER_ADDRESS = 16            # at once from one address, so one machine cannot take them all (the Pi itself excepted)
LOOPBACK = ("127.0.0.1", "::1", "::ffff:127.0.0.1")


class Handler(BaseHTTPRequestHandler):
    server_version = "ZenithBoard/" + VERSION
    timeout = REQUEST_TIMEOUT_S     # StreamRequestHandler sets it on the socket: a silent connection is closed

    def log_message(self, fmt, *args):  # keep journald quiet
        pass

    def parse_request(self):
        """1.4.6: a body is read by its Content-Length alone. Transfer-Encoding, or two Content-Length headers, is how a
        proxy in front and this server could read one request as two (request smuggling): refused, never guessed."""
        if not super().parse_request():
            return False
        if self.headers.get("Transfer-Encoding") is not None or len(self.headers.get_all("Content-Length") or []) > 1:
            self.close_connection = True
            self._send(400, b"Send the body with one Content-Length, not Transfer-Encoding.", "text/plain")
            return False
        return True

    @staticmethod
    def _header_values(ctype, cache):
        """-> (content type, cache rule), both taken from our own tables; anything unknown gets the safe default."""
        return HEADER_TYPES.get(ctype, "application/octet-stream"), CACHE_RULES.get(cache, "no-store")

    def _send(self, code, body, ctype="application/json", cache="no-store", headers=None):
        if isinstance(body, (dict, list)):
            # NaN and Infinity are not JSON: a browser's JSON.parse refuses the whole answer (0.99.14, review B6, W7).
            # Python writes them unless told not to; a value that still slips through becomes null, never a 500.
            try:
                body = json.dumps(body, allow_nan=False)
            except ValueError:
                body = json.dumps(_finite(body), allow_nan=False)
            body = body.encode("utf-8")
        ctype, cache = self._header_values(ctype, cache)
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        for k, v in (headers or {}).items():          # the console's security headers and its cookie (0.39.0)
            if k in console.SECURITY_HEADERS or k == "Set-Cookie":
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _stream(self, reply):
        """A console download (0.42.0): read and sent in 64 kB pieces, so a backup of tens of MB never sits in memory."""
        try:
            fh = open(reply.stream, "rb")
        except OSError:
            self._send(404, {"error": "No backup yet."})
            return
        with fh:
            self.send_response(200)
            self.send_header("Content-Type", reply.ctype)
            self.send_header("Content-Length", str(os.fstat(fh.fileno()).st_size))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Disposition", 'attachment; filename="%s"' % reply.download)
            for k, v in reply.headers.items():
                if k in console.SECURITY_HEADERS:
                    self.send_header(k, v)
            self.end_headers()
            shutil.copyfileobj(fh, self.wfile, 65536)

    def _console(self, cfg, url):
        """The web console (0.39.0): its own checks, then its reply. None when the path is not the console's."""
        body = b""
        if self.command == "POST":
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                n = -1
            if not 0 <= n <= console.MAX_BODY:
                self._send(413, b"too large", "text/plain")
                return True
            body = self.rfile.read(n) if n else b""
        req = console.Request(self.command, url.path, parse_qs(url.query), dict(self.headers.items()),
                              self.client_address[0], body, dict(cfg, _VERSION=VERSION))
        reply = _CONSOLE.handle(req)
        if reply is None:
            return None
        if reply.file:
            self._file(STATIC_DIR, reply.file, reply.headers)
            return True
        if reply.stream:
            self._stream(reply)
            return True
        out = reply.body if reply.body is not None else b""
        if isinstance(out, str):
            out = out.encode("utf-8")
        self._send(reply.code, out, reply.ctype, headers=reply.headers)
        return True

    def do_POST(self):
        url = urlparse(self.path)
        cfg = load_config()
        if not client_allowed(self.client_address[0], cfg.get("ALLOW_FROM", "private")):
            self._send(403, b"This wall answers its own network only (ALLOW_FROM).", "text/plain")
        elif self._console(cfg, url) is None:
            self._send(405, b"method not allowed", "text/plain")

    def do_GET(self):
        url = urlparse(self.path)
        path = url.path
        cfg = load_config()
        if not client_allowed(self.client_address[0], cfg.get("ALLOW_FROM", "private")):
            return self._send(403, b"This wall answers its own network only (ALLOW_FROM).", "text/plain")
        if (path.startswith("/api/") or path.startswith("/social/preview")) and not wall_host_ok(cfg, self.headers.get("Host")):
            return self._send(403, b"Open the wall by the Pi's address (hostname -I), its own name or a name of yours listed in "
                                   b"CONSOLE_HOSTS:  sudo zenithboard config-set CONSOLE_HOSTS your.name", "text/plain")
        if path == "/console" or path.startswith("/console/"):
            return self._console(cfg, url)
        if path.startswith("/static/console") or path.startswith("/static/vendor/"):
            return self._static(path, console.SECURITY_HEADERS)
        if path == "/console-sw.js":                  # 0.53.0: at the root, so that its scope can be /console itself
            return self._static("/static/console-sw.js", console.SECURITY_HEADERS)
        if path == "/api/config":
            return self._send(200, public_config(cfg))
        if path == "/api/health":
            return self._send(200, {"ok": True, "version": VERSION})
        if path == "/api/planes":
            return self._planes(cfg, parse_qs(url.query))
        if path == "/api/stats":
            if not cfg_bool(cfg, "STATS"):
                return self._send(200, {"enabled": False, "version": VERSION})
            rng = range_of((parse_qs(url.query).get("range") or ["30d"])[0])   # 0.37.0: 24h, 7d or 30d
            got = read_stats(rng=rng) or {"enabled": True, "samples": 0, "hours": [], "days": [], "today": None, "best": None}
            return self._send(200, dict(got, version=VERSION, units=public_config(cfg)["units"],
                                        theme=public_config(cfg).get("theme"), fleet=read_fleet(cfg, rng=rng)))
        if path == "/api/farthest":                    # asked by the statistics timer every quarter hour (lib/stats.sh)
            return self._send(200, farthest_answer(cfg))
        if path == "/api/seen":                        # the same timer, 0.54.18: every aircraft of today and yesterday
            # for the timer, not the network; behind a reverse proxy everyone comes from 127.0.0.1, with its header
            if self.client_address[0] not in ("127.0.0.1", "::1", "::ffff:127.0.0.1") or self.headers.get("X-Forwarded-For") \
                    or self.headers.get("Forwarded"):
                return self._send(404, b"not found", "text/plain")
            return self._send(200, {"enabled": cfg_bool(cfg, "STATS"), "days": _seen.snapshot()})
        if path == "/stats":
            return self._file(STATIC_DIR, "stats.html")
        if path == "/social/preview":                 # the picture `zenithboard social test` drew, to look at before posting anything
            if not os.path.isfile(os.path.join(SOCIAL_DIR, social_preview_name())):
                # the audit of 22-23 October 2026: a bare "not found" after a try on an empty sky said nothing
                msg = ("No picture yet: a try draws one only when an aircraft with a track is inside the sharing radius, "
                       "and none has been. Try again when the wall shows one nearby (see what the try printed).\n")
                return self._send(404, msg.encode("utf-8"), "text/plain; charset=utf-8")
            return self._file(SOCIAL_DIR, social_preview_name())
        if re.match(r"^/flags/[A-Z]{2}\.png$", path):   # 0.37.0: the statistics page's flags (country-flag-icons, MIT)
            return self._file(os.path.join(DATA_DIR, "flags"), path[len("/flags/"):])
        # the summaries' pictures (0.35.0, 0.36.0); 0.55.2: post 1, the period, has its own too
        if path in ("/social/preview1", "/social/preview2", "/social/preview3", "/social/preview4"):
            name = "preview%s.png" % path[-1]
            if not os.path.isfile(os.path.join(SOCIAL_DIR, name)):
                # 0.36.1: "not found" alone, seen on the reference Pi, did not say why: that post had nothing to say
                # at the last test (its lists did not cover the week), or no test was run since 0.35.0
                msg = ("No picture for weekly post %s: at the last 'sudo zenithboard social summary weekly test' it had nothing "
                       "to say (see what the test printed), or the test has not been run since this post exists.\n" % path[-1])
                return self._send(404, msg.encode("utf-8"), "text/plain; charset=utf-8")
            return self._file(SOCIAL_DIR, name)
        if path.startswith("/demo/") and cfg_bool(cfg, "DEMO"):
            return self._file(DEMO_DIR, path[len("/demo/"):])
        return self._static(path)

    def _planes(self, cfg, query):
        units = cfg.get("UNITS", "metric")
        try:
            radius_km = float(query["radius_km"][0])
        except (KeyError, ValueError, IndexError):
            radius_km = None
        if radius_km is None or not math.isfinite(radius_km):     # 0.99.14 (review B6, W7): ?radius_km=nan or inf
            radius_km = radius_to_km(cfg_float(cfg, "RADIUS", 10), units)
        radius_km = min(max(radius_km, 0.1), 500.0)
        data, path = read_aircraft(cfg)
        if data is None:
            return self._send(200, {"error": "no_data", "path": path, "server_id": SERVER_ID,
                                    "planes": [], "total": 0})
        demo = cfg_bool(cfg, "DEMO")
        # DEMO_REAL_PHOTOS lets the demo ask Planespotters and adsbdb about its handful of real aircraft, so photos
        # and routes can be checked on a Pi that has no antenna yet. The invented aircraft keep their mock data.
        real_lookups = not demo or cfg_bool(cfg, "DEMO_REAL_PHOTOS")
        lookup = lookup_photo if cfg_bool(cfg, "SHOW_PHOTOS") and real_lookups else None
        route_lookup = lookup_route if cfg_bool(cfg, "SHOW_ROUTES") and real_lookups else None
        aircraft_lookup = lookup_aircraft if cfg_bool(cfg, "SHOW_ROUTES") and real_lookups else None
        route_fallback = lookup_route_fallback if route_lookup is not None else None
        only = (query.get("hex") or [""])[0].strip().lower()
        only = only if re.match(r"^[0-9a-f]{6}$", only) else None     # an ICAO address or nothing: no other input reaches the loop
        def describe(hex_code=only, radius=radius_km):
            return build_planes(data, cfg_float(cfg, "LAT", 0), cfg_float(cfg, "LON", 0), radius,
                                load_airlines(cfg), lookup, demo, load_types(cfg), route_lookup, aircraft_lookup, route_fallback,
                                only_hex=hex_code, local_db=local_db_dir(cfg),
                                airline_lookup=lookup_airline if real_lookups and cfg_bool(cfg, "AIRLINE_LOOKUP") else None,
                                route_third=lookup_route_vrs if route_lookup is not None and cfg_bool(cfg, "ROUTE_VRS") else None)
        planes, total = describe()

        def squawking(hex_code):                    # the one aircraft, wherever it is in range, as the wall shows any other
            found = describe(hex_code, 100000.0)[0]
            return found[0] if found else None
        # 1.2: the emergencies heard anywhere in range, for the wall's banner; the demo's invented sky has none
        return self._send(200, {"planes": planes, "total": total, "radius_km": radius_km,
                                "squawks": [] if demo else squawks_for_wall(data, describe=squawking),
                                "server_id": SERVER_ID, "updated": time.time()})

    def _static(self, path, headers=None):
        rel = "index.html" if path in ("/", "") else path.lstrip("/")
        if rel.startswith("static/"):
            rel = rel[len("static/"):]
        return self._file(STATIC_DIR, rel, headers)

    def _file(self, root, rel, headers=None):
        full = os.path.realpath(os.path.join(root, rel))
        if not full.startswith(os.path.realpath(root) + os.sep) or not os.path.isfile(full):
            return self._send(404, b"not found", "text/plain")
        ctype = FILE_TYPES.get(os.path.splitext(full)[1].lower(), "application/octet-stream")
        with open(full, "rb") as fh:
            body = fh.read()
        return self._send(200, body, ctype, headers=headers)


_CONSOLE = console.Console()
console.COUNTRY = icao_country          # 1.5.0: the watch list's page shows each aircraft's flag
console.JETS = {"is_jet": is_business_jet, "registrations": registrations_of, "flown_by": flown_by}     # 1.6.0


class WallServer(ThreadingHTTPServer):
    """ThreadingHTTPServer that can also sit on an IPv6 address. 1.4.6: an address outside ALLOW_FROM is answered and
    closed before anything is read, and connections are capped, overall and per address."""
    daemon_threads = True

    def __init__(self, bind, handler):
        if ":" in bind[0]:
            self.address_family = socket.AF_INET6
        self._slots = threading.BoundedSemaphore(MAX_CONNECTIONS)
        self._per = {}
        self._per_lock = threading.Lock()
        super().__init__(bind, handler)

    @staticmethod
    def _refuse(request, status, text):
        """A short answer written straight away, then the connection closed: nothing of the request is read."""
        body = text.encode("utf-8")
        try:
            request.settimeout(2)
            request.sendall(b"HTTP/1.0 " + status + b"\r\nContent-Type: text/plain\r\nContent-Length: "
                            + str(len(body)).encode() + b"\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n" + body)
        except OSError:
            pass                                 # it left before its refusal: the connection is closed all the same

    def verify_request(self, request, client_address):
        if client_allowed(client_address[0], load_config().get("ALLOW_FROM", "private")):
            return True
        self._refuse(request, b"403 Forbidden", "This wall answers its own network only (ALLOW_FROM).")
        return False

    def process_request(self, request, client_address):
        addr = client_address[0]
        with self._per_lock:
            mine = self._per.get(addr, 0)
            busy = addr not in LOOPBACK and mine >= MAX_PER_ADDRESS
            if not busy:
                busy = not self._slots.acquire(blocking=False)
            if not busy:
                self._per[addr] = mine + 1
        if busy:
            self._refuse(request, b"503 Service Unavailable", "Too many connections at once. Try again in a few seconds.")
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self._release(addr)
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._release(client_address[0])

    def handle_error(self, request, client_address):
        """A visitor who went away mid-answer (a closed tab, a cut Wi-Fi, a connection given up) is not an error of the
        wall's: no traceback in the journal for it. Anything else is printed as before."""
        if isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            return
        super().handle_error(request, client_address)

    def _release(self, addr):
        with self._per_lock:
            n = self._per.get(addr, 0) - 1
            if n > 0:
                self._per[addr] = n
            else:
                self._per.pop(addr, None)
        self._slots.release()


def main():
    cfg = load_config()
    port = int(os.environ.get("PORT") or cfg.get("PORT") or 8080)
    bind = str(cfg.get("BIND_ADDRESS") or "0.0.0.0").strip() or "0.0.0.0"
    httpd = WallServer((bind, port), Handler)
    threading.Thread(target=farthest_watch, daemon=True).start()
    print("ZenithBoard FlightInfo %s listening on %s:%d, answering %s (config: %s)"
          % (VERSION, bind, port, cfg.get("ALLOW_FROM", "private"), CONFIG_FILE), flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        sys.exit(0)


if __name__ == "__main__":
    main()
