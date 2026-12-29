# SPDX-License-Identifier: GPL-3.0-or-later
"""Lot 3 (1.4): remarkable aircraft, from plane-alert-db's watch list (github.com/sdr-enthusiasts/plane-alert-db,
ODbL 1.0, credited where it is used).

The owner's count of 14 December 2026 (`zenithboard stats watchlist`, thirty-one days on the reference Pi): 622 listed
aircraft heard, 52 on a day at the median. His choice the same day:
  * Bluesky, public: the states and their armed forces, rescue and public service, the remarkable airframes. Never a
    company's or a private person's aircraft.
  * Telegram, his own chat: all of it, private owners included.
  * Words: the list's own labels never shown (*Dictator Alert*, *Oligarch* and its other jokes and judgements are
    left out: "censure les mots type dictator alert et tout ce qui est controversial"). At most "possibly carrying
    the leaders of" a country or a company ("tiens-toi à possible dirigeant de xyz pays / corporation"). Never a
    person's name in a post or a message: the operator column of the private categories names people.
  * 1.5.1 (the owner, 29 December 2026, of his own page): for private owners, companies and remarkable aircraft the
    presumed person or organisation, with the model, "c'est aussi sympa"; for the armed forces and rescue the
    organisation alone. So the operator is now kept for every group on the Pi, and Table.get() still gives none for
    a private owner: the posts and the Telegram messages, which read only get(), name no one as before.

The list is downloaded by `zenithboard watchlist on|update` and reduced here to what the services read: one line per
aircraft, its address, its group, whether its category is the transport of a state's leaders, and its operator (left
empty for a private owner). A category the list adds later and this table does not know counts as private: the
safest place for something not read yet.
"""
import csv
import os
import sys
import time

GROUPS = ("state", "rescue", "remarkable", "company", "private")
BLUESKY_DEFAULT = "state,rescue,remarkable"
TELEGRAM_DEFAULT = "state,rescue,remarkable,company,private"

# Read on 14 December 2026, category by category, with the operators each holds (the list's 54 categories).
CATEGORY_GROUP = {
    # the states and their armed forces
    "USAF": "state", "Other Air Forces": "state", "GAF": "state", "RAF": "state", "United States Navy": "state",
    "United States Marine Corps": "state", "Other Navies": "state", "Royal Navy Fleet Air Arm": "state",
    "Army Air Corps": "state", "Toy Soldiers": "state", "Special Forces": "state", "Gunship": "state", "UAV": "state",
    "Zoomies": "state", "Watch Me Fly": "state", "Nuclear": "state", "Governments": "state", "Head of State": "state",
    "Royal Aircraft": "state", "Quango": "state", "Dictator Alert": "state", "Papers Please": "state",
    "Radiohead": "state",
    # rescue and public service
    "Flying Doctors": "rescue", "Police Forces": "rescue", "UK National Police Air Service": "rescue",
    "Aerial Firefighter": "rescue", "Fire Fighting": "rescue", "Coastguard": "rescue", "Dogs with Jobs": "rescue",
    "CAP": "rescue",
    # remarkable airframes and work
    "Distinctive": "remarkable", "Historic": "remarkable", "Aerobatic Teams": "remarkable", "Hired Gun": "remarkable",
    "Oxcart": "remarkable", "Gas Bags": "remarkable", "Big Hello": "remarkable", "Ptolemy would be proud": "remarkable",
    "Perfectly Serviceable Aircraft": "remarkable",
    # companies
    "As Seen on TV": "company", "Bizjets": "company", "Climate Crisis": "company",
    # private people (their names are in the operator column: never kept)
    "Oligarch": "private", "Don't you know who I am?": "private", "Jesus he Knows me": "private", "Football": "private",
    "PIA": "private", "Vanity Plate": "private", "Jump Johnny Jump": "private", "You came here in that thing?": "private",
    "Joe Cool": "private",
}
# Two categories mix state aircraft and civil ones: the list's own class decides (Mil, Gov: state; the rest: company)
BY_CLASS = {"Ukraine", "Da Comrade"}
# The categories whose aircraft carry a state's leaders: "possibly carrying the leaders of" its country
LEADERS = {"Head of State", "Governments", "Royal Aircraft", "Dictator Alert", "Radiohead"}


def group_of(category, cls):
    category = (category or "").strip()
    if category in BY_CLASS:
        return "state" if cls in ("Mil", "Gov") else "company"
    return CATEGORY_GROUP.get(category, "private")


def groups_of(text, default):
    """'state,rescue' -> {'state','rescue'}; 'none' -> set(); words not known are left out."""
    words = [w.strip().lower() for w in str(default if text is None else text).split(",") if w.strip()]
    return set() if words == ["none"] else {w for w in words if w in GROUPS}


def _clean(text, n=60):
    return " ".join(str(text or "").replace("\t", " ").split())[:n]


def build(src, dst):
    """plane-alert-db.csv -> the reduced file the services read; returns the number of aircraft. Only the address,
    the category's group, the leaders' mark and the operator (a private owner's too since 1.5.1, for the owner's own
    page only) are kept; never the tags, the links or the images."""
    with open(src, encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh))
    head = [h.lstrip("$#").strip().lower() for h in rows[0]] if rows else []
    if "icao" not in head or "category" not in head:
        raise ValueError("not plane-alert-db's columns: " + ",".join(rows[0][:6] if rows else []))
    ci, ca = head.index("icao"), head.index("category")
    co = head.index("operator") if "operator" in head else None
    cc = head.index("cmpg") if "cmpg" in head else None
    out = []
    for r in rows[1:]:
        if len(r) <= max(ci, ca):
            continue
        h = r[ci].strip().lower()
        if len(h) != 6 or any(x not in "0123456789abcdef" for x in h):
            continue
        cat = r[ca].strip()
        g = group_of(cat, r[cc].strip() if cc is not None and cc < len(r) else "")
        op = _clean(r[co]) if co is not None and co < len(r) else ""
        if op.lower() == "private":
            op = ""
        out.append("%s\t%s\t%s\t%s\n" % (h, g, "1" if cat in LEADERS else "0", op))
    tmp = dst + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write("# ZenithBoard's reduced copy of plane-alert-db (ODbL 1.0): address, group, leaders, operator\n")
        fh.writelines(out)
    os.replace(tmp, dst)            # its mode and group are set by the shell step that calls this (lib/social.sh)
    return len(out)


