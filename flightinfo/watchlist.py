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
import datetime
import os
import re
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


# 1.5.3 (the owner's recording of 29 December 2026: "un vol easyJet, c'est pas une liste de surveillance"). The list's
# "Vanity Plate" holds aircraft for their registration alone (G-EZUS). An airliner there is an ordinary flight: left
# out. The companies there are read one by one from the list of that day; a name not in this set stays "private", which
# no post ever names: a person is never taken for a company.
VANITY = "Vanity Plate"
AIRLINER = re.compile(r"^(A19N|A2[01]N|A3[0-9]{2}|A35K|B7[0-9]{2}|B7[0-9][A-Z]|B3[7-9]M|BCS[13]|E1[79]0|E19[05]|E29[05]|E75[LS]|CRJ[0-9X]|AT[47][0-9]|DH8[A-D])$")
VANITY_COMPANIES = {
    "aflac", "air hamburg", "airgo flugservice", "bmw", "bretagne angleterre irlande", "business wings",
    "dawn meats group", "deer jet", "drilling systems", "execujet europe ag", "friedkin intl",
    "horizon flight training", "ineos", "j c bamford excavators", "jc bamford excavators", "luxaviation uk",
    "major aviation", "marvelair aircraft management", "pektron group", "silesian university of technology",
    "skypark uk", "skyservice business aviation", "smart jet", "union pacific railroad", "volare aviation"}


def group_of(category, cls, operator="", icao_type="", model=""):
    """The aircraft's group, or None for one the list holds that is nothing to watch (1.5.3)."""
    category = (category or "").strip()
    if category == VANITY:
        if AIRLINER.match((icao_type or "").strip().upper()) and not re.search(r"BBJ|ACJ", model or "", re.I):
            return None
        op = " ".join((operator or "").lower().split())
        if op == "federal aviation administration":
            return "state"
        return "company" if op in VANITY_COMPANIES else "private"
    if category == "Distinctive" and cls == "Mil":
        return "state"              # 1.5.3: NATO's AWACS, the USAF's RC-135 and U-2, the Navy's P-8: armed forces first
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

    def col(r, name):
        i = head.index(name) if name in head else None
        return r[i].strip() if i is not None and i < len(r) else ""
    out = []
    for r in rows[1:]:
        if len(r) <= max(ci, ca):
            continue
        h = r[ci].strip().lower()
        if len(h) != 6 or any(x not in "0123456789abcdef" for x in h):
            continue
        cat = r[ca].strip()
        g = group_of(cat, r[cc].strip() if cc is not None and cc < len(r) else "", col(r, "operator"),
                     col(r, "icao type"), col(r, "type"))
        if g is None:
            continue
        op = _clean(r[co]) if co is not None and co < len(r) else ""
        if op.lower() == "private":
            op = ""
        reg = _clean(col(r, "registration"), 12).upper()
        out.append("%s\t%s\t%s\t%s\t%s\n" % (h, g, "1" if cat in LEADERS else "0", op, "" if "?" in reg else reg))
    tmp = dst + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write("# ZenithBoard's reduced copy of plane-alert-db (ODbL 1.0): address, group, leaders, operator, registration\n")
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
                    if len(f) in (4, 5) and f[1] in GROUPS:      # four: a copy built before 1.5.3
                        rows[f[0]] = (sys.intern(f[1]), f[2] == "1", sys.intern(f[3]) if f[3] else "",
                                      f[4] if len(f) == 5 else "")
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
PASSAGE_RANGES = {"24h": 1, "7d": 7, "30d": PASSAGE_DAYS}      # 1.6.1: the page's toggle, as /stats's
# 1.6.0 (the owner, 29 December 2026: "oui fais-le"): every business jet heard, on the list or not. A group of his page
# and of the terminal only: not one of GROUPS, which the posts and the messages choose from.
BIZJET = "bizjet"
PAGE_GROUPS = GROUPS + (BIZJET,)


def _jets(stats_dir, names, rows, is_jet):
    """The addresses of the business jets of those days: no military mark, not one the list gives to a state or to a
    rescue service. Read first, for a jet whose type came on some of its days only."""
    known, jets, mil = {}, set(), set()
    for name in names:
        try:
            with open(os.path.join(stats_dir, name), encoding="utf-8") as fh:
                for line in fh:
                    f = line.rstrip("\n").split("\t")
                    h = f[0].strip().lower()
                    if len(f) > 5 and f[5].strip() == "1":
                        mil.add(h)
                    code = f[3].strip().upper() if len(f) > 3 else ""
                    if code and code not in known:
                        known[code] = bool(is_jet(code, f[4].strip() if len(f) > 4 else ""))
                    if code and known[code]:
                        jets.add(h)
        except OSError:
            continue
    return set(h for h in jets - mil if (rows.get(h) or ("",))[0] not in ("state", "rescue"))


