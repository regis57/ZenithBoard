# SPDX-License-Identifier: GPL-3.0-or-later
"""Run: python3 -m unittest discover -s tests -v"""
import contextlib
import io
import json
import shutil
import tempfile
import os
import sys
import threading
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "flightinfo"))
import server  # noqa: E402

HERE = os.path.dirname(__file__)
LAT, LON = 49.246, 6.223


class ServerTests(unittest.TestCase):
    def test_env_parser(self):
        out = server.parse_env_text('# c\nUNITS=imperial\nLAT="49.2"\n\nBAD LINE\nX=\'y\'\n')
        self.assertEqual(out, {"UNITS": "imperial", "LAT": "49.2", "X": "y"})

    def test_haversine_and_bearing(self):
        self.assertAlmostEqual(server.haversine_km(0, 0, 0, 1), 111.195, delta=0.2)
        self.assertAlmostEqual(server.bearing_deg(0, 0, 1, 0), 0, delta=0.01)
        self.assertAlmostEqual(server.bearing_deg(0, 0, 0, 1), 90, delta=0.01)

    def test_radius_units(self):
        self.assertAlmostEqual(server.radius_to_km(10, "imperial"), 16.09344)
        self.assertEqual(server.radius_to_km(10, "metric"), 10)

    def test_build_planes(self):
        data = self._demo()
        planes, total = server.build_planes(data, LAT, LON, 10)
        self.assertEqual(total, 12)                     # no-position and stale aircraft ignored
        self.assertEqual(len(planes), 11)               # the EZY45RF at ~57 km is outside 10 km
        self.assertEqual(planes[0]["hex"], "dd0013")    # nearest first
        near, _ = server.build_planes(data, LAT, LON, 2)
        self.assertEqual([p["hex"] for p in near], ["dd0013", "3c6444", "dd0010", "3e1a2b"])
        ground = [p for p in near if p["hex"] == "3c6444"][0]
        self.assertTrue(ground["on_ground"])
        self.assertEqual(ground["alt_ft"], 0)
        far, _ = server.build_planes(data, LAT, LON, 100)
        self.assertEqual(len(far), 12)

    def _demo(self):
        with open(os.path.join(HERE, "..", "flightinfo", "demo", "aircraft.json")) as fh:
            return json.load(fh)

    def test_airline_lookup(self):
        air = {"AFR": {"name": "Air France", "iata": "AF"}}
        self.assertEqual(server.airline_for("AFR1234", air), ("AFR", {"name": "Air France", "iata": "AF"}))
        self.assertEqual(server.airline_for("afr12a ", air)[0], "AFR")
        self.assertEqual(server.airline_for("XYZ99", air), ("XYZ", None))      # unknown airline
        self.assertEqual(server.airline_for("N123AB", air), (None, None))      # registration used as callsign
        self.assertEqual(server.airline_for("", air), (None, None))

    def test_describe_type(self):
        k = server.describe_type({"t": "EC35", "category": "A7"})
        self.assertEqual((k["shape"], k["military"], k["type_name"]), ("heli", False, "Airbus H135"))
        self.assertEqual(server.describe_type({"category": "A7"})["shape"], "heli")
        self.assertEqual(server.describe_type({"t": "B748"})["variant"], "hump")
        self.assertTrue(server.describe_type({"t": "F16"})["military"])
        self.assertTrue(server.describe_type({"t": "A332", "dbFlags": 1})["military"])      # e.g. an A330 tanker
        self.assertFalse(server.describe_type({"t": "A332", "dbFlags": 0})["military"])
        self.assertEqual(server.describe_type({})["shape"], "narrow")

    def test_demo_planes(self):
        air = server.load_airlines(dict(server.DEFAULTS, DEMO="1", USER_DATA_DIR="/nonexistent"))
        planes, _ = server.build_planes(self._demo(), LAT, LON, 10, air, None, demo=True)
        by = {p["hex"]: p for p in planes}
        self.assertEqual(by["dd0001"]["airline"], "Zenith Air")
        self.assertTrue(by["dd0001"]["photo"].startswith("/demo/photos/"))
        self.assertEqual(by["dd0001"]["type_name"], "Airbus A320")
        self.assertEqual(by["3e1a2b"]["shape"], "heli")
        self.assertIsNone(by["3e1a2b"]["airline"])
        self.assertEqual((by["dd0003"]["shape"], by["dd0003"]["variant"]), ("quad", "deck"))
        self.assertEqual((by["dd0012"]["shape"], by["dd0012"]["variant"]), ("quad", "hump"))
        self.assertEqual(by["dd0010"]["shape"], "fighter")
        self.assertTrue(by["dd0010"]["military"])
        self.assertEqual(by["dd0010"]["airline"], "MILITARY")
        self.assertEqual(by["dd0011"]["shape"], "airlifter")
        self.assertIsNone(by["dd0010"]["photo"])                                  # no photo -> the wall shows its animated scene
        self.assertIsNone(by["4ca7b3"]["photo"])
        for p in planes:                                                          # every demo photo file exists
            if p["photo"]:
                self.assertTrue(os.path.isfile(os.path.join(HERE, "..", "flightinfo", p["photo"].replace("/demo/", "demo/"))), p["photo"])

    def test_photo_credit_and_link(self):
        # 0.24.5, Planespotters' photo API terms: the tablet fetches the picture from the address the API gave,
        # unchanged; the Pi neither fetches, keeps nor passes it on
        src = "https://t.plnspttrs.net/12345/1234567_abcdef_280.jpg"
        lookup = lambda h: {"url": src, "photographer": "Jane Doe", "link": "https://www.planespotters.net/photo/1"} if h == "dd0001" else None  # noqa: E731
        planes, _ = server.build_planes(self._demo(), LAT, LON, 10, {}, lookup, demo=False)
        by = {p["hex"]: p for p in planes}
        self.assertEqual(by["dd0001"]["photo"], src)
        self.assertEqual(by["dd0001"]["photo_credit"], "Jane Doe")
        self.assertEqual(by["dd0001"]["photo_link"], "https://www.planespotters.net/photo/1")
        self.assertIsNone(by["dd0002"]["photo"])

    def test_no_logo_api(self):
        self.assertFalse(hasattr(server, "find_logo"))
        self.assertNotIn("show_logos", server.public_config(dict(server.DEFAULTS)))
        self.assertNotIn("SHOW_LOGOS", server.DEFAULTS)

    def test_curated_airline_names(self):
        air = server.load_airlines(dict(server.DEFAULTS))
        self.assertEqual(air["SWR"]["name"], "Swiss")

    def test_public_config_defaults(self):
        cfg = dict(server.DEFAULTS, UNITS="bogus")
        self.assertEqual(server.public_config(cfg)["units"], "metric")
        self.assertEqual(server.public_config(dict(cfg, THEME="purple"))["theme"], "amber")   # amber is the default
        self.assertEqual(server.public_config(cfg)["radius_presets"], [1, 2, 5, 10, 15, 30, 50])


class DataFilesTest(unittest.TestCase):
    def test_every_country_of_the_address_blocks_has_its_flag(self):
        # 0.54.13 (the audit of 22-23 October 2026): nothing checked that a country the decoder can name has a flag to show
        here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "flightinfo", "data")
        with open(os.path.join(here, "icao_countries.json"), encoding="utf-8") as fh:
            codes = {b[2] for b in json.load(fh)["blocks"] if b[2]}
        self.assertGreater(len(codes), 150)
        missing = sorted(c for c in codes if not os.path.isfile(os.path.join(here, "flags", c + ".png")))
        self.assertEqual(missing, [])

    def test_the_newer_preview_is_the_one_shown(self):
        # 0.54.13: preview.png (the dots) or preview.jpg (split-flap with a map), the newer when both are there
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d)
        self.addCleanup(setattr, server, "SOCIAL_DIR", server.SOCIAL_DIR); server.SOCIAL_DIR = d
        self.assertEqual(server.social_preview_name(), "preview.png", "neither yet: the dots' name")
        for name, age in (("preview.png", 100), ("preview.jpg", 50)):
            with open(os.path.join(d, name), "wb") as fh:
                fh.write(b"x")
            os.utime(os.path.join(d, name), (time.time() - age, time.time() - age))
        self.assertEqual(server.social_preview_name(), "preview.jpg")
        os.utime(os.path.join(d, "preview.png"), None)
        self.assertEqual(server.social_preview_name(), "preview.png")


class DraftLanguageTest(unittest.TestCase):
    def test_a_language_marked_draft_is_not_offered(self):
        # 0.54.13 (the audit of 22-23 October 2026): the hold-back was checked by a grep only
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d)
        self.addCleanup(setattr, server, "I18N_DIR", server.I18N_DIR); server.I18N_DIR = d
        for code in ("fr", "de"):
            os.makedirs(os.path.join(d, code))
            with open(os.path.join(d, code, "console.json"), "w") as fh:
                fh.write("{}")
        self.assertEqual(server.web_langs(), ["en", "fr", "de"])
        open(os.path.join(d, "de", "draft.txt"), "w").close()
        self.assertEqual(server.web_langs(), ["en", "fr"])


class ThrottledLookupTests(unittest.TestCase):
    """Planespotters refuses bursts with 403, so slow lookups are spaced out and failures are retried."""

    def make(self, found_ttl=None):
        self.calls = []

        def fake(key):
            self.calls.append((key, time.monotonic()))
            if key == "ref403":
                return None, False                      # refused / no answer
            if key == "nopic":
                return None, True                       # reached, but nothing published
            return {"url": "http://x/p.jpg", "photographer": "P", "link": "l"}, True

        return server.ThrottledLookup(fake, gap=0.2, retry=0.4, miss_retry=1000, found_ttl=found_ttl)

    def test_requests_are_spaced_and_failures_retried(self):
        lk = self.make()
        for h in ("a1", "a2", "a3", "ref403", "nopic"):
            lk.get(h)
        time.sleep(1.8)
        self.assertEqual(len(self.calls), 5, "every key must be asked for exactly once")
        gaps = [self.calls[i + 1][1] - self.calls[i][1] for i in range(len(self.calls) - 1)]
        self.assertTrue(all(g >= 0.18 for g in gaps), "requests were sent too fast: %s" % gaps)

        self.assertIsNotNone(lk.get("a1"))
        self.assertIsNone(lk.cache["ref403"]["value"], "a refused lookup must not become a value")
        self.assertIsNotNone(lk.cache["ref403"]["retry_at"], "a refused lookup must stay retryable")
        self.assertIsNone(lk.cache["nopic"]["value"])

        n = len(self.calls)
        for _ in range(5):
            lk.get("a1")
            lk.get("nopic")
        time.sleep(0.5)
        self.assertEqual(len(self.calls), n, "a settled key must not be asked for again")

        lk.get("ref403")                                 # past `retry` by now
        time.sleep(0.6)
        self.assertGreater(len(self.calls), n, "a refused lookup must be retried later")

    def test_found_values_expire_when_a_ttl_is_set(self):
        lk = self.make(found_ttl=0.3)
        lk.get("x1")
        time.sleep(0.4)
        self.assertIsNotNone(lk.get("x1"), "the old value is still served while it is refreshed")
        time.sleep(0.5)
        self.assertEqual(len([c for c in self.calls if c[0] == "x1"]), 2, "a stale value must be looked up again")

    def test_the_state_says_what_the_service_last_answered(self):
        # 0.99.3: for the log line of a post without a route
        lk = self.make()
        self.assertIsNone(lk.state("a1"))
        lk.get("a1"); lk.get("ref403"); lk.get("nopic")
        self.assertEqual(lk.state("nopic"), "waiting")
        time.sleep(0.9)
        self.assertEqual((lk.state("a1"), lk.state("ref403"), lk.state("nopic")), ("found", "failed", "unknown"))
        full = server.ThrottledLookup(lambda k: (time.sleep(1), (None, True))[1], gap=0, retry=5, miss_retry=5, max_queue=1)
        for k in ("k1", "k2", "k3", "k4"):
            full.get(k)
        self.assertIn("queue full", [full.state(k) for k in ("k1", "k2", "k3", "k4")])


class RouteMissRetryTests(unittest.TestCase):
    """1.4.3 (PAL5003, 19 December 2026; RYR73JA, 0.99.3): a callsign no source knows is asked again within a passage."""

    ROUTE = {"from": {"icao": "LFML", "iata": "MRS", "name": "Marseille", "lat": 43.4393, "lon": 5.2214},
             "to": {"icao": "ELLX", "iata": "LUX", "name": "Luxembourg", "lat": 49.6233, "lon": 6.2044}}

    def test_a_missed_callsign_is_asked_again_in_minutes_not_hours(self):
        self.assertEqual(server.ROUTE_MISS_RETRY_S, 600)
        self.assertEqual(server._routes.miss_retry, server.ROUTE_MISS_RETRY_S)
        self.assertEqual(server._routes2.miss_retry, server.ROUTE_MISS_RETRY_S)

    def test_the_vrs_files_keep_their_own_longer_delay(self):
        # the files are read from memory for a day: asking sooner would read the same file
        self.assertEqual(server._routes3.miss_retry, server.VRS_MISS_RETRY_S)
        self.assertGreater(server.VRS_MISS_RETRY_S, server.ROUTE_MISS_RETRY_S)
        self.assertLessEqual(server.VRS_MISS_RETRY_S, server.VRS_FILE_TTL_S)

    def test_a_route_added_later_reaches_the_wall(self):
        calls = []
        answers = iter([(None, True), (self.ROUTE, True)])

        def fetch(key):
            calls.append(key)
            return next(answers)

        lk = server.ThrottledLookup(fetch, gap=0, retry=5, miss_retry=0.5)

        def lookup(flight):
            return lk.get(flight)
        lookup.pending, lookup.state = lk.pending, lk.state

        def ask():
            return server.checked_route("PAL5003", 49.1, 6.2, 0, 450, lookup, None)[0]

        self.assertIsNone(ask())
        time.sleep(0.2)
        self.assertEqual(lk.state("PAL5003"), "unknown")
        self.assertIsNone(ask())
        time.sleep(0.1)
        self.assertEqual(len(calls), 1, "not asked again before its delay")
        time.sleep(0.4)
        ask()                                           # past the delay: queued again, the old answer served meanwhile
        time.sleep(0.2)
        self.assertEqual(len(calls), 2)
        self.assertEqual(ask()["to"]["icao"], "ELLX", "the route found the second time is shown")


class LateRouteLogTests(unittest.TestCase):
    """1.4.4: a route that arrives on a later asking is written in the log, to count what 1.4.3's retry brings."""

    FOUND = ({"from": {"icao": "LFML"}, "to": {"icao": "ELLX"}}, True)

    def logged(self, answers, name="route (adsbdb)"):
        it = iter(answers)
        lk = server.ThrottledLookup(lambda key: next(it), gap=0, retry=0.1, miss_retry=0.2, name=name)
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            for _ in answers:
                lk.get("PAL5003")
                time.sleep(0.35)                         # past the delay each time: the next get asks again
        return buf.getvalue()

    def test_a_route_found_after_an_unknown_is_written(self):
        out = self.logged([(None, True), self.FOUND])
        self.assertIn("route (adsbdb) PAL5003: found on a later asking, ", out)
        self.assertIn(" after it was first unknown", out)

    def test_an_answer_found_at_once_is_not_written(self):
        self.assertEqual(self.logged([self.FOUND]), "")

    def test_a_key_still_unknown_is_not_written(self):
        self.assertEqual(self.logged([(None, True), (None, True)]), "")

    def test_a_failed_asking_in_between_does_not_forget_the_first_unknown(self):
        out = self.logged([(None, True), (None, False), self.FOUND])
        self.assertIn("found on a later asking", out)

    def test_a_lookup_without_a_name_says_nothing(self):
        self.assertEqual(self.logged([(None, True), self.FOUND], name=None), "")

    def test_the_three_route_sources_have_names_and_the_time_reads_well(self):
        self.assertEqual([server._routes.name, server._routes2.name, server._routes3.name],
                         ["route (adsbdb)", "route (hexdb)", "route (VRS)"])
        self.assertEqual((server._ago(45), server._ago(119), server._ago(660)), ("45 s", "119 s", "11 min"))

    def test_a_crashing_fetch_does_not_kill_the_worker(self):
        seen = []

        def fetch(key):
            seen.append(key)
            if key == "boom":
                raise RuntimeError("bad answer")
            return "ok", True

        lk = server.ThrottledLookup(fetch, gap=0.0, retry=5, miss_retry=5)
        lk.get("boom")
        lk.get("fine")
        time.sleep(0.4)
        self.assertEqual(seen, ["boom", "fine"])
        self.assertEqual(lk.peek("fine"), "ok")


    def test_a_key_turned_away_by_a_full_queue_is_asked_once_the_queue_has_room(self):
        # 0.99.14 (review B6, W3): a key refused by a full queue was given the failure's retry period, as if asked
        gate, seen = threading.Event(), []

        def fetch(key):
            seen.append(key)
            gate.wait(5)
            return "v-" + key, True

        lk = server.ThrottledLookup(fetch, gap=0.05, retry=60, miss_retry=60, max_queue=1)
        lk.get("k1")
        deadline = time.monotonic() + 2
        while not seen and time.monotonic() < deadline:
            time.sleep(0.01)                            # k1 is with the worker, blocked
        lk.get("k2")                                    # fills the queue
        lk.get("k3")                                    # turned away
        self.assertEqual(lk.state("k3"), "queue full")
        gate.set()
        deadline = time.monotonic() + 3
        while lk.peek("k3") is None and time.monotonic() < deadline:
            lk.get("k3")                                # the wall asks again on every pass
            time.sleep(0.05)
        self.assertEqual(lk.peek("k3"), "v-k3", "asked as soon as the queue had room, not a retry period later")
        self.assertEqual(seen.count("k3"), 1)

    def test_a_full_cache_drops_old_answers_never_a_queued_key(self):
        # 0.99.14 (review B6, W4): the cache was wiped whole when full, queued keys with it, so they were asked twice
        gate, seen = threading.Event(), []

        def fetch(key):
            seen.append(key)
            gate.wait(5)
            return "v-" + key, True

        lk = server.ThrottledLookup(fetch, gap=0.05, retry=60, miss_retry=60, max_entries=5)
        keys = ["k%d" % i for i in range(10)]
        for k in keys:
            lk.get(k)
        deadline = time.monotonic() + 2
        while not seen and time.monotonic() < deadline:
            time.sleep(0.01)
        gate.set()
        deadline = time.monotonic() + 5
        while len(seen) < 10 and time.monotonic() < deadline:
            for k in keys:                              # the wall asks again for what it has no answer for
                if k not in seen:
                    self.assertTrue(lk.pending(k), "%s is queued: its answer is on its way" % k)
                    lk.get(k)
            time.sleep(0.005)
        time.sleep(0.1)
        self.assertEqual(sorted(seen), keys, "every key asked exactly once")
        self.assertLessEqual(len(lk.cache), 5)
        self.assertEqual(lk.peek("k9"), "v-k9", "the latest answer is kept")
        self.assertIsNone(lk.peek("k0"), "the oldest answers go first")

    def test_a_setting_that_is_not_a_finite_number_is_no_setting(self):
        # 0.99.14 (review B6, W7): float() reads "nan" and "inf"
        for bad in ("nan", "NaN", "inf", "-inf", "x", ""):
            self.assertEqual(server.cfg_float({"RADIUS": bad}, "RADIUS", 10), 10.0, repr(bad))
        self.assertEqual(server.cfg_float({"RADIUS": "25"}, "RADIUS", 10), 25.0)

    def test_an_answer_is_never_written_with_nan(self):
        def no_constant(name):
            raise ValueError("not JSON: " + name)
        sent = {}

        class Fake(object):
            def _header_values(self, ctype, cache):
                return ctype, cache

            def send_response(self, code):
                sent["code"] = code

            def send_header(self, k, v):
                pass

            def end_headers(self):
                pass

        f = Fake()
        f.wfile = type("W", (), {"write": lambda self, b: sent.update(body=b)})()
        server.Handler._send(f, 200, {"a": float("nan"), "b": [1.5, float("inf")], "c": "x"})
        self.assertEqual(sent["code"], 200)
        self.assertEqual(json.loads(sent["body"], parse_constant=no_constant), {"a": None, "b": [1.5, None], "c": "x"})


ADSBDB_SAMPLE = {"response": {"flightroute": {
    "callsign": "DLH4YK",
    "origin": {"country_iso_name": "DE", "iata_code": "MUC", "icao_code": "EDDM", "municipality": "Munich", "name": "Munich Airport"},
    "destination": {"country_iso_name": "BG", "iata_code": "SOF", "icao_code": "LBSF", "municipality": "Sofia", "name": "Sofia Airport"}}}}


# A real adsbdb answer, read on 15 October 2026: the route comes with the airline behind the callsign.
ADSBDB_EASYJET = {"response": {"flightroute": {
    "callsign": "EZY1234", "callsign_icao": "EZY1234", "callsign_iata": "U21234",
    "airline": {"name": "easyJet", "icao": "EZY", "iata": "U2", "country": "United Kingdom", "country_iso": "GB", "callsign": "EASY"},
    "origin": {"country_iso_name": "GB", "country_name": "United Kingdom", "elevation": 135, "iata_code": "EDI", "icao_code": "EGPH",
               "latitude": 55.95015, "longitude": -3.37229, "municipality": "Edinburgh", "name": "Edinburgh Airport"},
    "destination": {"country_iso_name": "FR", "country_name": "France", "elevation": 885, "iata_code": "BSL", "icao_code": "LFSB",
                    "latitude": 47.60068, "longitude": 7.52112, "municipality": "Saint-Louis", "name": "EuroAirport Basel-Mulhouse-Freiburg"}}}}


