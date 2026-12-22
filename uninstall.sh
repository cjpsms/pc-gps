#!/bin/sh
set -e
[ "$(id -u)" = 0 ] || { echo "run with sudo" >&2; exit 1; }
systemctl disable --now pc-gps.service || true
rm -f /usr/local/bin/pc-gps /etc/systemd/system/pc-gps.service /etc/geoclue/conf.d/90-pc-gps.conf
systemctl daemon-reload
systemctl try-restart geoclue.service
