import importlib.machinery
import importlib.util
import json
import os
import socket
import struct
import tempfile
import time
import unittest
import urllib.error

loader = importlib.machinery.SourceFileLoader("pc_gps", os.path.join(os.path.dirname(os.path.abspath(__file__)), "pc-gps"))
spec = importlib.util.spec_from_loader("pc_gps", loader)
g = importlib.util.module_from_spec(spec)
loader.exec_module(g)


def signed(number, value):
    return g.field_int(number, value & (1 << 64) - 1)


def bss(mac, ssid, age=0):
    return {1: bytes.fromhex(mac.replace(":", "")), 2: struct.pack("I", 2412),
            6: bytes([0, len(ssid)]) + ssid, 7: struct.pack("i", -5000), 10: struct.pack("I", age)}


class Tests(unittest.TestCase):
    def test_gga(self):
        line = g.gga(-33.5, 151.25, 30, 0).decode()
        self.assertTrue(line.startswith("$GPGGA,000000.00,3330.0000,S,15115.0000,E,1,04,8.0,"))
        self.assertTrue(line.endswith("\r\n"))
        body, checksum = line[1:].strip().split("*")
        total = 0
        for char in body:
            total ^= ord(char)
        self.assertEqual(int(checksum, 16), total)
        self.assertEqual(len(body.split(",")), 15)

    def test_gga_rounds_up_to_next_degree(self):
        self.assertIn(",1100.0000,N,", g.gga(10.9999999999, 0, 30, 0).decode())

    def test_apple_request_length(self):
        packet = g.apple_request(["00:00:5e:00:53:01"])
        at = packet.index(b"8.1.12B411") + 10
        self.assertEqual(struct.unpack_from(">II", packet, at), (1, len(packet) - at - 8))

    def test_apple_reply(self):
        def item(mac, lat, lon):
            return g.field_bytes(2, g.field_bytes(1, mac) + g.field_bytes(2, signed(1, lat) + signed(2, lon) + signed(3, 25)))
        data = b"\0" * 10 + item(b"0:0:5e:0:53:1", -3350000000, 15125000000) + item(b"0:0:5e:0:53:2", -18000000000, -18000000000)
        self.assertEqual(g.apple_reply(data), {"00:00:5e:00:53:01": (-33.5, 151.25, 25)})

    def test_combine_drops_far_point(self):
        lat, lon, _ = g.combine([(-40, 60.0, 5.0, 30), (-50, 10.0, 10.0, 20), (-50, 10.0002, 10.0, 20)])
        self.assertAlmostEqual(lat, 10.0001, 6)
        self.assertAlmostEqual(lon, 10.0, 6)

    def test_combine_needs_two(self):
        for points in ([], [(-40, 1, 1, 30)], [(-40, 1, 1, 30), (-40, 2, 2, 30)]):
            with self.assertRaises(g.LookupFailed):
                g.combine(points)

    def test_networks_left_out(self):
        self.assertEqual(g.read_bss(bss("00:00:5e:00:53:01", b"cafe")), ("00:00:5e:00:53:01", -50, 2412))
        self.assertIsNone(g.read_bss(bss("00:00:5e:00:53:01", b"cafe_nomap")))
        self.assertIsNone(g.read_bss(bss("00:00:5e:00:53:01", b"")))
        self.assertIsNone(g.read_bss(bss("02:00:5e:00:53:01", b"phone")))
        self.assertIsNone(g.read_bss(bss("00:00:5e:00:53:01", b"cafe", 60_000)))

    def test_falls_back_and_reports(self):
        def fail(_):
            raise OSError("offline")
        scan, services = g.scan, dict(g.SERVICES)
        try:
            g.scan = lambda _: ({"a": (-50, 1), "b": (-50, 1)}, True)
            g.SERVICES.update(apple=fail, beacondb=lambda _: (1, 2, 3))
            self.assertEqual(g.locate(0, ["apple", "beacondb"])[3], "beacondb")
            g.SERVICES["beacondb"] = fail
            with self.assertRaisesRegex(g.LookupFailed, "apple: offline; beacondb: offline"):
                g.locate(0, ["apple", "beacondb"])
        finally:
            g.scan = scan
            g.SERVICES.update(services)

    def test_server(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "s")
            server = g.Server(path, 1)

            def connect():
                client = socket.socket(socket.AF_UNIX)
                client.settimeout(0.5)
                client.connect(path)
                return client
            first = connect()
            time.sleep(0.1)
            server.publish(-33.512345, 151.256789, 30)
            line = first.recv(99)
            self.assertIn(b"3330.7407,S", line)
            time.sleep(0.05)  # Sentences carry hundredths of a second.
            late = connect()
            again = late.recv(99)
            self.assertIn(b"3330.7407,S", again)
            self.assertNotEqual(again, line)
            web = g.serve_coarse(server, 0)
            url = f"http://127.0.0.1:{web.server_port}/v1/geolocate"
            reply = json.loads(g.post(url, b"{}", "application/json"))
            self.assertEqual(reply, {"location": {"lat": -33.51, "lng": 151.26}, "accuracy": 1000})
            with self.assertRaises(urllib.error.HTTPError):
                g.post(url.replace("127.0.0.1", "localhost"), b"{}", "application/json")
            late.close()
            server.drop_closed()
            self.assertEqual(len(server.clients), 1)
            time.sleep(1.1)
            stale = connect()
            with self.assertRaises(TimeoutError):
                stale.recv(99)
            with self.assertRaises(urllib.error.HTTPError):
                g.post(url, b"{}", "application/json")
            web.shutdown()
            web.server_close()
            first.close()
            stale.close()
            server.sock.close()


if __name__ == "__main__":
    unittest.main()