ADSBDB_AIRLINE_JFA = {"response": [{"name": "Jetfly Aviation", "icao": "JFA", "iata": None, "country": "Luxembourg",
                                    "country_iso": "LU", "callsign": None}]}       # read on 14 November 2026
ADSBDB_AIRLINE_TAY = {"response": [{"name": "ASL Airlines Belgium", "icao": "TAY", "iata": "3V", "country": "Belgium",
                                    "country_iso": "BE", "callsign": "QUALITY"}]}


class AirlineByDesignatorTests(unittest.TestCase):
    """1.1: a callsign with no route had no airline name (the owner's `stats gaps`, 14 November 2026: forty prefixes).
    Its three letters are asked of adsbdb's airline endpoint, when AIRLINE_LOOKUP is on."""

    def setUp(self):
        with server._learned["lock"]:
            server._learned["data"].clear()
        with server._airline_names.lock:
            server._airline_names.cache.clear()

    def know(self, icao, info):
        with server._airline_names.lock:
            server._airline_names.cache[icao] = {"value": info, "retry_at": None, "queued": False, "state": None}

    def test_the_real_answers_give_the_name_and_never_the_country(self):
        self.assertEqual(server.parse_airline_name(ADSBDB_AIRLINE_JFA, "JFA"),
                         {"name": "Jetfly Aviation", "iata": None, "cc": None, "learned": True})
        self.assertEqual(server.parse_airline_name(ADSBDB_AIRLINE_TAY, "TAY"),
                         {"name": "ASL Airlines Belgium", "iata": "3V", "cc": None, "learned": True})

    def test_an_answer_that_is_not_one_name_for_these_letters_gives_none(self):
        P = server.parse_airline_name
        two = {"response": ADSBDB_AIRLINE_JFA["response"] + [{"name": "Another Company", "icao": "JFA"}]}
        same = {"response": ADSBDB_AIRLINE_JFA["response"] * 2}
        self.assertIsNone(P(two, "JFA"), "two companies under one designator: no name rather than a guess")
        self.assertEqual(P(same, "JFA")["name"], "Jetfly Aviation")
        self.assertIsNone(P(ADSBDB_AIRLINE_JFA, "TAY"), "the answer is about other letters")
        self.assertEqual(P({"response": ADSBDB_AIRLINE_JFA["response"][0]}, "JFA")["name"], "Jetfly Aviation")
        for bad in (None, {}, {"response": "unknown airline"}, {"response": []}, {"response": [None, 3]},
                    {"response": [{"icao": "JFA", "name": ""}]}, {"response": [{"icao": "JFA", "name": "x" * 61}]},
                    {"response": [{"icao": "JFA", "name": "<b>Jet</b>"}]}):
            self.assertIsNone(P(bad, "JFA"), bad)
        self.assertEqual(P({"response": [{"icao": "jfa", "name": "Jetfly Aviation Ltd.", "iata": "toolong"}]}, "JFA"),
                         {"name": "Jetfly Aviation", "iata": None, "cc": None, "learned": True})

    def test_the_name_is_asked_only_when_the_lookup_is_given(self):
        asked = []
        lookup = lambda icao: asked.append(icao) or None
        self.assertEqual(server.airline_for("JFA12K", {}), ("JFA", None))
        self.assertEqual(asked, [], "off: nothing asked")
        self.assertEqual(server.airline_for("JFA12K", {}, lookup), ("JFA", None))
        self.assertEqual(asked, ["JFA"])

    def test_the_built_in_list_and_the_route_answer_come_first(self):
        asked = []
        lookup = lambda icao: asked.append(icao) or {"name": "FROM THE LOOKUP"}
        self.assertEqual(server.airline_for("JFA1", {"JFA": {"name": "Built in"}}, lookup)[1]["name"], "Built in")
        server.learn_airline(ADSBDB_EASYJET)
        self.assertEqual(server.airline_for("EZY1", {}, lookup)[1]["name"], "easyJet")
        self.assertEqual(asked, [])

    def test_a_registration_flown_as_a_callsign_is_never_asked(self):
        asked = []
        lookup = lambda icao: asked.append(icao) or {"name": "A STRANGER"}
        for cs in ("GABCD", "FGXYZ", "OOABC", "N123AB", "", "JFA"):
            self.assertIsNone(server.airline_for(cs, {}, lookup)[1], cs)
        self.assertEqual(asked, [])

    def test_a_name_already_in_memory_is_shown_everywhere_without_asking_again(self):
        self.know("JFA", {"name": "Jetfly Aviation", "iata": None, "cc": None, "learned": True})
        self.assertEqual(server.airline_for("JFA12K", {})[1]["name"], "Jetfly Aviation")     # the statistics' reading
        self.assertIsNone(server.airline_cc("JFA", server.airline_for("JFA12K", {})[1]), "the flag stays the registration's")

    def test_only_three_letters_ever_leave(self):
        saved = server._airline_names.get
        self.addCleanup(setattr, server._airline_names, "get", saved)
        asked = []
        server._airline_names.get = lambda key: asked.append(key)
        for bad in ("JF", "JFAX", "JF1", "../x", "J FA", "JFÀ", None, ""):
            self.assertIsNone(server.lookup_airline(bad))
        server.lookup_airline(" jfa ")
        self.assertEqual(asked, ["JFA"])

    def test_the_wall_names_it_and_the_two_found_wrong_are_in_the_built_in_list(self):
        ac = {"now": 1, "aircraft": [{"hex": "4d0221", "flight": "JFA12K  ", "lat": 49.26, "lon": 6.21, "alt_baro": 30000, "seen_pos": 1}]}
        asked = []
        info = {"name": "Jetfly Aviation", "iata": None, "cc": None, "learned": True}
        off, _ = server.build_planes(ac, 49.25, 6.2, 20, {})
        on, _ = server.build_planes(ac, 49.25, 6.2, 20, {}, airline_lookup=lambda icao: asked.append(icao) or info)
        self.assertEqual((off[0]["airline"], on[0]["airline"], asked), (None, "Jetfly Aviation", ["JFA"]))
        builtin = server.load_airlines({})
        # adsbdb said "Jetairfly" (its former name) and "Pantanal Linhas Aereas" (Brazil) for the
        # two designators heard over Moselle: checked against other sources, 14 November 2026
        self.assertEqual((builtin["JAF"]["name"], builtin["PTN"]["name"]), ("TUI fly Belgium", "Platoon Aviation"))
        # 1.1.1, the rest of the owner's forty prefixes: OCN came back as "O Air" where the aircraft are Discover Airlines'
        self.assertEqual(builtin["OCN"]["name"], "Discover Airlines")

    def test_a_prefix_adsbdb_names_after_another_company_is_never_asked(self):
        # OOM ("Zoom Airlines") and ECA ("Eurocypria Airlines"): not the aircraft heard today, their right name not found
        asked = []
        lookup = lambda icao: asked.append(icao) or {"name": "A STRANGER"}
        for cs in ("OOM12A", "ECA4521"):
            self.assertEqual(server.airline_for(cs, {}, lookup), (cs[:3], None))
        self.know("OOM", {"name": "Zoom Airlines", "iata": None, "cc": None, "learned": True})
        self.assertIsNone(server.airline_for("OOM12A", {})[1], "nor shown from memory")
        self.assertEqual(asked, [])
        self.assertEqual(server.airline_for("OOM12A", {"OOM": {"name": "Named by the list"}}, lookup)[1]["name"], "Named by the list")
        self.assertEqual(server.DEFAULTS["AIRLINE_LOOKUP"], "0", "off by default")

    def test_the_handler_asks_only_with_the_setting_on_and_never_in_the_demo(self):
        import http.client, tempfile, threading
        asked = []
        data = {"now": 1, "aircraft": [{"hex": "4d0221", "flight": "JFA12K  ", "lat": 49.26, "lon": 6.21, "alt_baro": 30000, "seen_pos": 1}]}
        saved = {n: getattr(server, n) for n in ("read_aircraft", "lookup_airline", "CONFIG_FILE")}
        self.addCleanup(lambda: [setattr(server, n, v) for n, v in saved.items()])
        server.read_aircraft = lambda cfg: (data, "/run/readsb/aircraft.json")
        server.lookup_airline = lambda icao: asked.append(icao) or None
        with tempfile.NamedTemporaryFile("w", suffix=".env", delete=False) as fh:
            cfgpath = fh.name
        self.addCleanup(os.unlink, cfgpath)
        server.CONFIG_FILE = cfgpath
        httpd = server.WallServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)

        def planes(text):
            with open(cfgpath, "w") as fh:
                fh.write("LAT=49.25\nLON=6.2\nRADIUS=20\nSHOW_PHOTOS=0\nSHOW_ROUTES=0\n" + text)
            server._cfg_cache.update(mtime=None)
            c = http.client.HTTPConnection("127.0.0.1", httpd.server_address[1], timeout=5); c.request("GET", "/api/planes")
            body = json.loads(c.getresponse().read()); c.close(); return body
        self.assertEqual(len(planes("")["planes"]), 1)
        planes("AIRLINE_LOOKUP=0\n")
        self.assertEqual(asked, [], "off, and off by default: no three letters leave the Pi")
        planes("AIRLINE_LOOKUP=1\nDEMO=1\n")
        self.assertEqual(asked, [], "the demo asks nothing")
        planes("AIRLINE_LOOKUP=1\n")
        self.assertEqual(asked, ["JFA"])


class SquawkBannerTests(unittest.TestCase):
    """1.2 (asked by the owner, 26 October 2026): the wall is told of the emergency squawks heard anywhere in range, by
    the rule the Telegram service has believed them by since 0.99.6."""

    def setUp(self):
        server._wall_squawks["watch"] = server.SquawkWatch()

    def ac(self, **more):
        return dict({"hex": "4CA7B1", "flight": "EZY17QZ ", "squawk": "7700", "seen": 1, "lat": 50.04, "lon": 8.56}, **more)

    def test_a_code_is_believed_on_two_reads_or_with_the_aircrafts_own_status(self):
        data = {"aircraft": [self.ac()]}
        self.assertEqual(server.squawks_for_wall(data, 1000.0), [], "one reply decoded once can be a bad decode")
        self.assertEqual(server.squawks_for_wall(data, 1002.0), [])
        self.assertEqual(server.squawks_for_wall(data, 1005.0),
                         [{"hex": "4ca7b1", "code": "7700", "flight": "EZY17QZ", "where": {"near": "Kelsterbach"}, "plane": None}])
        server._wall_squawks["watch"] = server.SquawkWatch()
        got = server.squawks_for_wall({"aircraft": [self.ac(squawk="1000", emergency="nordo")]}, 1000.0)
        self.assertEqual([(g["hex"], g["code"], g["flight"]) for g in got], [("4ca7b1", "7600", "EZY17QZ")])

    def test_never_a_position_and_nothing_but_letters_and_figures(self):
        data = {"aircraft": [self.ac(flight="<b>x</b> EZY1\n", emergency="general")]}
        got = server.squawks_for_wall(data, 1000.0)
        self.assertEqual((got[0]["hex"], got[0]["code"], got[0]["flight"]), ("4ca7b1", "7700", "BXBEZY1"))
        self.assertEqual(set(got[0]), {"hex", "code", "flight", "where", "plane"})
        self.assertNotIn("50.04", json.dumps(got)); self.assertNotIn("8.56", json.dumps(got))

    def test_where_it_is_a_town_near_it_or_a_city_and_how_far_never_its_position(self):
        # 14 November 2026, the owner on the first banner: "what plane and where"
        server._squawk_where.clear()
        self.assertEqual(server.squawk_where(self.ac(), 1000.0), {"near": "Kelsterbach"})
        sea = server.squawk_where(self.ac(hex="4ca7b2", lat=54.5, lon=4.0), 1000.0)         # the North Sea: no town within 15 km
        self.assertEqual(set(sea), {"city", "km"})
        self.assertGreater(sea["km"], 15)
        for bad in (self.ac(hex="4ca7b3", lat=None), self.ac(hex="4ca7b4", lat="50", lon="8"), self.ac(hex="4ca7b5", lat=True, lon=8.0), {"hex": "4ca7b6"}):
            self.assertIsNone(server.squawk_where(bad, 1000.0))
        # asked every two seconds by every wall: the places are read once a minute per aircraft
        calls = []
        self.addCleanup(setattr, server, "_towns_near", server._towns_near)
        server._towns_near = lambda lat, lon, km: calls.append(1) or {"Somewhere": 1.0}
        self.assertEqual(server.squawk_where(self.ac(), 1030.0), {"near": "Kelsterbach"})
        self.assertEqual(server.squawk_where(self.ac(), 1061.0), {"near": "Somewhere"})
        self.assertEqual(len(calls), 1)

    def test_the_aircraft_is_described_as_the_wall_describes_any_other(self):
        asked = []
        got = server.squawks_for_wall({"aircraft": [self.ac(emergency="general")]}, 1000.0, describe=lambda h: asked.append(h) or {"hex": h, "type": "A320"})
        self.assertEqual((asked, got[0]["plane"]), (["4ca7b1"], {"hex": "4ca7b1", "type": "A320"}))

        def broken(h):
            raise RuntimeError("no")
        self.assertIsNone(server.squawks_for_wall({"aircraft": [self.ac(emergency="general")]}, 1001.0, describe=broken)[0]["plane"])

    def test_what_is_not_an_emergency_or_not_an_aircraft_says_nothing(self):
        rows = [self.ac(squawk="7000"), self.ac(hex="zzzzzz"), self.ac(seen=120), self.ac(seen="x"), None, "x", {}, self.ac(squawk=7700, hex="~4ca7b1")]
        for now in (1000.0, 1005.0):
            self.assertEqual(server.squawks_for_wall({"aircraft": rows}, now), [])
        for bad in (None, {}, {"aircraft": None}, {"aircraft": "x"}):
            self.assertEqual(server.squawks_for_wall(bad, 1010.0), [])
        many = {"aircraft": [self.ac(hex="4ca7%02x" % i, emergency="general") for i in range(12)]}
        self.assertEqual(len(server.squawks_for_wall(many, 1020.0)), 5, "five at most: a wall shows one at a time")

    def test_the_telegram_service_believes_by_the_same_rule(self):
        import telegram
        self.assertIs(telegram.Squawks, server.SquawkWatch)
        self.assertEqual((telegram.CONFIRM_S, telegram.STATUS_CODE, tuple(sorted(telegram.EMERGENCY))),
                         (server.SQUAWK_CONFIRM_S, server.SQUAWK_STATUS, server.SQUAWK_CODES))

    def test_the_handler_gives_them_and_the_demo_none(self):
        import http.client, tempfile, threading
        data = {"now": 1, "aircraft": [self.ac(emergency="general")]}
        saved = {n: getattr(server, n) for n in ("read_aircraft", "CONFIG_FILE")}
        self.addCleanup(lambda: [setattr(server, n, v) for n, v in saved.items()])
        server.read_aircraft = lambda cfg: (data, "/run/readsb/aircraft.json")
        with tempfile.NamedTemporaryFile("w", suffix=".env", delete=False) as fh:
            cfgpath = fh.name
        self.addCleanup(os.unlink, cfgpath)
        server.CONFIG_FILE = cfgpath
        httpd = server.WallServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)

        def get(path, text):
            with open(cfgpath, "w") as fh:
                fh.write("LAT=49.25\nLON=6.2\nRADIUS=5\nSHOW_PHOTOS=0\nSHOW_ROUTES=0\n" + text)
            server._cfg_cache.update(mtime=None)
            c = http.client.HTTPConnection("127.0.0.1", httpd.server_address[1], timeout=5); c.request("GET", path)
            body = json.loads(c.getresponse().read()); c.close(); return body
        got = get("/api/planes", "")
        self.assertEqual(got["planes"], [], "the aircraft is far outside the wall's radius")
        sq = got["squawks"]
        self.assertEqual([(s["hex"], s["code"], s["flight"], s["where"]) for s in sq], [("4ca7b1", "7700", "EZY17QZ", {"near": "Kelsterbach"})], "and heard all the same")
        self.assertEqual((sq[0]["plane"]["hex"].lower(), sq[0]["plane"]["flight"]), ("4ca7b1", "EZY17QZ"), "described as the wall describes any aircraft")
        self.assertNotIn("lat", sq[0]["plane"]); self.assertNotIn("lon", sq[0]["plane"])
        self.assertEqual(get("/api/planes", "DEMO=1\n")["squawks"], [])
        self.assertIs(get("/api/config", "")["squawk_banner"], False)
        self.assertIs(get("/api/config", "SQUAWK_BANNER=1\n")["squawk_banner"], True)
        self.assertEqual(server.DEFAULTS["SQUAWK_BANNER"], "0", "off by default")
        self.assertEqual(get("/api/config", "PRESET_KITCHEN=squawk=1 mode=flap\n")["presets"], {"kitchen": {"squawk": "1", "mode": "flap"}})


class SlowConnectionTests(unittest.TestCase):
    """1.4.6: a connection that never finishes its request is closed, an address outside ALLOW_FROM is refused before
    anything is read, connections are capped, and a body is read by one Content-Length only."""

    def start(self, allow="private", **limits):
        import tempfile, threading
        saved = {n: getattr(server, n) for n in ("CONFIG_FILE", "MAX_CONNECTIONS", "MAX_PER_ADDRESS", "LOOPBACK")}
        saved_timeout = server.Handler.timeout
        self.addCleanup(lambda: [setattr(server, n, v) for n, v in saved.items()])
        self.addCleanup(setattr, server.Handler, "timeout", saved_timeout)
        with tempfile.NamedTemporaryFile("w", suffix=".env", delete=False) as fh:
            fh.write("ALLOW_FROM=%s\n" % allow)
        self.addCleanup(os.unlink, fh.name)
        server.CONFIG_FILE = fh.name
        server._cfg_cache.update(mtime=None)
        self.addCleanup(server._cfg_cache.update, mtime=None)
        for k, v in limits.items():
            setattr(server, k, v) if k != "timeout" else setattr(server.Handler, "timeout", v)
        httpd = server.WallServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        return httpd.server_address[1]

    def silent(self, port):
        import socket
        s = socket.create_connection(("127.0.0.1", port), timeout=5)
        s.sendall(b"GET / HTTP/1.1\r\nHost: 127.0.0.1\r\n")          # its headers never end
        self.addCleanup(s.close)
        return s

    def raw(self, port, data):
        import socket
        s = socket.create_connection(("127.0.0.1", port), timeout=5)
        self.addCleanup(s.close)
        if data:
            s.sendall(data)
        out = b""
        while True:
            try:
                got = s.recv(4096)
            except OSError:
                break
            if not got:
                break
            out += got
        return out

    def test_the_defaults(self):
        self.assertEqual((server.Handler.timeout, server.MAX_CONNECTIONS, server.MAX_PER_ADDRESS), (20, 64, 16))

    def test_a_silent_connection_is_closed(self):
        port = self.start(timeout=0.5)
        s = self.silent(port)
        t = time.time()
        self.assertEqual(s.recv(100), b"", "closed by the wall")
        self.assertLess(time.time() - t, 4)

    def test_an_address_outside_allow_from_is_answered_before_it_sends_anything(self):
        port = self.start(allow="10.0.0.0/8")
        got = self.raw(port, b"")
        self.assertTrue(got.startswith(b"HTTP/1.0 403"), got[:40])
        self.assertIn(b"ALLOW_FROM", got)

    def test_one_address_cannot_take_every_connection(self):
        port = self.start(MAX_PER_ADDRESS=3, LOOPBACK=())
        for _ in range(3):
            self.silent(port)
        time.sleep(0.2)
        self.assertTrue(self.raw(port, b"").startswith(b"HTTP/1.0 503"))

    def test_the_pi_itself_is_held_only_by_the_overall_cap(self):
        port = self.start(MAX_PER_ADDRESS=2, MAX_CONNECTIONS=4)
        for _ in range(3):
            self.silent(port)
        time.sleep(0.2)
        ok = self.raw(port, b"GET /api/health HTTP/1.0\r\nHost: 127.0.0.1\r\n\r\n")
        self.assertTrue(ok.startswith(b"HTTP/1.0 200"), "the loopback is past its per-address count, the overall cap is not reached")
        self.silent(port)
        time.sleep(0.2)
        self.assertTrue(self.raw(port, b"").startswith(b"HTTP/1.0 503"), "four held: the fifth is refused")

    def test_a_slot_comes_back_when_a_connection_ends(self):
        port = self.start(MAX_PER_ADDRESS=1, LOOPBACK=())
        for _ in range(3):
            got = self.raw(port, b"GET /api/health HTTP/1.0\r\nHost: 127.0.0.1\r\n\r\n")
            self.assertTrue(got.startswith(b"HTTP/1.0 200"), got[:40])
            time.sleep(0.1)

    def test_transfer_encoding_and_two_lengths_are_refused(self):
        port = self.start()
        te = self.raw(port, b"POST /console/api/login HTTP/1.1\r\nHost: 127.0.0.1\r\nTransfer-Encoding: chunked\r\n\r\n0\r\n\r\n")
        self.assertTrue(te.startswith(b"HTTP/1.0 400"), te[:40])
        two = self.raw(port, b"POST /console/api/login HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Length: 2\r\n"
                             b"Content-Length: 40\r\n\r\n{}")
        self.assertTrue(two.startswith(b"HTTP/1.0 400"), two[:40])
        one = self.raw(port, b"GET /api/health HTTP/1.0\r\nHost: 127.0.0.1\r\n\r\n")
        self.assertTrue(one.startswith(b"HTTP/1.0 200"))


