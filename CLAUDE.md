# ZenithBoard — working rules for an AI session

Read this first. It holds what the owner (Régis, regis57) has settled over the releases; the wiki
(`docs/wiki/`) holds the rest. Nothing here is advice: each line was learnt on the real Pi.

## What this is

A Raspberry Pi that listens to ADS-B and shows the aircraft overhead on a tablet as a dot-matrix wall or a
split-flap board, feeds ADSB Exchange / FlightAware / Flightradar24 / Plane Finder / AirNav Radar, posts the aircraft crossing a radius to Bluesky,
and writes them, with the emergency squawks heard anywhere in range, to the owner's own Telegram chat. GPL-3.0-or-later. One reference Pi: a 3B (1 GB), outdoors,
on Wi-Fi, near Trémery (Moselle). The owner tests on it; a session never reaches it.

## Language

- Code, comments, README, wiki, CHANGELOG, commit messages: **English**.
- Replies to the owner: **French** (he writes a mix; answer in French).

## Hard rules (never relax them)

- **No airline logos and no manufacturer logos**, in dots or otherwise. Country flags stand in for them.
- **Never disable package signature checking** (apt, the signed-update check). Not as a quick fix either.
- **Features are off by default** and controllable both by command and by menu.
- **Every change is reversible**: an `off` puts back what `on` found; an import keeps a `.bak`; a destructive
  step asks for a typed word.
- **Nothing ships that nobody has seen**: a new picture, shape or screen is previewed (rendered to PNG, or the
  wall screenshotted in headless Chromium) before it is merged.
- **Verify against real answers, not guesses**: a lookup, a rate limit, a hardware figure is checked on the real
  service, the real documentation or the real Pi before it is written down.
- **Secrets never land in config.env, logs or chat**: the Bluesky app password lives in
  `/etc/zenithboard/social.env` (root:zenithboard 0640). A session never creates accounts, never types a
  password or token anywhere, never edits the owner's Bluesky profile.
- **Measure before building**: a feature that depends on what the sky looks like waits for the counters
  (`zenithboard stats gaps`, the field log) rather than an assumption.
- Mastodon is gone (0.19.0) and stays gone. No paid tier, no telemetry, no cloud account.

## After 1.0 (since 14 November 2026)

The owner closed the release candidate and published **1.0.0** on 14 November 2026 (the same code as 0.99.26; the month
hands-off stopped at fourteen days, *assumé*; the fixed IP address still never applied on a real Pi, said in
Project-status). **The freeze of 25 October is over.** Features are built again, **in the lots of
`docs/wiki/Roadmap.md` → The lots after 1.0, in their order**: lot 0 (the base) first, then lot 1, one lot after the
other. A request that is in no lot is written under *Waiting for 1.1* and placed in a lot with the owner, not built on
the spot. What he put off after the lots, and what is not planned, he confirmed the same day: do not reopen them.
A feature is a minor version, a fix or a change with no change of behaviour a patch.

**1.1.0 (14 November 2026)** holds lots 0 and 1, published the day it was written at the owner's word, before any of
it ran on the reference Pi (said in Project-status): his first paste after the update is read before lot 2 is started.
The old command names are gone (Command-reference → *Names removed in 1.1*).

**1.2.0 (15 November 2026)** holds lot 2 (the squawk banner, `MLAT_NETWORK`, the receiver alert), published at the owner's
word. What the Pi has and has not shown of it is in Project-status. **Next: lot 3**, measured first: nothing of the watch
list is built before the counter has run on the Pi and the owner has said which categories he wants.

