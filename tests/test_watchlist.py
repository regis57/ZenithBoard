# SPDX-License-Identifier: GPL-3.0-or-later
"""Lot 3 (1.4): the watch list. The categories' groups, the reduced copy (never the list's labels; since 1.5.1 a
private owner's presumed name, kept for the owner's page and never given to a post), the rule in both services with the groups the owner chose on 14 December 2026, and the words."""
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "flightinfo"))
import watchlist  # noqa: E402
import social  # noqa: E402
import telegram  # noqa: E402
import post_lang  # noqa: E402

LIST = """$ICAO,$Registration,$Operator,$Type,$ICAO Type,#CMPG,$Tag 1,$#Tag 2,$#Tag 3,Category,$#Link
4B7F4C,T-785,Swiss Air Force,Dassault Falcon 900EX,F900,Mil,VIP,Gravy Train,,Other Air Forces,https://x
33ffad,MM62345,Italian Air Force,Gulfstream G650,GLF6,Mil,VIP,,,Governments,https://x
150001,RA-96012,Russia Special Flight Detachment,Ilyushin Il-96,IL96,Gov,Dictator Alert,President4Life,,Dictator Alert,https://x
3c6a01,D-HDRF,DRF Luftrettung,Airbus H145,EC45,Civ,Air Ambo,,,Flying Doctors,https://x
00a2e4,ZS-XYZ,Aeronexus,Bombardier Global 6000,GL6T,Civ,Bizjet,,,As Seen on TV,https://x
4241aa,VP-BXX,Oleg Someone,Boeing 767,B763,Civ,Oligarch,,,Oligarch,https://x
a00001,N1XX,Famous Person,Gulfstream G650,GLF6,Civ,Elon,,,Don't you know who I am?,https://x
508001,UR-XXX,Antonov Airlines,An-124,A124,Civ,Cargo,,,Ukraine,https://x
508002,UR-MIL,Ukraine Air Force,Il-76,IL76,Mil,,,,Ukraine,https://x
c00001,C-NEW,Someone New,Cessna,C172,Civ,,,,A Category Added Later,https://x
zz0001,BAD,Bad Row,X,X,Civ,,,,Historic,https://x
"""


class WatchListTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        src = os.path.join(self.d, "plane-alert-db.csv")
        with open(src, "w", encoding="utf-8") as fh:
            fh.write(LIST)
        self.out = os.path.join(self.d, "watchlist.tsv")
        self.n = watchlist.build(src, self.out)
        self._file, self._table, self._groups = social.WATCHLIST_FILE, social.WATCH, social.WATCH_GROUPS
        social.WATCH = watchlist.Table(self.out)

    def tearDown(self):
        social.WATCHLIST_FILE, social.WATCH, social.WATCH_GROUPS = self._file, self._table, self._groups
        shutil.rmtree(self.d)

    def rows(self):
        with open(self.out, encoding="utf-8") as fh:
            return [x.rstrip("\n").split("\t") for x in fh if not x.startswith("#")]

    def test_the_reduced_copy_keeps_five_columns_and_none_of_the_labels(self):
        self.assertEqual(self.n, 10)                         # the address that is not one is left out
        rows = {r[0]: r for r in self.rows()}
        self.assertEqual(rows["4b7f4c"], ["4b7f4c", "state", "0", "Swiss Air Force", "T-785"])
        self.assertEqual(rows["33ffad"][1:3], ["state", "1"])
        self.assertEqual(rows["150001"][1:3], ["state", "1"])  # the transport of a state's leaders
        self.assertEqual(rows["3c6a01"][1], "rescue")
        self.assertEqual(rows["00a2e4"][1:], ["company", "0", "Aeronexus", "ZS-XYZ"])
        # 1.5.1: private owners, and a category not read yet, keep the presumed name for the owner's page
        self.assertEqual(rows["4241aa"][1:], ["private", "0", "Oleg Someone", "VP-BXX"])
        self.assertEqual(rows["a00001"][1:], ["private", "0", "Famous Person", "N1XX"])
        self.assertEqual(rows["c00001"][1:], ["private", "0", "Someone New", "C-NEW"])
        for h in ("4241aa", "a00001", "c00001"):             # and the services, which read get(), are given none
            self.assertEqual(social.WATCH.get(h, set(watchlist.GROUPS))["operator"], "")
        self.assertEqual(social.WATCH.get("00a2e4", {"company"})["operator"], "Aeronexus")
        self.assertEqual((rows["508001"][1], rows["508002"][1]), ("company", "state"))   # by the list's own class
        with open(self.out, encoding="utf-8") as fh:
            text = fh.read()
        for word in ("Dictator", "President4Life", "Oligarch", "Gravy", "https", "Elon", "Bizjet", "Don't you know"):
            self.assertNotIn(word, text)

    def test_a_vanity_plate_is_sorted_by_who_flies_it(self):
        # 1.5.3 (the owner: "un vol easyJet, c'est pas une liste de surveillance")
        g = watchlist.group_of
        self.assertIsNone(g("Vanity Plate", "Civ", "Easyjet", "A320", "Airbus A320-214"))
        self.assertIsNone(g("Vanity Plate", "Civ", "Challenge Airlines", "B744", "Boeing 747"))
        self.assertEqual(g("Vanity Plate", "Civ", "Deer Jet", "B788", "Boeing 787-BBJ"), "company")
        self.assertEqual(g("Vanity Plate", "Civ", "Air Hamburg", "E35L", "Embraer Legacy 650"), "company")
        self.assertEqual(g("Vanity Plate", "Gov", "Federal Aviation Administration", "GLF4", ""), "state")
        for person in ("Phil Knight", "Private", "", "Someone Unknown"):
            self.assertEqual(g("Vanity Plate", "Civ", person, "GLF6", ""), "private", "never taken for a company")
        self.assertEqual(g("Climate Crisis", "Civ", "Royal Jet", "B737", ""), "company", "an airliner type elsewhere stays")
        self.assertEqual((g("Distinctive", "Mil"), g("Distinctive", "Civ")), ("state", "remarkable"))

    def test_every_category_of_the_list_read_on_14_december_has_a_group(self):
        cats = ["USAF", "Other Air Forces", "Toy Soldiers", "Police Forces", "Flying Doctors", "Oxcart", "Distinctive",
                "United States Navy", "Historic", "As Seen on TV", "Coastguard", "GAF", "Jump Johnny Jump",
                "Aerial Firefighter", "Hired Gun", "Papers Please", "Dictator Alert", "Governments",
                "United States Marine Corps", "Gunship", "Joe Cool", "UAV", "RAF", "Ptolemy would be proud",
                "Dogs with Jobs", "Other Navies", "Climate Crisis", "Special Forces", "Zoomies",
                "You came here in that thing?", "Army Air Corps", "Big Hello", "Vanity Plate", "Royal Navy Fleet Air Arm",
                "Aerobatic Teams", "Da Comrade", "Don't you know who I am?", "Perfectly Serviceable Aircraft",
                "Watch Me Fly", "Bizjets", "Ukraine", "Oligarch", "Quango", "Jesus he Knows me",
                "UK National Police Air Service", "Football", "Nuclear", "CAP", "Head of State", "PIA", "Gas Bags",
                "Royal Aircraft", "Radiohead", "Fire Fighting"]
        self.assertEqual(len(cats), 54)
        self.assertEqual([c for c in cats if c not in watchlist.CATEGORY_GROUP and c not in watchlist.BY_CLASS], [])

    def test_groups_are_read_as_written(self):
        self.assertEqual(watchlist.groups_of(None, "state,rescue"), {"state", "rescue"})
        self.assertEqual(watchlist.groups_of("none", "state"), set())
        self.assertEqual(watchlist.groups_of("State, bogus,private", ""), {"state", "private"})

    def plane(self, hex_code, **kw):
        p = {"hex": hex_code, "registration": "X-TEST", "type": "F900", "type_name": "Falcon 900", "alt_ft": 36000,
             "gs_kt": 420, "track": 90, "flight": "TEST1"}
        p.update(kw)
        return p

    def test_off_by_default_nothing_changes(self):
        c = dict(social.DEFAULTS)
        rules = social.rules_of(c)
        self.assertNotIn("watchlist", rules)
        self.assertEqual(social.interest(self.plane("4b7f4c", military=True), rules, {})[1], "military")

    def test_bluesky_speaks_of_the_owners_three_groups_only(self):
        c = dict(social.DEFAULTS, WATCHLIST="1", SOCIAL_AREA="Trémery")
        rules = social.rules_of(c)
        self.assertEqual(social.WATCH_GROUPS, {"state", "rescue", "remarkable"})
        why = lambda h: social.interest(self.plane(h), rules, {})[1]
        self.assertEqual([why(h) for h in ("4b7f4c", "33ffad", "3c6a01")], ["watchlist"] * 3)
        self.assertEqual([why(h) for h in ("00a2e4", "4241aa", "a00001", "508001")], [None] * 4)
        text = social.post_text(self.plane("4b7f4c", military=True), c, "watchlist", shape="factual")
        self.assertTrue(text.startswith("Remarkable aircraft, Swiss Air Force: Military flight"), text)
        text = social.post_text(self.plane("33ffad"), c, "watchlist", shape="factual")
        self.assertTrue(text.startswith("State aircraft of Italy, possibly carrying its leaders: "), text)
        text = social.post_text(self.plane("150001"), c, "watchlist", shape="lookup")
        self.assertTrue(text.startswith("State aircraft of Russia, possibly carrying its leaders: Look up"), text)
        self.assertNotIn("Dictator", text)

    def test_telegram_speaks_of_all_and_never_names_a_private_owner(self):
        c = dict(social.DEFAULTS, **telegram.DEFAULTS)
        c.update(WATCHLIST="1", SOCIAL_AREA="Trémery")
        rules = telegram.rules_of(c)
        self.assertEqual(social.WATCH_GROUPS, set(watchlist.GROUPS))
        said = {}
        for h in ("00a2e4", "4241aa", "a00001", "33ffad"):
            p = self.plane(h)
            why = social.interest(p, rules, {})[1]
            self.assertEqual(why, "watchlist")
            said[h] = telegram.fill("crossing", p, c, why)
        self.assertIn("An aircraft of Aeronexus, possibly carrying its leaders.", said["00a2e4"])
        self.assertIn("A remarkable aircraft.", said["4241aa"])
        self.assertIn("A state aircraft of Italy, possibly carrying its leaders.", said["33ffad"])
        for text in said.values():
            for word in ("Oleg", "Famous", "Oligarch", "Don't you know"):
                self.assertNotIn(word, text)
        c["WATCHLIST_TELEGRAM"] = "none"
        self.assertNotIn("watchlist", telegram.rules_of(c))

    def test_the_words_are_in_every_language_of_the_posts(self):
        keys = list(social.WATCH_OPENINGS.values()) + list(social.WATCH_WHY.values())
        for code in post_lang.LANGS[1:]:
            L = post_lang.get(code)
            for k in keys:
                self.assertTrue(L.words.get(k), (code, k))
        c = dict(social.DEFAULTS, WATCHLIST="1", SOCIAL_LANG="fr", SOCIAL_AREA="Trémery")
        social.rules_of(c)
        text = social.post_text(self.plane("33ffad"), c, "watchlist", shape="factual")
        self.assertRegex(text, r"^Avion d'État \(Italie\), transportant peut-être ses dirigeants[ \u00a0\u202f]: Vol TEST1")

    def test_a_list_that_is_not_plane_alert_db_is_refused(self):
        bad = os.path.join(self.d, "bad.csv")
        with open(bad, "w") as fh:
            fh.write("<html>not found</html>\n")
        with self.assertRaises(ValueError):
            watchlist.build(bad, os.path.join(self.d, "other.tsv"))
        self.assertFalse(os.path.exists(os.path.join(self.d, "other.tsv")))


if __name__ == "__main__":
    unittest.main()