class Table(object):
    """The reduced file in memory, read again when it changes (looked at once a minute at most)."""
    CHECK_S = 60

    def __init__(self, path):
        self.path, self.mtime, self.rows, self.checked = path, None, {}, 0.0

    def _fresh(self):
        now = time.time()
        if now - self.checked < self.CHECK_S and self.mtime is not None:
            return
        self.checked = now
        try:
            m = os.stat(self.path).st_mtime
        except OSError:
            self.mtime, self.rows = None, {}
            return
        if m == self.mtime:
            return
        rows = {}
        try:
            with open(self.path, encoding="utf-8") as fh:
                for line in fh:
                    if line.startswith("#"):
                        continue
                    f = line.rstrip("\n").split("\t")
                    if len(f) == 4 and f[1] in GROUPS:
                        rows[f[0]] = (sys.intern(f[1]), f[2] == "1", sys.intern(f[3]) if f[3] else "")
        except OSError:
            rows = {}
        self.mtime, self.rows = m, rows

    def get(self, hex_code, groups):
        """{group, leaders, operator} for that aircraft when its group is one of those chosen, else None."""
        if not groups:
            return None
        self._fresh()
        row = self.rows.get(str(hex_code or "").strip().lower())
        if not row or row[0] not in groups:
            return None
        # 1.5.1: a private owner's name is kept for the owner's page (passages), never given to a post or a message
        return {"group": row[0], "leaders": row[1], "operator": row[2] if row[0] != "private" else ""}

    def __len__(self):
        self._fresh()
        return len(self.rows)


# 1.5.0 (the owner, 29 December 2026: "un bilan des avions privés spéciaux ... que je peux ouvrir de la console, pas
# de diffusion"): which listed aircraft this antenna heard, day by day, for the console's own page. 1.5.1, the owner
# the same night: the operator for every group there, as the list gives it; for private owners, companies and
# remarkable aircraft it is who the list presumes flies it, and the page says "presumed".
PRESUMED_GROUPS = ("private", "company", "remarkable")
PASSAGE_DAYS = 30


def passages(stats_dir, table, group, days=PASSAGE_DAYS, today=None, country=None):
    """{group, groups: {group: aircraft heard}, days: [YYYY-MM-DD...], aircraft: [...]} from the statistics' fleet-DAY
    files (address, callsign, altitude, type, category, military flag, HHMM first seen) and the reduced list.
    Each aircraft: {hex, cc, type, callsigns, operator, presumed, leaders, seen: {day: [HHMM, callsign]}}, the most
    often heard first. Nothing of the list's own labels, and no position."""
    if group not in GROUPS:
        group = "private"
    table._fresh()
    rows = table.rows
    day0 = today or time.strftime("%Y-%m-%d")
    try:
        names = sorted(n for n in os.listdir(stats_dir) if n.startswith("fleet-") and len(n) == 16 and n[6:] <= day0)
    except OSError:
        names = []
    names = names[-max(1, min(int(days), 60)):]
    heard, per_group = {}, dict((g, set()) for g in GROUPS)
    for name in names:
        day = name[6:]
        try:
            fh = open(os.path.join(stats_dir, name), encoding="utf-8")
        except OSError:
            continue
        with fh:
            for line in fh:
                f = line.rstrip("\n").split("\t")
                h = f[0].strip().lower() if f else ""
                row = rows.get(h)
                if not row:
                    continue
                per_group[row[0]].add(h)
                if row[0] != group:
                    continue
                f = (f + [""] * 7)[:7]
                a = heard.setdefault(h, {"hex": h, "cc": (country(h) if country else None) or None, "type": "",
                                         "callsigns": [], "leaders": row[1], "operator": row[2],
                                         "presumed": row[0] in PRESUMED_GROUPS, "seen": {}})
                cs = f[1].strip().upper()[:8]
                if f[3].strip() and not a["type"]:
                    a["type"] = f[3].strip().upper()[:8]
                if cs and cs not in a["callsigns"]:
                    a["callsigns"].append(cs)
                hhmm = f[6].strip() if f[6].strip().isdigit() and len(f[6].strip()) == 4 else ""
                a["seen"][day] = [hhmm, cs]
    out = sorted(heard.values(), key=lambda a: (-len(a["seen"]), -int(max(a["seen"]).replace("-", "")), a["hex"]))
    return {"group": group, "groups": dict((g, len(s)) for g, s in per_group.items()), "days": [n[6:] for n in names],
            "aircraft": out, "listed": len(rows)}


def main(argv):
    if len(argv) == 3 and argv[0] == "build":
        print(build(argv[1], argv[2]))
        return 0
    if len(argv) == 2 and argv[0] == "count":
        t = Table(argv[1])
        t._fresh()
        n = {}
        for g, _, _ in t.rows.values():
            n[g] = n.get(g, 0) + 1
        print(" ".join("%s=%d" % (g, n.get(g, 0)) for g in GROUPS))
        return 0
    sys.stderr.write("usage: watchlist.py build SRC.csv DST.tsv | count DST.tsv\n")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
