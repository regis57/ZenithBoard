# Testing

The suite answers one question: *does this behave the same after the change?* It cannot answer *does this work on a Raspberry Pi* — nothing here touches real hardware — so a green run and [Project status](Project-status) are two different promises.

No test framework is installed. Python uses `unittest` from the standard library; the shell and Node tests are plain scripts that exit non-zero on failure. Two Node tests, `test_console_keys.js` (0.99.18) and `test_stats_page.js` (0.99.20), drive the pages in headless Chromium and need Playwright: `npm install playwright@1.56.1`, then `npx playwright install chromium` (CI installs both).

## Run everything

The same suites CI runs (CI names each file in `.github/workflows/ci.yml`; these globs pick up the same files, and
`tests/test_docs.sh` fails when the list leaves one out). A suite that fails says `FAIL` and its name, and the loop goes on
to the next one, so one run shows every failure:

```bash
shellcheck -x -S warning install.sh bin/zenithboard bin/zenithboard-demo lib/*.sh tests/*.sh tools/*.sh
python3 -m unittest discover -s tests -v
for t in tests/test_*.sh; do bash "$t" || echo "FAIL $t"; done
for t in tests/test_*.js; do node "$t" || echo "FAIL $t"; done
for f in flightinfo/static/*.js tools/*.js tools/graphs1090-look/*.js; do node --check "$f" || echo "FAIL $f"; done
```

