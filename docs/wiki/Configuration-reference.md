# Configuration reference

Every setting lives in one file: **`/etc/zenithboard/config.env`**. It is a plain `KEY=value` file, one per line, no quotes needed.

You rarely need to edit it by hand. Each setting has a menu entry or a command, and those validate what you give them. If you do edit it, `sudo systemctl restart zenithboard-flightinfo` is not needed for display settings — the server reads the file on every request — but it is needed for `PORT`.

Read the whole file with `zenithboard config`.

## The wall

| Key | Default | Set with | What it does |
|---|---|---|---|
| `UNITS` | `metric` | `zenithboard units metric\|imperial\|aviation` | km, km/h, m — or miles, knots, feet — or nautical miles, knots, feet (aviation, 0.55.0). The radius is read in the same unit, and `/stats` gives its distances in it |
| `THEME` | `amber` | `zenithboard colour amber\|green\|red\|white\|turquoise` | Dot colour of every wall. A tablet can override it with a link. `blue` (taken out in 0.23.0) shows amber |
| `DISPLAY_MODE` | `dots` | `zenithboard mode dots\|flap` | Dot matrix, or the airport split-flap board |
| `RADIUS` | `10` | `zenithboard radius N` | Detection radius in your unit. Allowed: 1, 2, 5, 10, 15, 30, 50 |
| `CYCLE_SECONDS` | `14` | `zenithboard cycle N` | How long each aircraft stays on screen, 2 to 60 seconds. A row too long for its width scrolls once in that time |
| `SHOW_PHOTOS` | `1` | `zenithboard photos on\|off` | Aircraft photos from Planespotters, and since 1.5.2 the photo links of the watch list's page. Needs internet on the Pi |
| `FLAGS` | `1` | the gear on the tablet, or this line | The two flags on the dot-matrix wall: where the aircraft is registered, and where it was built. With them on, the airline and model rows hold twelve characters instead of fourteen |
| `SQUAWK_BANNER` | `0` | `zenithboard squawk-banner on\|off`, the menu, or the gear on the tablet | 1.2: the wall says an emergency squawk (7500, 7600, 7700) heard anywhere in range, for thirty seconds. Nothing is published |
| `SHOW_ROUTES` | `1` | `zenithboard routes on\|off` | Where the flight comes from and goes to. Needs internet |
| `ROUTE_VRS` | `0` | `zenithboard config-set ROUTE_VRS 1\|0`, or the menu | 1.3: a third opinion on routes, Virtual Radar Server's files on GitHub (CC0), read when adsbdb and hexdb have no route this flight can be on, and since 1.4.5 for a stop between the two ends they give (the leg being flown is shown). Needs internet |
| `AIRLINE_LOOKUP` | `0` | `zenithboard config-set AIRLINE_LOOKUP 1\|0`, or the menu | 1.1: the airline of a callsign that has no route, its three letters asked of adsbdb.com. Needs internet |
| `LOCAL_DB` | `0` | `zenithboard data localdb on\|off` | Registrations and models from tar1090's aircraft database on this Pi, before adsbdb and hexdb (0.26.0). Offline |
| `LOCAL_DB_DIR` | `/usr/local/share/tar1090/git-db/db` | `zenithboard config-set LOCAL_DB_DIR PATH` | Where that database is |
| `PORT` | `8080` | `zenithboard config-set PORT 8090` | The wall's port. Needs a restart of the service |
| `BIND_ADDRESS` | `0.0.0.0` | `zenithboard config-set BIND_ADDRESS 127.0.0.1` | The interface the wall listens on. `127.0.0.1` keeps it to this Pi (behind a reverse proxy, say: every visitor then looks like the Pi itself, so the proxy must do the filtering `ALLOW_FROM` did; see [Security](Security)). Needs a restart of the service |
| `ALLOW_FROM` | `private` | `zenithboard config-set ALLOW_FROM any` | Who may read the wall: `private` (home networks: 10/8, 172.16/12, 192.168/16, the Pi itself, link-local and their IPv6 equivalents), `all`, or a list of networks such as `10.8.0.0/24,100.64.0.0/10`; since 0.45.0 the list may name `private` too (`private,100.64.0.0/10` is what `tailscale on` makes). Anyone else gets a 403. An unreadable value means `private` |

## Position and region

| Key | Default | Set with | What it does |
|---|---|---|---|
| `LAT` | asked at install | `zenithboard location LAT LON [ALT_M]` | Antenna latitude. The command also updates the decoder and the feeders |
| `LON` | asked at install | same | Antenna longitude |
| `MLAT_NETWORK` | `adsbx` | `zenithboard mlat adsbx\|flightaware\|airnav\|none`, the menu, the console | 1.2: the network whose MLAT client runs, one at a time. The network must be installed |
| `ALT_M` | `0` | same | Antenna height above sea level, in whole metres, -500 to 9000 (one range for the command, the import and the console since lot 0 after 1.0). Matters for MLAT |
| `REGION` | `world` | `zenithboard region world\|us` | `us` adds the optional 978 MHz UAT step to the menu |

