# SPDX-License-Identifier: GPL-3.0-or-later
"""1.5.0: the watch list's page, for the console's session only (the owner, 29 December 2026)."""
import datetime
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "flightinfo"))
sys.path.insert(0, os.path.dirname(__file__))
import console          # noqa: E402
import watchlist        # noqa: E402
from test_console import TempDirs   # noqa: E402

TSV = ("3b7541\tstate\t0\tFrench Air Force\n"
       "4b1805\tstate\t1\tSwiss Government\n"
       "a00001\tprivate\t0\tJean Exemple\n"
       "a00002\tprivate\t0\t\n"
       "c00001\tcompany\t0\t\n")


def fleet(d, day, lines):
    with open(os.path.join(d, "fleet-" + day), "w") as fh:
        fh.write("".join("\t".join(x) + "\n" for x in lines))


class PassagesTests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d)
        self.tsv = os.path.join(self.d, "watchlist.tsv")
        with open(self.tsv, "w") as fh:
            fh.write(TSV)
        self.stats = os.path.join(self.d, "stats")
        os.makedirs(self.stats)
        fleet(self.stats, "2026-12-26", [("a00001", "FHJOE", "4500", "PC12", "A1", "", "0912"),
                                         ("3b7541", "CTM1024", "31000", "A332", "A5", "1", "1405"),
                                         ("4ca123", "RYR1", "37000", "B738", "A3", "", "0700")])
        fleet(self.stats, "2026-12-27", [("A00001", "", "5000", "", "", "", "1730"),
                                         ("a00002", "DABCD", "39000", "C25A", "A2", "", "2210")])
        fleet(self.stats, "2026-12-28", [("a00001", "FHJOE", "4000", "PC12", "A1", "", "0805"),
                                         ("c00001", "NJE1", "41000", "C68A", "A2", "", "1200")])
        self.table = watchlist.Table(self.tsv)

    def get(self, group, **kw):
        return watchlist.passages(self.stats, self.table, group, today="2026-12-28", **kw)

    def test_private_day_by_day_the_most_heard_first(self):
        got = self.get("private", country=lambda h: "FR" if h == "a00001" else None)
        self.assertEqual(got["days"], ["2026-12-26", "2026-12-27", "2026-12-28"])
        self.assertEqual([a["hex"] for a in got["aircraft"]], ["a00001", "a00002"])
        joe = got["aircraft"][0]
        self.assertEqual((joe["cc"], joe["type"], joe["callsigns"], joe["operator"], joe["presumed"]), ("FR", "PC12", ["FHJOE"], "Jean Exemple", True))
        self.assertEqual(joe["seen"], {"2026-12-26": ["0912", "FHJOE"], "2026-12-27": ["1730", ""], "2026-12-28": ["0805", "FHJOE"]})
        self.assertEqual(got["groups"], {"state": 1, "rescue": 0, "remarkable": 0, "company": 1, "private": 2})

    def test_the_operator_for_every_group_presumed_where_the_list_presumes(self):
        # 1.5.1 (the owner, 29 December 2026): the presumed person or organisation on his own page; states and rescue
        # are their organisation
        st = self.get("state")["aircraft"][0]
        self.assertEqual((st["operator"], st["presumed"]), ("French Air Force", False))
        self.assertEqual(self.get("private")["aircraft"][1]["operator"], "", "nothing in the list, nothing shown")
        self.assertTrue(self.get("company")["aircraft"][0]["presumed"])
        self.assertIsNone(self.table.get("a00001", {"private"})["operator"] or None, "never to a post or a message")

    def test_nothing_of_a_position_nor_of_the_lists_labels(self):
        text = json.dumps(self.get("private"))
        for word in ("lat", "lon", "Joe Cool", "Vanity", "4500", "5000"):
            self.assertNotIn(word, text)

    def test_one_entry_per_airframe_by_its_registration_and_the_military_the_list_misses(self):
        # 1.5.3 (the owner's recording, 29 December 2026)
        with open(self.tsv, "w") as fh:
            fh.write("3b7541\tstate\t0\tFrench Air Force\tF-UJCG\n4b1805\tstate\t1\tSwiss Government\n")
        fleet(self.stats, "2026-12-27", [("3b7541", "CTM2085", "31000", "A332", "A5", "1", "0800"),
                                         ("ae6d7b", "", "24000", "C30J", "A3", "1", "1010")])
        self.table = watchlist.Table(self.tsv)
        got = {a["hex"]: a for a in self.get("state")["aircraft"]}
        self.assertEqual((got["3b7541"]["reg"], got["3b7541"]["callsigns"], got["3b7541"]["listed"]), ("F-UJCG", ["CTM1024", "CTM2085"], True))
        self.assertEqual((got["ae6d7b"]["reg"], got["ae6d7b"]["listed"], got["ae6d7b"]["type"]), ("", False, "C30J"))
        self.assertNotIn("4ca123", got, "not military, not on the list")

    def test_every_business_jet_on_the_list_or_not(self):
        # 1.6.0 (the owner, 29 December 2026: "oui fais-le")
        jets = {"C25A", "C68A", "GLF6"}
        fleet(self.stats, "2026-12-27", [("a00002", "", "39000", "", "", "", "2210"), ("4d0001", "NJE4K", "41000", "GLF6", "A2", "", "0901"),
                                         ("4d0002", "ABC1", "41000", "GLF6", "A2", "1", "0902"), ("4b1805", "SUI1", "39000", "GLF6", "A2", "", "0903")])
        fleet(self.stats, "2026-12-28", [("a00002", "DABCD", "39000", "C25A", "A2", "", "1000"), ("4d0001", "NJE9P", "41000", "GLF6", "A2", "", "1100"),
                                         ("c00001", "NJE1", "41000", "C68A", "A2", "", "1200"), ("4ca123", "RYR1", "37000", "B738", "A3", "", "0700")])
        got = watchlist.passages(self.stats, self.table, "bizjet", today="2026-12-28", is_jet=lambda c, k: c in jets,
                                 registrations=lambda hs: {"4d0001": "CS-GLX"}, flown_by=lambda c: "NetJets Europe" if c.startswith("NJE") else "")
        a = {x["hex"]: x for x in got["aircraft"]}
        self.assertEqual(sorted(a), ["4d0001", "a00002", "c00001"], "no airliner, nothing military, no state's jet")
        self.assertEqual((a["4d0001"]["reg"], a["4d0001"]["operator"], a["4d0001"]["presumed"], a["4d0001"]["listed"]),
                         ("CS-GLX", "NetJets Europe", False, False))
        self.assertEqual(len(a["a00002"]["seen"]), 2, "its type came on one of its two days: both count")
        self.assertEqual(self.get("bizjet")["group"], "private", "without the wall's rules, as an unknown group")
        self.assertNotIn("bizjet", watchlist.GROUPS, "never a group of the posts")

    def test_an_unknown_group_is_private_and_the_days_are_bounded(self):
        self.assertEqual(self.get("../etc")["group"], "private")
        self.assertEqual(len(watchlist.passages(self.stats, self.table, "private", days=2, today="2026-12-28")["days"]), 2)
        self.assertEqual(watchlist.passages(self.stats, self.table, "private", today="2026-12-27")["days"][-1], "2026-12-27",
                         "a day after today is not read")

    def test_the_periods_of_the_statistics_page(self):
        # 1.6.1 (the owner, 31 December 2026): 24 h, 7 and 30 days, counted as /stats counts them
        fleet(self.stats, "2026-12-10", [("a00001", "FHJOE", "4500", "PC12", "A1", "", "0912")])
        def ask(rng, group="private", at="2026-12-28 18:00", **kw):
            now = datetime.datetime.strptime(at, "%Y-%m-%d %H:%M")
            got = watchlist.passages(self.stats, self.table, group, now=now, rng=rng, **kw)
            return got, [(a["hex"], len(a["seen"])) for a in got["aircraft"]]
        got, who = ask("30d")
        self.assertEqual((len(got["days"]), got["kept"], dict(who)["a00001"]), (4, 4, 4))
        got, who = ask("7d")
        self.assertEqual((got["range"], len(got["days"]), got["kept"], dict(who)["a00001"]), ("7d", 3, 4, 3))
        got, who = ask("24h")                       # yesterday 17:30 is out, yesterday 22:10 in; the last heard first
        self.assertEqual((got["days"], who), (["2026-12-27", "2026-12-28"], [("a00001", 1), ("a00002", 1)]))
        self.assertEqual(ask("24h", at="2026-12-28 17:00")[1], [("a00001", 2), ("a00002", 1)])
        self.assertEqual(ask("24h", at="2026-12-31 12:00")[1], [], "nothing in the day: empty, the days kept still said")
        self.assertEqual(ask("24h", at="2026-12-31 12:00")[0]["kept"], 4)
        self.assertEqual(ask("../x")[0]["range"], "30d")
        fleet(self.stats, "2026-12-28", [("c00009", "XX1", "41000", "", "A2", "", "1200")])
        fleet(self.stats, "2026-12-11", [("c00009", "XX1", "41000", "C68A", "A2", "", "1200")])
        self.assertEqual(ask("24h", "bizjet", is_jet=lambda c, k: c == "C68A")[1], [("c00009", 1)],
                         "a jet by the type of another day kept")

    def test_no_statistics_and_no_list_say_nothing_heard(self):
        got = watchlist.passages(os.path.join(self.d, "none"), watchlist.Table(os.path.join(self.d, "none.tsv")), "private")
        self.assertEqual((got["days"], got["aircraft"], got["listed"]), ([], [], 0))


