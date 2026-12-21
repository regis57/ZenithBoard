# SPDX-License-Identifier: GPL-3.0-or-later
# shellcheck shell=bash
# Menu 2 - FlightInfo: the dot-matrix wall for an old tablet.

# Monthly aircraft-type data refresh (model names for the silhouettes). The timer follows AUTO_DATA_REFRESH.
data_refresh_apply() {
  if [ "$(cfg_get AUTO_DATA_REFRESH 1)" = 1 ]; then
    install -m 644 "$ZB_HOME/systemd/zenithboard-data-refresh.service" "$ZB_HOME/systemd/zenithboard-data-refresh.timer" "${ZB_UNIT_DIR}"/
    systemctl daemon-reload; systemctl enable --now zenithboard-data-refresh.timer >/dev/null 2>&1 || warn "could not enable the monthly refresh timer"
  else
    systemctl disable --now zenithboard-data-refresh.timer >/dev/null 2>&1 || true
  fi
}

data_refresh_now() {
  install -d -m 755 "$ZB_DATA/data"
  python3 "$ZB_HOME/tools/update_types.py" --out "$ZB_DATA/data/types.json"
}

# Copy the project (this clone) to /opt/zenithboard so the services do not depend on where it was cloned.
deploy_files() {
  local src; src="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
  if [ "$src" != "$ZB_HOME" ]; then
    install -d -m 755 "$ZB_HOME"
    # ACARS left ZenithBoard in 0.30.0 and its files are no longer shipped. A Pi still running it keeps the
    # ingester (acars/) and acarsdec's launcher (bin/run-acarsdec) its services start, until `acars remove`:
    # an update never stops a service its owner kept (0.30.1)
    local keep=""
    if [ -f "${ZB_UNIT_DIR}"/zenithboard-acars-ingest.service ] || [ -f "${ZB_UNIT_DIR}"/zenithboard-acarsdec.service ]; then
      keep=$(mktemp -d)
      [ -d "$ZB_HOME/acars" ] && cp -a "$ZB_HOME/acars" "$keep/"
      [ -f "$ZB_HOME/bin/run-acarsdec" ] && cp -a "$ZB_HOME/bin/run-acarsdec" "$keep/"
    fi
    rm -rf "${ZB_HOME:?}/flightinfo" "${ZB_HOME:?}/acars" "${ZB_HOME:?}/lib" "${ZB_HOME:?}/bin" "${ZB_HOME:?}/systemd" "${ZB_HOME:?}/tools"
    # the audit of 22-23 October 2026: an interrupted copy (a full card) left /opt/zenithboard without its files and
    # nothing said so
    cp -r "$src/flightinfo" "$src/lib" "$src/bin" "$src/systemd" "$src/tools" "$src/install.sh" "$src/LICENSE" "$ZB_HOME/" || {
      err "Copying ZenithBoard's files from $src to $ZB_HOME failed (a full card? zenithboard health says): ZenithBoard is incomplete there."
      err "Once the cause is fixed:  sudo bash $src/install.sh --deploy"
      return 1; }
    if [ -n "$keep" ]; then
      [ -d "$keep/acars" ] && cp -a "$keep/acars" "$ZB_HOME/"
      [ -f "$keep/run-acarsdec" ] && cp -a "$keep/run-acarsdec" "$ZB_HOME/bin/"
      rm -rf "$keep"
    fi
    printf '%s\n' "$src" > "$ZB_HOME/.source"      # where to `git pull` from when updating
  fi
  chmod +x "$ZB_HOME/install.sh" "$ZB_HOME"/bin/*
  ln -sf "$ZB_HOME/bin/zenithboard" "$ZB_BIN_DIR/zenithboard"
  # 0.99.11 (review B3): every install and update puts the data folder's owners right (root's, the service's own
  # subfolders), the wall installed or not: a Pi that feeds only can have stats/ and the trust folder too
  [ ! -d "$ZB_DATA" ] || ensure_zb_user
}

install_flightinfo() {
  log "Installing FlightInfo"
  apt_install python3 || return 1
  ensure_zb_user; deploy_files
  install -m 644 "$ZB_HOME/systemd/zenithboard-flightinfo.service" "${ZB_UNIT_DIR}"/
  systemctl daemon-reload
  systemctl enable zenithboard-flightinfo; systemctl restart zenithboard-flightinfo
  data_refresh_apply
  [ -f "$ZB_DATA/data/types.json" ] || [ "$(cfg_get AUTO_DATA_REFRESH 1)" != 1 ] || data_refresh_now || warn "Aircraft model list not downloaded (no internet?). The wall works without it; retry: sudo zenithboard data update"
  echo "    Open on your tablet:  http://$(local_ip):$(cfg_get PORT 8080)/"
}

remove_flightinfo() {
  log "Removing FlightInfo"
  systemctl disable --now zenithboard-flightinfo 2>/dev/null || true
  systemctl disable --now zenithboard-data-refresh.timer 2>/dev/null || true
  rm -f "${ZB_UNIT_DIR}"/zenithboard-flightinfo.service "${ZB_UNIT_DIR}"/zenithboard-data-refresh.service "${ZB_UNIT_DIR}"/zenithboard-data-refresh.timer
  systemctl daemon-reload
}

# 0.99.22 (review of 0.99.8): `photos on|off` and `routes on|off` restarted the wall, so every tablet reloaded with
# the new setting; the menu's two switches only wrote it, and an open tablet kept its old one until it was reloaded
# by hand. The command and the menu now both come here.
wall_photos_set() {   # wall_photos_set 1|0
  cfg_set SHOW_PHOTOS "$1"; restart_flightinfo
  if [ "$1" = 1 ]; then echo "Aircraft photos are ON. The wall reloads by itself within a few seconds."
  else echo "Aircraft photos are OFF: the animated sky scene is shown instead."; fi
}
# 1.1: the airline of a callsign that has no route (business and charter flights, an airline's second certificate):
# its three letters are asked of adsbdb.com, once, and the name kept in memory. Off by default.
wall_airlines_set() {   # wall_airlines_set 1|0
  cfg_set AIRLINE_LOOKUP "$1"; restart_flightinfo
  if [ "$1" = 1 ]; then echo "Airline names by callsign are ON: the three letters of a callsign without a known airline are looked up on adsbdb.com. The wall reloads by itself."
  else echo "Airline names by callsign are OFF: no three-letter code is sent to the internet for a name."; fi
}
# 1.3 (the owner's post of FIN9RL, 14 December 2026, a charter neither adsbdb nor hexdb knew): a third opinion on routes,
# the files Virtual Radar Server's users keep on GitHub (CC0), asked when the first two have nothing this flight can be
# on. Since 1.4.5 (LY841, Tel Aviv -> Liège -> New York shown Tel Aviv -> New York) also for a stop between the two
# ends adsbdb or hexdb give. Off by default.
wall_route_vrs_set() {   # wall_route_vrs_set 1|0
  cfg_set ROUTE_VRS "$1"; restart_flightinfo
  if [ "$1" = 1 ]; then echo "Third opinion on routes (Virtual Radar Server's files) is ON: the callsign's airline file is read from GitHub when adsbdb and hexdb have no route this flight can be on, and for a stop between the two airports they give (the leg being flown is shown). The wall reloads by itself."
  else echo "Third opinion on routes is OFF: routes come from adsbdb and hexdb alone."; fi
}
# 1.2 (asked by the owner, 26 October 2026): the wall says an emergency squawk (7500, 7600, 7700) heard anywhere in the
# antenna's range, for thirty seconds. The default of every screen; a tablet's gear can choose its own. Off by default.
wall_squawk_banner_set() {   # wall_squawk_banner_set 1|0
  cfg_set SQUAWK_BANNER "$1"; restart_flightinfo
  if [ "$1" = 1 ]; then echo "Emergency squawk banner: ON. When 7500, 7600 or 7700 is heard anywhere in range, the wall shows the code, what it means and the callsign for 30 seconds. See it now: open the wall with  ?squawk_test=7700  at the end of its address. The wall reloads by itself."
  else echo "Emergency squawk banner: OFF. A tablet that turned it on in its own gear panel keeps it."; fi
}
wall_routes_set() {   # wall_routes_set 1|0
  cfg_set SHOW_ROUTES "$1"; restart_flightinfo
  if [ "$1" = 1 ]; then echo "Flight routes are ON (origin and destination, looked up by callsign). The wall reloads by itself."
  else echo "Flight routes are OFF: no callsign is sent to the internet."; fi
}

change_radius() {
  local r; r=$(pick_radius) || return 0
  [ -n "$r" ] && cfg_set RADIUS "$r" && restart_flightinfo
}
