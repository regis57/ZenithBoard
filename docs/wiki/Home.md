# ZenithBoard

A Raspberry Pi that listens to the aircraft overhead and shows them on a tablet or a TV as a dot-matrix wall or an airport split-flap board. It can also feed what it hears to ADSB Exchange, FlightAware, Flightradar24 and Plane Finder, and post the aircraft crossing a radius to Bluesky.

Current version: **1.6.1** (31 December 2026: the watch list's page over 24 hours, 7 days or 30 days, as `/stats`. 1.6.0, 29 December 2026: *Business jets* on the watch list's page and `zenithboard stats watchlist bizjet`, every business jet heard, on the list or not. 1.5.3 the same day: the watch list's page has one row per airframe, its callsigns apart, its photos linked at once; no more easyJet; the military aircraft the list misses. 1.5.2 the same day: on the watch list's page a callsign opens the aircraft's photo on Planespotters. 1.5.1 the same day: the watch list's page and command show who the list presumes flies a private, company or remarkable aircraft, never in a post. 1.5.0 the same day: the watch list day by day, `zenithboard stats watchlist private` and the console's own page *On this Pi → Watch list*, for you only, never posted. 28 December 2026, 1.4.6: a connection that never finishes its request is closed after 20 seconds, an address outside `ALLOW_FROM` refused before anything is read, at most 64 connections at once and 16 from one address; a service's name cut before it is cleaned, a name of 20,000 commas held the wall 17 s. 21 December 2026, 1.4.5: with `ROUTE_VRS` on, a flight with a stop between the two airports adsbdb gives shows the leg it is flying, LY841 Tel Aviv → Liège rather than → New York. 20 December 2026, 1.4.4: a route that arrives on a later asking is written in the wall's log, to count what 1.4.3's retry brings; 1.4.3 the same day: a callsign no source knows is asked again every ten minutes while the aircraft is in view, instead of every two hours, so a route added later reaches the wall. 17 December 2026: the registration flag from the aircraft's address for a military serial; English thousands with a comma. 15 December 2026: a CodeQL note fixed. 14 December 2026: lot 3, the watch list of remarkable aircraft in the posts and the Telegram crossings, off by default; 1.3.1 the same day: `zenithboard stats watchlist`, the count lot 3 is decided on; and 1.3.0 the same day: a third opinion on routes, Virtual Radar Server's files, off by default, the small lot the owner put before lot 3. 9 December 2026: a jet the aircraft database files as a helicopter is no longer shown or posted as one. 15 November 2026: lot 2 of the [Roadmap](Roadmap#the-lots-after-10), the emergency squawk banner on the wall, the choice of the network that does MLAT, the receiver alert in the Telegram chat; all off or as before by default. 1.1, 14 November 2026: the first release after 1.0, lots 0 and 1 of the [Roadmap](Roadmap#the-lots-after-10), published before it ran on the reference Pi; [Project status](Project-status) says what the Pi has shown since. 1.0.0, the same day: the owner closed the release candidate, fourteen days into its last month hands-off, the fresh install on a blank card redone. What is not proven on hardware stays said in [Project status](Project-status); features come again from 1.1, in lots: [Roadmap](Roadmap#the-lots-after-10)).

## Installing it

Installation, the menus and every setting are in the [README](https://github.com/regis57/ZenithBoard#readme). This wiki does not repeat them. What it holds is the three things a README is a poor place for: where the project is going, what has really been proven, and how the software works inside.

## Where it is going

* **[Roadmap](Roadmap)** — what is being worked on now, what comes next, and what will never be built.
* **[Project status](Project-status)** — what runs on real hardware today, what is only unit-tested, and the field log.

## How it works

* **[Architecture](Architecture)** — the processes, the ports, the files, and who writes what.
* **[Configuration reference](Configuration-reference)** — every setting in `config.env`.
* **[Command reference](Command-reference)** — the whole `zenithboard` command, with examples.
* **[The wall](The-wall)** — the dot grid, the boxes, the two looks, the per-tablet links.

## Running it

* **[When a provider changes something](Providers)** — what happens when FlightAware, ADSB Exchange, Flightradar24 or Plane Finder move a file or change a key, and what to do.
* **[Routes, photos and data](Routes-photos-and-data)** — the outside services, the caches, and what happens when they are down.
* **[Reliability and diagnostics](Reliability-and-diagnostics)** — the watchdogs, the health screen, and how to read a bad night.
* **[Gain tuning](Gain-tuning)** — getting the dongle's gain right.
* **[Hardware](Hardware)** — which Pi, measured: a 1 GB Pi 3B runs everything. What moving the card to a bigger Pi changes, and why it is rarely worth it.

## Working on it

* **[Code tour](Code-tour)** — a map of the modules and the systemd units.
* **[Testing](Testing)** — the test suite and the two patterns it is built on.
* **[Social sharing](Social-sharing)** — the aircraft worth a post, on Bluesky, as a picture of the wall: dot-matrix with a map, split-flap with a map, or dot-matrix with the track in dots; off by default.
* **[Telegram](Telegram)** — text messages to your own chat or group (0.99.6): the aircraft crossing the sharing radius, and the emergency squawks anywhere in range, never posted to Bluesky; off by default.
* **[Statistics](Statistics)** — messages per hour, the farthest aircraft, aircraft per day; off by default.
* **[Translation plan](Translation-plan)** — the console, the pages and the posts in 22 languages, and your own post templates with tags. French is out (0.47.0).
* **[Translating](Translating)** — the review sheets: correct your language beside the English, no account needed.
* **[The menu](The-menu)** — every screen of `sudo zenithboard menu`, by what you want to do, starting with *Start here*.
* **[Moving to a new card](Moving-to-a-new-card)** — your ZenithBoard on another card, step by step, with WinSCP from Windows.
* **[Fresh install](Fresh-install)** — from a blank SD card to a finished ZenithBoard, step by step, ending in the web console.
* **[Backup and restore](Backup-and-restore)** — one file to move to a new card: settings, statistics, graphs, logs, the networks' identities.
* **[Web console](Web-console)** — the settings from a browser or a phone on your home network, a phone signed in by QR code; a test, off by default.
* **[Release process](Release-process)** — versions, changelog, and how a change reaches a Pi.
* **[Contributing](Contributing)** — how to propose a change, and the house style.
* **[Security](Security)** — what is exposed, what is checked, what is trusted.