class HostileAnswerTests(unittest.TestCase):
    """1.4.6 (the owner's measure, 28 December 2026): a name from a service held the wall 17 seconds when it held 20,000
    commas. Names are cut before they are cleaned, the airline regex starts once per run, and an answer is bounded."""

    def quick(self, fn, text):
        t = time.time()
        out = fn(text)
        self.assertLess(time.time() - t, 0.5, "%s took %.2f s" % (fn.__name__, time.time() - t))
        return out

    def test_twenty_thousand_commas_are_quick(self):
        self.quick(server.clean_airline_name, "Air" + "," * 20000 + "x")
        self.quick(server.clean_airline_name, "Air" + ", " * 20000 + "x")
        self.quick(server.city_of_airport, "X" + " (" * 20000)
        self.quick(server.city_of_airport, "X" + " ," * 20000)

    def test_the_regex_alone_is_linear_on_a_run_of_commas(self):
        t = time.time()
        server._CORP_RE.sub("", "Air" + "," * 20000 + "x")
        self.assertLess(time.time() - t, 0.5)

    def test_real_names_are_cleaned_as_before(self):
        for raw, want in (("American Airlines Inc.", "American Airlines"), ("Iberia, S.A.", "Iberia"),
                          ("Lufthansa Cargo AG", "Lufthansa Cargo"), ("British Airways PLC", "British Airways"),
                          ("Acme Air Co., Ltd.", "Acme Air"), ("easyJet", "easyJet")):
            self.assertEqual(server.clean_airline_name(raw), want, raw)
        self.assertEqual(server.city_of_airport("Turin Airport (Caselle Airport)"), "Turin")
        self.assertEqual(server.city_of_airport("Frankfurt-Hahn Airport"), "Frankfurt-Hahn")

    def test_a_bracket_left_open_by_the_cut_goes(self):
        name = "Madrid Airport (" + "Adolfo Suarez Madrid-Barajas " * 6 + ")"
        self.assertGreater(len(name), server.AIRPORT_NAME_MAX)
        self.assertEqual(server.city_of_airport(name), "Madrid")

    def test_an_answer_past_its_bound_is_refused(self):
        import io
        self.assertEqual(server._json_answer(io.BytesIO(b'{"a": 1}')), {"a": 1})
        with self.assertRaises(ValueError):
            server._json_answer(io.BytesIO(b'{"a": "' + b"x" * server.JSON_MAX + b'"}'))


class PhotoPageTests(unittest.TestCase):
    """1.5.2: the watch list's page asks for its photos through the wall's lookup, a few at a time."""

    def test_a_few_at_a_time_then_the_link(self):
        import threading
        go, saved = threading.Event(), server._photos
        self.addCleanup(setattr, server, "_photos", saved)
        link = "https://www.planespotters.net/photo/1/x"

        def fetch(h):
            go.wait(5)
            return (None if h == "ffffff" else {"url": "u", "link": link}), True
        server._photos = server.ThrottledLookup(fetch, gap=0, retry=60, miss_retry=60)
        keys = ["%06x" % i for i in range(30)] + ["ffffff"]
        self.assertEqual([server.photo_page(k) for k in keys], [(None, True)] * 31, "all still to come")
        self.assertLessEqual(server._photos.backlog(), server.PHOTO_PAGE_BACKLOG, "the wall never waits behind the page")
        go.set()
        end = time.time() + 5
        while time.time() < end and any([server.photo_page(k)[1] for k in keys]):
            time.sleep(0.02)
        self.assertEqual(server.photo_page(keys[0]), (link, False))
        self.assertEqual(server.photo_page("ffffff"), (None, False), "no photo: answered, nothing to wait for")


class LearnedAirlineTests(unittest.TestCase):
    """0.17.0: a callsign outside the built-in list gets its airline name from the route answer the wall already asks for."""

    def setUp(self):
        with server._learned["lock"]:
            server._learned["data"].clear()

    def test_the_real_answer_names_the_airline(self):
        self.assertEqual(server.parse_airline(ADSBDB_EASYJET), {"icao": "EZY", "name": "easyJet", "iata": "U2", "cc": "GB"})
        self.assertEqual(server.parse_route(ADSBDB_EASYJET)["to"]["iata"], "BSL")     # the route still comes out of the same answer

    def test_learned_name_shows_for_every_callsign_of_that_prefix(self):
        self.assertEqual(server.airline_for("EZY52AB", {}), ("EZY", None))            # not in the built-in list: bare
        server.learn_airline(ADSBDB_EASYJET)
        self.assertEqual(server.airline_for("EZY52AB", {}), ("EZY", {"name": "easyJet", "iata": "U2", "cc": "GB", "learned": True}))
        self.assertEqual(server.airline_for("EZY1", {}), ("EZY", {"name": "easyJet", "iata": "U2", "cc": "GB", "learned": True}))
        self.assertEqual(server.airline_for("RYR1", {}), ("RYR", None))              # another prefix learns nothing from it

    def test_builtin_list_wins_over_what_was_learned(self):
        server.learn_airline(ADSBDB_EASYJET)
        self.assertEqual(server.airline_for("EZY1", {"EZY": {"name": "EASYJET SHORT", "iata": "U2"}})[1]["name"], "EASYJET SHORT")

    def test_corporate_suffixes_are_dropped_and_broken_answers_teach_nothing(self):
        self.assertEqual(server.clean_airline_name("American Airlines Inc."), "American Airlines")
        self.assertEqual(server.clean_airline_name("Lufthansa Cargo AG"), "Lufthansa Cargo")
        self.assertEqual(server.clean_airline_name("  Air  France "), "Air France")
        for bad in ({"response": "unknown callsign"}, {"response": {"flightroute": {"airline": {"name": "X", "icao": "TOOLONG"}}}},
                    {"response": {"flightroute": {"airline": {"icao": "ABC", "name": ""}}}}, None, "garbage"):
            self.assertIsNone(server.learn_airline(bad))
        self.assertEqual(server._learned["data"], {})

    def test_the_wall_shows_the_learned_name(self):
        server.learn_airline(ADSBDB_EASYJET)
        ac = {"hex": "4071f1", "flight": "EZY52AB ", "lat": 49.7, "lon": 6.2, "seen_pos": 1, "alt_baro": 35000, "gs": 440, "track": 90}
        planes, _ = server.build_planes({"aircraft": [ac]}, 49.6, 6.1, 100, airlines={})
        self.assertEqual(planes[0]["airline"], "easyJet")
        self.assertEqual(planes[0]["airline_icao"], "EZY")


class OnlyHexTest(unittest.TestCase):
    """0.18.2: social sharing asks the wall about one far aircraft (a range record) without setting off lookups
    for everything in between."""

    def test_only_that_aircraft_and_no_lookup_for_the_others(self):
        asked = []
        data = {"aircraft": [{"hex": "aaaaaa", "lat": 49.61, "lon": 6.13, "seen_pos": 1, "flight": "AAA1"},
                             {"hex": "bbbbbb", "lat": 49.62, "lon": 6.14, "seen_pos": 1, "flight": "BBB2"}]}
        planes, total = server.build_planes(data, 49.6, 6.13, 500, route_lookup=lambda cs: asked.append(cs), only_hex="bbbbbb")
        self.assertEqual([p["hex"] for p in planes], ["bbbbbb"])
        self.assertEqual(asked, ["BBB2"])
        self.assertEqual(total, 2)


class HelicopterEnvelopeTest(unittest.TestCase):
    """1.2.3: EJU5435 at 36,000 ft and 355 kt was posted as a helicopter, OE-XPE, AS-350 (the owner's Bluesky,
    9 December 2026): the database's airframe for that address was not the one flying."""

    def _plane(self, **ac):
        base = {"hex": "440abc", "flight": "EJU5435 ", "lat": 49.2, "lon": 6.2, "seen_pos": 1, "track": 170,
                "r": "OE-XPE", "t": "AS50", "category": "A3"}
        base.update(ac)
        photo = lambda h: {"url": "https://cdn.example/p.jpg", "photographer": "X", "link": "https://example/p"}
        return server.build_planes({"aircraft": [base]}, 49.25, 6.2, 50, {}, photo)[0][0]

    def test_a_jet_filed_as_a_helicopter_loses_the_wrong_airframe(self):
        p = self._plane(alt_baro=36000, gs=355)
        self.assertEqual(p["shape"], "narrow")             # from the transponder's own category, A3
        self.assertIsNone(p["registration"])
        self.assertIsNone(p["type"])
        self.assertFalse(p["type_name"])
        self.assertIsNone(p["photo"])
        self.assertEqual(p["type_doubt"], "OE-XPE AS50")

    def test_speed_alone_is_enough(self):
        self.assertEqual(self._plane(alt_baro=9000, gs=300)["shape"], "narrow")

    def test_a_real_helicopter_stays_one(self):
        p = self._plane(alt_baro=1500, gs=110, category="A7")
        self.assertEqual((p["shape"], p["registration"], p["type"]), ("heli", "OE-XPE", "AS50"))
        self.assertIsNone(p["type_doubt"])
        self.assertTrue(p["photo"])
        self.assertEqual(self._plane(alt_baro="ground", gs=None)["shape"], "heli")

    def test_a_tilt_rotor_is_not_judged_by_it(self):
        p = self._plane(alt_baro=24000, gs=270, t="V22", r="168000", category="A3")
        self.assertEqual((p["shape"], p["variant"]), ("heli", "tilt"))

    def test_the_envelope(self):
        heli = {"shape": "heli", "variant": None}
        self.assertTrue(server.beyond_helicopter(heli, 36000, 355))
        self.assertFalse(server.beyond_helicopter(heli, 25000, 250))
        self.assertFalse(server.beyond_helicopter(heli, None, float("nan")))
        self.assertFalse(server.beyond_helicopter({"shape": "narrow"}, 36000, 450))


class RouteTests(unittest.TestCase):
    def test_a_callsign_s_other_leg_is_not_this_flight(self):
        # 0.99.2, the owner's post of 28 October 2026: CCA897 (Beijing → Madrid → São Paulo) over the Moselle, heading
        # south-west, was posted "Madrid → São Paulo": a point 1 240 km short of Madrid fitted the long leg's corridor
        mad = {"iata": "MAD", "lat": 40.4719, "lon": -3.5626}
        gru = {"iata": "GRU", "lat": -23.4356, "lon": -46.4731}
        pek = {"iata": "PEK", "lat": 40.0801, "lon": 116.5846}
        self.assertIsNone(server.route_plausible({"from": mad, "to": gru}, 49.2, 6.3, 225, 492), "not there yet")
        self.assertTrue(server.route_plausible({"from": pek, "to": mad}, 49.2, 6.3, 225, 492), "the leg it is on")
        self.assertIsNone(server.route_plausible({"from": pek, "to": mad}, 38.9, -9.5, 230, 480), "past the destination")
        self.assertTrue(server.route_plausible({"from": mad, "to": gru}, 38.9, -9.5, 230, 480))
        # just after take-off, a turn back over the field is still the flight
        self.assertTrue(server.route_plausible({"from": mad, "to": gru}, 40.7, -3.4, 60, 250))

    def test_parse_real_adsbdb_answer(self):
        r = server.parse_route(ADSBDB_SAMPLE)
        self.assertEqual(r["from"], {"iata": "MUC", "icao": "EDDM", "name": "Munich Airport", "city": "Munich", "country": "DE"})
        self.assertEqual(r["to"]["iata"], "SOF")

    def test_parse_unknown_or_broken_answers(self):
        self.assertIsNone(server.parse_route({"response": "unknown callsign"}))
        self.assertIsNone(server.parse_route({"response": {"flightroute": {}}}))
        self.assertIsNone(server.parse_route("garbage"))
        self.assertIsNone(server.parse_route(None))
        half = server.parse_route({"response": {"flightroute": {"origin": {"municipality": "Metz"}}}})
        self.assertEqual(half["from"]["city"], "Metz")
        self.assertIsNone(half["to"])

    def test_implausible_routes_are_dropped(self):
        def ap(code, lat, lon, city=""):
            return {"iata": code, "icao": "", "name": code + " Airport", "city": city or code, "country": "", "lat": lat, "lon": lon}
        ema, lux = ap("EMA", 52.83, -1.33), ap("LUX", 49.63, 6.20)
        mad, mxp = ap("MAD", 40.49, -3.57), ap("MXP", 45.63, 8.72)
        ok = server.route_plausible
        # the same airport twice (a real case: East Midlands to East Midlands)
        self.assertIsNone(ok({"from": ema, "to": dict(ema)}, 49.3, 6.3, 60, 250))
        # LUX-EMA seen near the line, heading to EMA (west-north-west): kept
        r = {"from": lux, "to": ema}
        self.assertIs(ok(r, 50.5, 4.0, 300, 250), r)
        # Madrid-Milan, but the aircraft is far north of that line over Lorraine: dropped
        self.assertIsNone(ok({"from": mad, "to": mxp}, 49.0, 6.5, 120, 450))
        # on the Madrid-Milan line: kept
        r = {"from": mad, "to": mxp}
        self.assertIs(ok(r, 43.0, 3.0, 65, 450), r)
        # on the line but flying the other way (callsign reused for the return leg): dropped
        self.assertIsNone(ok(r, 43.0, 3.0, 245, 450))
        # no airport position (older cache / odd answer): cannot check, kept
        r2 = {"from": {"city": "A"}, "to": {"city": "B"}}
        self.assertIs(ok(r2, 49.0, 6.0, 0, 400), r2)
        self.assertIsNone(ok(None, 49.0, 6.0))
        # just after take-off the heading may point anywhere: not judged near the airports
        r = {"from": lux, "to": ema}
        self.assertIs(ok(r, 49.7, 6.3, 150, 180), r)
        # only one end known: kept
        r3 = {"from": lux, "to": None}
        self.assertIs(ok(r3, 40.0, 0.0, 0, 400), r3)

    def test_parse_keeps_airport_position_only_when_given(self):
        a = dict(ADSBDB_SAMPLE["response"]["flightroute"]["origin"], latitude=48.35, longitude=11.78)
        r = server.parse_route({"response": {"flightroute": {"origin": a, "destination": ADSBDB_SAMPLE["response"]["flightroute"]["destination"]}}})
        self.assertEqual((r["from"]["lat"], r["from"]["lon"]), (48.35, 11.78))
        self.assertNotIn("lat", r["to"])

    def test_build_planes_drops_a_route_that_cannot_be_this_flight(self):
        ema = {"iata": "EMA", "icao": "EGNX", "name": "East Midlands", "city": "East Midlands", "country": "GB", "lat": 52.83, "lon": -1.33}
        data = {"aircraft": [{"hex": "4b0001", "flight": "LGL12", "lat": 49.25, "lon": 6.22, "seen_pos": 0, "track": 60, "gs": 250}]}
        planes, _ = server.build_planes(data, 49.246, 6.223, 10, {}, None, False, None, lambda cs: {"from": ema, "to": dict(ema)})
        self.assertIsNone(planes[0]["route"])

    def test_hexdb_route_parsing(self):
        self.assertEqual(server.parse_hexdb_route("EGNX-ELLX-EGNX"), [("EGNX", "ELLX"), ("ELLX", "EGNX")])
        self.assertEqual(server.parse_hexdb_route("EIDW-EGLL"), [("EIDW", "EGLL")])
        for bad in ("", None, "EIDW", "EIDW-", "EIDW-EGLL-<script>", "EIDWX-EGLL", "EGNX-EGNX", "A-B-C-D-E-F-G-H"):
            self.assertEqual(server.parse_hexdb_route(bad), [], bad)

    def test_second_opinion_from_hexdb_is_cached_and_lean(self):
        calls = []
        airports = {"EGNX": (52.83, -1.33), "ELLX": (49.63, 6.20), "EGLL": (51.47, -0.46)}

        def fake(path):
            calls.append(path)
            if path.startswith("/route/icao/"):
                return {"flight": "LGL12", "route": "EGNX-ELLX-EGNX"}
            code = path.rsplit("/", 1)[1]
            lat, lon = airports[code]
            return {"icao": code, "airport": code + " Airport", "location": code + " City", "country_code": "XX", "latitude": lat, "longitude": lon}
        real, server._hexdb_json = server._hexdb_json, fake
        server._airport_cache.clear()
        try:
            value, ok = server._route2_api("LGL12")
            self.assertTrue(ok)
            self.assertEqual([(r["from"]["icao"], r["to"]["icao"]) for r in value], [("EGNX", "ELLX"), ("ELLX", "EGNX")])
            n = len(calls)
            self.assertEqual(n, 1 + 2, "one route request and one per DISTINCT airport (2), not per leg end: %s" % calls)
            server._route2_api("LGL12")
            self.assertEqual(len(calls), n + 1, "the airports are remembered: only the route is asked again")
            # an unreachable service is "no answer", never "not found"
            def down(path):
                raise OSError("no internet")
            server._hexdb_json = down
            server._airport_cache.clear()
            self.assertEqual(server._route2_api("LGL12"), (None, False))
        finally:
            server._hexdb_json = real
            server._airport_cache.clear()

    def test_a_town_for_hexdbs_airports(self):
        # 0.25.3, the real hexdb answers behind the posts: an airport's name and position, no town ("location" absent)
        self.assertEqual(server.city_of_airport("Brussels South Charleroi Airport", 50.4592, 4.45382), "Charleroi")
        self.assertEqual(server.city_of_airport("Turin Airport (Caselle Airport)", 45.2008, 7.64963), "Turin")
        self.assertEqual(server.city_of_airport("Weeze Airport (Niederrhein Airport)", 51.6024, 6.14217), "Weeze")
        self.assertEqual(server.city_of_airport("Palma de Mallorca Airport", 39.5517, 2.73881), "Palma de Mallorca")
        self.assertEqual(server.city_of_airport("Frankfurt-Hahn Airport", 49.9487, 7.26389), "Frankfurt-Hahn")
        self.assertEqual(server.city_of_airport("London Stansted Airport", 51.885, 0.235), "London Stansted")
        # 0.25.4, a real post: KLM105 read "Amsterdam Schiphol -> Cape Town"
        self.assertEqual(server.city_of_airport("Amsterdam Airport Schiphol", 52.3086, 4.76389), "Amsterdam")
        self.assertEqual(server.city_of_airport("Paris Charles de Gaulle Airport", 49.0097, 2.54778), "Paris Charles de Gaulle")
        self.assertEqual(server.city_of_airport("Milan-Malpensa Airport", 45.6306, 8.72811), "Milan-Malpensa")
        self.assertEqual(server.city_of_airport("Turin Airport (Caselle Airport)"), "Turin", "without a position")
        self.assertEqual(server.city_of_airport(""), "")
        real, server._hexdb_json = server._hexdb_json, lambda path: {
            "country_code": "BE", "region_name": "Hainaut", "iata": "CRL", "icao": "EBCI",
            "airport": "Brussels South Charleroi Airport", "latitude": 50.4592, "longitude": 4.45382}
        server._airport_cache.clear()
        try:
            a = server._hexdb_airport("EBCI")
            self.assertEqual((a["city"], a["name"]), ("Charleroi", "Brussels South Charleroi Airport"))
        finally:
            server._hexdb_json = real
            server._airport_cache.clear()

    def test_the_small_words_of_a_town_in_lower_case(self):
        # 0.25.3: adsbdb writes "Palma De Mallorca"; the town writes "Palma de Mallorca"
        self.assertEqual(server.tidy_place("Palma De Mallorca"), "Palma de Mallorca")
        self.assertEqual(server.tidy_place("Frankfurt Am Main"), "Frankfurt am Main")
        self.assertEqual(server.tidy_place("La Rochelle"), "La Rochelle")
        self.assertEqual(server.tidy_place("Metz"), "Metz")
        a = server._airport({"municipality": "Palma De Mallorca", "name": "Palma de Mallorca Airport", "icao_code": "LEPA"})
        self.assertEqual(a["city"], "Palma de Mallorca")

    def test_wall_takes_the_second_opinion_only_when_the_first_is_wrong(self):
        ema = {"iata": "EMA", "icao": "EGNX", "name": "East Midlands", "city": "East Midlands", "country": "GB", "lat": 52.83, "lon": -1.33}
        lux = {"iata": "LUX", "icao": "ELLX", "name": "Luxembourg", "city": "Luxembourg", "country": "LU", "lat": 49.63, "lon": 6.20}
        data = {"aircraft": [{"hex": "4b0001", "flight": "LGL12", "lat": 50.6, "lon": 3.9, "seen_pos": 0, "track": 300, "gs": 250}]}
        asked = []
        def second(cs):
            asked.append(cs)
            return [{"from": ema, "to": lux}, {"from": lux, "to": ema}]
        planes, _ = server.build_planes(data, 50.6, 3.9, 10, {}, None, False, None, lambda cs: {"from": ema, "to": dict(ema)}, None, second)
        self.assertEqual(planes[0]["route"]["to"]["icao"], "EGNX", "the leg the aircraft is really on (LUX to EMA, heading west-north-west)")
        self.assertEqual(planes[0]["route"]["from"]["icao"], "ELLX")
        # the first answer is fine: the second service is not even asked
        asked.clear()
        good = {"from": lux, "to": ema}
        planes, _ = server.build_planes(data, 50.6, 3.9, 10, {}, None, False, None, lambda cs: good, None, second)
        self.assertEqual(asked, [])
        self.assertIs(planes[0]["route"], good)
        # nothing plausible from either: empty
        planes, _ = server.build_planes(data, 50.6, 3.9, 10, {}, None, False, None, lambda cs: {"from": ema, "to": dict(ema)}, None, lambda cs: None)
        self.assertIsNone(planes[0]["route"])
        # a second opinion that cannot be checked (no airport positions) is not believed
        unchecked = [{"from": {"city": "A"}, "to": {"city": "B"}}]
        planes, _ = server.build_planes(data, 50.6, 3.9, 10, {}, None, False, None, lambda cs: {"from": ema, "to": dict(ema)}, None, lambda cs: unchecked)
        self.assertIsNone(planes[0]["route"])

    def test_hexdb_is_asked_when_adsbdb_does_not_know_the_callsign(self):
        # 0.99.3, the owner's posts of 29 October 2026: EZY41AY over Trémery heading south-east, unknown to adsbdb;
        # hexdb (asked by hand that morning) had EGGW-LSZH, Luton -> Zurich
        ltn = {"iata": "LTN", "icao": "EGGW", "city": "Luton", "lat": 51.8747, "lon": -0.3683}
        zrh = {"iata": "ZRH", "icao": "LSZH", "city": "Zurich", "lat": 47.4647, "lon": 8.5492}
        data = {"aircraft": [{"hex": "4ca001", "flight": "EZY41AY", "lat": 49.24, "lon": 6.23, "seen_pos": 0, "track": 140, "gs": 478}]}
        first = lambda cs: None
        first.pending = lambda cs: False
        first.state = lambda cs: "unknown"
        asked = []
        def second(cs):
            asked.append(cs)
            return [{"from": ltn, "to": zrh}]
        second.pending = lambda cs: False
        second.state = lambda cs: "found"
        planes, _ = server.build_planes(data, 49.25, 6.2, 50, {}, None, False, None, first, None, second)
        self.assertEqual(asked, ["EZY41AY"])
        self.assertEqual(planes[0]["route"]["to"]["iata"], "ZRH")
        self.assertIsNone(planes[0]["route_why"])
        # adsbdb did not answer at all (timeout): hexdb is not asked, adsbdb is asked again in a minute
        asked.clear()
        first.state = lambda cs: "failed"
        planes, _ = server.build_planes(data, 49.25, 6.2, 50, {}, None, False, None, first, None, second)
        self.assertEqual(asked, [])
        self.assertIsNone(planes[0]["route"])
        self.assertEqual(planes[0]["route_why"], "adsbdb did not answer")

    def test_a_missing_route_says_why(self):
        # RYR95AL, 29 October 2026: adsbdb and hexdb both say Bergamo -> Cologne, the aircraft flies south over Metz
        bgy = {"iata": "BGY", "icao": "LIME", "city": "Bergamo", "lat": 45.6739, "lon": 9.70417}
        cgn = {"iata": "CGN", "icao": "EDDK", "city": "Cologne", "lat": 50.8659, "lon": 7.14274}
        data = {"aircraft": [{"hex": "4ca002", "flight": "RYR95AL", "lat": 49.24, "lon": 6.23, "seen_pos": 0, "track": 180, "gs": 414}]}
        first = lambda cs: {"from": bgy, "to": cgn}
        first.pending = lambda cs: False
        first.state = lambda cs: "found"
        second = lambda cs: [{"from": bgy, "to": cgn}]
        second.pending = lambda cs: False
        second.state = lambda cs: "found"
        planes, _ = server.build_planes(data, 49.25, 6.2, 50, {}, None, False, None, first, None, second)
        self.assertIsNone(planes[0]["route"])
        self.assertEqual(planes[0]["route_why"], "adsbdb gave a route this aircraft cannot be on, hexdb gave a route this aircraft cannot be on")
        # neither knows it
        first = lambda cs: None
        first.pending = lambda cs: False
        first.state = lambda cs: "unknown"
        second = lambda cs: None
        second.pending = lambda cs: False
        second.state = lambda cs: "unknown"
        planes, _ = server.build_planes(data, 49.25, 6.2, 50, {}, None, False, None, first, None, second)
        self.assertEqual(planes[0]["route_why"], "adsbdb did not know the callsign, hexdb did not know the callsign")
        # still on its way: said so (0.99.4: social posts after two minutes anyway), and routes off: nothing to say
        second.pending = lambda cs: True
        planes, _ = server.build_planes(data, 49.25, 6.2, 50, {}, None, False, None, first, None, second)
        self.assertEqual((planes[0]["pending"], planes[0]["route_why"]), (["route"], "adsbdb did not know the callsign, hexdb's answer still on its way"))
        planes, _ = server.build_planes(data, 49.25, 6.2, 50, {}, None, False, None, None, None, None)
        self.assertIsNone(planes[0]["route_why"])

    def test_a_post_before_the_answer_says_it_was_still_on_its_way(self):
        # 0.99.4, EJU81FR at 21:27 on 29 October 2026: posted after the two-minute wait with hexdb's answer (Brussels ->
        # Nice) still on its way, and the log said nothing
        data = {"aircraft": [{"hex": "440001", "flight": "EJU81FR", "lat": 49.3, "lon": 6.2, "seen_pos": 0, "track": 160, "gs": 492}]}
        first = lambda cs: None
        first.pending = lambda cs: False
        first.state = lambda cs: "unknown"
        second = lambda cs: None
        second.pending = lambda cs: True
        second.state = lambda cs: "waiting"
        second.backlog = lambda: 14
        planes, _ = server.build_planes(data, 49.25, 6.2, 50, {}, None, False, None, first, None, second)
        self.assertEqual(planes[0]["pending"], ["route"])
        self.assertEqual(planes[0]["route_why"], "adsbdb did not know the callsign, hexdb's answer still on its way (14 lookups queued)")
        first.pending = lambda cs: True
        first.state = lambda cs: "waiting"
        first.backlog = lambda: 3
        planes, _ = server.build_planes(data, 49.25, 6.2, 50, {}, None, False, None, first, None, second)
        self.assertEqual(planes[0]["route_why"], "adsbdb's answer still on its way (3 lookups queued)")

    def test_a_registration_is_said_not_looked_up_rather_than_not_asked(self):
        # 0.99.4: "adsbdb was not asked" for T7NYD or 399127 read like a fault
        self.assertEqual(server.lookup_route.state("T7NYD"), "not an airline callsign")
        self.assertEqual(server.lookup_route.state(""), "no callsign")
        data = {"aircraft": [{"hex": "399127", "lat": 49.3, "lon": 6.2, "seen_pos": 0, "track": 160, "gs": 200},
                             {"hex": "4d0001", "flight": "T7NYD", "lat": 49.31, "lon": 6.2, "seen_pos": 0, "track": 160, "gs": 200}]}
        planes, _ = server.build_planes(data, 49.25, 6.2, 50, {}, None, False, None, server.lookup_route, None, None)
        whys = sorted(p["route_why"] for p in planes)
        self.assertEqual(whys, ["no callsign, routes are looked up for airline callsigns only",
                                "not an airline callsign, routes are looked up for airline callsigns only"])

    def test_only_airline_callsigns_are_looked_up(self):
        asked = []
        real = server._routes
        server._routes = type("Fake", (), {"get": staticmethod(lambda k: asked.append(k) or {"from": None, "to": None})})()
        try:
            for cs in ("DLH4YK", "RYR8WL", "EZY45RF", "ZZA210", "dlh4yk ", "DEZPA", "N123AB", "D-EZPA", "", None, "SAMU34"):
                server.lookup_route(cs)
        finally:
            server._routes = real
        self.assertEqual(asked, ["DLH4YK", "RYR8WL", "EZY45RF", "ZZA210", "DLH4YK"])   # SAMU34: four letters, not an airline callsign

    def test_build_planes_uses_demo_route_then_lookup(self):
        data = {"aircraft": [
            {"hex": "dd0001", "flight": "ZZA210", "lat": 49.25, "lon": 6.22, "seen_pos": 0, "demo_route": {"from": {"city": "A"}, "to": {"city": "B"}}},
            {"hex": "3c6444", "flight": "DLH4YK", "lat": 49.26, "lon": 6.22, "seen_pos": 0},
            {"hex": "aaaaaa", "flight": "", "lat": 49.27, "lon": 6.22, "seen_pos": 0}]}
        asked = []
        planes, _ = server.build_planes(data, 49.246, 6.223, 10, {}, None, True, None, lambda cs: asked.append(cs) or {"from": {"city": "MUNICH"}, "to": None})
        by = {p["hex"]: p for p in planes}
        self.assertEqual(by["dd0001"]["route"]["to"]["city"], "B", "a demo route wins")
        self.assertEqual(by["3c6444"]["route"]["from"]["city"], "MUNICH")
        self.assertEqual(asked, ["DLH4YK", ""])
        planes, _ = server.build_planes(data, 49.246, 6.223, 10, {}, None, True, None, None)
        self.assertIsNone({p["hex"]: p for p in planes}["3c6444"]["route"], "no lookup configured -> no route")

    def test_demo_has_routes_for_some_aircraft_only(self):
        with open(os.path.join(os.path.dirname(__file__), "..", "flightinfo", "demo", "aircraft.json"), encoding="utf-8") as fh:
            data = json.load(fh)
        planes, _ = server.build_planes(data, 49.246, 6.223, 10, {}, None, True, None, None)
        with_route = [p["hex"] for p in planes if p["route"]]
        self.assertGreaterEqual(len(with_route), 5)
        self.assertLess(len(with_route), len(planes), "some demo aircraft must show the no-route state")