Changing the position in `config.env` by hand is the one case where hand-editing is a bad idea: four other places store it too, and only the command updates them all.

## Receiver

| Key | Default | Set with | What it does |
|---|---|---|---|
| `DECODER` | `readsb` | The ADSB menu | `readsb` or `dump1090-fa`. Decides which `/run/...` and `/etc/default/...` files are used |
| `ADSB_SDR` | empty | The ADSB menu | Serial number of the 1090 MHz dongle. Only needed with more than one dongle |
| `UAT978` | `0` | The UAT menu | Whether the 978 MHz receiver is installed |
| `UAT_SDR` | empty | The UAT menu | Serial number of the 978 MHz dongle. Must differ from the others |

The dongle gain is **not** here. It lives in `RECEIVER_OPTIONS` in `/etc/default/readsb` (or `/etc/default/dump1090-fa`), because that is where the decoder reads it. See [Gain tuning](Gain-tuning).

## Network

| Key | Default | Set with | What it does |
|---|---|---|---|
| `WIFI` | empty | `zenithboard wifi on\|off` | Whether the Wi-Fi radio should be on. Re-applied at every boot |
| `WIFI_COUNTRY` | empty | `zenithboard wifi country XX` | Regulatory country code, e.g. `FR`. Re-applied at every boot |
| `DDNS_PROVIDER` | `none` | `zenithboard ddns set PROVIDER NAME` | `duckdns`, `noip` or `freedns` |
| `DDNS_HOST` | empty | same | Your host name at that provider |

The dynamic-DNS **token is not stored here.** It is asked for interactively and kept in a root-only file, so that `zenithboard config` can be pasted into an issue without leaking it.

## Upkeep