def passages(stats_dir, table, group, days=PASSAGE_DAYS, today=None, country=None, is_jet=None,
             registrations=None, flown_by=None, rng=None, now=None):
    """{group, groups: {group: aircraft heard}, days: [YYYY-MM-DD...], aircraft: [...]} from the statistics' fleet-DAY
    files (address, callsign, altitude, type, category, military flag, HHMM last seen) and the reduced list.
    Each aircraft: {hex, reg, cc, type, callsigns, operator, presumed, leaders, listed, seen: {day: [HHMM, callsign]}},
    the most often heard first. Nothing of the list's own labels, and no position. 1.5.3: one entry per airframe, by its
    registration; and an aircraft the decoder's own database marks military that the list does not hold is with the
    states too (listed False): it was heard, and the page said nothing of it. 1.6.0, the group "bizjet": is_jet(type, category) says what one is,
    registrations(addresses) and flown_by(callsign) name those the list does not hold; the wall's server gives all three.
    1.6.1 (the owner, 31 December 2026: "que le filtre 24/7/30 soit également applicable"): rng is 24h, 7d or 30d, counted
    as /stats does: 7 and 30 calendar days ending today; 24 hours are today and what was last heard yesterday from this
    time on, the last heard first. "kept" is how many days are on the card, whatever the period."""
    if group not in PAGE_GROUPS or (group == BIZJET and not is_jet):
        group = "private"
    table._fresh()
    rows = table.rows
    now = now or datetime.datetime.now()
    day0 = today or now.strftime("%Y-%m-%d")
    try:
        names = sorted(n for n in os.listdir(stats_dir) if n.startswith("fleet-") and len(n) == 16 and n[6:] <= day0)
    except OSError:
        names = []
    kept, cut, yday = names[-max(1, min(int(days), 60)):], "", ""
    names = kept
    if rng is not None:
        rng = rng if rng in PASSAGE_RANGES else "30d"
        back = 1 if rng == "24h" else PASSAGE_RANGES[rng] - 1
        first = (datetime.datetime.strptime(day0, "%Y-%m-%d") - datetime.timedelta(days=back)).strftime("%Y-%m-%d")
        names = [n for n in kept if n[6:] >= first]
        if rng == "24h":
            cut, yday = now.strftime("%H%M"), first
    heard, per_group = {}, dict((g, set()) for g in GROUPS)
    jets = _jets(stats_dir, kept, rows, is_jet) if group == BIZJET else ()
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
                if day == yday and (len(f) < 7 or f[6].strip() < cut):
                    continue
                row = rows.get(h)
                if not row and rows and len(f) > 5 and f[5].strip() == "1":
                    row = ("state", False, "", "")
                if row:
                    per_group[row[0]].add(h)
                if group == BIZJET:
                    if h not in jets:
                        continue
                    row = row or (BIZJET, False, "", "")
                elif not row or row[0] != group:
                    continue
                f = (f + [""] * 7)[:7]
                a = heard.setdefault(h, {"hex": h, "cc": (country(h) if country else None) or None, "type": "",
                                         "callsigns": [], "leaders": row[1], "operator": row[2], "reg": row[3],
                                         "listed": h in rows, "presumed": row[0] in PRESUMED_GROUPS, "seen": {}})
                cs = f[1].strip().upper()[:8]
                if f[3].strip() and not a["type"]:
                    a["type"] = f[3].strip().upper()[:8]
                if cs and cs not in a["callsigns"]:
                    a["callsigns"].append(cs)
                hhmm = f[6].strip() if f[6].strip().isdigit() and len(f[6].strip()) == 4 else ""
                a["seen"][day] = [hhmm, cs]
    if group == BIZJET:
        regs = registrations([h for h, a in heard.items() if not a["reg"]]) if registrations else {}
        for h, a in heard.items():
            a["reg"] = a["reg"] or regs.get(h, "")
            if not a["operator"] and flown_by:          # who the callsigns say, the one most days say
                who = [w for w in (flown_by(s[1]) for s in a["seen"].values()) if w]
                a["operator"] = max(sorted(set(who)), key=who.count) if who else ""
    out = sorted(heard.values(), key=lambda a: (-len(a["seen"]), -int(max(a["seen"]).replace("-", "")), a["hex"]))
    if rng == "24h":
        out.sort(key=lambda a: max((d, s[0]) for d, s in a["seen"].items()), reverse=True)
    return {"group": group, "range": rng or "30d", "kept": len(kept), "groups": dict((g, len(s)) for g, s in per_group.items()), "days": [n[6:] for n in names],
            "aircraft": out, "listed": len(rows)}


def main(argv):
    if len(argv) == 3 and argv[0] == "build":
        print(build(argv[1], argv[2]))
        return 0
    if len(argv) == 2 and argv[0] == "count":
        t = Table(argv[1])
        t._fresh()
        n = {}
        for g in (r[0] for r in t.rows.values()):
            n[g] = n.get(g, 0) + 1
        print(" ".join("%s=%d" % (g, n.get(g, 0)) for g in GROUPS))
        return 0
    sys.stderr.write("usage: watchlist.py build SRC.csv DST.tsv | count DST.tsv\n")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
