"""Maps in Chat, without going online: the internet is made up."""
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
from harness import extras, maps
from harness.files import CommandError

TILE = "https://tiles.openfreemap.org/planet/20260101/3/1/2.pbf"


def photon(name, lat, lon):
    return {"features": [{"properties": {"name": name, "city": "Town", "country": "Land"}, "geometry": {"coordinates": [lon, lat]}}]}


class MapTests(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        self.asked, self.online = [], True
        for patch in (mock.patch.object(config, "DATA_DIR", Path(box.name)), mock.patch.object(maps, "_get", self.get), mock.patch.object(maps, "_seen", {}), mock.patch.object(maps.time, "sleep")):
            patch.start()
            self.addCleanup(patch.stop)

    def get(self, address, _seconds=20):
        self.asked.append(address)
        if not self.online:
            raise CommandError("The map service cannot be reached")
        if "photon" in address:
            if "Broken" in address:
                raise CommandError("The map service answered with error 500.")
            return json.dumps(photon("Bath", -32.9, 151.7) if "Bath" in address else {"features": []}).encode(), "json"
        if "nominatim" in address:
            return json.dumps([{"lat": "1.5", "lon": "2.5", "name": "Other", "display_name": "Other, Land", "boundingbox": ["1", "2", "2", "3"]}] if "Nowhere" not in address else []).encode(), "json"
        return b"tile\nwith lines", "application/x-protobuf"

    def test_only_pieces_of_the_map(self):
        for bad in ("https://example.com/x", "http://tiles.openfreemap.org/x", "https://tiles.openfreemap.org.evil.example/x", "https://tiles.openfreemap.org/../x", "file:///c:/x", "", None, TILE + "x" * 400):
            with self.subTest(bad=bad), self.assertRaises(CommandError):
                maps.piece(bad)
        self.assertEqual(self.asked, [])

    def test_a_piece_is_kept_and_works_offline(self):
        first = maps.piece(TILE)
        self.assertEqual((first, maps.piece(TILE), len(self.asked)), ((b"tile\nwith lines", "application/x-protobuf"), first, 1))
        file, = (config.DATA_DIR / "maps").iterdir()
        old = time.time() - 90 * 86400
        os.utime(file, (old, old))
        self.online = False
        self.assertEqual(maps.piece(TILE), first)                # too old, but better than nothing
        with self.assertRaises(CommandError):
            maps.piece(TILE + "?new")

    def test_the_oldest_pieces_go_first(self):
        for n in range(3):
            maps.piece(f"{TILE}?{n}")
        files = sorted((config.DATA_DIR / "maps").iterdir())
        for n, file in enumerate(files):
            os.utime(file, (n + 1, n + 1))
        with mock.patch.object(maps, "KEPT_MB", 2.5 * files[0].stat().st_size / 2**20):
            maps.tidy()
        self.assertEqual(sorted((config.DATA_DIR / "maps").iterdir()), files[1:])

    def test_places(self):
        bath, other, broken, nowhere, point, wrong = maps.find(["Bath, Town", "Other", "Broken", "Nowhere", "-32.95, 151.75", "95, 10"])
        self.assertEqual((bath["lat"], bath["lon"], bath["address"]), (-32.9, 151.7, "Town, Land"))
        self.assertEqual((other["found"], broken["lat"], nowhere, wrong), ("Other", 1.5, None, None))
        self.assertEqual((point["lat"], point["lon"]), (-32.95, 151.75))
        asked = len(self.asked)
        maps.find(["bath, town"])
        self.assertEqual(len(self.asked), asked)                 # known already

    def test_no_connection_is_said(self):
        self.online = False
        with self.assertRaises(CommandError):
            maps.find(["Bath", "Other"])
        for bad in ([], "Bath", ["x"] * 26):
            with self.assertRaises(CommandError):
                maps.find(bad)

    def test_the_model_is_told_and_never_in_private(self):
        self.assertIn("```map", extras.teach(["maps"]))
        self.assertIn("maps", extras.NOT_PRIVATE)
        self.assertNotIn("maps", [c["key"] for c in extras.choices(private=True)])


if __name__ == "__main__":
    unittest.main()