class WatchlistPageTests(TempDirs):
    CFG = {"CONSOLE": "1", "STATS": "1", "WATCHLIST": "1", "THEME": "green"}

    def setUp(self):
        super().setUp()
        self.stats = os.path.join(self.root, "stats")
        os.makedirs(self.stats)
        fleet(self.stats, "2026-12-28", [("a00001", "FHJOE", "4000", "PC12", "A1", "", "0805")])
        tsv = os.path.join(self.root, "watchlist.tsv")
        with open(tsv, "w") as fh:
            fh.write(TSV)
        saved = {k: getattr(console, k) for k in ("STATS_DIR", "WATCHLIST_FILE", "WATCH")}
        self.addCleanup(lambda: [setattr(console, k, v) for k, v in saved.items()])
        console.STATS_DIR, console.WATCHLIST_FILE, console.WATCH = self.stats, tsv, watchlist.Table(tsv)
        self.c = console.Console()
        self.tok, _ = self.c.sessions.create("password", "Mac")

    def req(self, path, cookie=None, client="192.168.1.20", query=None):
        hd = {"Host": "192.168.1.196:8080", "User-Agent": "Mozilla/5.0 (Macintosh)"}
        if cookie:
            hd["Cookie"] = "zbc=" + cookie
        return self.c.handle(console.Request("GET", path, query or {}, hd, client, b"", self.CFG))

    def test_the_page_is_served_and_its_data_needs_a_session(self):
        page = self.req("/console/watchlist")
        self.assertEqual((page.code, page.file), (200, "watchlist.html"))
        self.assertIn("Content-Security-Policy", page.headers)
        self.assertEqual(self.req("/console/api/watchlist").code, 401, "signed out: nothing")
        got = self.req("/console/api/watchlist", cookie=self.tok, query={"group": ["private"]})
        self.assertEqual(got.code, 200)
        self.assertEqual((got.body["group"], got.body["theme"], got.body["on"], got.body["file"]), ("private", "green", True, True))
        self.assertEqual(got.body["aircraft"][0]["callsigns"], ["FHJOE"])

    def test_outside_the_home_network_nothing_at_all(self):
        self.assertEqual(self.req("/console/watchlist", client="8.8.8.8").code, 403)
        self.assertEqual(self.req("/console/api/watchlist", cookie=self.tok, client="8.8.8.8").code, 403)

    def test_the_console_links_it_and_the_page_holds_no_data(self):
        here = os.path.join(os.path.dirname(__file__), "..", "flightinfo", "static")
        def read(name):
            with open(os.path.join(here, name), encoding="utf-8") as fh:
                return fh.read()
        self.assertIn('"/console/watchlist"', read("console.js"))
        js = read("watchlist.js")
        self.assertIn('fetch("/console/api/watchlist?group="', js)
        self.assertIn('credentials: "same-origin"', js)
        self.assertIn('"photos/reg/"', js)                # 1.5.3: the link is there at once, nothing asked for it
        self.assertNotIn("innerHTML", js, "everything from the list goes in as text")


if __name__ == "__main__":
    unittest.main()