class RegistrationCountryTests(unittest.TestCase):
    """1.4.2: the owner's post of IAM9002 (17 December 2026), an Italian Air Force A319, MM62243: a military serial
    has no prefix to read a country from, so the wall and the post's picture had no flag on the REG row."""

    def test_the_address_gives_the_country_of_registration(self):
        data = {"aircraft": [{"hex": "33ffaf", "flight": "IAM9002", "lat": 49.25, "lon": 6.17, "seen_pos": 0,
                              "alt_baro": 35000, "track": 150, "gs": 441, "r": "MM62243", "t": "A319"}]}
        planes, _ = server.build_planes(data, 49.25, 6.2, 50, {}, None, False)
        self.assertEqual(planes[0]["reg_cc"], "IT")

    def test_the_wall_and_the_picture_fall_back_on_it(self):
        here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
        for f in ("flightinfo/static/app.js", "tools/social-render.js"):
            with open(os.path.join(here, f), encoding="utf-8") as fh:
                self.assertIn("Flags.country(p.registration) || p.reg_cc", fh.read(), f)


class VrsRouteTests(unittest.TestCase):
    """1.3: Virtual Radar Server's route files as a third opinion (ROUTE_VRS), after the owner's post of FIN9RL on
    14 December 2026: adsbdb had Berlin-Tegel -> Helsinki, hexdb nothing, the VRS files Geneva -> Helsinki."""
    ROUTES = {"routes/schema-01/F/FIN-all.csv": "\ufeffCallsign,Code,Number,AirlineCode,AirportCodes\nFIN1,FIN,1,FIN,EFHK-KLAX\n"
                                                 "FIN9RL,FIN,9RL,FIN,LSGG-EFHK\nFIN9R,FIN,9R,FIN,EFHK-LSGG\n",
              "routes/schema-01/R/RYR-all.csv": None,
              "routes/schema-01/R/RYR-2.csv": "Callsign,Code,Number,AirlineCode,AirportCodes\nRYR26XQ,RYR,26XQ,RYR,EGSS-LIRZ\n",
              "routes/schema-01/A/ABR-all.csv": "Callsign,Code,Number,AirlineCode,AirportCodes\nABR4VA,ABR,4VA,ABR,EBLG-LSGG-EDDM\r\n",
              "airports/schema-01/L/LS.csv": "Code,Name,ICAO,IATA,Location,CountryISO2,Latitude,Longitude,AltitudeFeet\n"
                                             "LSGG,Geneva Cointrin International Airport,LSGG,GVA,Geneva,CH,46.238098,6.108950,1411\n",
              "airports/schema-01/E/EF.csv": "Code,Name,ICAO,IATA,Location,CountryISO2,Latitude,Longitude,AltitudeFeet\n"
                                             "EFHK,Helsinki Vantaa Airport,EFHK,HEL,Helsinki,FI,60.317200,24.963301,179\n",
              "airports/schema-01/E/EB.csv": "Code,Name,ICAO,IATA,Location,CountryISO2,Latitude,Longitude,AltitudeFeet\n"
                                             "EBLG,Liege Airport,EBLG,LGG,Liège,BE,50.637402,5.443220,659\n",
              "airports/schema-01/E/ED.csv": "Code,Name,ICAO,IATA,Location,CountryISO2,Latitude,Longitude,AltitudeFeet\n"
                                             "EDDM,Munich Airport,EDDM,MUC,Munich,DE,48.353802,11.786100,1487\n"}

    def setUp(self):
        self.read = []
        self._text = server._vrs_text
        server._vrs_text = lambda path: self.read.append(path) or self.ROUTES.get(path)
        server._airport_cache.clear()

    def tearDown(self):
        server._vrs_text = self._text
        server._airport_cache.clear()

    def test_callsigns_are_written_as_the_files_write_them(self):
        # their README: EZY0001 -> EZY1, EZY0000 -> EZY0, EZY00AB -> EZY0AB
        self.assertEqual([server.vrs_callsign(c) for c in ("EZY1200", "EZY0001", "EZY0000", "EZY00AB", "FIN9RL")],
                         ["EZY1200", "EZY1", "EZY0", "EZY0AB", "FIN9RL"])
        self.assertIsNone(server.vrs_callsign("F-GKXA"))
        self.assertIsNone(server.vrs_callsign("DLH"))

    def test_fin9rl_is_geneva_to_helsinki_and_kept_over_metz(self):
        routes, ok = server._route3_api("FIN9RL")
        self.assertTrue(ok)
        self.assertEqual([(r["from"]["iata"], r["from"]["city"], r["to"]["iata"], r["to"]["city"]) for r in routes],
                         [("GVA", "Geneva", "HEL", "Helsinki")])
        # where the owner's post put it: over Metz, northbound, 387 kt
        self.assertIsNotNone(server.route_plausible(routes[0], 49.25, 6.17, 5, 387, strict=True))
        # a callsign that is only the start of another (FIN9R) is not taken for it
        self.assertEqual(server._route3_api("FIN9R")[0][0]["to"]["iata"], "GVA")

    def test_a_big_airline_is_read_from_the_file_of_the_first_digit(self):
        routes, ok = server._route3_api("RYR26XQ")
        self.assertTrue(ok)
        self.assertEqual(self.read[:2], ["routes/schema-01/R/RYR-all.csv", "routes/schema-01/R/RYR-2.csv"])
        self.assertIsNone(routes)              # Stansted and Perugia are not in these airport files: no half route

    def test_several_legs_are_all_offered_and_unknown_callsigns_are_an_answer(self):
        routes, _ = server._route3_api("ABR4VA")
        self.assertEqual([(r["from"]["icao"], r["to"]["icao"]) for r in routes], [("EBLG", "LSGG"), ("LSGG", "EDDM")])
        self.assertEqual(server._route3_api("FIN123"), (None, True))
        self.assertEqual(server._route3_api("MTL363C"), (None, True))      # no file for the airline at all

    def test_github_out_of_reach_is_asked_again_later(self):
        def down(path):
            raise OSError("no route to host")
        server._vrs_text = down
        self.assertEqual(server._route3_api("FIN9RL"), (None, False))

    def test_the_third_opinion_is_asked_only_when_the_first_two_have_nothing(self):
        txl = {"iata": "TXL", "icao": "EDDT", "city": "Berlin", "lat": 52.56, "lon": 13.29}
        hel = {"iata": "HEL", "icao": "EFHK", "city": "Helsinki", "lat": 60.3172, "lon": 24.9633}
        gva = {"iata": "GVA", "icao": "LSGG", "city": "Geneva", "lat": 46.2381, "lon": 6.1090}
        data = {"aircraft": [{"hex": "461f50", "flight": "FIN9RL", "lat": 49.25, "lon": 6.17, "seen_pos": 0, "track": 5, "gs": 387}]}
        first = lambda cs: {"from": txl, "to": hel}
        first.pending = lambda cs: False
        first.state = lambda cs: "found"
        second = lambda cs: None
        second.pending = lambda cs: False
        second.state = lambda cs: "unknown"
        asked = []
        third = lambda cs: asked.append(cs) or [{"from": gva, "to": hel}]
        third.pending = lambda cs: False
        third.state = lambda cs: "found"
        # off (the default): the post of 14 December, and its log line word for word
        planes, _ = server.build_planes(data, 49.25, 6.2, 50, {}, None, False, None, first, None, second)
        self.assertIsNone(planes[0]["route"])
        self.assertEqual(planes[0]["route_why"], "adsbdb gave a route this aircraft cannot be on, hexdb did not know the callsign")
        # on: Geneva -> Helsinki
        planes, _ = server.build_planes(data, 49.25, 6.2, 50, {}, None, False, None, first, None, second, route_third=third)
        self.assertEqual((planes[0]["route"]["from"]["iata"], planes[0]["route"]["to"]["iata"]), ("GVA", "HEL"))
        self.assertIsNone(planes[0]["route_why"])
        # adsbdb's route fits: since 1.4.5 the third is asked for a stop between its two ends (none here), and the route stays
        asked.clear()
        first2 = lambda cs: {"from": gva, "to": hel}
        first2.pending = lambda cs: False
        first2.state = lambda cs: "found"
        planes, _ = server.build_planes(data, 49.25, 6.2, 50, {}, None, False, None, first2, None, second, route_third=third)
        self.assertEqual((asked, planes[0]["route"]["from"]["iata"]), (["FIN9RL"], "GVA"))
        # all three wrong or unknown: the log says what each answered
        none = lambda cs: None
        none.pending = lambda cs: False
        none.state = lambda cs: "unknown"
        planes, _ = server.build_planes(data, 49.25, 6.2, 50, {}, None, False, None, first, None, second, route_third=none)
        self.assertEqual(planes[0]["route_why"], "adsbdb gave a route this aircraft cannot be on, hexdb did not know the callsign, VRS did not know the callsign")
        # the VRS route the aircraft cannot be on is refused like the others (flown the other way: Helsinki -> Geneva)
        back = lambda cs: [{"from": hel, "to": gva}]
        back.pending = lambda cs: False
        back.state = lambda cs: "found"
        planes, _ = server.build_planes(data, 49.25, 6.2, 50, {}, None, False, None, first, None, second, route_third=back)
        self.assertIsNone(planes[0]["route"])
        self.assertTrue(planes[0]["route_why"].endswith(", VRS gave a route this aircraft cannot be on"))
        # still on its way: the post waits for it and the log names it
        none.pending = lambda cs: True
        none.backlog = lambda: 2
        planes, _ = server.build_planes(data, 49.25, 6.2, 50, {}, None, False, None, first, None, second, route_third=none)
        self.assertEqual((planes[0]["pending"], planes[0]["route_why"]),
                         (["route"], "adsbdb gave a route this aircraft cannot be on, VRS's answer still on its way (2 lookups queued)"))

    def test_off_by_default_and_said_in_the_settings(self):
        self.assertEqual(server.DEFAULTS["ROUTE_VRS"], "0")
        with open(os.path.join(os.path.dirname(__file__), "..", "lib", "common.sh")) as fh:
            self.assertIn("\nROUTE_VRS=0\n", fh.read())