| Key | Default | Set with | What it does |
|---|---|---|---|
| `AUTO_DATA_REFRESH` | `1` | `zenithboard data auto on\|off` | Monthly refresh of the aircraft-type list |
| `LOG_AUTOCLEAN` | `0` | `zenithboard logs auto on\|off` | Daily clean-up keeping the last 7 days |
| `NETWATCH` | `0` | `zenithboard netwatch on\|off` | The network watchdog. See [Reliability](Reliability-and-diagnostics) |
| `GAINLOG` | `0` | `zenithboard gain log on\|off` | The 24-hour gain log. See [Gain tuning](Gain-tuning) |
| `WIFI_HARDEN` | `0` | `zenithboard wifi harden on\|off` | The two Wi-Fi profile settings above are applied. `WIFI_HARDEN_PREV` keeps what they were, for `off` |
| `PRESET_NAME` | — | `zenithboard preset add\|del` | A tablet preset, e.g. `PRESET_KITCHEN="theme=green mode=flap"`; `?p=kitchen` applies it. Comes along in `settings export` |
| `STATS` | `0` | `zenithboard stats on\|off` | A sample every 15 minutes for the `/stats` page and `zenithboard stats`. See [Statistics](Statistics) |
| `TAILSCALE` | `0` | `zenithboard tailscale on\|off` | Whether Tailscale was switched on from ZenithBoard (0.45.0). What it installed: `/etc/zenithboard/tailscale.state` (`BY_ZB=1`) |
| `CONSOLE_TAILSCALE` | `0` | `zenithboard tailscale console on\|off` | The web console answers Tailscale's addresses (`100.64.0.0/10`) and `*.ts.net` names too |
| `GRAPHS_LOOK` | `zenithboard` (0.44.0; `original` before) | `zenithboard graphs look zenithboard\|original` | graphs1090 in ZenithBoard's look (0.43.0). The look itself is a marked block at the end of `/etc/default/graphs1090` and three files beside graphs1090's page; this keeps the choice for after an update or a new `graphs on` |
| `GRAPHS1090` | `0` | `zenithboard graphs on\|off` | Whether graphs1090 was turned on (0.32.0). What `on` found, to put it back, is in `/etc/zenithboard/graphs1090.state`. See [Statistics](Statistics#graphs1090-years-of-the-decoders-graphs-optional) |
| `CONSOLE` | `0` | `zenithboard console on\|off` | The web console at `/console` (0.39.0). Its password's hash is in `console.env`, never here. See [Web console](Web-console) |
| `CONSOLE_LANG` | *(empty)* | `zenithboard console lang CODE` | The web pages' language (console, `/stats`, graphs1090's page) for the browsers that did not choose their own with the flag at the top: `en`, `fr` (0.47.0; only the languages translated on this Pi). Empty: the console asks at its first visit, then sets it |
| `CONSOLE_PHONE_SIGNIN` | `0` | `zenithboard console phone-signin on\|off` | A computer's console sign-in page shows a QR code that a phone already signed in approves (0.40.0) |
| `CONSOLE_HOSTS` | — | `zenithboard config-set CONSOLE_HOSTS name1,name2` | Names, besides an address, `*.local`, `*.lan`, `*.home.arpa` and the Pi's own name, that the console may be opened by (a guard against DNS rebinding). Since 0.54.0 the wall's data (`/api/*`, `/social/preview*`) answers to the same names, and to `DDNS_HOST`; a router's own name (`pi.fritz.box`) goes here. Not asked when `ALLOW_FROM=any` |
| `TELEGRAM` | `0` | `zenithboard telegram on\|off` | Text messages to your own Telegram chat (0.99.6). See [Telegram](Telegram). The bot's token and the chat are in `telegram.env`, not here |
| `TELEGRAM_CROSSINGS` | `1` | `zenithboard telegram crossings on\|off` | A message for each aircraft crossing the sharing radius (`SOCIAL_RADIUS_KM`), once per crossing |
| `TELEGRAM_HEALTH` | `0` | `zenithboard telegram health on\|off` | 1.2: the receiver alert, said in the chat ([Telegram](Telegram#the-receiver-alert-12-off-by-default)). Needs `STATS=1` |
| `HEALTH_DEAF_MESSAGES` | `2000` | `zenithboard config-set` | Under this many messages in a quarter hour, twice running: the receiver is deaf. 1 to 999999 |
| `HEALTH_DROP_PERCENT` | `40` | same | By day, an hour under this share of the same hour a week earlier, twice running. 1 to 99 |
| `HEALTH_RANGE_PERCENT` | `85` | same | A day's median range under this share of the fourteen days before, two days running. 1 to 99 |
| `TELEGRAM_CLOSEST` | `0` | `zenithboard telegram closest on\|off` | 1.1: the closest the aircraft came to the antenna, added to its crossing message at the exit. The Telegram messages only |
| `TELEGRAM_SQUAWKS` | `1` | `zenithboard telegram squawks on\|off` | A message for each emergency squawk (7500, 7600, 7700) anywhere in range, once per flight and code. Never posted to Bluesky |
| `TELEGRAM_RULES` | `all` | `zenithboard telegram rules LIST` | Which crossings: `all`, or some of `military,helicopter,heavy` |
| `TELEGRAM_LANG` | *(empty)* | `zenithboard telegram lang CODE\|posts` | The messages' language; empty: the posts' (`SOCIAL_LANG`) |
| `TELEGRAM_UNITS` | *(empty)* | `zenithboard telegram units NAME\|posts` | The messages' units; empty: the posts' |
| `RADARBOX_STATION` | — | written by ZenithBoard | AirNav Radar's station serial (`EXTRPI…`), once rbfeeder has printed it: the console links its page. Not a secret (the page is public); removed with AirNav Radar (0.99.6) |
| `SOCIAL` | `0` | `zenithboard social on\|off` | Post the aircraft overhead to Bluesky. See [Social sharing](Social-sharing). The account's secret is in `social.env`, not here |
| `SOCIAL_RADIUS_KM` | `15` | `zenithboard social words` | An aircraft is a candidate while inside it. Separate from `RADIUS`. The Telegram messages' crossings use it too (0.99.6) |
| `SOCIAL_AREA` | empty | same | The place named in the posts, in your words: a town name (`Trémery`) reads *above Trémery*, a phrase (`near Metz`) is kept. Never derived from the position |
| `SOCIAL_GAP_MIN` | `0` | same | At least this many minutes between two posts; `0`, the default since 0.20.0, is none: every crossing of the sharing radius is posted, once. (0.19.x defaulted to 120 and never went under 10.) A config file that still says `120` keeps it: set `0` with `social words` for every crossing |
| `WATCHLIST` | `0` | `zenithboard watchlist on\|off`, the menu | 1.4: remarkable aircraft from plane-alert-db's watch list, in the posts and the Telegram crossings |
| `WATCHLIST_BLUESKY` | `state,rescue,remarkable` | `zenithboard watchlist groups bluesky LIST\|none`, the menu | 1.4: the groups the public posts speak of |
| `WATCHLIST_TELEGRAM` | `state,rescue,remarkable,company,private` | `zenithboard watchlist groups telegram LIST\|none`, the menu | 1.4: the groups the Telegram crossings speak of; a private owner is never named |
| `SOCIAL_IGNORE` | empty | `zenithboard social ignore add\|remove\|clear`, the menu, the console | 1.1: aircraft never to post, comma-separated registrations, ICAO addresses or callsigns in capitals (fifty at most). The Telegram crossings leave them out too; never the squawks |
| `SOCIAL_RULES` | `rare,military,helicopter,heavy,farthest` | same | What is worth a post; `all` is every rule at once: everything that flies over, the special aircraft first |
| `SOCIAL_HASHTAGS` | `#ADSB #avgeek #ZenithBoard` | `zenithboard social hashtags WORD...` or `social words` | Ending every post; `none` for none at all. Eight at most, letters, digits and `_`. `#avgeek` becomes `#helicopter` or `#military` when one of those is posted |
| `SOCIAL_STYLE` | `dotmap` | `zenithboard social look dotmap\|flap\|alternate` | The picture: the dot-matrix wall with a map, the split-flap board with a map, or the two in turn. `dots` (the track in dots, no map) was taken out in 0.24.0 and is read as `dotmap` |
| `SOCIAL_PLACES` | `0` | `zenithboard social places on\|off` | `1`: the town names of the maps from the region's own list, `/var/lib/zenithboard/social/places-local.tsv.gz` (0.27.0) |
| `SOCIAL_PLACES_KM` | `400` | `zenithboard config-set SOCIAL_PLACES_KM 300`, then `social places on` | How far around the receiver that list reaches (50 to 1 000 km) |
| `SOCIAL_WEEKLY` | `0` | `zenithboard social summary weekly on\|off` | `1`: a summary of the week, from the statistics (0.33.0) |
| `SOCIAL_WEEKLY_AT` · `SOCIAL_WEEKLY_PARTS` | `sun 19:00` · `1,2,3,4` | `zenithboard social summary weekly at …` · `parts …` | Its day and time on the Pi's clock, and its posts (0.38.0) |
| `SOCIAL_DAILY` · `SOCIAL_DAILY_AT` · `SOCIAL_DAILY_PARTS` | `0` · `21:00` · `1` | `zenithboard social summary daily …` | The summary of the last 24 hours (0.38.0) |
| `SOCIAL_MONTHLY` · `SOCIAL_MONTHLY_AT` · `SOCIAL_MONTHLY_PARTS` | `0` · `1 09:00` · `1,2,3,4` | `zenithboard social summary monthly …` | The summary of the last 30 days, on a day of the month 1 to 28 (0.38.0) |
| `SOCIAL_SENTENCE` | `factual` | `zenithboard social sentence LIST` | The words of a post: `factual`, `story`, `board`, `spotter`, `lookup`, `custom` (your own templates, 0.51.0), several (`story,lookup`) or `random` (0.29.0) |
| `SOCIAL_LANG` | `en` | `zenithboard social lang CODE` | The posts' language (0.51.0): every word of the aircraft posts and the summaries, numbers and dates as that language writes them; the pictures keep English |
| `SOCIAL_PHOTOLINK` | `0` | `zenithboard social photolink on\|off` | `1`: a last line linking to the aircraft's Planespotters photo page, with the photographer's name (0.25.0) |
| `SOCIAL_UNITS` | empty | `zenithboard social units metric\|imperial\|aviation\|wall` | The posts' units, picture and text; empty = the wall's `UNITS` (0.24.3) |
| `SOCIAL_THEME` | empty | `zenithboard social colour NAME\|wall\|rotate` | The picture's colour: `amber`, `green`, `red`, `white`, `turquoise`; empty = the wall's `THEME`; `rotate` = the colours in turn. `blue` (taken out in 0.23.0) gives the wall's colour |
| `SOCIAL_MAP` | `normal` | `zenithboard social map NAME` | The map of the `dotmap` and `flap` pictures: `normal`, `night`, `satellite`, `terrain`, `none` (no map, nothing fetched), `rotate` (the four maps in turn) |
| `PATCHES` | `0` | `zenithboard patches on\|off` | Debian security fixes installed daily by themselves. See [Security](Security) |
| `PATCHES_PKG_BY_ZB` | `0` | set by `patches on` | Whether `patches on` installed unattended-upgrades itself, so that `patches off` knows to remove it again |
| `UPDATE_VERIFY` | `1` | by hand | Check the signature on the code before `zenithboard update` installs it. Set to `0` on a fork or your own branch. See [Security](Security) |
| `HW_NOTICE_SEEN` | unset | set by the installer | Remembers that the "this Pi model is tight for this" notice has been shown once |

The hardware watchdog and the persistent logs are **not** keys: they are system files, and `zenithboard watchdog status` / `keeplogs status` read the real state rather than a remembered one.

## ACARS (until 0.29.0)

The `ACARS_*` settings belonged to the ACARS chain that left ZenithBoard in 0.30.0. They do nothing now; `sudo zenithboard acars remove` deletes them with the rest.

## Defaults in the code

The default for every key is in one place, `lib/common.sh`, in a single block. A key missing from `config.env` falls back to that default rather than to an empty value, so an older config keeps working after an update.