Run the whole set before pushing. It takes about two and a half minutes on a four-core laptop (measured 31 October 2026:
the shell tests 1 min 20 s, Python 30 s, Node 25 s with its two Chromium suites, shellcheck a few seconds), and the shell
tests are the ones that catch the expensive mistakes. The tests that draw with Pillow (the split-flap and map pictures, the summaries' cards) need it and its font, or they
are skipped (`needs_pil` in `test_social.py`, 0.99.21 review B14): `sudo apt install python3-pil fonts-dejavu-core` (CI
installs them). The social tests draw in a temporary folder of their own, never in `/run/zenithboard/social`.

## What covers what

| Test | Covers |
|---|---|
| `test_server.py` | Route plausibility, the hexdb second opinion and its cache, the VRS third opinion (1.3: callsigns written as the files write them, a big airline's split files, FIN9RL; 1.4.5: LY841's leg to Liège, the files' cache bounded by count and size), the lookup queue and cache when full, what `build_planes` shows, `/api/planes` with a radius or a setting that is not a finite number, a service's name of 20,000 commas cleaned in under half a second and its answer bounded, a connection that never finishes closed, an address outside `ALLOW_FROM` refused before it sends anything, the connection caps, `Transfer-Encoding` refused (1.4.6), `/api/seen` answered on the loopback only and never through a proxy's `X-Forwarded-For` or `Forwarded` (asked of the running server) |
| `test_aircraft.py` | Reading `aircraft.json`, merging 1090 MHz with UAT |
| `test_memory.py` | `zenithboard memory` (0.34.0), against a `/proc` and a cgroup tree made in a temporary folder: a service's processes added up (the social service's Python and Node together), PSS when readable and RSS otherwise, the small services counted together, what runs outside the services, the largest processes |
| `test_places.py` | The region's own list of places (0.27.0), made from real lines of GeoNames' country files (`tools/make_local_places.py`), and the maps naming from it |
| `test_units.sh` | Every systemd unit is sandboxed and keeps exactly what its job needs: the exposure score from `systemd-analyze` itself, each unit under its ceiling |
| `test_patches.sh` | Debian security patches: the rule written, exactly what it allows, and that `off` puts the Pi back as it was (apt-get and dpkg stubs) |
| `test_security.sh` | `zenithboard security` against a Pi of stubs (ss, sshd, systemd-analyze, curl, dpkg), first with every hole open, then every hole closed: each line's verdict, its fix, the exit status |
| `test_backup.sh` | Backup and restore (0.42.0): what a backup holds and never holds, what the console's backup leaves out, the archives refused, the typed word, a restore on a new card (settings, what was on switched on again, statistics merged, posting history, the networks' identities, graphs1090's history, what was there before kept) |
| `test_graphs.sh` | graphs1090 (0.32.0, off by default): `on` refuses without lighttpd or room in `/run`, runs the author's installer and notes the packages it added; `off` runs its uninstaller and removes those packages only (never a purge, which deletes the history), keeps the history, leaves a package something else needs |
| `test_tailscale.sh` | Tailscale (0.45.0, off by default): the repository for this system's version, a list refused unless it is Tailscale's own and signed, the wall told to answer Tailscale's range and told to stop exactly, `remove` after the typed word taking only what ZenithBoard installed, the console over Tailscale only when chosen |
| `test_legacy.sh` | 0.30.0: what an older ZenithBoard left of ACARS and Grafana is found, said by status and update (never removed by an update), removed by `acars remove` after the typed word; no menu or command offers ACARS any more |
| `test_update_types.py` | The monthly aircraft-type refresh |
| `test_gain.sh` | The real gain steps, editing `RECEIVER_OPTIONS`, reading `stats.json`, the advice, the 24-hour log and its pruning |
| `test_reliability.sh` | Both watchdogs, the netwatch decisions, the Wi-Fi diagnosis and reset, the health screen |
| `test_network.sh` | Fixed address and DHCP |
| `test_wifi.sh` | Radio, country, scan, connect, forget |
| `test_logs_uat.sh` | Log size, caps, clean-up; the UAT step |
| `test_hardware.sh` | Pi model detection and the warnings for the tighter models |
| `test_update_sync.sh`, `test_versions.sh` | That the updater knows every component, that every unit file is refreshed, that the wall is asked which version it is actually running and restarted when it is behind, and that the version numbers agree (`lib/versions.sh`, the server, `Home.md`, `Project-status.md`: 0.54.1; before, only the shape of the number was checked) |
| `test_fr24_key.sh` | The Flightradar24 signing key, by fingerprint |
| `test_mlat.sh` | 1.2, which network does MLAT (`MLAT_NETWORK`), with stand-ins for systemctl, piaware-config and apt: ADSB Exchange by default and nothing moved; the others switched off before the chosen one is switched on; a network not installed cannot be chosen, nor Flightradar24; the network that held MLAT being removed gives it back to ADSB Exchange; Flightradar24's stays off whatever is chosen; a feeder restarted only when its switch moved; each choice says how to go back |
| `test_radarbox.sh` | AirNav Radar (0.99.6): its key by fingerprint and a refused repository leaving nothing, `rbfeeder.ini` written section by section with MLAT off, the MLAT guard, the sharing key kept by a backup, a restore and a removal, the position |
| `test_watchlist.py`, `test_social.sh` (watch list) | Lot 3 (1.4): every one of the list's 54 categories in a group, the reduced copy (four columns, a private owner's name never kept, nor a label, a tag or a link; a category not known is private; Ukraine and Da Comrade by the list's class), the rule off by default, Bluesky's three groups and Telegram's five, the words (*State aircraft of Italy, possibly carrying its leaders*) and in every language of the posts; on, off, update, groups by command, a download that is not the list keeping the copy |
| `test_telegram.py`, `test_telegram.sh` | Telegram (0.99.6): the squawk rule (two reads, the aircraft's own status, once per flight and code, anywhere in range), one message per crossing and the rules, the words in the messages' language and never the receiver, the pacing and Telegram's answers (429, a supergroup, a token never in an error) against a stand-in for its Bot API; the token's file, on and off, each setting, the templates and their .bak, the console's actions, the unit's sandbox |
| `test_menus.sh` | Every menu has exactly one `back` entry and no dead item |
| `test_i18n.sh` | The pages' languages (0.47.0): every shipped catalogue complete and in the English's shape, the language codes the same everywhere, the review sheets current, a reviewer's corrections applied (a broken one refused), `console lang`, graphs1090's copy put and taken away exactly |
| `test_install.sh` | `install.sh` run as a newcomer runs it, against a whiptail that answers from a script and records every screen: the flags, the first-run wizard from a blank settings file to the main menu, a bad latitude or altitude asked again, the hardware notice once, a clear stop when whiptail cannot be installed, no error on a machine that is not a Pi, the five colours and the six settings groups the README names |
| `test_format.js` | Formatting and unit conversion on the wall |
| `test_shapes.js`, `test_scene.js`, `test_flap.js` | Silhouettes, the animated scene, the split-flap board |
| `test_flags.js`, `test_server.py` → `RegistrationCountryTests` | The two flags on the wall: the country read from the registration (1.4.2: else from the ICAO address, MM62243 → Italy), the country the aircraft was built in, and the drawing, which fits its box, stays distinguishable from its neighbours and is never a black band lost on a black wall |
| `test_scroll.js` | A name too long for its row turns continuously: the real `textRow` and `row()` taken from `app.js`, every offset of a full turn one dot left of the one before (0.14.2) |
| `test_settings.sh` | Settings export never carries a secret, import takes only `KEY=VALUE` and keeps a way back; preset names, keys and what the wall serves; Wi-Fi hardening sets two things and `off` puts them back (against an `nmcli` stub); the `stats gaps` counters against a wall stub on the loopback; the typed word before each destructive menu step |
| `test_social.py`, `test_social.sh` | The posts' words for every case (the altitude never read as a distance), the choice under the rules, the track memory, both real renderers — Node's PNG with its labelled rows and the wall's colours, Pillow's split-flap JPEG with fake map tiles, the tile address, cache and fallbacks — the exact requests sent to Bluesky (against fakes shaped like the real answers), the secrets file's mode and contents, the 0.19.0 clean-up of a Mastodon token, the picture settings, on/off/remove, and the audit's line |
| `test_statsjs.js` | The statistics charts' axis: a handful of round lines whatever the size, from ten to billions of messages; the farthest aircraft's line, with each part left out when it is not known, in English and in French |
| `test_units_table.js` | The pages' units (`static/units.js`) against `tests/units_table.json`; no factor written in another page script; the wall's and the statistics' pages load `units.js` before the script that uses it |
| `test_units_table.py` | The Python units (`flightinfo/units.py`) against the same table; no factor written in another Python file |
| `test_receiver_health.py` | 1.2, the receiver alert: the three rules of `flightinfo/receiver_health.py` on months shaped like the owner's (a normal month, a month of fewer aircraft, the quietest night say nothing; deaf, a drop by day, a range that wears away do), a flicker being one alert, the thresholds as settings, the file read whatever is in it; and the Telegram service: off by default, one message at the start and one at the end, in the messages' language, never counted as a crossing, `health check` replaying the days kept |
| `test_saved_state.py` | What the two posting services remember (`flightinfo/saved_state.py`): a missing or cut file reads as empty, an unchanged state is not written again, a write by another process is noticed, a card that refuses does not stop the service, SIGTERM writes before leaving (the Bluesky service too), and neither service writes `state.json` by itself |
| `test_rules.py` | The settings' one table of rules (`lib/rules.tsv`): the shell reader (the command, the menus, the presets, the import) and the Python reader (the web console) give the same answer for every key against some sixty values, hostile ones among them; the console's choices and ranges come from the table, with no list of its own left; the sharing settings too (radius, gap, look, map, colour, the rules worth a post or a message) |
| `test_post_lang.py` | The posts' language (0.51.0): the plural rules against Node's Intl for every language, numbers, dates, countries, the clock and the metric units as CLDR writes them (0.52.1: pukul 13.50, 839 км/ч, Arabic's metre by the count; English unchanged), the templates' `[parts]`, filters and French elision, the owner's templates checked, and every shipped catalogue turned into real posts and summaries that fit and leave nothing unfilled |
| `test_i18n.js` | The pages' translation (0.47.0): English as key and fallback, placeholders, French and Russian plurals, decimals, the browser's language at the first visit, every word the console asks for in the French catalogue |
| `test_server.py` → `FarthestTest`, `test_stats.sh` | The farthest aircraft (0.22.0): what the watch keeps and ignores, the nearest city against GeoNames' real positions (Luxembourg-City's nearest of 100 000 is Trier), no district and no position in what is written, the route check, the timer waiting for a route on its way, never replacing a farther record, pruning |
| `test_watchlist_page.py` | 1.5.3: one entry per airframe by its registration, the military aircraft the list misses, the link made without asking anybody, a vanity plate sorted by who flies it (`test_watchlist.py`); 1.5.0: the watch list's page: day by day from the fleet files, the most heard first, the groups counted; the operator for every group, presumed for private owners, companies and remarkable aircraft (1.5.1), and never given to a post (`Table.get`); the earlier rule, the operator only for states, rescue and remarkable aircraft; no position nor the list's labels in the answer; an unknown group read as private, the days bounded, nothing after today; `/console/watchlist` served, its data refused signed out (401) and outside the home network (403); the console's link, and no `innerHTML` in the page's script |
| `test_stats.sh` (watch list) | 1.3.1: `stats watchlist` against a five-aircraft list and three day files: the days and the list named with its licence, distinct aircraft and per day, by group and category, an address in capitals matched, what was never heard left out, a category listed most days first, a category not heard said so, no day file said so |
| `test_layout.js` | The settings gear clears the photo and the silhouette on 15 screen sizes |
| `test_poll.js` | How the wall talks to the Pi (0.99.17): the whole of `app.js` run against a stand-in page, clock and `fetch`. A Pi that hangs: one request out at a time, each given up after five seconds, NO ANSWER after the third; a name the Pi refuses (403): WRONG NAME on the dots and the flaps, no reload, no failure counted; the ALLOW_FROM refusal still a failure; an error from `/api/config` leaves the defaults; every screen's words fit 128 dots and 16 flaps, in letters the font and the flaps have |
| `test_console_keys.js` | The console with the keyboard, in headless Chromium through Playwright (0.99.18): the page's own scripts against stand-in answers of the Pi and its real list of actions. Enter in a field runs its action once and leaves its button waiting; the focus stays on a switch drawn again after its question; a question and the Activity drawer take the focus, keep Tab inside and give it back; the page reads the Pi again after two minutes (not while a field has the focus) and when its tab is shown again. On a 360 px phone in en, fr, ru, de and ar (0.99.19): no tile's figure or line and no tab label cut, no label broken inside a word, a title on every figure and line, a toast that lets taps through and stays clear of the tab bar; in Arabic at 1280 px the side bar's mark on its right edge. Needs `playwright` (CI installs 1.56.1 and its Chromium) |
| `test_stats_page.js` | `/stats` and graphs1090's page in ZenithBoard's look, in headless Chromium through Playwright (0.99.20): `/stats` from the real `read_stats()` over eight days of made-up samples and a made-up fleet; graphs1090's page a stand-in of its `index.html` patched by the real `graphs_look_apply`, and of its `graphs.js` rewriting the address to `?timeframe=` as the real one does. On a 360 px phone the military rows have no bar and the page does not scroll sideways; at 360 and 1280 px a chart's tooltip stays inside the screen at both ends and at the top, and a scroll hides it; at 768, 900 and 1024 px every box's figure fits, in en, ar and fi; in Arabic a cargo airline's model keeps its gap from the name; graphs1090's page opened with `?lang=fr` or `?lang=ar` is in that language; at 320 and 360 px its name in dots fits the screen. `--shots DIR` also writes the preview's pictures. Needs `playwright` |
| `test_pages_smoke.js` | The wall, `/stats` and `/console` loaded in headless Chromium from the release's own server, started as the demo starts it: fails on any page error, on a script or style of ours that does not load, on an empty page. The guard put in before the changes of lot 0 (after 1.0) |
| `test_update_verify.sh` | The update's signature check: the whole decision table, real expired and current gpg keys, the one-time question for older installs, and that the private download folder outlives the sub-shell that asked for it |
| `test_console.py`, `test_console.sh` | The web console (0.39.0): the fixed list refuses anything else (shell characters, ranges, unknown actions); scrypt; home networks only and the Host check against DNS rebinding; the sign-in limits, also for a burst sent at once (0.99.10: five tries, two hashes at a time, *Busy* not counted); sessions kept as hashes, their lifetimes, a sign-out for everyone; a pairing code working once, and refused once its maker is signed out, revoked or older than a sign-out for everyone, like a yes to a computer (0.99.10); every request path (cookie flags, the CSRF header, the origin, JSON only); the root helper against a stand-in command, with forged, oversized and linked job files ignored; `console password`, `on`, `off`, `pair`, `forget` |
| `test_adsbx_stats.sh` | ADSB Exchange's stats (0.52.0): refused without the feed; their script from the pinned address; exactly the packages it added noted (one removed earlier with its settings left is not counted as there) and removed by `off`, unless something now needs one; the video group put back; the UUID kept; a copy installed by hand removed without touching a package; a link in `/tmp` never followed; only a real UUID makes a link; removing ADSB Exchange takes the stats first; `on`, `status` and the update never print the UUID (theirs hidden), health hides it; what `off` could not put back (apt busy, the group refused) kept for the next `off`; graphs1090's shared packages left; one package installer at a time |
| `test_console.py` → `AppTest` | The console as an app (0.53.0): the manifest meets Chrome's install criteria (name, standalone, start inside its scope, 192, 512 and maskable PNG icons of the sizes they say), the page links it, the service worker caches nothing and registers only over https, the files served with their types and the console's headers. Checked in Chromium too: no installability error on a secure address |
| `test_docs.sh` | Every command the program accepts, and every line of its help, appears on the [Command reference](Command-reference) page; the names of its *Names removed in 1.1* table are still accepted with a line saying so, and nothing ZenithBoard runs or prints (the web console's actions, the menus, the services, the messages, the translations, the wiki) uses one, so that 1.1 can drop them without breaking anything (0.99.26); CI and CLAUDE.md's local run name every shell and Node suite; every `tests/test_*` file has a row on this page (0.99.21 review B14) |
| `test_pr_footer.py` | What takes the signature of a tool off a pull request's description (`tools/pr_footer.py`, run by the workflow *PR description* when one is opened or edited): the signature at the very end and its rule go, two of them too, not another character moves, and nothing is written unless told |

## The two patterns

Almost every shell test rests on one of these. Learn them and the suite stops being mysterious.

**1. Stub programs on `PATH`.** The code under test calls `systemctl`, `nmcli`, `ping`, `ip`, `logger`, `vcgencmd`, `journalctl`. The test writes a fake one of each into a temporary directory, puts that directory first on `PATH`, and has it print whatever the scenario needs. Nothing real is called, and the test can then assert which commands were attempted.

```bash
mk_stub nmcli 'echo "wifi connected MyNetwork"'
PATH="$STUB_DIR:$PATH"
```

**2. Environment overrides for every path.** No module hard-codes a system path. Each one reads an override first, so a test can point it at a temporary directory:

`ZB_SYSTEMD_CONF_DIR`, `ZB_JOURNALD_DIR`, `ZB_RUN_DIR`, `ZB_VAR_DIR`, `ZB_JOURNAL_DIR`, `ZB_WATCHDOG_DEV`, `ZB_UPTIME_FILE`, `ZB_NETWATCH_SLEEP`, `ZB_DEFAULT_DIR`, `ZB_STATS_DIR`, `ZB_PI_MODEL_FILE`, and for the installer as a whole `ZENITHBOARD_ETC`, `ZENITHBOARD_HOME` and `ZENITHBOARD_BIN_DIR` (the settings folder, `/opt/zenithboard` and where the `zenithboard` command is linked).

`ZB_NETWATCH_SLEEP=0` is the one that makes testing a watchdog bearable: a test for the 12-minute reboot decision runs instantly.

## Adding a test

Copy the nearest existing file; they all share a shape. A shell test sets up a temporary directory and its stubs, sources the module, runs a case, compares against an expected string, and counts failures. Keep each case's name on the same line as its command — a missing space there produces an unbound-variable error that looks like a bug in the module rather than in the test.

Then add the file to `.github/workflows/ci.yml`. It is a list, not a glob, on purpose: a new test is visible in the diff. `tests/test_docs.sh` fails for any `tests/test_*.sh` or `tests/test_*.js` that the list leaves out, so forgetting this step is caught (0.53.6; five suites had gone unrun in CI since 0.39.0). Give it a row under *What covers what* too: the same test fails for a `tests/test_*` file this page does not name (0.99.21).

## What else runs in CI

Beyond the suite: **CodeQL** (Python and JavaScript, on every pull request and weekly), and a **monthly check of the pinned download addresses** (`tools/check-links.sh`, which you can also run by hand) that opens an issue when a provider moves a file. The reasoning behind those, and the tools deliberately not used, is on the [Security](Security) page.

## A note on shellcheck

It runs at `-S warning` with `-x` so it follows `source`. Two codes come up often when a shell array and a plain variable share a name, SC2178 and SC2128. The fix is a different name, not a suppression comment.
