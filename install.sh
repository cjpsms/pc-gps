#!/bin/sh
set -e
cd "$(dirname "$0")"
[ "$(id -u)" = 0 ] || { echo "run with sudo" >&2; exit 1; }
getent group geoclue >/dev/null || { echo "geoclue is not installed" >&2; exit 1; }
install -Dm755 pc-gps /usr/local/bin/pc-gps
install -Dm644 pc-gps.service /etc/systemd/system/pc-gps.service
install -Dm644 geoclue.conf /etc/geoclue/conf.d/90-pc-gps.conf
systemctl daemon-reload
systemctl enable pc-gps.service
systemctl restart pc-gps.service
systemctl try-restart geoclue.service