class VrsStopoverTests(unittest.TestCase):
    """1.4.5: the owner's Telegram message of LY841 (20 December 2026, 22:42), an El Al A300-600 northbound over
    Tremery shown Tel Aviv -> New York; the VRS files have LLBG-EBLG-KJFK, a stop at Liege."""
    setUp, tearDown = VrsRouteTests.setUp, VrsRouteTests.tearDown
    ROUTES = dict(VrsRouteTests.ROUTES)
    ROUTES.update({
        "routes/schema-01/E/ELY-all.csv": "Callsign,Code,Number,AirlineCode,AirportCodes\nELY841,ELY,841,ELY,LLBG-EBLG-KJFK\n"
                                          "ELY843,ELY,843,ELY,LLBG-LGAV\n",
        "airports/schema-01/L/LL.csv": "Code,Name,ICAO,IATA,Location,CountryISO2,Latitude,Longitude,AltitudeFeet\n"
                                       "LLBG,Ben Gurion International Airport,LLBG,TLV,Tel Aviv,IL,32.011398,34.886700,135\n",
        "airports/schema-01/K/KJ.csv": "Code,Name,ICAO,IATA,Location,CountryISO2,Latitude,Longitude,AltitudeFeet\n"
                                       "KJFK,John F Kennedy International Airport,KJFK,JFK,New York,US,40.639801,-73.778900,13\n",
    })
    TLV = {"icao": "LLBG", "iata": "TLV", "name": "Ben Gurion", "city": "Tel Aviv", "lat": 32.0114, "lon": 34.8867}
    JFK = {"icao": "KJFK", "iata": "JFK", "name": "John F Kennedy", "city": "New York", "lat": 40.6398, "lon": -73.7789}
    OVER = (49.25, 6.20, 345, 450)                      # over Tremery, northbound, 834 km/h

    def lookups(self, adsbdb_route):
        first = lambda cs: adsbdb_route
        first.pending, first.state = (lambda cs: False), (lambda cs: "found" if adsbdb_route else "unknown")
        third = lambda cs: server._route3_api(cs)[0]
        third.pending, third.state = (lambda cs: False), (lambda cs: "found")
        return first, third

    def test_ly841_shows_the_leg_to_liege(self):
        first, third = self.lookups({"from": self.TLV, "to": self.JFK, "flight_iata": "LY841"})
        route, waiting, why = server.checked_route("ELY841", *self.OVER, first, None, third)
        self.assertEqual((route["from"]["iata"], route["to"]["iata"], route["to"]["city"]), ("TLV", "LGG", "Liège"))
        self.assertEqual(route.get("flight_iata"), "LY841", "the ticket number adsbdb gave is kept")
        self.assertFalse(waiting)
        self.assertIsNone(why)

    def test_without_route_vrs_the_two_ends_stay(self):
        first, _ = self.lookups({"from": self.TLV, "to": self.JFK})
        route = server.checked_route("ELY841", *self.OVER, first, None, None)[0]
        self.assertEqual(route["to"]["iata"], "JFK")

    def test_other_ends_or_a_direct_route_are_left_alone(self):
        # ELY843 is direct in the files; a route whose ends differ from the files' is not changed either
        for cs, to in (("ELY843", self.JFK), ("ELY841", {"icao": "EGLL", "iata": "LHR", "city": "London", "lat": 51.47, "lon": -0.4543})):
            first, third = self.lookups({"from": self.TLV, "to": to})
            route = server.checked_route(cs, *self.OVER, first, None, third)[0]
            self.assertEqual(route["to"]["iata"], to["iata"], cs)

    def test_no_leg_the_aircraft_can_be_on_keeps_the_route(self):
        # far out over the Atlantic, westbound: not on Tel Aviv -> Liege, and the second leg is not chosen blindly
        first, third = self.lookups({"from": self.TLV, "to": self.JFK})
        legs = [server._leg_of_stopover({"from": self.TLV, "to": self.JFK}, third("ELY841"), 49.25, 6.2, 170, 450)]
        self.assertEqual((legs[0]["from"]["iata"], legs[0]["to"]["iata"]), ("TLV", "JFK"))

    def test_the_file_cache_is_bounded_by_size_and_count(self):
        server._vrs_text = self._text
        saved, opener = dict(server._vrs_files), server.urllib.request.urlopen
        server._vrs_files.clear()
        third = server.VRS_BYTES_KEPT // 3

        class Answer(object):
            def __init__(self, size):
                self.size = size

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self, n):
                return b"x" * self.size
        try:
            server.urllib.request.urlopen = lambda req, timeout=0: Answer(third)
            for i in range(5):
                server._vrs_text("big-%d.csv" % i)
            self.assertLessEqual(sum(len(t) for _, t in server._vrs_files.values()), server.VRS_BYTES_KEPT)
            self.assertIn("big-4.csv", server._vrs_files, "the newest file is kept")
            server.urllib.request.urlopen = lambda req, timeout=0: Answer(10)
            for i in range(server.VRS_FILES_KEPT + 5):
                server._vrs_text("small-%d.csv" % i)
            self.assertLessEqual(len(server._vrs_files), server.VRS_FILES_KEPT)
        finally:
            server.urllib.request.urlopen = opener
            server._vrs_files.clear()
            server._vrs_files.update(saved)


class UatMergeTests(unittest.TestCase):
    def test_path_only_when_enabled(self):
        self.assertIsNone(server.uat_json_path({"UAT978": "0"}))
        self.assertIsNone(server.uat_json_path({}))
        self.assertEqual(server.uat_json_path({"UAT978": "1"}), "/run/skyaware978/aircraft.json")
        self.assertEqual(server.uat_json_path({"UAT978": "1", "AIRCRAFT_JSON_978": "/x.json"}), "/x.json")

    def test_lists_are_joined(self):
        a = {"now": 5, "aircraft": [{"hex": "aaaaaa", "lat": 1, "lon": 1}]}
        u = {"aircraft": [{"hex": "~123456", "lat": 2, "lon": 2}]}
        out = server.merge_aircraft(a, u)
        self.assertEqual([x["hex"] for x in out["aircraft"]], ["aaaaaa", "~123456"])
        self.assertEqual(out["now"], 5)

    def test_same_aircraft_keeps_the_fresher_entry(self):
        a = {"aircraft": [{"hex": "ABCDEF", "seen_pos": 9, "tag": "1090"}]}
        u = {"aircraft": [{"hex": "abcdef", "seen_pos": 1, "tag": "978"}]}
        out = server.merge_aircraft(a, u)
        self.assertEqual(len(out["aircraft"]), 1)
        self.assertEqual(out["aircraft"][0]["tag"], "978")
        out = server.merge_aircraft(u, a)
        self.assertEqual(out["aircraft"][0]["tag"], "978")

    def test_missing_or_broken_sides_are_harmless(self):
        self.assertEqual(server.merge_aircraft({}, {"aircraft": [{"hex": "a"}]})["aircraft"], [{"hex": "a"}])
        self.assertEqual(server.merge_aircraft({"aircraft": [{"hex": "a"}]}, {})["aircraft"], [{"hex": "a"}])
        self.assertEqual(server.merge_aircraft({"aircraft": [3, None, {"hex": "b"}]}, {"aircraft": "x"})["aircraft"], [{"hex": "b"}])

    def test_read_json(self):
        self.assertIsNone(server.read_json("/nonexistent/file.json"))



class LocalDatabaseTests(unittest.TestCase):
    """0.26.0: tar1090's aircraft database on the Pi. EWG8QR (4D2087) went out with no registration and no model;
    adsbdb and hexdb did not know it. The shard below is cut from tar1090-db 3.14.1722 (db/4.js), with its real entry
    for 4D2087; the child file 40.js stands for the longer prefixes."""

    def setUp(self):
        import gzip, tempfile
        self.d = tempfile.mkdtemp()
        self.addCleanup(__import__("shutil").rmtree, self.d)
        with open(os.path.join(self.d, "4.js"), "wb") as fh:
            fh.write(gzip.compress(json.dumps({"D2087": ["9H-EWG", "A320", "00", "AIRBUS A-320"], "children": ["40"]}).encode()))
        with open(os.path.join(self.d, "40.js"), "wb") as fh:
            fh.write(gzip.compress(json.dumps({"6A8E": ["G-EZUH", "A319", "00", "AIRBUS A-319"]}).encode()))
        server._localdb_shards.clear(); server._localdb_hexes.clear()
        self.addCleanup(server._localdb_shards.clear); self.addCleanup(server._localdb_hexes.clear)

    def test_the_real_entry_and_a_child_file(self):
        self.assertEqual(server.local_aircraft("4d2087", self.d),
                         {"registration": "9H-EWG", "icao_type": "A320", "type": "AIRBUS A-320", "manufacturer": ""})
        self.assertEqual(server.local_aircraft("406A8E", self.d)["registration"], "G-EZUH")
        self.assertIsNone(server.local_aircraft("4D9999", self.d))
        self.assertIsNone(server.local_aircraft("A12345", self.d), "no file for that prefix")
        self.assertIsNone(server.local_aircraft("zzz", self.d))
        self.assertIsNone(server.local_aircraft("4D2087", None))

    def test_many_at_once_for_the_statistics(self):
        # 0.31.0: the fleet files' types, each file read once and the wall's caches left alone
        reads = []
        real = server._read_shard
        self.addCleanup(setattr, server, "_read_shard", real)
        server._read_shard = lambda d, p: reads.append(p) or real(d, p)
        got = server.local_types(["4d2087", "406a8e", "406A8E", "4d9999", "a12345", "zzz", ""], self.d)
        self.assertEqual(got, {"4d2087": "A320", "406a8e": "A319"})
        self.assertEqual(sorted(reads), ["4", "40", "A"], "4.js once though three addresses start with 4")
        self.assertEqual((server._localdb_shards, server._localdb_hexes), ({}, {}))
        self.assertEqual(server.local_types(["4d2087"], None), {})

    def test_off_by_default_and_only_with_the_folder(self):
        self.assertIsNone(server.local_db_dir({}))
        self.assertEqual(server.local_db_dir({"LOCAL_DB": "1", "LOCAL_DB_DIR": self.d}), self.d)
        self.assertIsNone(server.local_db_dir({"LOCAL_DB": "1", "LOCAL_DB_DIR": self.d + "/none"}))

    def test_the_wall_takes_it_before_asking_the_internet(self):
        asked = []
        def online(h):
            asked.append(h); return None
        data = {"aircraft": [{"hex": "4d2087", "flight": "EWG8QR  ", "lat": LAT + 0.01, "lon": LON, "alt_baro": 32000,
                              "gs": 440, "track": 0}]}
        planes, _ = server.build_planes(data, LAT, LON, 10, aircraft_lookup=online, local_db=self.d)
        self.assertEqual((planes[0]["registration"], planes[0]["type"]), ("9H-EWG", "A320"))
        self.assertEqual(asked, [], "found on the card: nothing asked online")
        planes, _ = server.build_planes(data, LAT, LON, 10, aircraft_lookup=online)
        self.assertIsNone(planes[0]["registration"]); self.assertEqual(asked, ["4d2087"], "off: as before")


class AircraftLookupTests(unittest.TestCase):
    SAMPLE = {"response": {"aircraft": {"type": "C Series 300", "icao_type": "BCS3", "manufacturer": "Bombardier",
                                        "mode_s": "4B1805", "registration": "HB-JCN"}}}

    def test_parse(self):
        info = server.parse_aircraft(self.SAMPLE)
        self.assertEqual((info["icao_type"], info["registration"], info["manufacturer"]), ("BCS3", "HB-JCN", "Bombardier"))
        for bad in ({"response": "unknown aircraft"}, {"response": {"aircraft": {}}}, "x", None):
            self.assertIsNone(server.parse_aircraft(bad))

    def test_hexdb_is_asked_when_adsbdb_does_not_know_the_airframe(self):
        # 0.25.1, from a real post: TF-AKE (4CC54B), an Air Atlanta cargo 747, had blank REG and model rows; adsbdb
        # answered "unknown aircraft". hexdb's real answer for it, from the Pi:
        hexdb = {"ModeS": "4CC54B", "Registration": "TF-AKE", "Manufacturer": "Boeing", "ICAOTypeCode": "B744",
                 "Type": "747 409F", "RegisteredOwners": "Air Atlanta Icelandic", "OperatorFlagCode": "ABD"}
        self.assertEqual(server.parse_hexdb_aircraft(hexdb),
                         {"icao_type": "B744", "type": "747 409F", "manufacturer": "Boeing", "registration": "TF-AKE"})
        for bad in ({"status": "404", "error": "Aircraft not found."}, {}, "x", None):
            self.assertIsNone(server.parse_hexdb_aircraft(bad))
        import io
        asked = []

        class Resp(io.BytesIO):
            def __enter__(self): return self
            def __exit__(self, *a): return False

        def opener(req, timeout=None):
            asked.append(req.full_url)
            body = {"response": "unknown aircraft"} if "adsbdb" in req.full_url else hexdb
            return Resp(json.dumps(body).encode())
        self.addCleanup(setattr, server.urllib.request, "urlopen", server.urllib.request.urlopen)
        server.urllib.request.urlopen = opener
        info, ok = server._aircraft_api("4CC54B")
        self.assertTrue(ok)
        self.assertEqual((info["registration"], info["icao_type"]), ("TF-AKE", "B744"))
        self.assertEqual([u.split("/")[2] for u in asked], ["api.adsbdb.com", "hexdb.io"])
        # adsbdb knows it: hexdb is not asked
        del asked[:]
        server.urllib.request.urlopen = lambda req, timeout=None: asked.append(req.full_url) or Resp(json.dumps(self.SAMPLE).encode())
        info, ok = server._aircraft_api("4B1805")
        self.assertEqual((info["registration"], len(asked)), ("HB-JCN", 1))

    def test_only_hex_codes_are_looked_up(self):
        asked = []
        real = server._aircraft
        server._aircraft = type("Fake", (), {"get": staticmethod(lambda k: asked.append(k) or None)})()
        try:
            for h in ("4b1805", "4B1805 ", "zzzzzz", "12345", "", None):
                server.lookup_aircraft(h)
        finally:
            server._aircraft = real
        self.assertEqual(asked, ["4B1805", "4B1805"])

    def test_model_comes_from_lookup_when_the_decoder_has_none(self):
        data = {"aircraft": [
            {"hex": "4b1805", "flight": "SWR123", "lat": 49.25, "lon": 6.22, "seen_pos": 0},            # decoder knows nothing
            {"hex": "3c6444", "flight": "DLH4YK", "lat": 49.26, "lon": 6.22, "seen_pos": 0, "t": "A320", "r": "D-AIUA"}]}
        asked = []
        def lk(h):
            asked.append(h)
            return server.parse_aircraft(self.SAMPLE)
        planes, _ = server.build_planes(data, 49.246, 6.223, 20, {}, None, False, {}, None, lk)
        by = {p["hex"]: p for p in planes}
        self.assertEqual((by["4b1805"]["type"], by["4b1805"]["registration"], by["4b1805"]["type_name"]), ("BCS3", "HB-JCN", "Airbus A220-300"))
        self.assertEqual(by["3c6444"]["type"], "A320")
        self.assertEqual(asked, ["4b1805"])                      # the decoder already knew the other one: no request

    def test_unknown_type_falls_back_on_maker_and_name(self):
        info = {"icao_type": "ZZ99", "type": "Skyfoo 9", "manufacturer": "Acme", "registration": "X-1"}
        data = {"aircraft": [{"hex": "aaaaaa", "lat": 49.25, "lon": 6.22, "seen_pos": 0}]}
        planes, _ = server.build_planes(data, 49.246, 6.223, 20, {}, None, False, {}, None, lambda h: info)
        self.assertEqual(planes[0]["type_name"], "Acme Skyfoo 9")

    def test_no_lookup_when_turned_off(self):
        data = {"aircraft": [{"hex": "aaaaaa", "lat": 49.25, "lon": 6.22, "seen_pos": 0}]}
        planes, _ = server.build_planes(data, 49.246, 6.223, 20, {}, None, False, {}, None, None)
        self.assertIsNone(planes[0]["type"])


class DisplayModeTests(unittest.TestCase):
    def test_display_mode_is_dots_unless_flap_is_chosen(self):
        self.assertEqual(server.public_config({})["display_mode"], "dots")
        self.assertEqual(server.public_config({"DISPLAY_MODE": "flap"})["display_mode"], "flap")
        self.assertEqual(server.public_config({"DISPLAY_MODE": "FLAP"})["display_mode"], "flap")
        self.assertEqual(server.public_config({"DISPLAY_MODE": "weird"})["display_mode"], "dots")


class ThemeTest(unittest.TestCase):
    """A colour lives in four places at once. When they drift, a theme silently falls back to amber."""

    def _read(self, *parts):
        with open(os.path.join(os.path.dirname(__file__), "..", *parts)) as fh:
            return fh.read()

    def test_every_theme_is_known_everywhere(self):
        css, html, shell = self._read("flightinfo", "static", "style.css"), \
            self._read("flightinfo", "static", "index.html"), self._read("lib", "common.sh")
        for name in server.THEMES:
            if name != "amber":                        # amber is the default, it has no rule of its own
                self.assertIn('body[data-theme="%s"]' % name, css, name)
            self.assertIn('<option value="%s">' % name, html, name)
        # the command, the menus, the import and the web console read lib/rules.tsv, as the server does (lot 0 after 1.0)
        rules_line = [l for l in self._read("lib", "rules.tsv").split("\n") if l.startswith("THEME\t")][0]
        self.assertEqual(tuple(rules_line.split("\t")[2].split(" ")), tuple(server.THEMES))
        self.assertIn('valid_theme() { rule_ok THEME', shell)
        # the tablet's own list, which a remembered or linked colour is checked against (0.23.0)
        app = self._read("flightinfo", "static", "app.js")
        self.assertIn("var THEMES = %s;" % json.dumps(list(server.THEMES)).replace('","', '", "'), app)

    def test_turquoise_stays_and_the_dark_blue_is_gone_everywhere(self):
        # 0.23.0, asked for by the owner: the dark blue read poorly, on the wall and on a phone. Turquoise stays
        css = self._read("flightinfo", "static", "style.css")
        self.assertIn("--dot: #00d6d7", css)           # turquoise
        self.assertNotIn("blue", server.THEMES)
        for parts in (("flightinfo", "static", "style.css"), ("flightinfo", "static", "index.html")):
            self.assertNotIn("0404e2", self._read(*parts), parts)
            self.assertNotIn('"blue"', self._read(*parts), parts)
        self.assertNotIn("blue", self._read("lib", "common.sh").split("valid_theme()")[1].split("\n")[0].split("#")[0])
        self.assertNotIn("blue", self._read("lib", "social.sh").split("SOCIAL_THEMES=")[1].split("\n")[0].split("#")[0])
        # a wall still set to blue is not changed by an update: it shows amber, and the update says so
        self.assertEqual(server.public_config({"THEME": "blue"})["theme"], "amber")

    def test_an_unknown_colour_falls_back_on_amber(self):
        self.assertEqual(server.public_config({"THEME": "mauve"})["theme"], "amber")
        self.assertEqual(server.public_config({"THEME": "turquoise"})["theme"], "turquoise")


class FlagsAndCycleTest(unittest.TestCase):
    """The flags are on unless a Pi says otherwise, and an aircraft stays on screen for 14 seconds."""

    def test_flags_are_on_even_on_a_pi_installed_before_they_existed(self):
        self.assertTrue(server.public_config({})["flags"])            # no FLAGS line in an older config.env
        self.assertTrue(server.public_config({"FLAGS": "1"})["flags"])
        self.assertFalse(server.public_config({"FLAGS": "0"})["flags"])

    def test_the_wall_is_told_whether_there_is_a_statistics_page_to_offer(self):
        # 0.17.4: the gear panel shows a way to /stats, but only while statistics are on — a link to a feature
        # nobody switched on leads to a page that says "off", which is a dead end dressed as a door.
        self.assertFalse(server.public_config({})["stats"])            # off by default, and on an older config.env
        self.assertFalse(server.public_config({"STATS": "0"})["stats"])
        self.assertTrue(server.public_config({"STATS": "1"})["stats"])

    def test_an_aircraft_stays_fourteen_seconds(self):
        self.assertEqual(server.public_config({})["cycle_seconds"], 14)
        self.assertEqual(server.DEFAULTS["CYCLE_SECONDS"], "14")
        self.assertEqual(server.public_config({"CYCLE_SECONDS": "6"})["cycle_seconds"], 6)

    def test_a_setting_that_starts_off_still_starts_off(self):
        self.assertFalse(server.public_config({})["demo"])            # cfg_bool's own default is unchanged


