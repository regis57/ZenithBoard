# ZenithBoard — ADSB Flight Info

[![License: GPL v3+](https://img.shields.io/badge/license-GPL--3.0--or--later-blue.svg)](LICENSE)
[![CI](https://github.com/regis57/ZenithBoard/actions/workflows/ci.yml/badge.svg)](https://github.com/regis57/ZenithBoard/actions/workflows/ci.yml)
<a href="https://buymeacoffee.com/regis57"><img src="https://img.buymeacoffee.com/button-api/?text=Buy%20me%20a%20beer&emoji=%F0%9F%8D%BA&slug=regis57&button_colour=FFDD00&font_colour=000000&font_family=Cookie&outline_colour=000000&coffee_colour=ffffff" alt="Buy me a beer" height="20"></a>

> **1.2.0 (15 November 2026).** Lot 2 of the [Roadmap](https://github.com/regis57/ZenithBoard/wiki/Roadmap#the-lots-after-10), the wall and the receiver: an **emergency squawk banner** on the wall (which aircraft and where, for thirty seconds), the **choice of the network that does MLAT** (ADSB Exchange, FlightAware, AirNav Radar or none), and a **receiver alert** in the Telegram chat when the antenna, its cable or the dongle goes deaf or weak, on three rules measured on a real month. All three off, or as before, until you turn them on. [Project status](https://github.com/regis57/ZenithBoard/wiki/Project-status) says what has run on the reference Pi and what has not.
>
> **1.1.0 (14 November 2026).** The first release after 1.0, lots 0 and 1 of the [Roadmap](https://github.com/regis57/ZenithBoard/wiki/Roadmap#the-lots-after-10): airline names for callsigns without a route, the heading in the posts and messages, aircraft never to post, the closest distance in the Telegram messages (the new settings are off by default), and the old command names removed. Published the day it was written, **before any of it ran on the reference Pi**: [Project status](https://github.com/regis57/ZenithBoard/wiki/Project-status) says what the Pi has shown since.
>
> **1.0.0 (14 November 2026).** The release candidate ran on the reference Pi from 25 October 2026, with a fresh install redone on a blank card; the owner closed it on 14 November, fourteen days into the last month hands-off. What is still not proven on hardware is said in [Project status](https://github.com/regis57/ZenithBoard/wiki/Project-status). Features come again from 1.1, in lots ([Roadmap](https://github.com/regis57/ZenithBoard/wiki/Roadmap#the-lots-after-10)). A report in the [issues](https://github.com/regis57/ZenithBoard/issues) helps most.

**See the planes flying right above your house, on an old tablet, in glowing dot-matrix lights — and share the same antenna with the big flight-tracking networks.**

ZenithBoard turns a Raspberry Pi (a 1 GB Pi 3B runs everything, measured; any newer one too) and a cheap USB radio dongle into:

1. **An ADS-B receiver** that feeds **ADSB Exchange** (mandatory base layer) and, if you want, **FlightAware**, **Flightradar24**, **Plane Finder** and **AirNav Radar** — with **one single MLAT client**, because several at once overload a Raspberry Pi.
2. **FlightInfo**, a responsive **flight wall** for any tablet or screen with a browser, in **dot matrix** or in the style of an **old airport split-flap board**. It automatically cycles through every aircraft inside the radius you choose (1, 2, 5, 10, 15, 30 or 50 km / miles) — callsign, type, altitude, speed, where the flight comes from and goes to, distance and direction — and refreshes itself.
3. **Social sharing** *(optional)*: the aircraft crossing a radius you choose, posted to **Bluesky** as a picture of the wall beside a map of its track.
4. **Telegram messages** *(optional, 0.99.6)*: the same crossings, and the **emergency squawks** (7500, 7600, 7700) heard anywhere in range, written to **your own Telegram chat** or group — never posted publicly.

Everything is installed from one menu, and you can come back at any time to add or remove parts.

> **Status:** running every day on the author's Raspberry Pi 3B (Raspberry Pi OS, Debian 13) with readsb and all five networks (ADSB Exchange with the only MLAT client, FlightAware, Flightradar24, Plane Finder, AirNav Radar), the wall, the statistics, graphs1090, the Bluesky posts, the Telegram messages, the web console and Tailscale, 436 MB of its 905 still free (31 October 2026). Parts that could not be tried on real hardware yet (978 MHz UAT for the US) are marked as such. Please open an issue with anything that breaks. The full picture of what is proven and what is not is in the wiki: **[Project status](https://github.com/regis57/ZenithBoard/wiki/Project-status)**.

Inspired by [jprochazka/adsb-receiver](https://github.com/jprochazka/adsb-receiver). ZenithBoard is an independent project with a smaller scope, not a fork.

---

## See it

**Watch** on [ZenithBoard's YouTube channel](https://www.youtube.com/@ZenithBoard-ADSB): [what it does, in one minute](https://youtu.be/TWK3FKOwq-c) · [the wall: dot matrix or split-flap](https://youtu.be/4lqsWafiTMY) · [Bluesky posts, Telegram messages and statistics](https://youtu.be/d1pPrW5etX0) · [the 30-second Short](https://youtube.com/shorts/ccRPiT7RReM)

<p align="center"><img src="docs/images/wall/zb-wall.gif" alt="The dot-matrix wall in turquoise: BAW357, a British Airways A320neo, its airline name scrolling beside the registration flag, then the next aircraft, D-IDBA, a Raytheon 390" width="460">&nbsp;<img src="docs/images/wall/zb-flap-roll.gif" alt="The split-flap look in green, letters rolling from RYR6QU, Bergamo to Luxembourg, to the next aircraft" width="460"></p>

<p align="center"><img src="docs/images/wall/zb-three-colours.jpg" alt="The wall in amber and turquoise dot matrix, and in green split-flap" width="640"></p>
<p align="center"><em>Recorded on the reference Pi, 20 October 2026 (0.26.1). The tablet also shows the aircraft's photo from Planespotters; it is left out of these captures, as Planespotters' terms ask that its photos be shown only by the screen that fetches them, never copied.</em></p>

**New to ADS-B?** [zenithboard.app](https://zenithboard.app/) explains what the signal is, how to build a receiver for about 60 to 120 €, how to join the networks that share the sky, and what ZenithBoard does, in the same languages as the console.

The story behind the project: [ZenithBoard on regis-hennequin.info](https://regis-hennequin.info/beyond-the-desk/adsb/zenithboard/).

---

## Contents

| | |
|---|---|
| **1. Get started** | [What you need](#what-you-need) · [Install, step by step](#install--step-by-step) |
| **2. Network** | [Wi-Fi](#wi-fi) · [Fixed IP](#fixed-ip-address) · [A name for your wall](#a-name-for-your-wall) · [Ports](#network-ports-what-answers-where) |
| **3. The wall** | [What it shows](#what-the-wall-shows) · [Look](#look-dot-matrix-or-airport-split-flap-board) · [Colours](#colours) · [Units, radius, position](#units-radius-and-position) · [Silhouettes](#aircraft-silhouettes) · [Routes and models](#flight-routes) · [Photos](#photos) · [Demo](#try-it-without-any-hardware) |
| **4. The receiver** | [Gain](#gain-tune-the-dongle-optional) · [978 MHz UAT (US)](#978-mhz-uat-united-states) · [Statistics](#statistics-messages-per-hour-range-aircraft-per-day-optional) |
| **5. Keep it running** | [Update](#updating-and-uninstalling) · [Logs](#logs-size-review-clean-optional) · [Share on Bluesky](#share-what-flies-over-on-bluesky-optional) · [Telegram](#telegram-messages-to-your-own-chat-optional) · [Reliability](#reliability-when-the-pi-freezes-or-loses-its-network-optional) · [Web console](#web-console-settings-from-a-browser-or-a-phone-optional-a-test) · [Security](#security) · [When a provider changes something](#when-flightaware-adsb-exchange-flightradar24-or-plane-finder-change-something) · [Troubleshooting](#troubleshooting) · [Known limits](#known-limits) |
| **Every command** | One table per subject, with what each one is for: **[Command reference](https://github.com/regis57/ZenithBoard/wiki/Command-reference)** (wiki) |
| **The wiki** | [Roadmap](https://github.com/regis57/ZenithBoard/wiki/Roadmap) · [Project status](https://github.com/regis57/ZenithBoard/wiki/Project-status) · [Architecture](https://github.com/regis57/ZenithBoard/wiki/Architecture) · [Settings](https://github.com/regis57/ZenithBoard/wiki/Configuration-reference) · [Commands](https://github.com/regis57/ZenithBoard/wiki/Command-reference) · [Testing](https://github.com/regis57/ZenithBoard/wiki/Testing) · [Security](https://github.com/regis57/ZenithBoard/wiki/Security) · [Providers](https://github.com/regis57/ZenithBoard/wiki/Providers) · [Social sharing](https://github.com/regis57/ZenithBoard/wiki/Social-sharing) · [Web console](https://github.com/regis57/ZenithBoard/wiki/Web-console) |

**Which defaults does what?** Everything in the menu (and `zenithboard ...`) sets the **default for every screen**. The gear icon on a tablet, or a link such as `?mode=flap`, only overrides it **for that tablet**; the gear's *Reset* returns the tablet to the Pi's default. So the two do not duplicate each other: one is the house rule, the other a personal choice.

---

# 1. Get started

## What you need

| Item | Notes |
|---|---|
| Raspberry Pi **3B or newer** | 1 GB is enough for ADS-B, the feeders, the wall and social sharing — measured on a Pi 3B, see [Which Raspberry Pi?](#which-raspberry-pi). Raspberry Pi OS **Lite** (Bookworm or newer) |
| Micro-SD card 16 GB+ | |
| **RTL-SDR dongle** + **1090 MHz antenna** | A dongle with a built-in 1090 filter (e.g. "ADS-B" or "FlightAware Pro Stick") gives the best range. |
| An old tablet or any screen | Anything with a modern browser on your home Wi-Fi. |
| Accounts | A free [ADSB Exchange](https://www.adsbexchange.com/myip/) key is asked during setup. FlightAware / Flightradar24 / Plane Finder / AirNav Radar accounts only if you choose them. |

### Which Raspberry Pi?

**Do not buy a bigger Pi for this.** How far you hear depends on the antenna, the dongle and the gain; the processor plays no part in it. The project's reference Pi is a 3B with 1 GB, and it has room to spare:

| The reference Pi 3B (1 GB, outdoors, on Wi-Fi), measured 17 October 2026 | |
|---|---|
| Running | readsb; ADS-B Exchange with its MLAT client, FlightAware, Flightradar24; the wall; DuckDNS; both watchdogs; persistent logs; social sharing posting every crossing |
| Memory | **656 MB of 1 GB still available**, no swap used |
| Social sharing | about 30–40 MB at rest; while it draws a picture, about 105 MB at most, plus Node up to 65 MB for a second or two |
| Temperature, power | 36 °C; no under-voltage and no throttling since the last start |

| Board | ADS-B + feeders + wall + social sharing |
|---|---|
| **Pi 3B / 3B+ (1 GB)** | **Measured: comfortable**, with ADS-B Exchange and four more feeders (FlightAware, Flightradar24, Plane Finder, AirNav Radar), Bluesky, Telegram, graphs1090 and Tailscale: 436 MB of 905 still available (31 October 2026). Ethernet or a strong Wi-Fi signal, and the official power supply |
| **Pi 4, 1 GB** | Comfortable (estimate: the same software, a faster processor) |
| **Pi 4, 2 GB or more / Pi 5** | Comfortable, and nothing more to gain for these over a Pi 3B (estimate) |
| Pi Zero 2 W (512 MB) / Pi 2 | ADS-B and the wall only, no extra feeders (estimate) |

The installer detects the board and its memory and tells you once what it is good for. `zenithboard status` and `zenithboard health` show the free memory; `sudo zenithboard memory` what each service uses, with its threads and open files.

**Already running on a Pi 3B, with a Pi 4 in a drawer?** The SD card would boot in it with everything as it is — the same system, ZenithBoard reads the board when it needs to, and the feeders keep their identities, which live on the card. But it needs a USB-C supply, may get another address from your router, draws more power and runs warmer, and for ADS-B it brings nothing you would see. What changes, and how to go back, on the wiki: **[Hardware](https://github.com/regis57/ZenithBoard/wiki/Hardware)**.

---

## Install — step by step

The same steps, with what to check after each, how to keep your feeders' identities when you replace a card, and the setup finished from the web console: wiki **[Fresh install](https://github.com/regis57/ZenithBoard/wiki/Fresh-install)**.

### 1. Prepare the SD card
1. Install **Raspberry Pi Imager** from <https://www.raspberrypi.com/software/>.
2. Choose your board (*Raspberry Pi 3*, *4* or *5*), then **Raspberry Pi OS Lite (64-bit)** (under "Raspberry Pi OS (other)"), then your SD card.
3. Click **Edit settings** and fill in: hostname (e.g. `zenithboard`), your username + password, your Wi-Fi (skip if you use Ethernet), time zone, and **enable SSH**.
4. Write the card, put it in the Pi, plug in the dongle (a USB 2.0 port is best) and power on. Wait 2–3 minutes.

### 2. Connect to the Pi
From your computer's terminal (Windows 10/11, macOS and Linux all have one):

```bash
ssh YOUR_USERNAME@zenithboard.local
```

If the name is not found, use the Pi's IP address from your router instead.

### 3. Download and run ZenithBoard
```bash
sudo apt update && sudo apt install -y git
git clone https://github.com/regis57/ZenithBoard.git
cd ZenithBoard
sudo ./install.sh
```

### 4. Answer the first questions
The first run asks, once:

* **Region** — *everywhere else* (1090 MHz only) or *United States and territories*. In the US many small aircraft use **978 MHz (UAT)**, so the installer offers an optional extra step for it (see [978 MHz UAT](#978-mhz-uat-united-states)) and starts with *imperial* units pre-selected. Elsewhere nothing about 978 MHz is shown.
* **Units** — *metric* (km, km/h, metres), *imperial* (miles, knots, feet) or, since 0.55.0, *aviation* (nautical miles, knots, feet: the way pilots and air traffic control count).
* **Antenna position** — latitude, longitude, altitude (needed by the decoder, MLAT and the wall's distance calculation). Tip: right-click your house in Google Maps to copy the coordinates.
* **Default radius** — how close a plane must be to appear on the wall.

<p align="center"><img src="docs/images/install-1-welcome.png" alt="The welcome screen lists the four first questions, then points at Start here" width="400"></p>
<p align="center"><img src="docs/images/install-2-units.png" alt="Choosing metric, imperial or aviation units" width="400"></p>

### 5. Start here
After the questions comes the main menu, **by what you want to do** (0.44.0). New here: choose **Start here**. It goes through the first installation in its order, skipping what is already done:

1. **A backup from another card**, if you are moving (copy it to the Pi first: [WinSCP from Windows](https://github.com/regis57/ZenithBoard/wiki/Moving-to-a-new-card)).
2. **ADS-B**: the decoder and ADSB Exchange, and the other networks you tick. Their own installers ask their own questions; the screen says what to answer.
3. **The wall**, the page the tablet shows. The web console is one of its pages, so it comes before it.
4. **What is worth switching on**, in one list, everything ticked: statistics, graphs1090 (in ZenithBoard's look), logs kept after a restart, both watchdogs, Debian's daily security fixes, the daily log clean-up, Wi-Fi hardening when on Wi-Fi. Untick what you do not want.
5. **The web console**: its password, then its address. You finish in your browser.

<p align="center"><img src="docs/images/menu-main.png" alt="The main menu: Start here, then ADS-B, The wall, Connectivity, Troubleshoot, Updates, Backup, Options, Exit" width="520"></p>

Afterwards, one menu per subject, seven entries at most, each with its way back: **1 ADS-B** (decoder and networks, the antenna, the gain, what is running), **2 The wall** (install, what it shows, its look, photos and routes, presets, remove), **3 Connectivity** (Wi-Fi, a fixed address, *from outside your home, safely*: a VPN rather than an open port, and why; a domain name), **4 Troubleshoot** (health, what is running, memory, logs, the security check, watchdogs, log housekeeping), **5 Updates** (ZenithBoard alone in seconds, everything, a choice, Debian's security fixes), **6 Backup** (make one, put one back, uninstall, the settings file), **7 Options** (statistics, graphs1090 and its look, Bluesky, the web console). Every screen: the wiki's [The menu](https://github.com/regis57/ZenithBoard/wiki/The-menu). Come back with `sudo zenithboard menu`.

Everything in the menus also exists as a command, which is quicker once you know what you want: `zenithboard status`, `sudo zenithboard update`, `zenithboard gain status`… The full list, grouped by subject with what each command is for, is the **[Command reference](https://github.com/regis57/ZenithBoard/wiki/Command-reference)** in the wiki.

<p align="center"><img src="docs/images/menu-start.png" alt="Start here: the five steps of the first installation" width="400">&nbsp;<img src="docs/images/menu-options.png" alt="7 Options: statistics, graphs1090, Bluesky, web console" width="400"></p>
<p align="center"><img src="docs/images/menu-connectivity.png" alt="3 Connectivity: Wi-Fi, fixed address, from outside your home safely, domain name, status" width="400">&nbsp;<img src="docs/images/menu-backup.png" alt="6 Backup: make, put back, manage, uninstall, settings file" width="400"></p>

**ADS-B, in detail** (menu *1 ADS-B → 1*, or step 2 of *Start here*) — pick the decoder (**readsb** is recommended; **dump1090-fa** is supported as an alternative; both feed the same local port so every feeder works with either). Then tick where to share. *ADSB Exchange is always on.* The ADSB Exchange script will ask for a station name and your position, and prints a link to see your feed. FlightAware prints a claim link; **Flightradar24** runs FR24's own sign-up after printing what to answer (paste your *sharing key* — flightradar24.com → account → *My data sharing* — if you already feed FR24; otherwise Enter); Beast, `127.0.0.1`, port `30005` and MLAT no are enforced afterwards; Plane Finder finishes setup on a small web page; **AirNav Radar** (0.99.6) comes from AirNav's own repository, its key checked against the fingerprint pinned in `lib/versions.sh`, makes its sharing key by itself and prints it with the claim steps (sign in to a free AirNav Radar account, open airnavradar.com/raspberry-pi/claim, paste the key into its *Sharing Key* field, *Claim!*; `sudo rbfeeder --showkey --no-start` shows the key again), its MLAT switched off (`autostart_mlat=false`). Unticking an installed feeder removes it after a confirmation (AirNav Radar's sharing key is kept on the Pi, so ticking it again is the same station).

**ADSB Exchange's stats** (0.52.0, optional, off by default): a tick in the same list, `sudo zenithboard adsbx-stats on`, or the console's *Receiver*. It installs ADSB Exchange's own *stats package*, which fills *Feed Details* on their [myip](https://www.adsbexchange.com/myip/) page (*Feed UID Not Found / No Stats* without it). You get their map of only the aircraft your antenna hears, viewable from anywhere, and your receiver's statistics. In exchange, the Pi sends them every 5 seconds the aircraft list their feed already gets, with its power warnings. `off` removes it and the packages it added. `zenithboard adsbx-stats url` prints the link to your map: keep it to yourself, since the aircraft on it show roughly where the antenna is. Details: [Providers](https://github.com/regis57/ZenithBoard/wiki/Providers#adsb-exchanges-stats-0520-optional).

**The wall** (menu *2 The wall → 1*, or step 3 of *Start here*) — installs the wall. At the end it prints the address, e.g. `http://192.168.1.50:8080/`.

*ACARS (menu 3 until 0.29.0) left ZenithBoard in 0.30.0: it was never run on the reference Pi and needed about 900 MB more than a 1 GB board has. A Pi that installed it keeps it until `sudo zenithboard acars remove`; `zenithboard status` says so.*

### 6. Put the wall on the tablet
Open the address that menu *2 The wall* printed at the end (`http://<pi-address>:8080/`, also shown by `zenithboard status`) in the tablet's browser. Tap the browser's *Add to Home Screen* for a full-screen app look, or tap the faint gear in the bottom-right corner → **Full screen**. The screen stays awake and the page reloads itself if the Pi restarts.

Check that everything is healthy at any time:

```bash
zenithboard status
```

---

# 2. Network

Everything below lives in the menu *3 Connectivity*, and is also available as `zenithboard` commands. One place for everything about how the Pi connects, **in the order you usually need it**: first *how it joins the network* (Wi-Fi), then *which address it has* (fixed IP), then *how to reach it from outside* (a domain name). Each part is optional, and **none of them changes which link is used**: a plugged Ethernet cable always stays the preferred connection, Wi-Fi is the fallback.

### Wi-Fi

Menu *3 Connectivity → 1 Wi-Fi* sets up the Pi's Wi-Fi without leaving the installer. It uses NetworkManager, the default on Raspberry Pi OS Bookworm and newer. On a Pi that does not have it (older images), the menu offers to install and enable it, after an explicit confirmation: the network is interrupted for a few seconds, `dhcpcd` is switched off, and Wi-Fi networks stored the old way are not carried over. Do it with the Ethernet cable plugged in (the command is `sudo zenithboard wifi install-nm`).

**A wired Ethernet cable is still the best choice for a feeder, and it stays the preferred connection.** When the cable is plugged in it carries all the traffic (lowest route metric); Wi-Fi is only the fallback and takes over if the cable is unplugged. The menu reminds you of this when you open it, and warns you before any change that could cut an SSH session running over Wi-Fi.

| Menu item | Command |
|---|---|
| **Turn Wi-Fi on / off** (kept after a reboot) | `sudo zenithboard wifi on` · `sudo zenithboard wifi off` |
| **Country** (required by law, sets the allowed channels) | `sudo zenithboard wifi country FR` |
| **Find and connect**: networks in range with signal strength, then the password | `zenithboard wifi scan` · `sudo zenithboard wifi connect "My network"` |
| **Hidden network** | `sudo zenithboard wifi connect "My network" --hidden` |
| **Saved networks**: connect, change password, auto-connect on/off, forget | `zenithboard wifi list` · `sudo zenithboard wifi forget "My network"` |
| **Status** (radio, country, network, wired/Wi-Fi priority) | `zenithboard wifi status` |
| **Hardening** (optional, off by default): keep rejoining after a loss, and the radio's power saving off | `sudo zenithboard wifi harden on` · `off` · `status` |

What is kept after a crash, a power cut or a reboot: each network is a NetworkManager profile file (root only, readable by nobody else, `/etc/NetworkManager/system-connections/zenithboard-wifi-*.nmconnection`), joined automatically at boot. The on/off choice and the country are saved in the ZenithBoard settings and re-applied at every boot by a small service (`zenithboard-wifi`). A Pi that was set up some other way is not touched until you use this menu once. The password is typed in a hidden field and goes straight into the protected file: it never appears on a command line.

Supported: networks with a password (WPA2, WPA3) and open networks. Not supported here: company networks (802.1X) and captive portals. *Not yet tried on a real Pi by the author (see [Known limits](#known-limits)): please report anything odd.*


### Fixed IP address

Menu *3 Connectivity → 2 A fixed address for the Pi*.

By default your router hands the Pi an address that may change. A **fixed address** keeps `http://<pi>:8080/` the same on every tablet, and is required if you later want to reach the wall from outside.

Pick **which connection** gets the address (the Ethernet profile, a Wi-Fi profile; the one in use is marked), then answer four questions, each with a proposed value you can accept with Enter:

| Question | Notes |
|---|---|
| **IP address** | Choose one *outside* your router's automatic range, or reserve it in the router. Typical: `192.168.1.50`. |
| **Subnet mask** | Autocompleted (`255.255.255.0`). Type `255.255.255.0` or just `24`. |
| **Gateway** | Your router. Autocompleted from the current route; the menu warns when it is not in the same network as the address. |
| **DNS servers** | **Cloudflare** (`1.1.1.1`, `1.0.0.1`), **Google** (`8.8.8.8`, `8.8.4.4`), your router, or your own. |

* **It does not change how the Pi connects.** Only the IPv4 address settings of the chosen connection are written; its auto-connect, its priority and its route metric are left alone, so Ethernet stays preferred and Wi-Fi stays the fallback exactly as before.
* **Kept after a crash, a power cut or a reboot** (it is stored in the connection's NetworkManager profile).
* **Undo:** *Back to automatic (DHCP)* in the same menu, or `sudo zenithboard net dhcp`. If you lose the Pi on the network, plug a keyboard and screen in and run that command.
* If you are connected through SSH over that same connection, the session drops: the menu says so and gives the new address.

| Command | |
|---|---|
| `zenithboard net status` | connections, addresses, default route, DNS |
| `sudo zenithboard net static 192.168.1.50 255.255.255.0 192.168.1.1 cloudflare` | fixed address (DNS: `cloudflare`, `google`, `router`, or `"9.9.9.9 149.112.112.112"`; add the connection's name as a last argument to pick one) |
| `sudo zenithboard net dhcp` | back to automatic |

### A name for your wall

Menu *3 Connectivity → 4 A domain name* (and *3 From outside your home, safely* first).

A **dynamic-DNS** service gives you a free name such as `myplanes.duckdns.org`. The Pi tells the service its current home address **every 5 minutes** (also after a reboot), so the name always finds your home even when your internet provider changes the address. You can then open the wall, and optionally the **tar1090 receiver map**, away from home.

| Service | Good for | How to get a free name |
|---|---|---|
| **[DuckDNS](https://www.duckdns.org/)** *(simplest)* | Most people | Sign in with Google or GitHub, type a sub-domain (`myplanes`), copy the **token** shown at the top. |
| **[No-IP](https://www.noip.com/)** | The best-known service | Create an account and a free hostname, then *Dynamic DNS → DDNS Keys* and create a key: a user name + password just for updates. The free plan asks you to confirm the hostname regularly (about monthly) or it is released. |
| **[FreeDNS](https://freedns.afraid.org/)** | Many domains to choose from | Create an account, *Subdomains → Add* (type A), then *Dynamic DNS* and copy the **Direct URL** (the menu also accepts just its last part). |

In the menu, **Help me choose** explains these three, **Set up** asks for the name and the token / key, and **Status** shows the last update, the public address, the address the name points to, and the links. The token is typed in a hidden field and kept in a root-only file (`/etc/zenithboard/ddns.curl`, mode 600): never on a command line, never in `config.env`, never in the logs. *Turn off* deletes it.

**A name alone opens nothing.** To reach the Pi from outside you also need:

1. a **fixed address** for the Pi (the previous section), so the router always sends traffic to the same machine;
2. **port forwarding** in your router (often under *NAT* or *Port forwarding*): forward port **8080** to the Pi's port 8080 for the **ZenithBoard wall** (`http://myplanes.duckdns.org:8080/`). **Not port 80** (the tar1090 map has no guard and shows where your antenna is) and never port 22: the menu says the same.

> **Privacy and safety.** These pages have **no password and no encryption**. The tar1090 map shows **where your antenna is**, and the wall shows distances from it. Forward only what you want to be public, or keep everything private with a VPN such as [Tailscale](https://tailscale.com/) or WireGuard (nothing to open).

**Tailscale, from the menu** (0.45.0, off by default): *3 Connectivity → 4 Tailscale*, or `sudo zenithboard tailscale on`. It installs Tailscale from its own repository, prints a sign-in link and its QR code for **your** free Tailscale account (ZenithBoard never makes one), and lets the wall answer it: the wall, `/stats` and graphs1090 from anywhere, from a phone or computer with the Tailscale app, no port opened, even behind CGNAT. The web console over it only if you choose (`tailscale console on`). `sudo zenithboard tailscale off` disconnects; `sudo zenithboard tailscale remove` signs out and uninstalls it (then remove the Pi from your account's machines). Step by step: [The menu](https://github.com/regis57/ZenithBoard/wiki/The-menu#tailscale). Some internet providers share one public address between many homes (CGNAT): no port can be opened then, and `zenithboard ddns status` warns you when it sees such an address.

| Command | |
|---|---|
| `sudo zenithboard ddns set duckdns myplanes.duckdns.org` | `duckdns`, `noip` or `freedns`; then asks for the token / key |
| `zenithboard ddns status` · `sudo zenithboard ddns update` · `sudo zenithboard ddns off` | state, refresh now, stop |

*Written and unit-tested without a Pi at hand (the services' answers are covered by tests; a real update was not run): please report anything odd.*

### Network ports (what answers where)

| Address | What | Notes |
|---|---|---|
| `http://<pi>:8080/` | **ZenithBoard wall** | Change with `sudo zenithboard config-set PORT 8090` |
| `http://<pi>:8081/` | ZenithBoard **demo** | Only while `zenithboard-demo` runs |
| `http://<pi>/tar1090/` | **Map of your own receiver** | Served on **port 80**, so it never clashes with 8080. Installed with readsb. If you also ran the ADSB Exchange web interface installer, that one is at `http://<pi>/adsbx/`. `zenithboard status` prints whichever you have. |
| <https://www.adsbexchange.com/myip/> | ADSB Exchange feed status | Open it from the same network as the Pi: it tells you whether your feed is received. *Feed Details* (your own map, your statistics) needs their stats package: `sudo zenithboard adsbx-stats on` (0.52.0, optional) |
| `http://<pi>:30053/` | Plane Finder setup page | Only if Plane Finder is installed |

`zenithboard status` prints the ones that apply to your Pi.

---

# 3. The wall

## What the wall shows

```
+--------------------------------------+---------------+
| ZZA210                               |   aircraft    |
| ZENITH AIR                           |   silhouette  |
| A320 F-ZZAA                          |   (dots)      |
| ALT  10670 M                         +---------------+
| SPD  833 KMH                         |  REAL PHOTO   |
| LUXEMBOURG                           |  of the plane |
| →PARIS                               |  - or, with   |
|                                      |  no photo, an |
| 6/7 3.6KM NNE                        |  animated sky |
+--------------------------------------+---------------+
```

* **Left (dots):** the flight (`FLT  BAW123`) and the registration (`REG  G-XLEA`), the airline name, the aircraft type, altitude and speed. Then **where the flight comes from** and, after an arrow, **where it is going**: the city when it fits, as a departure board says it, otherwise the airport's name (`LUXEMBOURG`, `→SAN JOSE`). See [Flight routes](#flight-routes). The last line gives the *position in the cycle*, the distance and the direction **from you** (`NNE`).
* **Top right (dots):** a **silhouette that matches the real aircraft design**: an A380 is drawn as a four-engine airliner, a Cessna as a single-engine propeller plane, an F-16 as a fighter. See [Aircraft silhouettes](#aircraft-silhouettes).
* **Bottom right (a real picture, not dots):** the **photo of that exact aircraft** from [Planespotters](https://www.planespotters.net/), with the photographer's name and a link to the photo page. When there is no photo (or no internet) it shows an **animated sky** with a **side view of the matching aircraft model**, labelled with the model name. The sky follows your clock as one continuous day: the sun rises along its arc and sets, the colours slide from dawn through midday to dusk, the clouds are lit from the side the sun is on, thin cirrus drifts overhead, and at night the stars twinkle under a crescent moon. Propellers and rotors turn.
* **Two small flags (dot matrix only):** at the right of the registration row (`REG`), **where the aircraft is registered**; at the right of the model row, **where it was built**. Both are drawn in the same dots as everything else, so they scale with the wall. The country comes from the registration itself (`OE-LMP` is Austria, `CN-` is Morocco and not Canada: the longest prefix wins), from a table inside the page — nothing is looked up over the network, and an unknown prefix shows no flag rather than a wrong one; since 1.4.2 a military serial (`MM62243`, `54+19`) takes the country of the aircraft's ICAO address instead. There are **no manufacturer logos**, in dots or otherwise: those marks are protected, and the country where the airframe is built carries the same meaning. A flag that would otherwise be invisible on a black wall gets a one-dot white outline: one carrying black (Germany, Belgium, Estonia), and the United Kingdom, whose union flag is mostly a very dark navy. The colours themselves are never changed to make a flag show — a lit black band, or a brightened navy, is a different flag. Switch them off for every screen with `FLAGS=0`, or for one tablet with the gear → **Flags**.
* **Names too long to fit turn continuously.** The flags take the last two characters of the text column (twelve instead of fourteen), so a long airline or model name scrolls: the row holds the name, three spaces, then the name again, and what leaves on the left is already arriving on the right — no jump back to the start. An aircraft stays **fourteen seconds** by default, time enough for a long name to come round (`sudo zenithboard cycle 8` to change it).
* Aircraft are shown nearest first, one at a time, for fourteen seconds each by default, with a wipe transition. With nothing in range the wall shows a clock and how many aircraft your antenna sees.

## Look: dot matrix or airport split-flap board

Two looks, same data. **Dot matrix** (default) is the dot display above. **Split-flap** imitates an old airport departure board (Frankfurt style): every row is made of small flaps, and when the wall moves to another aircraft the letters **roll one by one, row after row**, through the alphabet until they land on the new text. The photo and the silhouette stay as they are.

<p align="center"><img src="docs/images/wall/zb-flap-roll.gif" alt="The split-flap look in green: the letters roll one by one from RYR6QU to D-IDBA when the wall moves to the next aircraft" width="560"></p>

<p align="center"><img src="docs/images/wall/zb-beluga-flap.jpg" alt="The split-flap board showing an Airbus Beluga XL overhead: callsign BGA113J, A-330-700, 9750 m, 687 km/h, 32 km NNW (an older version of the board, the photo left out)" width="760"></p>
<p align="center"><em>A Beluga XL passing 32 km north-north-west, carrying wings to an assembly line. Its callsign has no airline name behind it, so that row stays blank — the board shows what it knows and nothing else.</em></p>

| Where | How |
|---|---|
| **Try it on one tablet only** | add `?mode=flap` to the address, e.g. `http://PI-IP:8080/?mode=flap` (back: `?mode=dots`) |
| **On the tablet** | gear icon → *Style* → *Split-flap* (gear → *Reset* returns to the Pi's default) |
| **Every screen** | `sudo zenithboard mode flap` (back to the default: `sudo zenithboard mode dots`) |
| **Menu** | `sudo zenithboard menu` → *2 The wall → 3 Its look* |
| **Without a Pi** | `./bin/zenithboard-demo`, then open `http://localhost:8081/?mode=flap` |

Not convincing? Nothing to undo: the dot matrix stays the default until you change it, and any of the ways above switches back at once. Colours work in both looks. Devices that ask for reduced motion get the final text without the rolling.

## Colours

The dots are **amber by default**. Pick amber, green, red, white or turquoise (`#00d6d7`). One colour at a time: the point is a lit sign, not a screenshot of a map. (A dark blue was offered until 0.23.0; it read poorly, on the wall and on a phone, and was taken out. A wall still set to it shows amber until you choose: the update says so.)

| Where | How |
|---|---|
| **Every screen** | `sudo zenithboard colour green` (back to the default: `sudo zenithboard colour amber`) |
| **Menu** | `sudo zenithboard menu` → *2 The wall → 3 Its look* |
| **One tablet only** | Tap the faint gear in the bottom-right corner → *Colour*. Or open `http://<pi>:8080/?theme=red`. The gear's **Reset** returns that tablet to the Pi's colour. |

## Units, radius and position

Three ways, pick the one that suits you.

| Where | How |
|---|---|
| **Command line** (affects every screen) | `sudo zenithboard units imperial` · `sudo zenithboard units metric` · `sudo zenithboard units aviation` · `sudo zenithboard radius 5` · `sudo zenithboard cycle 8` |
| **Menu** | `sudo zenithboard menu` (by subject: ADS-B, the wall, connectivity…) |
| **On the tablet** (that tablet only) | Tap the faint gear in the bottom-right corner: units, radius, seconds per plane, colour (amber / green / red / white / turquoise). Or use a link, see [Tablet links](#tablet-links-one-address-per-look) below. |

Radius presets are **1, 2, 5, 10, 15, 30, 50** — read as kilometres in metric mode, miles in imperial mode and nautical miles in aviation mode. Changes apply immediately, no restart or reinstall.

### Tablet links: one address per look

Each tablet can have its own look through the link you open. The settings are remembered by that tablet's browser, so you only need the link once. Replace `<pi>` by the Pi's address (shown by `zenithboard status`, e.g. `192.168.1.50`).

| Link | Units | Distance (radius) | Colour |
|---|---|---|---|
| `http://<pi>:8080/` | the Pi's setting | the Pi's setting | the Pi's setting |
| `http://<pi>:8080/?units=metric&radius=10&theme=amber` | metric: km, km/h, m | **10 km** | amber |
| `http://<pi>:8080/?units=metric&radius=15&theme=green` | metric | **15 km** | green |
| `http://<pi>:8080/?units=imperial&radius=5&theme=red` | imperial: miles, knots, ft | **5 miles** | red |
| `http://<pi>:8080/?units=imperial&radius=30&theme=white` | imperial | **30 miles** | white |
| `http://<pi>:8080/?units=metric&radius=50&theme=green&cycle=10` | metric | **50 km** | green, **10 s** per aircraft |

* `units` = `metric`, `imperial` or `aviation` · `radius` = `1`, `2`, `5`, `10`, `15`, `30` or `50` (**kilometres with `metric`, miles with `imperial`, nautical miles with `aviation`**) · `theme` = `amber`, `green`, `red` or `white` · `cycle` = seconds per aircraft (2 or more). Any of them can be left out.
* The distance on the wall's last line follows the same units: `6.7KM NW` in metric, `4.2MI NW` in imperial, `3.6NM NW` in aviation. Altitude is in metres or feet, speed in km/h or knots (feet and knots in both imperial and aviation).
* To go back to the Pi's settings, tap the gear → *Reset*.

### Moving the antenna (position)

```bash
sudo zenithboard location 49.1193 6.1757 180      # latitude, longitude, altitude in metres
```

(or menu *1 ADS-B → 2 The antenna*). The position is updated **everywhere ZenithBoard can reach**: the wall, readsb / dump1090-fa, ADSB Exchange (including its MLAT), Plane Finder and AirNav Radar. A summary then lists anything only the provider's website can change (FlightAware and Flightradar24 hold your position in your online account) with the page to open.

All settings live in one readable file: `/etc/zenithboard/config.env`.

> **Note — position and altitude per feeder**
>
> * **Altitude** is the height of the *antenna above sea level*: ground elevation at your house **plus** the antenna's height above the ground. `zenithboard location` takes it in **metres**.
> * **Precision:** 4 decimals (about 10 m) is plenty, e.g. `49.1193 6.1757`.
> * Updated automatically by `zenithboard location`: ZenithBoard, readsb / dump1090-fa, ADSB Exchange (feeder and MLAT), Plane Finder when its config file is found, AirNav Radar (its `rbfeeder.ini`).
> * **Flightradar24 — by hand:** [flightradar24.com](https://www.flightradar24.com) → your account → *My data sharing* → your receiver → edit latitude, longitude and altitude. FR24 wants the altitude in **feet** (metres × 3.281; 180 m ≈ 591 ft). The position is stored in your FR24 account, not on the Pi.
> * **FlightAware — by hand** (only if PiAware is installed): [flightaware.com/adsb/stats](https://flightaware.com/adsb/stats) → *My ADS-B* → your site → edit the location. Check the unit shown next to the altitude field before typing.
> * **Plane Finder — by hand** if the command could not do it: open `http://<pi-address>:30053` and change the position there (check the unit shown).
> * A wrong position on a provider's site does not break anything: aircraft are simply plotted slightly off there, and MLAT (ADSB Exchange only) is less accurate. Your own wall is not affected.

## Aircraft silhouettes

ZenithBoard has **no airline logos** (they are trademarks). It draws the **shape of the aircraft** instead, from original geometric drawings. There are 15 kinds, and some have variants:

| Silhouette | Examples |
|---|---|
| Single-aisle airliner | A320 family, 737, 757, A220, E-Jets, C919 |
| Wide-body twin | 777, 787, A330, A350, 767 (three-engine DC-10 / MD-11 and the Beluga have their own variants) |
| Four-engine airliner | 747 (with its hump), A380 (double deck), A340, 707, DC-8, BAe 146 |
| Rear-engined T-tail jet | CRJ, ERJ-145, MD-80, DC-9, 727, Fokker 100, Tu-154 |
| Turboprop | ATR 42/72, Dash 8, Saab 340, Do 328, King Air |
| Business jet | Citation, Learjet, Gulfstream, Falcon, Phenom, HondaJet |
| Light aircraft / twin piston | Cessna 172, Cirrus, Piper, Pilatus PC-12, TBM / Seneca, Baron |
| Helicopter | Single rotor, Chinook (two rotors), V-22 (tilt-rotor), gyrocopters |
| Fighter / delta-wing | F-16, F-15, F-18, F-35, MiG, Su-27 / Eurofighter, Rafale, Mirage, Gripen |
| Military transport / bomber | C-130, C-17, A400M, Il-76, An-124 / B-52, B-1, Tu-95 |
| Glider, balloon | |

Military aircraft are drawn in grey and labelled `MILITARY` when they have no airline.

**How the type is found:** every aircraft broadcasts its ICAO type code (`A388`, `C172`, `F16`...). ZenithBoard has a built-in table of those codes covering airliners, business and light aircraft, helicopters and military types. For a code it does not know, it uses the aircraft's ADS-B category, and, if you have the data refresh below, the engine description from the downloaded list. The code and the registration come from an aircraft database, looked up by the address the transponder sends; when that database says *helicopter* for an aircraft flying above 25,000 ft or faster than 250 kt, the entry is the wrong airframe (1.2.3), and its registration, model and photo are left out rather than shown wrong. Tilt-rotors are not judged by it.

### Aircraft model list: monthly refresh (optional)

To show full model names and to recognise newly registered type codes, ZenithBoard can download a free list of about 2,800 aircraft types from the [tar1090-db](https://github.com/wiedehopf/tar1090-db) project (itself derived from the Mictronics aircraft database). The list is downloaded **to your Pi only** and is never part of this repository.

* **On by default** when FlightInfo is installed: downloaded once at install, then refreshed **once a month** (it also catches up after the Pi was switched off).
* Turn it off or on: **`sudo zenithboard data auto off`** / **`on`**, or the menu *2 The wall → 4 Photos, routes, aircraft names → 3*.
* Refresh now: `sudo zenithboard data update`. Check: `zenithboard data status`.
* A failed download (no internet, broken file) changes nothing: the previous list stays in use, and the wall works without the list at all.

## Flight routes

ADS-B only carries the aircraft's identity, position, altitude and speed: **it never says where the flight comes from or goes to.** ZenithBoard therefore looks the route up from the callsign (for example `DLH4YK`) on [adsbdb.com](https://www.adsbdb.com/), a free community database, and shows the city when it fits in the 14 characters of the text column, otherwise the airport's name, otherwise the city cut at a word (`FRANKFURT`, never `FRANKFURT AM`). Accents are removed because the dot font has none (`ZÜRICH` → `ZURICH`).

* **Aircraft model fallback:** when your receiver does not know an aircraft's type or registration, the model row (`A320 F-ZZAA`, or the model name) is completed from adsbdb using the aircraft's 24-bit address. This is part of the same setting: with routes off, nothing is sent. Unknown aircraft keep an empty model row.
* **Registrations from the receiver map's database, offline (0.26.0, off by default):** `sudo zenithboard data localdb on` (or menu *2 The wall → 4 Photos, routes, aircraft names → 4*). The receiver map, tar1090, keeps an aircraft database on the card (`/usr/local/share/tar1090/git-db/db`) and updates it itself. With this on, the wall reads the registration and model there first, before asking adsbdb and hexdb: nothing is downloaded and nothing leaves the Pi. It knows airframes the online services do not: 9H-EWG (4D2087), a Eurowings A320, went out on a post with no registration because adsbdb and hexdb did not know it. About 25 MB of memory at most for the parts of the database in use. `zenithboard data status` says whether it is on and which version tar1090 has.
* **The airline name comes with the route.** adsbdb's answer names the airline too, so an airline outside the built-in list of ninety is shown by name from its first looked-up flight on (kept in memory until the next restart). The built-in list keeps priority.
* **Remarkable aircraft, from a watch list (1.4, off by default):** `sudo zenithboard watchlist on` (or menu *Bluesky → 3 Words and rules → 3*) reads [plane-alert-db](https://github.com/sdr-enthusiasts/plane-alert-db)'s open list (ODbL) and says first, in a post or a Telegram crossing, an air force's, a government's, an air ambulance's or a historic aircraft and who flies it: *Remarkable aircraft, Swiss Air Force: …*, *State aircraft of Italy, possibly carrying its leaders: …*. The public posts speak of states, rescue and remarkable airframes only; your Telegram chat of corporate and private jets too. The list's own labels are never shown, and no private owner is ever named in a post or a message. Only your own console page (1.5.1) shows the owner the list presumes, with the model, and links each aircraft's registration to its photos on Planespotters, its callsigns listed by day (1.5.3). Details: [Social sharing](https://github.com/regis57/ZenithBoard/wiki/Social-sharing#the-watch-list-14-off-by-default).
* **An airline name for a callsign without a route (1.1, off by default):** business jets, charters and some airlines' second companies fly with a callsign whose route nobody publishes, so the wall showed no airline for them. `sudo zenithboard config-set AIRLINE_LOOKUP 1` (or menu *2 The wall → 4 Photos, routes, aircraft names → 5*) asks adsbdb for the callsign's three letters, once, and keeps the name in memory. Only the name is taken, and the built-in list still wins: adsbdb holds an old name for a few of them.
* **An emergency squawk banner (1.2, off by default):** `sudo zenithboard squawk-banner on`, or a tablet's gear: when 7500, 7600 or 7700 is heard anywhere in the antenna's range, the wall says so for thirty seconds. See it with `?squawk_test=7700` in the wall's address. Nothing is published. [The wall](https://github.com/regis57/ZenithBoard/wiki/The-wall).
* **No route is shown** for aircraft whose callsign is not an airline callsign (private planes, helicopters, military) or that are not in the database: the two rows stay empty. Nor when both databases give another flight under the same callsign: it is refused rather than shown wrong. Each Bluesky post without a route says why in `zenithboard logs social`; in the owner's three days of 17 to 19 November 2026, most were business jets and charters that no database knows ([Routes, photos and data](https://github.com/regis57/ZenithBoard/wiki/Routes-photos-and-data#why-a-post-can-still-have-no-route)). Since 1.2.2 an aircraft back over the antenna waits again, up to two minutes, for a route still being looked up. Since 1.4.3 a callsign no source knows is asked again every ten minutes while the aircraft is in view (it was two hours), so a route added a few minutes later appears on the wall; a post already sent does not change. Since 1.4.4 each route that arrives that way is written in `zenithboard logs flightinfo` (*found on a later asking*), so it can be counted. Since 1.4.5, with `ROUTE_VRS` on, a flight with a stop between the two airports adsbdb gives shows the leg it is flying: El Al's LY841, Tel Aviv → Liège → New York, reads *Tel Aviv → Liège* over Moselle.
* **It is an indication, not a guarantee.** A callsign can be reused for another route, and the database is maintained by volunteers.
* **Answers that cannot be this flight are dropped** (rather than shown wrong): the same airport as origin and destination, an aircraft far from the line between the two airports (more than 120 km, or 20 % of the route length), or one flying away from the destination. The row stays empty then, unless a second source ([hexdb.io](https://www.hexdb.io/), asked once per callsign) knows a route the aircraft can really be on (it also handles callsigns with several legs, such as A-B-A). hexdb is also asked when adsbdb does not know the callsign at all (0.99.3: EZY41AY and RYR26XQ went out with no route that hexdb knew). **A third opinion (1.3, off by default):** `sudo zenithboard config-set ROUTE_VRS 1` (or menu *2 The wall → 4 → 6*) also reads [Virtual Radar Server's route files](https://github.com/vradarserver/standing-data) (public domain, on GitHub, no account) when adsbdb and hexdb have nothing this flight can be on: FIN9RL, a Finnair charter, went out without a route that they had (Geneva → Helsinki). The same check applies. A post that goes out without a route says why in `zenithboard logs social` (adsbdb did not know it, did not answer, gave a route this aircraft cannot be on…). A real flight that takes a long detour can be hidden too; that is the price of not showing wrong routes.
* **Privacy: showing routes means asking for them.** The radio does not say where a flight goes, so to show it the Pi sends **the callsign** of each aircraft in your radius (and, with statistics on, of the day's farthest aircraft) to adsbdb.com, and to hexdb.io when adsbdb does not know it or gives a route the aircraft cannot be on (with an airport's code when its position is needed); with the third opinion on, GitHub is asked for the airline's whole route file, never for the callsign. That is all that leaves: never your position, your radius or your address — a callsign is already broadcast in the clear by the aircraft and shown on every public flight map. Requests are spaced out (one every 1.5 s) and answers are kept for 12 hours. What the services can see is that some Pi, at your internet address, asks about flights; they cannot see where its antenna is. Turn it off if you prefer nothing to leave the Pi: `sudo zenithboard routes off` (or menu *2 The wall → 4 → 2 Routes*); the route rows then stay empty.
* Needs internet on the Pi; the wall works without it. If a lookup fails (network hiccup) it is retried after one minute.
* **Route missing on a flight you know?** Run `zenithboard routes test TRA913C` (use your callsign): it asks adsbdb from your Pi and prints what it knows, or why it could not. `zenithboard logs flightinfo` lists failed lookups.

## Photos

Photos come from the [Planespotters.net photo API](https://www.planespotters.net/photo/api), looked up by the aircraft's hex address. They belong to their photographers: the wall shows each photo unmodified, with the photographer's name and a link to the page on Planespotters (on a phone, where *· planespotters.net* does not fit beside the name, it is left out and the photo itself stays the link; a name too long for the corner wraps rather than being cut, 0.99.17). As Planespotters' [photo API terms](https://www.planespotters.net/photo/api) require, **the tablet loads each picture straight from Planespotters** (so it needs internet for photos; without it, the animated sky is shown), and the Pi keeps no picture: it only asks the API which photo there is, and remembers the answer a day at most (0.24.5; until then the Pi fetched the pictures for the tablet). The photos are never posted to Bluesky.

* Turn photos off or on: `sudo zenithboard photos off` / `on` (or menu *2 The wall → 4 → 1 Photos*). With photos off, the animated sky scene is shown for every aircraft.
* Not every aircraft has a photo; those show the animated scene.
* Planespotters limits how fast it can be asked and answers `403 Forbidden` to bursts, so the wall queues its lookups and makes **at most one request every 2 seconds**. With a busy sky the first aircraft of a cycle may show the animated scene and get its photo on the next pass. A refused lookup is retried ten minutes later, never remembered as "no photo".
* Check that your Pi can really reach the service, without waiting for an aircraft: `zenithboard photos test`. It asks Planespotters about a few well-photographed airliners and downloads one image. Add a hex address to test one aircraft: `zenithboard photos test 3c6444`.
* `zenithboard status` shows whether photos are on.

## Try it without any hardware
The demo uses invented airlines and an example of everything: an airliner, a business jet, an A380, a 747, a turboprop, a Cessna, a helicopter, an F-16, a C-130, plus mock "photos" (cartoon illustrations of the right aircraft model, marked *DEMO*) and invented routes. Some demo aircraft have a mock photo or a route and some deliberately do not, so you can see every state: photo or animated sky, route or empty rows. Run it from the ZenithBoard folder on any computer or Pi with Python 3:

```bash
./bin/zenithboard-demo                  # metric, amber
./bin/zenithboard-demo imperial green   # units, then colour
REAL_PHOTOS=1 ./bin/zenithboard-demo    # also fetch the real photos and routes of the demo's two real airliners
```

Then open **`http://<the-pi-address>:8081/`** (or `http://localhost:8081/` on the same computer).

> **Do not run the demo on port 8080.** The real wall already uses 8080 once FlightInfo is installed, and a second program on the same port fails with `Address already in use`. The demo therefore defaults to **8081**. If 8081 is also taken: `PORT=8082 ./bin/zenithboard-demo`.

---

# 4. The receiver

## Gain: tune the dongle (optional)

The gain is how much the dongle amplifies the radio signal. Too low and distant aircraft are lost; too high and strong nearby ones overload it. The **maximum (49.6 dB) is the usual best start**, and for many setups it is also the end. Nothing here is automatic: you look, then you change one step if the advice says so.

| | |
|---|---|
| **Menu** | `sudo zenithboard menu` → *1 ADS-B → 3 Gain* |
| **Check** | `zenithboard gain status` reads the decoder's own statistics of the last 15 minutes (messages, farthest aircraft, **share of very strong messages**) and says *too high*, *good* or *room to raise* |
| **Change** | `sudo zenithboard gain set max` · `gain set 40.2` · `gain down` · `gain up` · `gain set default` · the real steps: `zenithboard gain steps` |
| **Record 24 h** | `sudo zenithboard gain log on` · `gain log show` · `gain log clear` — a measurement every 15 minutes as a CSV table |

* **The rule of thumb:** 1 % to 5 % very strong messages is good. Above 5 % lower the gain by **one step**; under 1 % with a gain below the maximum is no reason to change anything by itself: the share depends on traffic and is lower at night. Check again at a **busy hour**, and only if it is still under 1 % then, try one step up.
* **Method:** change one step, wait 15 to 30 minutes (ideally at a busy time of day), run the check again, and keep what gives the most aircraft and the longest range. There is no universal best value: it depends on your dongle, antenna, any LNA or filter, and what transmits nearby.
* **The dongle only has fixed steps** (0.0, 0.9, 1.4 … 48.0, 49.6 dB): a value such as 30 becomes 29.7.
* **Careful with `-10`:** in the decoder options `--gain -10` does not mean "maximum", it switches the dongle's own automatic gain on, which is usually worse for aircraft. The check tells you when that is what you have. readsb's `--gain=auto` is a different, experimental feature and is left alone unless you replace it.
* **What it edits:** only the `--gain` part of `RECEIVER_OPTIONS` in `/etc/default/readsb` or `/etc/default/dump1090-fa`; the dongle serial and other options stay. On the PiAware SD-card image the gain lives in `/boot/piaware-config.txt`: use `sudo piaware-config rtlsdr-gain 49.6` there.
* **A 24-hour log, to tune on evidence instead of one reading:** `sudo zenithboard gain log on` records one measurement every 15 minutes into a CSV table, keeps the last 24 hours and nothing older, and stops when you say so. `zenithboard gain log show` prints it, `gain log clear` empties it, `gain log status` says how many measurements are in. The file is `/var/lib/zenithboard/gain-log.csv`, one line per quarter of an hour with the gain, the messages, the share of very strong ones, the farthest aircraft and the signal levels — enough to see the quiet night and the busy evening side by side before deciding. It is off until you turn it on. *(Opening it in a French Excel: use **Données → À partir d'un fichier texte/CSV** and choose the comma, rather than double-clicking.)*
* **Honest status:** the tests cover the file editing, the rounding and the advice from sample statistics; the radio part was **not tried on a real Pi** here. Please say so in an issue if your decoder writes its statistics somewhere else.

## 978 MHz UAT (United States)

In the United States many general-aviation aircraft transmit on **978 MHz (UAT)** instead of 1090 MHz; the rest of the world uses 1090 MHz only. ZenithBoard therefore asks for your **region** at the first run (change it any time: `sudo zenithboard region us|world`, or menu *1 ADS-B → 2 The antenna*). Only with `us` the optional UAT step appears: menu *1 ADS-B → 1 Decoder and networks* → tick **978 MHz UAT**.

* **What you need:** a **second SDR dongle** with its own serial number (`rtl_eeprom -d 1 -s 00000978`) and, for real range, a **978 MHz antenna** (a 1090 MHz antenna is poor at 978 MHz). The installer asks for that dongle's serial and refuses the serial already used for 1090 MHz ADS-B.
* **What gets installed:** FlightAware's `dump978-fa` and `skyaware978` (from the FlightAware package repository). UAT aircraft are written to `/run/skyaware978/aircraft.json`; the **wall merges them with the 1090 MHz aircraft** (an aircraft heard on both appears once). If PiAware is installed it is pointed at the 978 MHz receiver as well (check your FlightAware stats page).
* **Check it:** `sudo zenithboard status` shows the 978 MHz service and how many aircraft it hears; `sudo zenithboard logs uat` shows its log.
* **Not shared with other feeders:** ADSB Exchange, Flightradar24 and Plane Finder keep receiving 1090 MHz only. The tar1090 map does not show UAT unless you add the `skyaware978` instance yourself ([tar1090 documentation](https://github.com/wiedehopf/tar1090#978-uat-support)).
* **Honest status: experimental, outside 1.0.** This part was written from the dump978-fa / tar1090 documentation **without a 978 MHz setup to test it on** (the author lives in Europe). The tests cover the dongle configuration, the region logic and the merge of the two aircraft lists, not the radio. If something does not work on your Pi, please open an issue with `zenithboard status` and `zenithboard logs uat`.

---

# 5. Keep it running

## Updating and uninstalling

**One command updates everything** (ZenithBoard itself from GitHub, readsb / dump1090-fa, ADSB Exchange, FlightAware, Flightradar24, Plane Finder, AirNav Radar, FlightInfo). Your settings are kept:

```bash
sudo zenithboard update
```

**Or update only ZenithBoard and the wall**, in seconds, when a new version is out and the feeders need nothing: menu *5 Updates → 1 ZenithBoard and the wall only*, or `sudo zenithboard update quick`.

**Or update only some components.** Menu *5 Updates → 3 Choose what to update* shows the installed components as a list: tick the ones you want (Space), Enter to go. The same from the command line:

```bash
zenithboard update list                        # what is installed (and its version when known)
sudo zenithboard update only readsb flightinfo # just those two
```

Names: `zenithboard` (the ZenithBoard code itself), `readsb`, `dump1090`, `adsbx`, `piaware`, `fr24`, `planefinder`, `flightinfo`, `graphs1090`. Only what is installed is offered.

**Which version do I have?** `zenithboard version` (also shown at the top of the menu and in `zenithboard status`). After an update it should show the newest version listed in the [changelog](CHANGELOG.md); if the update could not fetch the code it prints `NOT updated: staying on version ...`. On a tablet the version is in the gear panel — with a link to the statistics page beside it while statistics are on — and at the foot of the statistics page, each linked to that version's release notes on GitHub — a link, not a lookup: nothing is asked of GitHub unless you tap it.

If a Pi still runs an older ZenithBoard whose update fails with *Diverging branches* (the project's history was rewritten), do this once, then update normally:

```bash
sudo chown -R "$USER":"$USER" ~/ZenithBoard      # earlier updates ran git as root: give the folder back to you
cd ~/ZenithBoard && git fetch origin && git reset --hard origin/main && sudo ./install.sh --deploy
sudo zenithboard update
```

The same is available in the menu (*5 Updates*). Run it whenever a provider releases a new version, or once a month.

```bash
sudo zenithboard menu                                 # add or remove any component at any time
sudo /opt/zenithboard/install.sh --uninstall-all      # remove everything
```

**Keep your settings as a file**, to put them back after a fresh install or to move them to another Pi — menu *6 Backup → 5 Settings only*, or:

```bash
zenithboard settings export                    # zenithboard-settings-HOST-DATE.env, no secret in it
sudo zenithboard settings import FILE          # the file from before is kept as config.env.bak-DATE
```

Nothing that looks like a secret leaves with it: the Bluesky app password, the Telegram bot's token and the feeders' keys stay in their own root-only files. An import takes only `KEY=VALUE` lines and says how many it skipped.

**Moving to a new card: a backup of everything** (0.42.0), the same menu or:

```bash
sudo zenithboard backup make                   # settings, what is on, statistics, graphs, kept logs, the networks' identities
sudo zenithboard backup restore FILE           # on the new card, before menu 1: asks you to type RESTORE
```

The new card carries on where the old one stopped: the same stations on ADSB Exchange, FlightAware, Flightradar24, Plane Finder and AirNav Radar, the same statistics and graphs, the old logs readable, and every feature that was on switched on again. The file holds Flightradar24's key: keep it to yourself. Switch the old card off first. Details, and why the MAC address does not get in the way: wiki [Backup and restore](https://github.com/regis57/ZenithBoard/wiki/Backup-and-restore). The web console makes one too, without the networks' identities.

**One exception: readsb is never removed automatically.** Its installer builds it from source and provides no way back, so ZenithBoard says so and prints the commands to run by hand rather than deleting system files it did not put there. Everything else is removed normally.

### When FlightAware, ADSB Exchange, Flightradar24 or Plane Finder change something

They do not warn ZenithBoard, so the project is built to fail small:

* **A new version** at the same address needs nothing but `sudo zenithboard update`. FlightAware and Flightradar24 update through their own APT repositories; ADSB Exchange's updater is fetched and run again each time. **Plane Finder is the exception**: its version is pinned, so a new client version is picked up when the number in [`lib/versions.sh`](lib/versions.sh) is bumped.
* **A moved or renamed file** stops the install or update of **that provider only**, with a warning naming it. What was already installed keeps running, the other providers and the wall are untouched, and the update still ends normally.
* **You hear about it first.** On the 1st of each month a check in the project requests every pinned address and opens an issue when one stops answering; the fix is one line in `lib/versions.sh`, released like any change. Then `sudo zenithboard update` is all it takes (`sudo zenithboard update only planefinder` retries just one).
* **A new Flightradar24 signing key is refused** until its fingerprint has been checked and recorded. Package signature checking is never turned off to get past it.
* **What cannot be seen coming:** an installer that changes what it does behind the same address. ADSB Exchange's, Flightradar24's and readsb's run as root and are trusted, not checked — the [Security](https://github.com/regis57/ZenithBoard/wiki/Security) page says so openly.

Provider by provider, how to fix it yourself, and what the maintainer does: wiki **[When a provider changes something](https://github.com/regis57/ZenithBoard/wiki/Providers)**.

## Logs: size, review, clean (optional)

Every service writes to the system journal, which already limits itself (up to 10 % of the disk, at most 4 GB, and it is kept in memory on many Pi setups). On a small SD card you may want less. Nothing changes unless you ask.

| Menu *4 Troubleshoot → 7 Log housekeeping* | Command |
|---|---|
| **Review** (size, limit, recent warnings) | `zenithboard logs usage` · `zenithboard logs review` |
| **Size**: set a maximum | `sudo zenithboard logs limit 50` (10-2000 MB) · `sudo zenithboard logs limit default` |
| **Automatic cleaning** (off by default): every day, messages older than 7 days are removed, so the last 7 days are always there | `sudo zenithboard logs auto on` · `off` · `status` |
| **Delete everything now** | `sudo zenithboard logs clean` |

The limit applies to all system logs (it is a journald setting, written to `/etc/systemd/journald.conf.d/zenithboard.conf`). To read a service's log: `zenithboard logs flightinfo|adsbexchange|piaware|fr24|planefinder|decoder|uat|social`.

---

## Statistics: messages per hour, range, aircraft per day (optional)

Off by default. `sudo zenithboard stats on` (or menu *7 Options → 1 Statistics*) takes one sample every fifteen minutes and keeps thirty days of them. Then `http://<pi-address>:8080/stats` shows the numbers and charts in ZenithBoard's own look, everything for the last 24 hours, 7 days or 30 days as you choose, in the order of the summary posts: four boxes (the busiest hour is one hour of a day, on average over the period), the farthest aircraft of the period, the sky by hour with the airlines (each with its flag) and models most seen, the cargo airlines and business jets, the military aircraft by country and general aviation, then how high they fly, the messages and the rest — and `zenithboard stats` prints the same in the terminal with a sparkline of the day's hours. Over 7 and 30 days the aircraft are counted once each, however many days they flew over: on the reference Pi, 24–30 October 2026, 6 855 distinct aircraft for 16 994 aircraft-days. The daily aircraft count is a floor, within a few percent since 0.54.18: the wall notes every aircraft it sees every five seconds and the sample adds them (before, a sample every fifteen minutes missed about 11% of them). About 30 KB a day on the card; `stats off` stops it and keeps the files. `zenithboard stats gaps` lists what the wall could not name or draw over those thirty days — callsign prefixes shown without an airline name, type codes drawn with the generic silhouette — which is how the next airline lookup and the next silhouettes get chosen on figures rather than guesses. `zenithboard stats watchlist` (1.3.1) counts, in the same thirty days, the aircraft of [plane-alert-db](https://github.com/sdr-enthusiasts/plane-alert-db)'s watch list (ODbL) your antenna heard, by category: the figures a watch-list alert will be decided on. Since 1.5.0 `zenithboard stats watchlist private` (or `company`, `state`, `rescue`, `remarkable`) lists the aircraft of a whole group as the posts sort them, and the web console has the same day by day in `/stats`'s look, for you only: *On this Pi → Watch list* opens `/console/watchlist`, which needs the console's session and is never posted. Its *Business jets* button (1.6.0; `zenithboard stats watchlist bizjet`) shows every business jet your antenna heard, on the list or not; like `/stats`, it covers 24 hours, 7 days or 30 days (1.6.1). Details on the wiki: [Statistics](https://github.com/regis57/ZenithBoard/wiki/Statistics#the-watch-list-day-by-day-150).

![The watch list's page in the web console, Business jets, thirty days](docs/images/watchlist-page.png)

*Simulated data: the aircraft, their registrations and their operators are invented. [On a phone](docs/images/watchlist-page-phone.png).*

**For years of the decoder's own graphs** (messages, range, signal, CPU, temperature), `sudo zenithboard graphs on` (menu *7 Options → 2 graphs1090*, off by default) installs [graphs1090](https://github.com/wiedehopf/graphs1090) with its author's installer, on port 8542 and at `/graphs1090` on the map's port. It needs the receiver map's lighttpd; its graphs live in memory and are written to the card once a day and at shutdown. `graphs off` puts back what `on` found and keeps the history. Its page and its graphs come in ZenithBoard's look (the default since 0.44.0); `sudo zenithboard graphs look original` gives it its own back. Details: [Statistics](https://github.com/regis57/ZenithBoard/wiki/Statistics#graphs1090-years-of-the-decoders-graphs-optional).

Under the four numbers, two lines name **the farthest aircraft of the day and of the thirty days**: when, the airline and flight number, where it flew from and to, the model, the altitude, the distance, and the city of 100 000 inhabitants or more nearest to it (`18/10 14:32 · easyJet U21234 (EZY1234) · Edinburgh (EDI) → Saint-Louis (BSL) · … · 329 km, 55 km from Lille, FR`). The decoder only says how far, so with statistics on the wall watches its aircraft list every five seconds and keeps the farthest one (since 0.99.5 the farthest box and chart take the larger of the decoder's quarter-hour figure and this one, so the box and the line agree); the route comes from the same lookup as the wall's, the city from a list shipped with ZenithBoard ([GeoNames](https://www.geonames.org/), CC BY 4.0), with nothing asked of the internet for it.

## Share what flies over on Bluesky (optional)

Off by default. Switched on, the Pi posts the aircraft worth a post — a military tanker, a Beluga, a type it has not seen in a month, the farthest of the month — to Bluesky, as a **picture** and a short text: `Flight Etihad #ETD11K · Airbus A380-800 · Paris → Abu Dhabi · altitude 8 500 m · above Trémery`. Two looks for the picture, each beside a map of the aircraft's track, both drawn by the Pi itself, with no browser, on a Pi 3B included:

| `dotmap` (the default) | `flap` |
|---|---|
| ![Dot-matrix picture with a map](docs/images/social-dotmap.jpg) | ![Split-flap picture with a map](docs/images/social-flap.jpg) |
| The dot-matrix wall beside a map with the aircraft's track: a light or dark relief map with the main roads, satellite or terrain, every town named once. *A real post from the reference Pi, 20 October 2026 (0.27.3): RYR5236, Pisa to Brussels, light map, the towns from the region's own list, villages in the empty parts* | The split-flap board beside the same map. *EWG86P, Palma to Cologne, on the light map (0.26.1)* |

Every aircraft post carries the aircraft's registration as a hashtag (*#EI-ENK*, 0.55.1), so Bluesky's search counts how often it crossed. `alternate` takes `dotmap` and `flap` in turn, and the map and the colour can turn too. The map can also be `none`: the track on black, nothing fetched. The posts follow the wall's units, or their own: `sudo zenithboard social units imperial` (ft, knots, mi) or `metric`, also in the picture wizard (0.24.3). The words come in five shapes, one or several drawn at each post (`sudo zenithboard social sentence story,lookup`, 0.29.0): factual, story, board, spotter, look up; since 0.51.0 also your own templates, with tags ZenithBoard fills in, and every post in the language you choose (`social lang`). Each post can end with a link to the aircraft's Planespotters photo page, the photographer named: `sudo zenithboard social photolink on` (0.25.0; the link only, never the picture). The towns on the maps come from lists shipped with ZenithBoard; where GeoNames knows few populations (Indonesia, much of Africa and Asia), `sudo zenithboard social places on` makes the region's own list on the Pi, once, from GeoNames' country files (0.27.0).

```bash
sudo zenithboard social setup     # the Bluesky account (an app password, never the real one), the words, the picture
sudo zenithboard social test      # draw the picture and print the text; post nothing (see it at http://<pi>:8080/social/preview)
sudo zenithboard social on        # from now on, under your rules; off at any time
sudo zenithboard social lang fr    # the posts in French (0.51.0; English by default), or any language of the web pages
sudo zenithboard social template add '{airline} {flight}[, {from} → {to}] at {altitude}. {why}'   # your own words (0.51.0)
```

**Summaries of the last 24 hours, the week and the last 30 days** are switches of their own, each at the day and time you choose with the posts you pick: `sudo zenithboard social summary weekly on` (off by default; `social summary weekly test` shows them first; menu *7 Options → 3 Bluesky → 5*). Aircraft heard, messages, the busiest day and hour, the airlines and models most seen, with a picture of the week by hour, then, two minutes apart, the cargo airlines and the business jets, the military aircraft by country with their flags, and general aviation (helicopters, light aircraft, gliders, drones), from the statistics; never a distance, a direction or a registration. Details: [Social sharing](https://github.com/regis57/ZenithBoard/wiki/Social-sharing#the-weeks-summary-0330-optional).

Or menu *7 Options → 3 Bluesky*. The wizard tries the account before going on, then asks for the place to name in the posts (your words), the sharing radius, the minimum gap between posts, the rules, and the picture: its look, its colour (the wall's, or any of its five), its map. **Nothing that gives your position away leaves the Pi**: no distance, no bearing, no photo; the track and the map are centred on the aircraft and nothing marks the receiver. The map comes from EOX's tile service, credited and linked in every post, cached on the Pi for a month. The secret lives in a root-owned file the service alone can read, the picture is drawn in memory and deleted after each post, and `zenithboard security` checks all of it. Why Bluesky and not X, Threads or Instagram, how to get the app password step by step, what each rule and each map means: wiki **[Social sharing](https://github.com/regis57/ZenithBoard/wiki/Social-sharing)**.

## Telegram: messages to your own chat (optional)

Off by default (0.99.6). The Pi writes to **your own Telegram chat**, or a group of yours, a short text message:

* for **each aircraft crossing the sharing radius** (the Bluesky posts' radius, one message per crossing; all of them, or only military aircraft, helicopters or heavies);
* for **each emergency squawk** — 7500 (unlawful interference), 7600 (radio failure), 7700 (general emergency) — heard **anywhere in the antenna's range**, once per flight and code, with what it means and where the aircraft is (the town nearest it, never a distance from the antenna). Since 1.2 the chat can also be told when the receiver itself goes deaf or weak (`sudo zenithboard telegram health on`, off by default, three rules measured on a real month). Since 1.1 a crossing's message can also say how close the aircraft came to the antenna (`sudo zenithboard telegram closest on`, off by default; the Telegram messages only, [Telegram](https://github.com/regis57/ZenithBoard/wiki/Telegram)). **Never posted to Bluesky**: an emergency is not a fact to broadcast.

```
🚨 Squawk 7700: General emergency
EZY17QZ · easyJet · Airbus A320 · G-EZWA 🇬🇧
Manchester (MAN) → Verona (VRN)
3 660 m · 556 km/h · descending
near Kelsterbach
14:05 · https://globe.adsbexchange.com/?icao=4ca7b1
```

Make a bot in Telegram with **@BotFather** (`/newbot`: it gives you a token), then:

```bash
sudo zenithboard telegram setup     # the bot's token (hidden, tried at once), then the chat: send /start to your bot, or add it to your group
zenithboard telegram test           # each message filled on an aircraft overhead now; sent nowhere (add send: to the chat, marked as a test)
sudo zenithboard telegram on        # from now on; off at any time
```

Or menu *7 Options → 5 Telegram*. The token stays on the Pi (`/etc/zenithboard/telegram.env`, root:zenithboard 0640), typed in the terminal only: never in the console, a log or a backup. The rest is in the web console, *Sharing → Telegram*: which crossings, the squawks, the messages' language and units (the posts' by default), and **your own messages**, one for each kind, with the posts' tags plus `{near}` and `{meaning}`. Paced as Telegram asks (about 20 messages a minute into a group). Details: [Telegram](https://github.com/regis57/ZenithBoard/wiki/Telegram) (wiki).

## Reliability: when the Pi freezes or loses its network (optional)

A Pi that runs for months can freeze or lose its network at night. Everything here is **off until you turn it on**: menu *4 Troubleshoot → 6 Watchdogs*, or commands.

| What | What it does | Menu / command |
|---|---|---|
| **Health check** | One screen: power (under-voltage), temperature, free memory, card space, **whether the previous boot ended normally or abruptly** (freeze, crash, power cut), and problems seen in the system logs (power, card, USB, out of memory) | `zenithboard health` |
| **Logs kept after a restart** (`keeplogs`) | The system log normally lives in memory and is **lost at every restart**, so after a freeze there is nothing to read. This keeps it on the card, capped at 50 MB (a size limit set in the Logs menu still applies) | `sudo zenithboard keeplogs on\|off` |
| **Hardware watchdog** | The Pi's own chip restarts it about 10 seconds after a **complete freeze** | `sudo zenithboard watchdog on\|off` |
| **Network watchdog** | Every 2 minutes the Pi checks that it can reach **your router**. After about 6 minutes without it the network is restarted; after about 12 minutes the Pi restarts. Never more than one restart every 3 hours (no restart loop if the router is simply off), and never in the first 10 minutes after a start | `sudo zenithboard netwatch on\|off\|status` |

* **Why two watchdogs?** The hardware one only helps when the whole Pi is frozen. On a Raspberry Pi 3 (and 3B+) the Ethernet port sits on the same internal USB hub as the USB ports, so a weak power supply or a misbehaving dongle can take the network down while the Pi itself keeps running: only the network watchdog catches that.
* **On Wi-Fi it also writes what the Wi-Fi sees** into the log when a check fails (is your saved network visible and how strongly, how many other networks are in range), and after about 8 minutes it switches the Wi-Fi radio off and on before restarting the Pi. Read it with `journalctl -t zenithboard-netwatch` or `zenithboard health`. If your network is *not visible* at night, look for a Wi-Fi schedule or a restart on your router.
* **It only looks at your router.** An internet outage alone (your provider) restarts nothing, since a restart would not fix it. Each decision is written to the system log (`journalctl -t zenithboard-netwatch`).
* **Find the cause after a freeze:** with *Logs kept after a restart* on, run `zenithboard health` after the restart. "Previous boot: ended ABRUPTLY" with an *under-voltage* line points to the power supply or cable (official 5 V supply, short cable; a powered USB hub for the dongle). Errors about the card (`mmc`, `ext4`) point to a worn SD card.
* **Honest status:** the tests cover the decisions (when it restarts the network, when it restarts the Pi and when it refuses to), the files written and the health screen with sample data. They do not freeze a real Pi.

## Web console: settings from a browser or a phone (optional, a test)

Since 0.39.0, `http://PI:8080/console` shows ZenithBoard's settings in the wall's look: an overview of the Pi (up time, temperature, memory, card, each service), the wall, the receiver, Bluesky and the summaries, the watchdogs, updates, and links to every page the Pi serves. One section on screen at a time: a side bar on a computer, tabs at the bottom of a phone. The menu and the `zenithboard` command stay as they are: each change in the console runs the same command, and you read what it printed.

![The web console](docs/images/console-overview.png)

**As an app** (0.53.0): its own icon and window on a phone or a computer. *System → The console as an app* says how for the browser in hand (Safari: *Add to Home Screen*; Chrome: *Install page as app*). Browsers' own Install button needs https, which the Pi's home address is not, so their menu does it. Details: wiki [Web console](https://github.com/regis57/ZenithBoard/wiki/Web-console#as-an-app-0530).

```
sudo zenithboard console password     # its own password, asked twice, kept as a hash
sudo zenithboard console on           # prints the address; off again: sudo zenithboard console off
sudo zenithboard console pair         # a QR code that signs a phone in, once, within 5 minutes
```

* **In 22 languages** (0.48.0: English, French, German, Dutch, Italian, Spanish, Portuguese (Brazil), Polish, Finnish, Estonian, Latvian, Lithuanian, Indonesian, Russian, Ukrainian, Arabic, Japanese, Korean, Chinese simplified and traditional; Swahili since 0.53.1; Hindi since 0.55.0): asked at the first visit, a flag at the top to change it; the statistics and graphs1090's pages follow. Each language has a review sheet to correct it: [Translating](https://github.com/regis57/ZenithBoard/wiki/Translating).
* **Off by default**, and it answers home networks only. Nine first steps (the antenna, the wall, the networks, statistics, the watchdogs, the summaries, your phone) open the first time, and again from *System*.
* **A new card, step by step, finished in the console**: [Fresh install](https://github.com/regis57/ZenithBoard/wiki/Fresh-install).
* **A phone signs in by QR code** (dark on its own white square, so it scans on a black screen) and stays signed in as long as it opens the console once a month; no password is needed for it. The terminal is for setting up, once, not for every visit. Face ID and passkeys need HTTPS under a domain name, which a Pi at a home address does not have.
* **The wall's server still changes nothing itself**: it hands one action from a fixed list to a small root helper, which checks it again and runs that one command. Uninstalling, Wi-Fi, fixed addresses, passwords and posting stay in the terminal.
* **A computer can be signed in by your phone** (off by default: `sudo zenithboard console phone-signin on`): its sign-in page shows a QR code, the phone shows the same four-digit code, you say yes.
* **Blocked?** SSH and the menu are always the way in; the console cannot touch SSH, Wi-Fi or the addresses. Password forgotten: `sudo zenithboard console password`; a change stuck: `sudo zenithboard console off`, then `on`; start again from zero: `console forget`, `password`, `on`. Every case, step by step: [Break-glass](https://github.com/regis57/ZenithBoard/wiki/Web-console#break-glass-when-the-console-is-in-the-way).
* The page travels unencrypted on your home network, like the wall. Details, and everything that protects it: [Web console](https://github.com/regis57/ZenithBoard/wiki/Web-console).

## Security

ZenithBoard runs as root, listens on your network and installs other people's software, so it is built to limit what can go wrong. The essentials:

* **The wall answers your home network only.** It has no login, by design: it is meant for a tablet on your home network, so it answers the private address ranges and gives everyone else a 403, forwarded port or not, before reading anything (1.4.6: a connection that never finishes its request is closed after 20 seconds, and no more than 64 are held at once, 16 from one address). To see it from outside, use a VPN into your home; to open it on purpose, `sudo zenithboard config-set ALLOW_FROM any`.
* **The services can only do their own job.** Every ZenithBoard service runs inside a systemd sandbox that keeps only what its job needs; the wall server runs as a system user that cannot log in and cannot write anywhere. Check it with `systemd-analyze security zenithboard-flightinfo` (about 1.3 on a Pi 3B: 0 is locked down, 10 is open).
* **Nothing is left at a default password, and the OS can patch itself.** `sudo zenithboard patches on` installs Debian's security fixes daily, from the security channel only, feeders untouched.
* **`zenithboard security` checks all of this on the running Pi** and says how to close whatever is open. On the author's own Pi it reports two warnings and both are decisions: the Debian patches are left for the owner to switch on, and SSH passwords stay because the Pi is reached from the home network only.
* **The repository is guarded too:** `main` accepts pull requests only, squash-merged, signed, with the tests and CodeQL green; GitHub secret scanning and push protection are on.
* **Updates are checked before they run.** `sudo zenithboard update` verifies the signature on the new code before `install.sh` runs as root. GitHub's current signing key ships with ZenithBoard (since 0.54.18), so a new card trusts it without a question; a key GitHub adds later is shown and asked about (compare with the key ID behind the **Verified** badge on GitHub). After that it is silent; a bad signature stops it outright. On a fork, `sudo zenithboard config-set UPDATE_VERIFY 0`.
* **Nothing from outside steers the Pi.** Photo addresses must be `https` inside `planespotters.net`, every header the wall sends comes from a fixed table in the program, downloads run as root go to a private folder over https only, and the dynamic-DNS token never appears on a command line or in a log.
* **Some things are trusted, and written down.** The installers of readsb, ADSB Exchange and Flightradar24 run as root and cannot be checked; their addresses are pinned in [`lib/versions.sh`](lib/versions.sh), and a monthly check opens an issue when one stops answering. readsb has no uninstaller, so removing it prints the commands instead.
* **The repository is checked on every change**: CodeQL, shellcheck, the test suite, and Dependabot for the CI actions, which are pinned to a commit.

| To | Do |
|---|---|
| Measure the sandbox | `systemd-analyze security zenithboard-flightinfo` |
| See the trusted signing keys | `sudo cat /var/lib/zenithboard/trust/signer.fpr` |
| Confirm the keys again from scratch | `sudo rm /var/lib/zenithboard/trust/signer.fpr` (the next update asks) |
| See which commit an update is about to install | `git -C ~/ZenithBoard rev-parse --short origin/main` |
| Report a problem privately | GitHub → *Security* → *Report a vulnerability* ([SECURITY.md](SECURITY.md)) |

The whole picture — what is exposed, every check, every trust decision, the tools deliberately not used, and a record of what was found and fixed — is on the wiki's **[Security](https://github.com/regis57/ZenithBoard/wiki/Security)** page.

## How it fits together

```
1090 MHz dongle
      |
      v
readsb (or dump1090-fa) --- aircraft.json ---> FlightInfo server ---> tablet (dot-matrix wall)
      |
      +-- Beast TCP 127.0.0.1:30005 --+--> ADSB Exchange   (+ the ONE mlat client)
                                      +--> FlightAware     (MLAT off)
                                      +--> Flightradar24   (MLAT off)
                                      +--> Plane Finder
                                      +--> AirNav Radar    (MLAT off)
```

**Single MLAT:** one network's MLAT client runs, ADSB Exchange's by default; since 1.2 `sudo zenithboard mlat flightaware|airnav|adsbx|none` gives it to another installed network ([Providers](https://github.com/regis57/ZenithBoard/wiki/Providers#mlat-one-client-the-network-of-your-choice-12); Flightradar24 asks for its own to stay off beside other networks). The installer switches MLAT off in the others, and `zenithboard status` counts running MLAT processes so you can verify it is exactly one.

The processes, the files each one reads and writes, and the timers are set out in the wiki: **[Architecture](https://github.com/regis57/ZenithBoard/wiki/Architecture)**.

## Troubleshooting

| Symptom | Try |
|---|---|
| Wall says **NO DATA – RECEIVER NOT RESPONDING** | `zenithboard status` — is the decoder running? `zenithboard logs decoder`. Dongle plugged in? |
| Wall says **NO ANSWER – THE TABLET LOST THE PI** | The decoder is not the problem: the tablet cannot reach the Pi. Is the tablet on the home Wi-Fi? Is the Pi on? It comes back by itself when the Pi answers. |
| Wall says **WRONG NAME – USE THE PI ADDRESS – OR ADD THIS NAME TO CONSOLE_HOSTS** | The Pi answered, and refused the name in the tablet's address bar: the wall's data answers only to the Pi's address (`hostname -I`), its own name (`.local`, `.lan`, `.home`) or a name you list. Open the wall by the address, or add your name: `sudo zenithboard config-set CONSOLE_HOSTS your.name`. The wall comes back by itself (0.99.17; it used to say NO ANSWER). |
| Wall says NO FLIGHTS for a long time | Raise the radius (`sudo zenithboard radius 30`). Check `zenithboard status` for the aircraft count. |
| Wall opens but looks cropped | Use the gear → **Full screen**, or *Add to Home Screen*. |
| Two MLAT clients in `status` | `sudo zenithboard mlat-guard` |
| `apt update` says the **Flightradar24 repository "is not signed"** (`SHA1 is not considered secure`) | Debian 13 (trixie) rejects the SHA1 signature of FR24's first key. `sudo zenithboard update` installs FR24's 2026 key, **only if its fingerprint is `ED84 3290 A602 4136 85E5 7D43 6F77 03F6 5FA1 BDAF`**, and never turns signature checking off. Then add Flightradar24 again from menu *1 ADS-B → 1 Decoder and networks*. |

**Still stuck?** [Ask for help](https://github.com/regis57/ZenithBoard/issues/new/choose): the form asks for what `zenithboard status` and `zenithboard health` print. That page is public, so remove your position, your domain name and your Wi-Fi network's name first.

---

## Known limits

* **Feeder download addresses** are pinned in [`lib/versions.sh`](lib/versions.sh) and were copied from each provider's own page on 6 October 2026. Providers rename and move files; a monthly check opens an issue when one stops answering, and the fix is one line in that file (a pull request is welcome). What happens meanwhile is under [When FlightAware, ADSB Exchange, Flightradar24 or Plane Finder change something](#when-flightaware-adsb-exchange-flightradar24-or-plane-finder-change-something).
* **FlightAware and Flightradar24 store your antenna position on their websites**: after `zenithboard location`, update it there too (the command tells you where).
* **The airline name list is built in** (about 90 major airlines). Other airlines are named from the route lookup, once it has answered for one of their flights since the last restart; until then, and with routes off, they show the callsign only.
* **Routes are looked up by callsign, not by flight.** A callsign can be reused for the other direction, so impossible answers are dropped rather than shown — a blank route row is better than a wrong one.
* **Some parts have never run on real hardware**, among them the 978 MHz UAT receiver, the fixed-IP menu, AirNav Radar and the Telegram messages (0.99.6). Plane Finder has fed from the reference Pi since 20 October 2026. They are written and unit-tested against stand-in programs, which proves the logic and nothing about the hardware.

Which is which, what has been proven on a real Pi, and the field log of what has actually gone wrong: **[Project status](https://github.com/regis57/ZenithBoard/wiki/Project-status)** in the wiki.

## Contributing & tests

The whole suite, what each test covers, and the two patterns it is built on are in the wiki: **[Testing](https://github.com/regis57/ZenithBoard/wiki/Testing)** and **[Contributing](https://github.com/regis57/ZenithBoard/wiki/Contributing)**. The short version — run this before opening a pull request, it is exactly what CI runs:

```bash
shellcheck -x -S warning install.sh bin/zenithboard bin/zenithboard-demo lib/*.sh tests/*.sh tools/*.sh
python3 -m unittest discover -s tests -v
for t in tests/test_*.sh; do bash "$t" || echo "FAIL $t"; done
for t in tests/test_*.js; do node "$t" || echo "FAIL $t"; done
```

Two standing rules: **no airline logos** (they are trademarks), and **package signature checking is never turned off**.

## Support the project

ZenithBoard is free and stays free. If it gives you pleasure and you would like to say thanks, you can [buy me a beer](https://buymeacoffee.com/regis57). It is never expected: a star, a bug report or a pull request helps just as much.

## License

ZenithBoard is free software under the **GNU General Public License v3.0 or later** — see [LICENSE](LICENSE).

Data it ships from others: place names from [GeoNames](https://www.geonames.org/) (CC BY 4.0); the ICAO address blocks by country from [tar1090](https://github.com/wiedehopf/tar1090) (GPL-2.0-or-later) and the military address blocks from [tar1090-db](https://github.com/wiedehopf/tar1090-db); the flags of the weekly posts from [country-flag-icons](https://gitlab.com/catamphetamine/country-flag-icons) (MIT, `flightinfo/data/flags/LICENSE`).