**1.3.0 (14 December 2026)** holds the small lot the owner put before lot 3 the same day (*petit lot à part*): a third
opinion on routes, Virtual Radar Server's files on GitHub (`ROUTE_VRS`, off by default). Lot 3 is 1.4, lot 4 1.7 (1.5.0 and 1.6.0 are the small lots 3b and 3c the owner put before it on 29 December 2026).
**Lot 3 is 1.4.0 (14 December 2026)**: its count 1.3.1 (`zenithboard stats watchlist`), read on the Pi the same day, then
the watch list (`WATCHLIST`, off by default) with the owner's groups: Bluesky states, rescue, remarkable; Telegram all.
The list's labels never shown, no private owner ever named in a post or a message (since 1.5.1 his own console page shows the presumed owner, at his word). **1.5.0 (29 December 2026)**, lot 3b: `zenithboard stats watchlist GROUP` and the console's own page `/console/watchlist` (day by day, the session only, never posted). **1.6.0 (same day)**, lot 3c: every business jet heard, on the list or not, same page and command (`bizjet`), never a group of the posts. **Next: lot 4** (the networks, 1.7).

## Workflow for a change

1. `git checkout main && git pull`, then a branch named for the change.
2. Make the change **with its tests and its docs in the same commit**: README where the feature is introduced,
   `docs/wiki/*.md` for the detail (Command-reference must list every command `bin/zenithboard` accepts —
   `tests/test_docs.sh` enforces it), CHANGELOG section at the top.
3. Version bump for any behaviour change: `lib/versions.sh` (ZB_VERSION), `flightinfo/server.py` (VERSION),
   `docs/wiki/Home.md` ("Current version"), `docs/wiki/Project-status.md` (the "version" line and a field-log
   row at the top of its table when something was learnt on the Pi). Patch for a fix, minor for a feature.
4. Full local CI, all four, before pushing:
   ```
   for t in tests/*.sh; do bash $t || echo "FAIL $t"; done
   python3 -m unittest discover -s tests
   for j in format shapes scene flap layout flags scroll statsjs units_table i18n poll console_keys stats_page pages_smoke; do node tests/test_$j.js || echo "FAIL $j"; done
   for f in flightinfo/static/*.js tools/*.js tools/graphs1090-look/*.js; do node --check "$f"; done
   shellcheck -x -S warning install.sh bin/zenithboard bin/zenithboard-demo lib/*.sh tests/*.sh tools/*.sh
   ```