class WhoMayReadTest(unittest.TestCase):
    """The wall has no login, so who may read it is decided by where they come from."""

    def test_home_networks_are_allowed_and_the_internet_is_not(self):
        for addr in ("192.168.1.20", "10.0.0.3", "172.16.4.4", "127.0.0.1", "::1", "fe80::1%wlan0", "::ffff:192.168.1.5"):
            self.assertTrue(server.client_allowed(addr, "private"), addr)
        for addr in ("8.8.8.8", "2a01:e0a:1::1", "100.64.0.1", "203.0.113.9"):
            self.assertFalse(server.client_allowed(addr, "private"), addr)

    def test_any_opens_it_and_a_list_narrows_it(self):
        self.assertTrue(server.client_allowed("8.8.8.8", "any"))
        self.assertTrue(server.client_allowed("10.8.0.5", "10.8.0.0/24, 192.168.1.0/24"))
        self.assertFalse(server.client_allowed("10.9.0.5", "10.8.0.0/24, 192.168.1.0/24"))
        self.assertTrue(server.client_allowed("192.168.1.77", "10.8.0.0/24, 192.168.1.0/24"))

    def test_a_broken_setting_falls_back_to_private_never_to_open(self):
        for policy in ("", None, "garbage", "10.8.0.0/99", "10.8.0.0/24,notanet"):
            self.assertTrue(server.client_allowed("192.168.1.5", policy), repr(policy))
            self.assertFalse(server.client_allowed("8.8.8.8", policy), repr(policy))
        self.assertFalse(server.client_allowed("notanip", "private"))

    def test_the_default_setting_is_private(self):
        self.assertEqual(server.DEFAULTS["ALLOW_FROM"], "private")
        self.assertEqual(server.DEFAULTS["BIND_ADDRESS"], "0.0.0.0")

    def test_the_planes_handler_asks_the_internet_only_when_the_settings_say_so(self):
        # 0.54.13 (the audit of 22-23 October 2026): no test went through /api/planes itself, so the wiring of SHOW_PHOTOS,
        # SHOW_ROUTES and DEMO ("off by default" decides the outgoing calls), the hex filter and no_data were not checked
        import http.client, tempfile, threading
        calls = []
        rec = lambda name: (lambda *a, **k: calls.append(name) or None)
        data = {"now": 1, "aircraft": [
            {"hex": "3c6444", "flight": "DLH4YK  ", "lat": 49.26, "lon": 6.21, "alt_baro": 30000, "track": 90, "gs": 400, "seen_pos": 1},
            {"hex": "4ca7b5", "flight": "RYR5ZK  ", "lat": 49.27, "lon": 6.19, "alt_baro": 32000, "track": 80, "gs": 420, "seen_pos": 1}]}
        answer = {"data": data}
        saved = {n: getattr(server, n) for n in ("read_aircraft", "lookup_photo", "lookup_route", "lookup_aircraft",
                                                  "lookup_route_fallback", "CONFIG_FILE")}
        self.addCleanup(lambda: [setattr(server, n, v) for n, v in saved.items()])
        server.read_aircraft = lambda cfg: (answer["data"], "/run/readsb/aircraft.json")
        for n in ("lookup_photo", "lookup_route", "lookup_aircraft", "lookup_route_fallback"):
            setattr(server, n, rec(n))
        with tempfile.NamedTemporaryFile("w", suffix=".env", delete=False) as fh:
            cfgpath = fh.name
        self.addCleanup(os.unlink, cfgpath)
        server.CONFIG_FILE = cfgpath

        def config(text):
            with open(cfgpath, "w") as fh:
                fh.write("LAT=49.25\nLON=6.2\nRADIUS=20\n" + text)
            server._cfg_cache.update(mtime=None)
        httpd = server.WallServer(("127.0.0.1", 0), server.Handler)
        port = httpd.server_address[1]
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)

        def planes(q=""):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=5); c.request("GET", "/api/planes" + q)
            r = c.getresponse(); body = json.loads(r.read(), parse_constant=no_constant); c.close(); return body

        def no_constant(name):                          # NaN or Infinity is not JSON: a browser refuses the answer
            raise AssertionError("not JSON: " + name)
        config("SHOW_PHOTOS=0\nSHOW_ROUTES=0\n")
        got = planes()
        self.assertEqual(sorted(p["hex"] for p in got["planes"]), ["3c6444", "4ca7b5"])
        self.assertEqual(calls, [], "photos and routes off: nothing asked of the internet")
        config("SHOW_PHOTOS=1\nSHOW_ROUTES=1\n")
        planes()
        self.assertIn("lookup_photo", calls)
        self.assertIn("lookup_route", calls)
        del calls[:]
        config("SHOW_PHOTOS=1\nSHOW_ROUTES=1\nDEMO=1\n")
        planes()
        self.assertEqual(calls, [], "the demo asks nothing of the internet unless DEMO_REAL_PHOTOS says so")
        config("SHOW_PHOTOS=0\nSHOW_ROUTES=0\n")
        self.assertEqual([p["hex"] for p in planes("?hex=4CA7B5")["planes"]], ["4ca7b5"], "one aircraft asked by its address")
        self.assertEqual(len(planes("?hex=../../x")["planes"]), 2, "anything but an address is ignored")
        # 0.99.13 (review B5, W6): the statistics timer asks without radius_km and relies on this: RADIUS in the
        # owner's units, here 20 miles, is turned into km by the wall (it once sent RADIUS itself as radius_km)
        config("SHOW_PHOTOS=0\nSHOW_ROUTES=0\nUNITS=imperial\n")
        self.assertAlmostEqual(planes()["radius_km"], 20 * 1.609344, places=2)
        config("SHOW_PHOTOS=0\nSHOW_ROUTES=0\nUNITS=aviation\n")
        self.assertAlmostEqual(planes()["radius_km"], 20 * 1.852, places=2)
        # 0.99.14 (review B6, W7): a radius or a setting that is not a finite number falls back, and the answer is JSON
        config("SHOW_PHOTOS=0\nSHOW_ROUTES=0\n")
        for q in ("?radius_km=nan", "?radius_km=inf", "?radius_km=-inf", "?radius_km=NaN"):
            self.assertEqual(planes(q)["radius_km"], 20.0, q)
        config("SHOW_PHOTOS=0\nSHOW_ROUTES=0\nRADIUS=nan\n")
        got = planes()
        self.assertEqual(got["radius_km"], 10.0, "RADIUS=nan in config.env: the default radius")
        config("SHOW_PHOTOS=0\nSHOW_ROUTES=0\nLAT=nan\n")
        planes()
        answer["data"] = None
        got = planes()
        self.assertEqual((got["error"], got["planes"], got["total"]), ("no_data", [], 0))
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5); c.request("GET", "/demo/aircraft.json")
        r = c.getresponse(); r.read(); c.close()
        self.assertEqual(r.status, 404, "the demo's files only when DEMO is on")

    def test_a_name_that_is_not_the_pis_gets_nothing_of_the_wall_data(self):
        # 0.54.0: DNS rebinding. The request comes from a home browser (a private address) with the attacker's own name
        # as Host: /api/planes would give the aircraft's positions, and the antenna's follows.
        import http.client, tempfile, threading
        with tempfile.NamedTemporaryFile("w", suffix=".env", delete=False) as fh:
            fh.write("ALLOW_FROM=private\nDDNS_HOST=zb.duckdns.org\nCONSOLE_HOSTS=pi.fritz.box\n")
            cfgpath = fh.name
        old_cfg = server.CONFIG_FILE
        server.CONFIG_FILE = cfgpath
        server._cfg_cache.update(mtime=None)
        httpd = server.WallServer(("127.0.0.1", 0), server.Handler)
        port = httpd.server_address[1]
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            def get(path, host="default"):
                c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
                if host is None:
                    c.putrequest("GET", path, skip_host=True); c.endheaders()
                else:
                    c.request("GET", path, headers={} if host == "default" else {"Host": host})
                r = c.getresponse(); body = r.read(); c.close()
                return r.status, body
            for path in ("/api/planes", "/api/stats", "/api/config", "/api/farthest", "/social/preview"):
                status, body = get(path, "evil.example.com")
                self.assertEqual(status, 403, path)
                self.assertIn(b"CONSOLE_HOSTS", body)
                self.assertNotIn(b"planes", body)
            self.assertEqual(get("/api/planes", "evil.example.com:8080")[0], 403)
            self.assertEqual(get("/api/planes", "192.168.1.196:8080")[0], 200, "the Pi's address")
            self.assertEqual(get("/api/planes")[0], 200, "127.0.0.1, as the statistics timer asks")
            self.assertEqual(get("/api/planes", "localhost:8080")[0], 200)
            self.assertEqual(get("/api/planes", "zenithboard.local")[0], 200, "mDNS")
            self.assertEqual(get("/api/planes", "zb.duckdns.org")[0], 200, "the owner's DDNS name")
            self.assertEqual(get("/api/planes", "pi.fritz.box")[0], 200, "a name listed in CONSOLE_HOSTS")
            self.assertEqual(get("/api/planes", None)[0], 200, "no Host header: not a browser")
            self.assertEqual(get("/", "evil.example.com")[0], 200, "the page itself holds nothing of the antenna's")
            with open(cfgpath, "w") as fh:
                fh.write("ALLOW_FROM=any\n")
            os.utime(cfgpath, (time.time() + 5, time.time() + 5))
            self.assertEqual(get("/api/planes", "evil.example.com")[0], 200, "opened to everyone on purpose")
        finally:
            httpd.shutdown(); httpd.server_close()
            server.CONFIG_FILE = old_cfg
            server._cfg_cache.update(mtime=None)
            os.unlink(cfgpath)

    def test_the_running_server_refuses_with_403(self):
        # The real server, on the loopback address. 127.0.0.1 is private, so the default lets it in; a list that
        # leaves the loopback out must turn the same request away with a 403 and not with a crash.
        import http.client, socket, tempfile, threading
        with tempfile.NamedTemporaryFile("w", suffix=".env", delete=False) as fh:
            fh.write("ALLOW_FROM=private\n")
            cfgpath = fh.name
        old_cfg = server.CONFIG_FILE
        server.CONFIG_FILE = cfgpath
        server._cfg_cache.update(mtime=None)                      # forget whatever config an earlier test loaded
        httpd = server.WallServer(("127.0.0.1", 0), server.Handler)
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True); t.start()
        try:
            def get(path):
                c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
                c.request("GET", path); r = c.getresponse(); body = r.read(); c.close()
                return r.status, body
            self.assertEqual(get("/api/health")[0], 200)
            with open(cfgpath, "w") as fh:
                fh.write("ALLOW_FROM=10.8.0.0/24\n")
            os.utime(cfgpath, (time.time() + 5, time.time() + 5))     # make the change visible to the mtime cache
            status, body = get("/api/health")
            self.assertEqual(status, 403)
            self.assertIn(b"ALLOW_FROM", body)
            with open(cfgpath, "w") as fh:
                fh.write("ALLOW_FROM=any\n")
            os.utime(cfgpath, (time.time() + 10, time.time() + 10))
            self.assertEqual(get("/api/health")[0], 200)
        finally:
            httpd.shutdown(); httpd.server_close()
            server.CONFIG_FILE = old_cfg
            server._cfg_cache.update(mtime=None)
            os.unlink(cfgpath)


class StatsTest(unittest.TestCase):
    """What the stats timer wrote, turned into what the page shows. Written against a folder made here."""

    def test_the_sky_by_hour(self):
        # 0.31.0: rows of 24 hours, the average of the aircraft with a position over the hour's samples; thirty rows
        # since 0.37.0 (fourteen before), whatever the page's toggle says
        import datetime
        d = self._dir()
        now = datetime.datetime(2026, 10, 20, 22, 0)
        with open(os.path.join(d, "stats.csv"), "w") as fh:
            fh.write("when,messages,farthest_km,aircraft_pos,aircraft_seen\n2026-10-20 13:00,1,1,30,1\n"
                     "2026-10-20 13:15,1,1,40,1\n2026-10-19 09:30,1,1,12,1\n2026-09-01 09:30,1,1,99,1\n")
        h = server.read_stats(d, now)["heat"]
        self.assertEqual(len(h), 30)
        self.assertEqual((h[-1]["day"], h[-1]["hours"][13], h[-1]["hours"][12]), ("2026-10-20", 35.0, None))
        self.assertEqual(h[-2]["hours"][9], 12.0)
        self.assertNotIn("2026-09-01", [r["day"] for r in h])

    def test_the_toggle_24_hours_7_days_30_days(self):
        # 0.37.0: each range its totals and one series: by hour for 24 hours, by day for 7 and 30
        import datetime
        d = self._dir()
        now = datetime.datetime(2026, 10, 20, 22, 10)
        lines = ["when,messages,farthest_km,aircraft_pos,aircraft_seen",
                 "2026-10-20 21:00,500,300,20,100", "2026-10-20 21:15,700,310,22,110", "2026-10-20 08:00,100,250,5,40",
                 # yesterday: inside and outside the window, which starts at 23:00 (0.99.22, S5: the row stamped 23:15
                 # measured 23:00 to 23:15; one stamped 23:00 measured the quarter hour before the window)
                 "2026-10-19 23:15,50,280,3,500", "2026-10-19 21:30,60,330,4,490",
                 "2026-10-15 12:00,1000,350,30,800", "2026-09-30 12:00,9,400,1,9"]
        with open(os.path.join(d, "stats.csv"), "w") as fh:
            fh.write("\n".join(lines) + "\n")
        for day, hexes in (("2026-10-20", "aaaaa1 aaaaa2"), ("2026-10-19", "aaaaa2 aaaaa3"), ("2026-10-15", "aaaaa4")):
            with open(os.path.join(d, "seen-" + day), "w") as fh:
                fh.write("\n".join(hexes.split()) + "\n")
        w = server.read_stats(d, now, "24h")["window"]
        self.assertEqual((w["range"], len(w["labels"]), w["labels"][-1]), ("24h", 24, "22h"))
        self.assertIsNone(w["totals"]["aircraft_days"], "24 hours keep their one figure")
        self.assertEqual(w["totals"]["messages"], 500 + 700 + 100 + 50, "21:30 yesterday is more than 24 hours ago")
        self.assertEqual(w["totals"]["farthest_km"], 310)
        self.assertEqual(w["totals"]["busiest_hour"], 21)
        self.assertEqual(w["aircraft"][w["labels"].index("21h")], 21.0, "the average with a position")
        w = server.read_stats(d, now, "7d")["window"]
        self.assertEqual((len(w["labels"]), w["labels"][0], w["labels"][-1]), (7, "14/10", "20/10"))
        self.assertEqual(w["totals"]["aircraft"], 4, "distinct over the days' files")
        # 0.99.24 (the owner, 10 November 2026): the days added up beside it, aaaaa2 counted on both its days
        self.assertEqual(w["totals"]["aircraft_days"], 2 + 2 + 1, "each day's distinct aircraft, added up")
        self.assertEqual(w["totals"]["farthest_km"], 350)
        self.assertEqual(w["totals"]["farthest_when"], "2026-10-15 11:45", "the quarter hour the row stamped 12:00 measured")
        self.assertEqual(w["aircraft"][-1], 2)
        w = server.read_stats(d, now, "30d")["window"]
        self.assertEqual(len(w["labels"]), 30)
        self.assertIn(400, w["farthest"], "the 30th of September is within thirty days")
        self.assertEqual(server.read_stats(d, now, "nonsense")["window"]["range"], "30d")

    def test_the_fleet_by_range(self):
        # 0.37.0: 24 hours reads today's file and yesterday's from the same time on (the last-seen column)
        import datetime
        d = self._dir()
        now = datetime.datetime(2026, 10, 20, 22, 10)
        with open(os.path.join(d, "fleet-2026-10-20"), "w") as fh:
            fh.write("4ca001\tRYR1\t30000\tB738\t\t\t0900\n")
        with open(os.path.join(d, "fleet-2026-10-19"), "w") as fh:
            fh.write("4ca002\tRYR2\t30000\tB738\t\t\t2300\n4ca003\tRYR3\t30000\tB738\t\t\t2000\n4ca004\tRYR4\t30000\tB738\n")
        with open(os.path.join(d, "fleet-2026-10-10"), "w") as fh:
            fh.write("4ca005\tRYR5\t30000\tB738\t\t\t1200\n")
        cfg = {"UNITS": "metric"}
        self.assertEqual(server.read_fleet(cfg, d, now, rng="24h")["airlines"], [("Ryanair", 2)])
        self.assertEqual(server.read_fleet(cfg, d, now, rng="7d")["airlines"], [("Ryanair", 4)])
        self.assertEqual(server.read_fleet(cfg, d, now, rng="30d")["airlines"], [("Ryanair", 5)])
        self.assertEqual(server.read_fleet(cfg, d, now, rng="24h")["types"][0][0], "Boeing 737-800", "as the posts write it")
        self.assertEqual(server.nice_name("AIRBUS A-320neo"), "Airbus A320neo")
        self.assertEqual(server.nice_name("DE HAVILLAND CANADA DHC-8-400"), "De Havilland Canada DHC-8-400")

    def test_everything_follows_the_period(self):
        # 0.43.0: the sky by hour, the fourth box and the farthest aircraft follow the toggle; every airline has a flag
        import datetime, json as js
        d = self._dir()
        now = datetime.datetime(2026, 10, 20, 22, 10)
        lines = ["when,messages,farthest_km,aircraft_pos,aircraft_seen", "2026-10-20 21:00,500,300,20,100",
                 "2026-10-20 09:00,100,200,40,50", "2026-10-15 12:00,1000,350,30,800"]
        with open(os.path.join(d, "stats.csv"), "w") as fh:
            fh.write("\n".join(lines) + "\n")
        for day, n in (("2026-10-20", 3), ("2026-10-15", 9)):
            with open(os.path.join(d, "seen-" + day), "w") as fh:
                fh.write("\n".join("a%05d" % i for i in range(n)) + "\n")
        for day, rec in (("2026-10-20", {"km": 300, "time": "21:00", "flight": "RYR1", "hex": "4ca001"}),
                         ("2026-10-19", {"km": 320, "time": "20:00", "flight": "", "hex": "3c6444"}),
                         ("2026-10-15", {"km": 350, "time": "12:00", "flight": "BAW1", "hex": "400001"})):
            with open(os.path.join(d, "farthest-" + day), "w") as fh:
                js.dump(rec, fh)
        s = server.read_stats(d, now, "24h")
        w = s["window"]
        self.assertEqual(len(w["heat"]), 1, "one row: the 24 hours")
        self.assertEqual(w["heat"][0]["labels"][-1], "22h")
        self.assertEqual(w["heat"][0]["hours"][w["labels"].index("09h")], 40.0)
        self.assertIsNone(w["heat"][0]["hours"][w["labels"].index("10h")], "an hour with no sample is no dot")
        self.assertEqual(w["busiest"], {"label": "09h", "aircraft": 40.0, "per": "hour"})
        self.assertNotIn("_counts", w)
        self.assertEqual(s["farthest"]["period"]["km"], 300, "yesterday's 20:00 is outside the 24 hours")
        self.assertEqual(s["farthest"]["period"]["cc"], "IE", "Ryanair: Ireland, where it is based")
        s = server.read_stats(d, now, "7d")
        self.assertEqual(len(s["window"]["heat"]), 7)
        self.assertEqual(s["window"]["busiest"], {"label": "15/10", "aircraft": 9, "per": "day"})
        self.assertEqual(s["farthest"]["period"]["km"], 350)
        self.assertEqual(s["farthest"]["period"]["cc"], "GB")
        self.assertEqual(len(server.read_stats(d, now, "30d")["window"]["heat"]), 30)
        self.assertEqual(server.read_farthest(d, now, "24h")["best"]["km"], 350, "the thirty days' best is kept too")
        # an airline's flag: where it is based (the lists), else where its aircraft are registered
        with open(os.path.join(d, "fleet-2026-10-20"), "w") as fh:
            fh.write("4ca001\tRYR1\t30000\tB738\n3c0001\tBCS1\t30000\tB752\n4b1801\tXYZ12\t30000\tA320\n")
        f = server.read_fleet({"UNITS": "metric"}, d, now, rng="7d")
        self.assertEqual(f["airline_cc"].get("Ryanair"), "IE")
        self.assertEqual(f["airline_cc"].get("DHL"), "DE", "EAT Leipzig, counted as DHL")
        self.assertEqual(f["airline_cc"].get("XYZ"), "CH", "an airline no list knows: its aircraft's registration")
        self.assertEqual(server.airline_cc("ABR"), "IE")
        self.assertEqual(server.parse_airline({"response": {"flightroute": {"airline": {"icao": "RYR", "name": "Ryanair", "country_iso": "IE"}}}})["cc"], "IE")

    def test_the_fleet_of_thirty_days(self):
        # 0.31.0: airlines by callsign prefix, types from the file (the sample looked them up), altitudes in bands;
        # an aircraft counted once over the days; airport vehicles are not a type; older than thirty days left out
        import datetime
        d = self._dir()
        now = datetime.datetime(2026, 10, 20, 22, 0)
        rows = {"fleet-2026-10-19": ["3c6444\tDLH4YK\t36000\tA320", "4ca123\tRYR5ZK\t35000\tB738", "4ca124\tRYR12\t3000\tB738",
                                     "4d2087\tEWG8QR\t\t", "3c0001\t\t50\tGND"],
                "fleet-2026-10-20": ["3c6444\tDLH4YK\t12000\t"],
                "fleet-2026-08-01": ["aaaaaa\tAFR1\t30000\tA320"]}
        for name, lines in rows.items():
            with open(os.path.join(d, name), "w") as fh:
                fh.write("\n".join(lines) + "\n")
        f = server.read_fleet({"UNITS": "metric"}, d, now)
        self.assertEqual((f["aircraft"], f["days"]), (5, 2))
        self.assertEqual(tuple(f["airlines"][0]), ("Ryanair", 2))
        self.assertNotIn("Air France", str(f["airlines"]), "older than thirty days")
        names = dict(f["types"])
        self.assertEqual(sum(names.values()), 3, "A320 once (two days), B738 twice, no GND")
        self.assertNotIn("GND", str(f["types"]))
        self.assertEqual(f["typed"], 3)
        c = dict(zip(f["altitudes"]["labels"], f["altitudes"]["counts"]))
        self.assertEqual((c["3–4"], c["10–11"], c["0–1"]), (1, 1, 1))     # 12 000 ft (the latest) 3.7 km; 35 000 ft; 3 000 ft
        self.assertEqual(server.read_fleet({"UNITS": "imperial"}, d, now)["altitudes"]["labels"][0], "0–5")

    def _dir(self):
        import tempfile
        d = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(d, ignore_errors=True))
        return d

    def test_no_folder_means_none(self):
        self.assertIsNone(server.read_stats(self._dir() + "/missing"))

    def test_rows_become_hours_days_and_today(self):
        import datetime
        d = self._dir()
        now = datetime.datetime(2026, 10, 15, 14, 7)
        lines = ["when,messages,farthest_km,aircraft_pos,aircraft_seen"]
        # yesterday: two samples; today: 13:15, 13:30, 13:45 and one at 02:15 (inside the 24 h window) and one 30 h ago
        # (outside). 0.99.22 (S5): a row counts in the quarter hour before its stamp, so the hour 13 is the rows stamped
        # 13:15 to 14:00 (13:00 to 13:30 before)
        lines += ["2026-10-14 09:00,1000,290,20,120", "2026-10-14 09:15,1100,301,22,130",
                  "2026-10-15 02:15,200,150,3,40", "2026-10-15 13:15,800,312,18,200", "2026-10-15 13:30,900,300,19,230",
                  "2026-10-15 13:45,700,280,17,260", "2026-10-14 07:30,50,100,1,10", "garbage,line", "2026-10-13 25:99,1,1,1,1"]
        with open(os.path.join(d, "stats.csv"), "w") as fh:
            fh.write("\n".join(lines) + "\n")
        with open(os.path.join(d, "seen-2026-10-15"), "w") as fh:
            fh.write("3c6444\n4ca123\na1b2c3\n\nff0001\n")       # four aircraft, one blank line
        r = server.read_stats(d, now)
        self.assertTrue(r["enabled"])
        self.assertEqual(r["samples"], 7)                         # the two broken lines are skipped
        self.assertEqual(r["since"], "2026-10-14 07:30")
        self.assertEqual(r["hours"][13]["messages"], 2400)        # 800 + 900 + 700
        self.assertEqual(r["hours"][13]["samples"], 3)
        self.assertEqual(r["hours"][2]["messages"], 200)
        self.assertEqual(r["hours"][9]["messages"], 0)            # yesterday 09:00 is more than 24 h before 14:07? no: 29 h ago -> outside
        self.assertEqual(r["hours"][7]["messages"], 0)            # 30 h ago: outside the window
        t = r["today"]
        self.assertEqual(t["day"], "2026-10-15")
        self.assertEqual(t["aircraft"], 4)                        # from the day file, not the CSV's running 260
        self.assertEqual(t["messages"], 2600)
        self.assertEqual(t["farthest_km"], 312)
        self.assertEqual(t["busiest_hour"], 13)
        self.assertEqual(t["busiest_messages"], 2400)
        days = {x["day"]: x for x in r["days"]}
        self.assertEqual(sorted(days), ["2026-10-14", "2026-10-15"])
        self.assertEqual(days["2026-10-14"]["farthest_km"], 301)
        self.assertEqual(days["2026-10-14"]["aircraft"], 130)     # no day file: the CSV's running count
        self.assertEqual(days["2026-10-14"]["messages"], 2150)
        self.assertEqual(r["best"], {"day": "2026-10-15", "farthest_km": 312})

    def test_a_row_counts_in_the_quarter_hour_it_measures(self):
        # 0.99.22 (review of 0.99.8, S5, the owner's choice of 31 October 2026): a row stamped T holds the messages and
        # the farthest of T - 15 min to T. Counted at its stamp, the row of D 00:00 (23:45 to 24:00 the day before)
        # was day D's and hour 00's, and each day lost its own last quarter hour to the next.
        import datetime
        d = self._dir()
        now = datetime.datetime(2026, 10, 21, 13, 50)
        lines = ["when,messages,farthest_km,aircraft_pos,aircraft_seen",
                 "2026-10-20 23:45,10,100,5,300", "2026-10-21 00:00,1000,400,7,2", "2026-10-21 00:15,20,50,6,3",
                 "2026-10-20 14:00,3000,450,9,100", "2026-10-20 14:15,5,60,4,110"]
        with open(os.path.join(d, "stats.csv"), "w") as fh:
            fh.write("\n".join(lines) + "\n")
        r = server.read_stats(d, now, "7d")
        days = {x["day"]: x for x in r["days"]}
        self.assertEqual(days["2026-10-20"]["messages"], 3000 + 5 + 10 + 1000, "D 00:00 is D-1's")
        self.assertEqual(days["2026-10-20"]["farthest_km"], 450)
        self.assertEqual(days["2026-10-21"]["messages"], 20)
        self.assertEqual(days["2026-10-21"]["farthest_km"], 50, "the 400 km of 23:45-24:00 is not the 21st's")
        self.assertEqual(r["today"]["messages"], 20)
        self.assertEqual(days["2026-10-21"]["aircraft"], 3, "the running count of aircraft stays in the sampler's day")
        self.assertEqual(days["2026-10-20"]["aircraft"], 300)
        self.assertEqual(r["hours"][23]["messages"], 1000 + 10, "D 00:00 is hour 23")
        self.assertEqual(r["hours"][0]["messages"], 20)
        w = r["window"]
        self.assertEqual(w["messages"][w["labels"].index("20/10")], 4015)
        self.assertEqual(w["messages"][w["labels"].index("21/10")], 20)
        self.assertEqual(w["farthest"][w["labels"].index("21/10")], 50)
        self.assertEqual(w["totals"]["busiest_hour"], 13, "14:00 measured 13:45 to 14:00")
        # 24 hours from 14:00 on the 20th: the row stamped 14:15 is the first slot's (14h), the one stamped 14:00 is not in
        w = server.read_stats(d, now, "24h")["window"]
        self.assertEqual(w["labels"][0], "14h")
        self.assertEqual(w["messages"][0], 5, "14:15 is hour 14, slot 0")
        self.assertEqual(w["totals"]["messages"], 5 + 10 + 1000 + 20, "14:00 measured 13:45 to 14:00, before the window")
        self.assertEqual(w["farthest"][w["labels"].index("23h")], 400, "D 00:00 is slot 23h")
        self.assertEqual(w["farthest"][w["labels"].index("00h")], 50)
        self.assertEqual((w["totals"]["farthest_km"], w["totals"]["farthest_when"]), (400, "2026-10-20 23:45"))
        # the aircraft with a position are a look at the stamp's moment: 00:00's 7 stays in 00h, 14:00's 9 in 14h
        self.assertEqual(w["aircraft"][w["labels"].index("00h")], 6.5)
        self.assertEqual(w["aircraft"][0], 6.5)

    def test_empty_file_is_on_but_empty(self):
        d = self._dir()
        with open(os.path.join(d, "stats.csv"), "w") as fh:
            fh.write("when,messages,farthest_km,aircraft_pos,aircraft_seen\n")
        r = server.read_stats(d)
        self.assertEqual(r["samples"], 0)
        self.assertIsNone(r["best"])
        self.assertEqual(r["today"]["aircraft"], 0)

    def test_a_weekly_preview_that_is_not_there_says_why(self):
        # 0.36.1: /social/preview2 answered a bare "not found" on the reference Pi after a test where that post had
        # nothing to say
        import http.client, threading
        d = self._dir()
        self.addCleanup(setattr, server, "SOCIAL_DIR", server.SOCIAL_DIR)
        server.SOCIAL_DIR = d
        httpd = server.WallServer(("127.0.0.1", 0), server.Handler); port = httpd.server_address[1]
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)

        def get(path):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=5); c.request("GET", path); r = c.getresponse(); b = r.read(); c.close(); return r.status, b
        # 0.37.0: the page's flags, two capital letters and nothing else
        self.assertEqual(get("/flags/FR.png")[0], 200)
        self.assertEqual(get("/flags/fr.png")[0], 404)
        self.assertEqual(get("/flags/../server.py")[0], 404)
        self.assertEqual(get("/flags/ZZ.png")[0], 404)
        st, body = get("/social/preview3")
        self.assertEqual(st, 404)
        self.assertIn(b"nothing to say", body)
        with open(os.path.join(d, "preview3.png"), "wb") as fh:
            fh.write(b"\x89PNG fake")
        self.assertEqual(get("/social/preview3")[0], 200)
        self.assertEqual(get("/social/preview5")[0], 404)
        # 0.55.2: the summary's post 1 has its own picture too, linked beside 2 to 4 in the console
        self.assertEqual(get("/social/preview1")[0], 404)
        with open(os.path.join(d, "preview1.png"), "wb") as fh:
            fh.write(b"\x89PNG fake")
        self.assertEqual(get("/social/preview1")[0], 200)
        with open(os.path.join(os.path.dirname(server.__file__), "static", "console.js")) as fh:
            js = fh.read()
        self.assertIn('["1", "2", "3", "4"].map(', js, "the summaries' card links post 1 too")
        self.assertIn('"/social/preview1"', js)
        # 0.54.8: the first preview, never drawn (a try on an empty sky), says why instead of a bare "not found"
        st, body = get("/social/preview")
        self.assertEqual(st, 404)
        self.assertIn(b"No picture yet", body)

    def test_a_cargo_airline_is_named_on_the_page(self):
        # 0.36.1: TAY (ASL Airlines Belgium) was listed bare among the airlines most seen
        import datetime
        d = self._dir()
        with open(os.path.join(d, "fleet-2026-10-20"), "w") as fh:
            fh.write("44a001\tTAY7GX\t30000\tB734\n")
        f = server.read_fleet({"UNITS": "metric"}, d, datetime.datetime(2026, 10, 20, 23, 0))
        self.assertEqual(f["airlines"], [("ASL Airlines Belgium", 1)])

    def test_the_api_says_off_when_the_setting_is_off(self):
        import http.client, tempfile, threading
        with tempfile.NamedTemporaryFile("w", suffix=".env", delete=False) as fh:
            fh.write("STATS=0\n"); cfgpath = fh.name
        old_cfg, old_dir = server.CONFIG_FILE, server.STATS_DIR
        server.CONFIG_FILE = cfgpath; server._cfg_cache.update(mtime=None)
        httpd = server.WallServer(("127.0.0.1", 0), server.Handler); port = httpd.server_address[1]
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            def get(path):
                c = http.client.HTTPConnection("127.0.0.1", port, timeout=5); c.request("GET", path); r = c.getresponse(); b = r.read(); c.close(); return r.status, b
            st, body = get("/api/stats")
            self.assertEqual(st, 200)
            # 0.17.2: the page names the version it runs, so a screenshot says which code drew it. It travels
            # with the answer whether statistics are on or off, because the page shows the line in both states.
            self.assertEqual(json.loads(body), {"enabled": False, "version": server.VERSION})
            st, body = get("/stats")
            self.assertEqual(st, 200); self.assertIn(b"ZenithBoard statistics", body)
            d = self._dir()
            with open(os.path.join(d, "stats.csv"), "w") as fh:
                fh.write("when,messages,farthest_km,aircraft_pos,aircraft_seen\n2026-10-15 13:00,800,312,18,200\n")
            server.STATS_DIR = d
            with open(cfgpath, "w") as fh:
                fh.write("STATS=1\n")
            os.utime(cfgpath, (time.time() + 5, time.time() + 5))
            st, body = get("/api/stats")
            j = json.loads(body)
            self.assertTrue(j["enabled"]); self.assertEqual(j["samples"], 1); self.assertEqual(j["days"][0]["farthest_km"], 312)
            self.assertEqual(j["window"]["range"], "30d", "no range: thirty days, as before 0.37.0")
            self.assertEqual(json.loads(get("/api/stats?range=7d")[1])["window"]["range"], "7d")
            self.assertEqual(json.loads(get("/api/stats?range=../x")[1])["window"]["range"], "30d")
            self.assertEqual(j["version"], server.VERSION)
        finally:
            httpd.shutdown(); httpd.server_close()
            server.CONFIG_FILE, server.STATS_DIR = old_cfg, old_dir
            server._cfg_cache.update(mtime=None); os.unlink(cfgpath)


