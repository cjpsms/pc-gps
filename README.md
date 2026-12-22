# pc-gps

Gives a Linux PC or laptop without a GPS receiver a real location, from the Wi-Fi networks around it.

It listens for nearby access points every 5 minutes, looks them up, and hands the result to
[geoclue](https://gitlab.freedesktop.org/geoclue/geoclue) as if a GPS receiver were connected. Programs that
ask geoclue for a location then get it without any changes.

One Python file, standard library only.

## Install

Needs Linux, Python 3, systemd, geoclue and a Wi-Fi card. You do not have to be connected to Wi-Fi, but the lookup needs internet.

```bash
git clone https://github.com/cjpsms/pc-gps
cd pc-gps
sudo ./install.sh
```

To remove it, run `sudo ./uninstall.sh`.

## Use

Once installed there is nothing to do. To see what other programs see, run geoclue's demo app (this is the path on Arch):

```bash
/usr/lib/geoclue-2.0/demos/where-am-i
```

To look up the position once, without the service:

```bash
sudo pc-gps now
sudo pc-gps now --json
```

Without `sudo` it can only use the last scan, which often holds too few networks.

To change how often it checks, edit `--interval` (seconds) in `/etc/systemd/system/pc-gps.service`, then run
`sudo systemctl daemon-reload` and `sudo systemctl restart pc-gps`. After waking from suspend it checks right away.

## How it works

1. Asks the kernel for a Wi-Fi scan over nl80211, so it works with iwd, wpa_supplicant and NetworkManager.
2. Looks up the access points with Apple's location service, then BeaconDB if that fails.
3. Keeps the largest group of access points that agree on a place (at least 2, within 300 m) and averages them by signal strength.
4. Sends a GPS sentence (NMEA GGA) to geoclue through `/run/pc-gps/nmea.sock`.
5. Answers geoclue's IP lookups on `127.0.0.1:4050` with the same position rounded to about 1 km. Programs that ask for
   a rough location would otherwise get an IP-based guess, which can be hundreds of kilometres off.

A position older than three checks is no longer handed out.

## Privacy

- The hardware addresses (BSSIDs) of nearby access points are sent to Apple. If Apple has no answer they go to BeaconDB,
  together with signal strength and frequency. Network names are never sent.
- Hidden networks, networks ending in `_nomap` and most phone hotspots are left out.
- Only the latest position is kept, in memory. There is no history, and coordinates are not written to the log.
- To avoid Apple, add `--services beacondb` to the `ExecStart` line of the service. BeaconDB has far less coverage in some countries.

## Limits

- The Apple service is unofficial and undocumented. It can change or stop at any time.
- It does not work where no known Wi-Fi is in range, and it is not for navigation.
- geoclue reports accuracy in fixed steps, so you will see 50, 100 or 300 m.
- Programs that do not use geoclue are not affected.

## Similar projects

- [wifilocate](https://github.com/heyncth/wifilocate): Python library for the same Apple lookup, with scanning on Windows.
- [locrust](https://github.com/drakeerv/locrust): a replacement for geoclue with Wi-Fi and Bluetooth scanning.

## Tests

```bash
python3 test_pc_gps.py
```

## License

MIT