5. Commit as the owner: `git -c user.name=regis57 -c user.email=8229295+regis57@users.noreply.github.com commit`. GitHub refuses pushes that expose the private e-mail (the owner's setting since 1 November 2026): always this noreply address.
   **No `Co-authored-by`, no "Generated with" lines** — the owner's standing rule.
   The signature the tool pastes under a pull request is taken off by the workflow *PR description*
   (`tools/pr_footer.py`): read the description again before merging, and clean an older one with
   Actions > PR description > Run workflow.
6. Push, open the PR with `gh api repos/regis57/ZenithBoard/pulls` (body from a file), wait for the five checks
   (CodeQL, analyze python, analyze javascript, test ×2) **and check each one's conclusion is `success`** — 0.27.0
   was merged with CodeQL failing because only "completed" was checked — then squash-merge with
   `gh api -X PUT .../pulls/N/merge -f merge_method=squash -f sha=…`. Check `commits/main` is verified and
   `releases/latest` carries the new tag (the release workflow tags `v<version>` by itself).
7. Sync the wiki: GitHub's wiki is a separate repository; `docs/wiki/*.md` is the source. From the owner's
   Chrome (a new tab, never his Pi tab at `rp3:8080`, the Pi's name: its address changed on 2 November 2026), for each changed page: fetch the raw file from
   `raw.githubusercontent.com/regis57/ZenithBoard/main/docs/wiki/NAME.md`, fetch `/wiki/NAME/_edit`, POST the
   form with `wiki[body]`, `wiki[format]=markdown`, `wiki[commit]`, and verify the stored body equals the file.
   A new page goes through `/wiki/_new` first. Without his browser, say the wiki is not synced.
8. **Documentation after every change, without being asked** (the owner's standing rule, 20 October 2026):
   README, `docs/wiki/*.md`, CHANGELOG, the field log in Project-status (what the owner's paste or recording
   showed), and the pictures in `docs/images/` when what they show has changed, then the wiki sync of step 7.
   A doc-only change goes through the same PR and checks, with no version bump. Report the pages updated.
9. Tell the owner, in French, what changed and, when the Pi needs it, the command:
   `cd ~/ZenithBoard && sudo zenithboard update` (or `sudo zenithboard update quick` for ZenithBoard and the
   wall alone). A config value the owner set is never changed by an update: the update says so and gives the command.

## Layout

- `install.sh` — the menu; `bin/zenithboard` — the command; `lib/*.sh` — one file per subject (social, stats,
  settings, wifi, update…); `flightinfo/server.py` — the wall's server; `flightinfo/static/app.js` — the
  128×80 dot wall; `format.js` the row text; `flags.js`, `shapes.js`; `flightinfo/social.py` — the Bluesky
  service; `flightinfo/telegram.py` — the Telegram service (`lib/telegram.sh` its commands, 0.99.6); `tools/social-render.js` — the dots picture; `flightinfo/social_card.py` — the split-flap picture.
- Tests run against stand-ins (stubs for systemctl, nmcli, apt, Bluesky, the wall): a green suite proves the
  logic, never the hardware. `docs/wiki/Project-status.md` says what has run on the real Pi.
- The owner shares his Pi by pasting `zenithboard health`, `sudo zenithboard social status`,
  `zenithboard logs social | tail`, screenshots and screen recordings. Read them fully before changing anything;
  a log line that contradicts a claim already made is corrected in CHANGELOG and told to him.

## Style

- Comments say why, in plain sentences, and name the release that introduced the line when it answers a
  finding ("seen on the real Pi, 0.19.2"). No decorative comments.
- Menus: every menu has exactly one way out (`tests/test_menus.sh`). Destructive steps are never the last
  entry before Exit.
- Posts and the wall never give the receiver's position away.
- The web pages are translated (0.47.0; 20 languages since 0.48.0, 21 with Swahili since 0.53.1, 22 with Hindi since 0.55.0): a word shown goes through `t("…")` (static HTML:
  `data-t`), the English is the key. **The owner's rule (22 October 2026): every new or changed English string on the
  console, `/stats` or graphs1090's page is translated into every language in the same commit** — `python3 tools/i18n.py
  sync LANG`, translate, `review LANG`, `check` (`tests/test_i18n.sh` fails otherwise). A reviewer's correction is
  checked against the English before it goes in (`apply FILE --dry`); an inexact one is left out (`--skip ID`) and a
  translation of ours found wrong is corrected in the catalogue and its sheet. The terminal, the menu and what the Pi
  prints stay English. Hausa and Yoruba were left out (90% not reachable); Swahili was held back
  (`i18n/<lang>/draft.txt`, the mechanism kept) and published by the owner on 22 October 2026 without a native review; Hindi was
  added at the owner's request on 25 October 2026, also without a native review (Tamil and Urdu wait for one);
  Arabic is right to left.

## Issues opened by people (26 December 2026)

*New issue* offers the help first (troubleshooting table, wiki, zenithboard.app), then two forms in
`.github/ISSUE_TEMPLATE/`: *Something does not work* (labels `contact`, `support`) and *Suggest an idea* (`contact`,
`idea`). Only the forms add `contact`: the issue the monthly *Download links* check opens through the API carries none
and is never counted as a contact. Leave that workflow as it is.

- When a `contact` issue is closed, give it **one cause label** and close it with the commit that removes the cause
  (`Fixes #N`) whenever there is one: `cause-docs` (the answer was missing, wrong or hard to find: fix the page or the
  message), `cause-bug` (the software was wrong: fix it with its test), `cause-outside` (a network, a provider or a
  browser changed: adapt, or say so in Providers), `cause-setup` (the person's own hardware or network: a clearer check
  or message if one can prevent the next).
- An idea follows the rule of *After 1.0* above: written under *Waiting for 1.1* and placed in a lot with the owner,
  never built on the spot.
- An issue is public. `zenithboard status` prints the position, the domain name and the Wi-Fi network's name, and
  `zenithboard config` prints `LAT`, `LON` and `DDNS_HOST`: when a paste still shows one, edit it out of the issue and
  tell the person.