class FarthestTest(unittest.TestCase):
    """0.22.0: which aircraft was the farthest of the day, with its airline, route and the large city nearest it.
    The decoder says only how far; the wall watches aircraft.json and the statistics timer writes the record down."""

    def _dir(self):
        import tempfile
        d = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(d, ignore_errors=True))
        return d

    def test_one_window_decides_the_slot_for_the_bars_the_boxes_and_the_line(self):
        # lot 0 after 1.0 (the review of 0.99.8, S5): StatsWindow is the one place that says which slot a moment falls
        # in. 24 hours: 24 hourly slots ending with the current hour; days: calendar days ending today; nothing after now.
        import datetime
        D = datetime.datetime
        now = D(2026, 10, 20, 14, 20, 30)
        w = server.StatsWindow(now, "24h")
        self.assertEqual((w.start, len(w.keys), w.labels[0], w.labels[-1], w.first_day), (D(2026, 10, 19, 15, 0), 24, "15h", "14h", "2026-10-19"))
        self.assertEqual([w.slot(D(2026, 10, 19, 14, 59)), w.slot(D(2026, 10, 19, 15, 0)), w.slot(D(2026, 10, 20, 14, 20)), w.slot(D(2026, 10, 20, 14, 21)), w.slot(None)],
                         [None, 0, 23, None, None])
        w = server.StatsWindow(now, "7d")
        self.assertEqual((w.start, w.labels[0], w.labels[-1], w.first_day), (D(2026, 10, 14), "14/10", "20/10", "2026-10-14"))
        self.assertEqual([w.slot(D(2026, 10, 13, 23, 59)), w.slot(D(2026, 10, 14)), w.slot(D(2026, 10, 20, 14, 20)), w.slot(D(2026, 10, 20, 23, 0))], [None, 0, 6, None])
        self.assertEqual(len(server.StatsWindow(now, "30d").keys), 30)
        self.assertEqual(server.StatsWindow(now, "nonsense").range, "30d")
        # the same day and month a year earlier is not in the window (the old code matched the label "20/10")
        self.assertIsNone(w.slot(D(2025, 10, 20, 12, 0)))

    def test_a_record_is_in_the_line_exactly_when_it_is_in_a_bar(self):
        # the line under the box and the box asked two functions: a record of today stamped later than now (a clock set
        # back), or with a time that cannot be read, was in the line and not in the box. Both ask StatsWindow now.
        import datetime, json as js
        d = self._dir()
        now = datetime.datetime(2026, 10, 20, 14, 20)
        with open(os.path.join(d, "stats.csv"), "w") as fh:
            fh.write("when,messages,farthest_km,aircraft_pos,aircraft_seen\n2026-10-20 10:00,100,300,20,50\n")
        for day, rec in (("2026-10-20", {"km": 500, "time": "18:00", "hex": "3c6444"}), ("2026-10-19", {"km": 450, "time": "9h", "hex": "3c6445"}),
                         ("2026-10-18", {"km": 400, "time": "12:00", "hex": "3c6446"})):
            with open(os.path.join(d, "farthest-" + day), "w") as fh:
                js.dump(rec, fh)
        for rng in ("24h", "7d", "30d"):
            s = server.read_stats(d, now, rng)
            box, line = s["window"]["totals"]["farthest_km"], s["farthest"]["period"]
            self.assertEqual(box, (line or {}).get("km") or 300, rng)
            self.assertEqual((line or {}).get("km"), None if rng == "24h" else 400, rng)

    def test_the_24_hours_begin_at_the_same_time_for_the_line_and_the_box(self):
        # 0.99.15 (review B7): the line under the box counted records from now minus 24 hours to the minute, the box and
        # the chart from the top of the hour 23 hours back. At 14:20, yesterday's 14:45 was in the line, not in the box:
        # the line said 400 km under a box saying 300. Now both start at 15:00 yesterday.
        import datetime, json as js
        d = self._dir()
        now = datetime.datetime(2026, 10, 20, 14, 20)
        self.assertEqual(server.StatsWindow(now, "24h").start, datetime.datetime(2026, 10, 19, 15, 0))
        with open(os.path.join(d, "stats.csv"), "w") as fh:
            fh.write("when,messages,farthest_km,aircraft_pos,aircraft_seen\n2026-10-20 10:00,100,300,20,50\n")
        rec = {"km": 400, "time": "14:45", "flight": "", "hex": "3c6444"}
        with open(os.path.join(d, "farthest-2026-10-19"), "w") as fh:
            js.dump(rec, fh)
        s = server.read_stats(d, now, "24h")
        box, line = s["window"]["totals"]["farthest_km"], s["farthest"]["period"]
        self.assertEqual(box, 300)
        self.assertIsNone(line, "yesterday's 14:45 is before the window's first hour: in neither")
        # a minute inside the first hour: in both, the box and the line saying the same
        rec["time"] = "15:00"
        with open(os.path.join(d, "farthest-2026-10-19"), "w") as fh:
            js.dump(rec, fh)
        s = server.read_stats(d, now, "24h")
        self.assertEqual((s["window"]["totals"]["farthest_km"], s["window"]["totals"]["farthest_when"]), (400, "2026-10-19 15:00"))
        self.assertEqual(s["farthest"]["period"]["km"], 400)
        self.assertEqual(s["window"]["farthest"][0], 400, "the chart's first hour, 15h")
        # a record later than now (a clock set back) is in neither either
        with open(os.path.join(d, "farthest-2026-10-20"), "w") as fh:
            js.dump({"km": 500, "time": "14:21", "flight": "", "hex": "3c6445"}, fh)
        s = server.read_stats(d, now, "24h")
        self.assertEqual((s["window"]["totals"]["farthest_km"], s["farthest"]["period"]["km"]), (400, 400))

    def test_the_line_and_the_box_agree_on_a_row_at_the_windows_start(self):
        # 0.99.22 (S5): the window starts at 15:00 yesterday. The row stamped 15:00 measured 14:45 to 15:00, before it,
        # as the line leaves out a record at 14:45: in neither. The row stamped 15:15 is in both's first hour.
        import datetime, json as js
        d = self._dir()
        now = datetime.datetime(2026, 10, 20, 14, 20)
        with open(os.path.join(d, "stats.csv"), "w") as fh:
            fh.write("when,messages,farthest_km,aircraft_pos,aircraft_seen\n2026-10-19 15:00,100,500,20,50\n"
                     "2026-10-19 15:15,100,350,20,50\n2026-10-20 10:00,100,300,20,50\n")
        with open(os.path.join(d, "farthest-2026-10-19"), "w") as fh:
            js.dump({"km": 500, "time": "14:50", "flight": "", "hex": "3c6444"}, fh)
        s = server.read_stats(d, now, "24h")
        self.assertIsNone(s["farthest"]["period"], "14:50 is before the window")
        self.assertEqual((s["window"]["totals"]["farthest_km"], s["window"]["totals"]["farthest_when"]),
                         (350, "2026-10-19 15:00"), "the box leaves out the quarter hour before the window too")
        self.assertEqual(s["window"]["farthest"][0], 350)

    def test_the_box_takes_the_farthest_written_down_when_it_is_farther(self):
        # 0.99.4, the owner's /stats#7d of 30 October 2026: the box said 183 NM on 30/10 00:30 (the decoder's quarter
        # hour), the line under it SQ308 at 262 NM on 25/10 (the wall's five-second watch, written down once a day)
        import datetime, json as js
        d = self._dir()
        now = datetime.datetime(2026, 10, 30, 8, 0)
        lines = ["when,messages,farthest_km,aircraft_pos,aircraft_seen", "2026-10-25 15:15,500,300,20,100",
                 "2026-10-30 00:30,100,339,40,50"]
        with open(os.path.join(d, "stats.csv"), "w") as fh:
            fh.write("\n".join(lines) + "\n")
        with open(os.path.join(d, "farthest-2026-10-25"), "w") as fh:
            js.dump({"km": 485.3, "time": "15:17", "flight": "SIA308", "hex": "76cee1"}, fh)
        w = server.read_stats(d, now, "7d")["window"]
        self.assertEqual((w["totals"]["farthest_km"], w["totals"]["farthest_when"]), (485, "2026-10-25 15:17"))
        self.assertEqual(w["farthest"][w["labels"].index("25/10")], 485, "the chart's day too")
        self.assertEqual(w["farthest"][w["labels"].index("30/10")], 339)
        self.assertIsNone(w["farthest"][w["labels"].index("26/10")], "a day with nothing stays a gap")
        # the busiest hour is one hour of a day: 15:00 on 25/10 alone, not the week's 15:00 added up
        self.assertEqual((w["totals"]["busiest_hour"], w["totals"]["busiest_messages"]), (15, 500))
        with open(os.path.join(d, "stats.csv"), "a") as fh:
            fh.write("2026-10-26 15:15,300,10,1,1\n")           # 15:00 to 15:15 (0.99.22, S5)
        w = server.read_stats(d, now, "7d")["window"]
        self.assertEqual(w["totals"]["busiest_messages"], 400, "800 over two days")
        self.assertEqual(w["totals"]["messages"], 900, "the week's total stays the sum")
        # a written-down record shorter than the quarter hour's changes nothing
        with open(os.path.join(d, "farthest-2026-10-30"), "w") as fh:
            js.dump({"km": 200, "time": "06:00", "flight": "", "hex": "3c6444"}, fh)
        w = server.read_stats(d, now, "7d")["window"]
        self.assertEqual(w["farthest"][w["labels"].index("30/10")], 339)
        # 24 hours: yesterday's 25/10 is outside, today's 06:00 is in the 06h slot
        w = server.read_stats(d, now, "24h")["window"]
        self.assertEqual((w["totals"]["farthest_km"], w["totals"]["farthest_when"][11:]), (339, "00:15"), "the row stamped 00:30 measured from 00:15 (0.99.22, S5)")

    def test_the_tracker_keeps_the_farthest_position_of_each_day(self):
        import datetime
        tr = server.FarthestTracker()
        noon = time.mktime(datetime.datetime(2026, 10, 18, 12, 0, 30).timetuple())
        tr.observe({"aircraft": [
            {"hex": "4ca123", "flight": "RYR8526 ", "r": "EI-DCL", "t": "B738", "lat": 49.9, "lon": 4.5, "alt_baro": 37000, "seen_pos": 0.5},
            {"hex": "3c6444", "flight": "DLH4YK", "lat": 51.5, "lon": 3.0, "alt_baro": 38000, "seen_pos": 0.4},   # farther still
            {"hex": "3c0001", "lat": 52.5, "lon": 2.0, "alt_baro": "ground", "seen_pos": 1},     # on the ground: not a range record
            {"hex": "3c0002", "lat": 53.0, "lon": 1.0, "alt_baro": 30000, "seen_pos": 45},       # position too old
            {"hex": "~2a0001", "lat": 53.0, "lon": 1.0, "alt_baro": 30000, "seen_pos": 1},       # a made-up address
            {"hex": "3c0003", "lat": 40.0, "lon": -9.0, "alt_baro": 30000, "seen_pos": 1},       # beyond what a receiver hears
            {"hex": "3c0004", "alt_baro": 30000},                                                # no position
        ]}, LAT, LON, now=noon)
        recs = tr.snapshot()
        self.assertEqual(len(recs), 1)
        r = recs[0]
        self.assertEqual((r["day"], r["time"], r["hex"], r["flight"], r["alt_ft"]), ("2026-10-18", "12:00", "3c6444", "DLH4YK", 38000))
        self.assertAlmostEqual(r["km"], server.haversine_km(LAT, LON, 51.5, 3.0), delta=0.1)
        # a nearer aircraft later the same day changes nothing; a farther one replaces the record
        tr.observe({"aircraft": [{"hex": "4ca123", "lat": 49.9, "lon": 4.5, "alt_baro": 37000}]}, LAT, LON, now=noon + 60)
        self.assertEqual(tr.snapshot()[0]["hex"], "3c6444")
        tr.observe({"aircraft": [{"hex": "4ca124", "lat": 52.2, "lon": 2.5, "alt_baro": 39000}]}, LAT, LON, now=noon + 120)
        self.assertEqual(tr.snapshot()[0]["hex"], "4ca124")
        # a new day starts its own record; two days are kept, not more
        for days in (1, 2, 3):
            tr.observe({"aircraft": [{"hex": "4ca125", "lat": 50.0, "lon": 6.0, "alt_baro": 9000}]}, LAT, LON, now=noon + days * 86400)
        self.assertEqual([x["day"] for x in tr.snapshot()], ["2026-10-20", "2026-10-21"])

    def test_a_callsign_heard_before_or_after_the_farthest_position_names_it(self):
        # 0.24.0, from the real page: "18/10 13:09 · TF-ICE · BOEING 737 MAX 8 · 11 890 m · 322 km", no flight and no
        # route. At the edge of range the decoder had the positions before the callsign; it came a few seconds later
        import datetime
        noon = time.mktime(datetime.datetime(2026, 10, 18, 13, 9, 0).timetuple())
        tr = server.FarthestTracker()
        tr.observe({"aircraft": [{"hex": "4cc2b1", "r": "TF-ICE", "t": "B38M", "lat": 51.6, "lon": 3.0, "alt_baro": 39000}]}, LAT, LON, now=noon)
        self.assertEqual(tr.snapshot()[0]["flight"], "")
        tr.observe({"aircraft": [{"hex": "4cc2b1", "flight": "ICE528  ", "lat": 51.4, "lon": 3.2, "alt_baro": 39000}]}, LAT, LON, now=noon + 20)
        r = tr.snapshot()[0]
        self.assertEqual((r["flight"], r["time"]), ("ICE528", "13:09"), "the record stays the farthest position, now named")
        # heard first, nearer, then the farthest position without it: named too
        tr.observe({"aircraft": [{"hex": "4cc2b2", "flight": "ICE529", "lat": 50.0, "lon": 6.0, "alt_baro": 30000}]}, LAT, LON, now=noon + 60)
        tr.observe({"aircraft": [{"hex": "4cc2b2", "lat": 52.0, "lon": 2.6, "alt_baro": 30000}]}, LAT, LON, now=noon + 120)
        self.assertEqual(tr.snapshot()[0]["flight"], "ICE529")
        # forgotten an hour after it was last heard
        tr.observe({"aircraft": []}, LAT, LON, now=noon + 60 + server.CALLSIGN_KEEP_S + 1)
        self.assertEqual(tr.calls, {})

    def test_the_nearest_city_of_100000_or_more(self):
        # checked against GeoNames' own positions: Luxembourg-City is under 100 000 there, so its nearest is Trier
        self.assertEqual(server.nearest_city(49.6116, 6.1319), {"name": "Trier", "country": "DE", "km": 40})
        self.assertEqual(server.nearest_city(49.25, 6.23)["name"], "Metz")
        self.assertEqual(server.nearest_city(45.76, 4.84)["name"], "Lyon")
        self.assertIsNone(server.nearest_city(0, 0, cities=[]))

    def test_the_city_list_names_cities_not_their_districts(self):
        names = {c[0] for c in server.load_cities()}
        # set differences, so a failure names the cities concerned (CodeQL: an assertTrue(a <= b) says nothing)
        self.assertEqual(set(), {"Paris", "Berlin", "Lyon", "Metz", "Trier", "Saarbrücken"} - names)
        self.assertEqual(set(), {"Paris 15 Vaugirard", "Neukölln", "Lyon 03", "Kreuzberg"} & names)
        # GeoNames gives these two an administrative area's population (checked, see tools/make_cities.py): the
        # preview named a point over the Channel "near Saint Peters", a part of Broadstairs of 7 000 people
        self.assertEqual(set(), {"Saint Peters", "Mendip"} & names)
        self.assertEqual(server.nearest_city(51.25, 2.0), {"name": "Brugge", "country": "BE", "km": 85})
        self.assertGreater(len(names), 4000)
        with open(server.CITIES_FILE, encoding="utf-8") as fh:
            head = fh.read(400)
        self.assertIn("GeoNames", head); self.assertIn("Creative Commons Attribution 4.0", head)     # the licence travels with it

    def test_the_route_answer_carries_the_flight_number(self):
        self.assertEqual(server.parse_route(ADSBDB_EASYJET)["flight_iata"], "U21234")      # the real answer of 15 October
        self.assertNotIn("flight_iata", server.parse_route(ADSBDB_SAMPLE))                 # an answer without one
        bad = json.loads(json.dumps(ADSBDB_EASYJET)); bad["response"]["flightroute"]["callsign_iata"] = "<script>"
        self.assertNotIn("flight_iata", server.parse_route(bad))

    REC = {"day": "2026-10-18", "time": "14:32", "hex": "406a1b", "flight": "EZY1234", "registration": "G-EZAB", "type": "A319",
           "category": "A3", "dbFlags": None, "alt_ft": 37000, "km": 151.2, "lat": 49.95, "lon": 4.4, "track": 135, "gs": 450}

    def test_a_record_described_with_its_airline_route_and_city(self):
        route = lambda cs: server.parse_route(ADSBDB_EASYJET) if cs == "EZY1234" else None
        d = server.describe_farthest(dict(self.REC), {}, route_lookup=route, airlines={"EZY": {"name": "easyJet"}}, types={})
        self.assertEqual((d["airline"], d["flight"], d["flight_iata"]), ("easyJet", "EZY1234", "U21234"))
        self.assertEqual(d["route"]["from"]["city"], "Edinburgh"); self.assertEqual(d["route"]["from"]["iata"], "EDI")
        self.assertEqual(d["route"]["to"]["iata"], "BSL")
        self.assertEqual((d["alt_ft"], d["km"], d["time"], d["registration"]), (37000, 151.2, "14:32", "G-EZAB"))
        self.assertEqual(d["near"], {"name": "Charleroi", "country": "BE", "km": 51})   # Charleville-Mézières, nearer, has 46 000
        self.assertEqual(d["pending"], [])
        # neither the aircraft's position nor the airports' leaves: the page names places, it does not plot them
        self.assertNotIn('"lat"', json.dumps(d)); self.assertNotIn('"lon"', json.dumps(d))

    def test_a_route_that_cannot_be_this_flight_is_dropped(self):
        route = lambda cs: server.parse_route(ADSBDB_EASYJET)
        far_off = dict(self.REC, lat=60.5, lon=20.0, track=0)          # over the Baltic, nowhere near Edinburgh-Basel
        self.assertIsNone(server.describe_farthest(far_off, {}, route_lookup=route, airlines={}, types={})["route"])

    def test_a_route_on_its_way_is_said_pending_and_none_asked_with_routes_off(self):
        asked = []
        def route(cs):
            asked.append(cs); return None
        route.pending = lambda cs: True
        d = server.describe_farthest(dict(self.REC), {}, route_lookup=route, airlines={}, types={})
        self.assertEqual(d["pending"], ["route"]); self.assertEqual(asked, ["EZY1234"])
        d = server.describe_farthest(dict(self.REC), {}, airlines={}, types={})       # SHOW_ROUTES=0: no lookup at all
        self.assertIsNone(d["route"]); self.assertEqual(d["pending"], [])
        self.assertIsNotNone(d["near"])                                                # the city needs no internet

    def test_the_page_reads_what_the_timer_wrote(self):
        import datetime
        d = self._dir()
        now = datetime.datetime(2026, 10, 18, 15, 0)
        with open(os.path.join(d, "stats.csv"), "w") as fh:
            fh.write("when,messages,farthest_km,aircraft_pos,aircraft_seen\n2026-10-16 21:00,9,355,1,1\n2026-10-18 14:45,9,322,1,1\n")
        def put(day, **kw):
            with open(os.path.join(d, "farthest-" + day), "w") as fh:
                json.dump(dict({"day": day, "time": "10:00", "hex": "abc123", "km": 300.0, "lat": 1.0, "secret": "x"}, **kw), fh)
        put("2026-10-18", km=318.4, flight="EZY1234")
        put("2026-10-17", km=340.0)
        put("2026-09-01", km=400.0)                                    # older than thirty days: not the month's best
        with open(os.path.join(d, "farthest-2026-10-15"), "w") as fh:
            fh.write("not json")
        r = server.read_stats(d, now)["farthest"]
        self.assertEqual(r["today"]["km"], 318.4); self.assertEqual(r["today"]["flight"], "EZY1234")
        self.assertEqual(r["best"]["day"], "2026-10-17")
        self.assertNotIn("lat", r["today"]); self.assertNotIn("secret", r["today"])   # only what the page shows
        self.assertFalse(r["best_box_detailed"])          # the box's 355 km of 16/10 came before the details were kept
        put("2026-10-16", km=352.0)
        self.assertTrue(server.read_stats(d, now)["farthest"]["best_box_detailed"])

    def test_the_api_answers_only_with_statistics_on(self):
        self.assertEqual(server.farthest_answer({"STATS": "0"}), {"enabled": False})
        old = server._farthest
        server._farthest = server.FarthestTracker()
        try:
            server._farthest.observe({"aircraft": [{"hex": "406a1b", "flight": "EZY1234", "lat": 49.95, "lon": 4.4, "alt_baro": 37000}]}, LAT, LON)
            got = server.farthest_answer({"STATS": "1", "SHOW_ROUTES": "0"})         # routes off: nothing asked of adsbdb
            self.assertTrue(got["enabled"]); self.assertEqual(len(got["days"]), 1)
            self.assertEqual(got["days"][0]["flight"], "EZY1234"); self.assertIsNone(got["days"][0]["route"])
        finally:
            server._farthest = old


class SeenTrackerTest(unittest.TestCase):
    """0.54.18: every aircraft of the day, noted every five seconds, so that the statistics count those that crossed
    between two quarter-hour samples (the owner's /stats was 11% under FlightAware's count)."""

    def test_it_keeps_every_real_address_with_the_fleet_columns(self):
        import datetime
        tr = server.SeenTracker()
        t0 = time.mktime(datetime.datetime(2026, 10, 23, 9, 15, 0).timetuple())
        tr.observe({"aircraft": [{"hex": "4CA123", "flight": "RYR5ZK  ", "alt_baro": 37000.0, "t": "B738", "category": "a3"},
                                 {"hex": "~2a0001"}, {"hex": "3c6444", "dbFlags": 1}, "junk"]}, now=t0)
        tr.observe({"aircraft": [{"hex": "4ca123", "alt_baro": 12000}]}, now=t0 + 600)       # no callsign this time
        day = tr.snapshot()["2026-10-23"]
        self.assertEqual(sorted(day), ["3c6444", "4ca123"], "the ~ address is made up, as the timer always counted")
        self.assertEqual(day["4ca123"], ["RYR5ZK", "12000", "B738", "A3", "", "0925"], "a blank keeps what was known")
        self.assertEqual(day["3c6444"][4], "1")

    def test_two_days_only(self):
        import datetime
        tr = server.SeenTracker()
        for d in (20, 21, 22):
            tr.observe({"aircraft": [{"hex": "abcdef"}]}, now=time.mktime(datetime.datetime(2026, 10, d, 12).timetuple()))
        self.assertEqual(sorted(tr.snapshot()), ["2026-10-21", "2026-10-22"])

    def test_the_watch_needs_no_position_for_it(self):
        with open(os.path.join(os.path.dirname(server.__file__), "server.py")) as fh:
            src = fh.read()
        i = src.index("def farthest_watch")
        self.assertLess(src.index("_seen.observe(data)", i), src.index("if lat or lon", i))

    def test_the_list_is_for_the_loopback_and_never_through_a_proxy(self):
        # review B14 (T4): this was a check of the source's text; now the running server is asked. The timer asks on
        # the loopback with no proxy header; behind a reverse proxy everyone comes from 127.0.0.1 with one of its
        # headers, and a home address is not the timer either: each of those gets a 404, as if nothing were there.
        import http.client, tempfile, threading
        with tempfile.NamedTemporaryFile("w", suffix=".env", delete=False) as fh:
            fh.write("ALLOW_FROM=private\nSTATS=1\n")
            cfgpath = fh.name
        self.addCleanup(os.unlink, cfgpath)
        old_cfg = server.CONFIG_FILE
        self.addCleanup(lambda: (setattr(server, "CONFIG_FILE", old_cfg), server._cfg_cache.update(mtime=None)))
        server.CONFIG_FILE = cfgpath
        server._cfg_cache.update(mtime=None)
        from_home = {"addr": None}

        class Handler(server.Handler):                 # what a request from another machine of the house looks like
            def setup(self):
                super().setup()
                if from_home["addr"]:
                    self.client_address = (from_home["addr"], 50000)
        httpd = server.WallServer(("127.0.0.1", 0), Handler)
        port = httpd.server_address[1]
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)

        def get(headers=None):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            c.request("GET", "/api/seen", headers=headers or {})
            r = c.getresponse(); body = r.read(); c.close()
            return r.status, body
        status, body = get()
        self.assertEqual(status, 200, "the statistics timer, on the loopback")
        self.assertIn("days", json.loads(body))
        self.assertEqual(get({"X-Forwarded-For": "192.168.1.50"})[0], 404, "through a proxy that says X-Forwarded-For")
        self.assertEqual(get({"Forwarded": "for=192.168.1.50"})[0], 404, "through a proxy that says Forwarded")
        from_home["addr"] = "192.168.1.50"
        self.assertEqual(get()[0], 404, "a home address, allowed to read the wall, is not the timer")
        from_home["addr"] = "::ffff:127.0.0.1"
        self.assertEqual(get()[0], 200, "the loopback written as IPv6")


class PhotoUrlTest(unittest.TestCase):
    """The photo address is somebody else's answer, and the Pi fetches it itself: it has to be checked first."""

    # The exact address Planespotters answered with on 13 October 2026. The pictures are on plnspttrs.net, not on
    # the planespotters.net the API itself answers on. 0.11.1 allowed only the latter, so every photo was refused
    # in silence and the wall drew its generic plane instead. The real address is pinned here so that a check
    # written from a guess cannot pass again.
    REAL_ANSWER = {"photos": [{"id": "1982059",
                               "thumbnail_large": {"src": "https://t.plnspttrs.net/36434/1982059_2d5d48e9d8_280.jpg"},
                               "link": "https://www.planespotters.net/photo/1982059/hb-jcn-swiss",
                               "photographer": "Mehrad Watson"}]}

    def test_the_address_planespotters_really_answers_is_allowed(self):
        self.assertTrue(server.photo_url_allowed(self.REAL_ANSWER["photos"][0]["thumbnail_large"]["src"]))

    def test_planespotters_addresses_are_allowed(self):
        for url in ("https://t.plnspttrs.net/36434/1982059_2d5d48e9d8_280.jpg",
                    "https://plnspttrs.net/x.jpg",
                    "https://cdn.planespotters.net/x.jpg",
                    "https://planespotters.net/photo.jpg",
                    "https://api.planespotters.net/pub/photos/hex/abc"):
            self.assertTrue(server.photo_url_allowed(url), url)

    def test_anything_else_is_refused(self):
        for url in ("http://cdn.planespotters.net/x.jpg",          # not https
                    "https://192.168.1.1/admin",                   # the home network
                    "https://127.0.0.1:8080/api/config",
                    "http://169.254.169.254/latest/meta-data/",
                    "file:///etc/zenithboard/config.env",
                    "https://evil.example/x.jpg",
                    "https://planespotters.net.evil.example/x.jpg",  # suffix that only looks right
                    "https://notplanespotters.net/x.jpg",
                    "https://plnspttrs.net.evil.example/x.jpg",     # the picture domain, as a prefix only
                    "https://notplnspttrs.net/x.jpg",
                    "http://t.plnspttrs.net/x.jpg",                 # the right host, but not https
                    "", None):
            self.assertFalse(server.photo_url_allowed(url), url)

    def test_an_answer_with_a_foreign_address_is_dropped(self):
        meta, ok = server.parse_photo_answer({"photos": [{"thumbnail_large": {"src": "https://evil.example/x.jpg"},
                                                          "photographer": "x", "link": "y"}]})
        self.assertIsNone(meta)
        self.assertTrue(ok)        # a complete answer, just not one to follow: do not keep asking

    def test_the_real_answer_is_kept_whole(self):
        meta, ok = server.parse_photo_answer(self.REAL_ANSWER)
        self.assertEqual(meta["url"], "https://t.plnspttrs.net/36434/1982059_2d5d48e9d8_280.jpg")
        self.assertEqual(meta["photographer"], "Mehrad Watson")
        self.assertTrue(ok)

    def test_a_photo_page_link_elsewhere_is_dropped(self):
        # 0.54.11: the link became the credit's href unchecked
        for link in ("javascript:alert(1)", "https://evil.example/photo/1", "http://www.planespotters.net/photo/1", "y"):
            meta, ok = server.parse_photo_answer({"photos": [{"thumbnail_large": {"src": "https://cdn.planespotters.net/x.jpg"},
                                                              "photographer": "Jane Doe", "link": link}]})
            self.assertEqual(meta["url"], "https://cdn.planespotters.net/x.jpg", link)
            self.assertIsNone(meta["link"], link)

    def test_a_normal_answer_is_kept(self):
        meta, ok = server.parse_photo_answer({"photos": [{"thumbnail_large": {"src": "https://cdn.planespotters.net/x.jpg"},
                                                          "photographer": "Jane Doe", "link": "https://www.planespotters.net/photo/1"}]})
        self.assertEqual(meta["url"], "https://cdn.planespotters.net/x.jpg")
        self.assertEqual(meta["photographer"], "Jane Doe")
        self.assertTrue(ok)


class UserAgentTest(unittest.TestCase):
    """Planespotters refuses a request that does not say who is asking and how to reach them."""

    def test_it_names_the_project_the_version_and_a_contact_address(self):
        self.assertTrue(server.USER_AGENT.startswith("ZenithBoard/" + server.VERSION))
        self.assertIn("https://github.com/regis57/ZenithBoard", server.USER_AGENT)

    def test_every_outside_request_uses_it(self):
        with open(os.path.join(os.path.dirname(__file__), "..", "flightinfo", "server.py")) as fh:
            source = fh.read()
        self.assertNotIn('"User-Agent": "ZenithBoard/%s"', source)   # the short form Planespotters refuses
        self.assertEqual(source.count('"User-Agent": USER_AGENT'), source.count('"User-Agent"'))


class ResponseHeaderTest(unittest.TestCase):
    """Only our own strings end up in a header."""

    def test_the_pi_keeps_no_photo_and_the_answer_a_day_at_most(self):
        # 0.24.5: the proxy and its cache of pictures are gone (Planespotters' terms); the API's answer, 24 h at most
        self.assertFalse(hasattr(server, "fetch_photo_bytes"))
        self.assertFalse(hasattr(server, "_photo_bytes"))
        self.assertEqual(server._photos.found_ttl, 24 * 3600)
        with open(server.__file__) as fh:
            self.assertNotIn('"/api/photo/"', fh.read())

    def test_header_values_only_ever_come_from_our_tables(self):
        hv = server.Handler._header_values
        self.assertEqual(hv("application/json", "no-store"), ("application/json", "no-store"))
        self.assertEqual(hv("image/png", "max-age=3600"), ("image/png", "max-age=3600"))
        # anything we did not write ourselves gets the safe default, line break or not
        self.assertEqual(hv("text/plain\r\nX-Evil: 1", "no-store\r\nSet-Cookie: a=b"),
                         ("application/octet-stream", "no-store"))
        self.assertEqual(hv("text/html; x=y", "public"), ("application/octet-stream", "no-store"))

    def test_files_are_typed_by_their_extension(self):
        for ext, want in ((".html", "text/html; charset=utf-8"), (".js", "text/javascript; charset=utf-8"),
                          (".css", "text/css; charset=utf-8"), (".svg", "image/svg+xml"), (".json", "application/json")):
            self.assertEqual(server.FILE_TYPES[ext], want)
            self.assertIn(want, server.HEADER_TYPES)       # and every one of them is allowed through _send

    def test_every_file_the_wall_serves_has_a_known_type(self):
        for folder in ("static", "demo"):
            root = os.path.join(os.path.dirname(__file__), "..", "flightinfo", folder)
            for dirpath, _, files in os.walk(root):
                for f in files:
                    self.assertIn(os.path.splitext(f)[1].lower(), server.FILE_TYPES, os.path.join(dirpath, f))


if __name__ == "__main__":
    unittest.main()
