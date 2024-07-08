import json
import random
import sqlite3
import subprocess
import sys
import unittest
from contextlib import closing
from itertools import groupby, product
from pathlib import Path

from inventory import build, load, report


def replay(stations, trips, stop):
    bounds = {}
    episodes = []
    for name, count, capacity in stations:
        trace = [
            sum(
                (dst == name and b <= t) - (src == name and a <= t)
                for _, src, dst, a, b in trips
            )
            for t in range(stop)
        ]
        bounds[name] = (-min(trace), capacity - max(trace))

        def signed(delta, count=count, capacity=capacity):
            value = count + delta
            return value if value < 0 else max(0, value - capacity)

        minute = 0
        for sign, group in groupby(map(signed, trace), key=lambda d: (d > 0) - (d < 0)):
            values = list(map(abs, group))
            end = minute + len(values)
            if sign:
                episodes.append(
                    (
                        name,
                        "short" if sign < 0 else "overflow",
                        minute,
                        end,
                        max(values),
                        sum(values),
                    )
                )
            minute = end
    return bounds, sorted(episodes)


def fewest_moves(stations, bounds):
    counts = [n for _, n, _ in stations]
    possible = [range(bounds[key][0], bounds[key][1] + 1) for key, _, _ in stations]
    return min(
        (
            sum(max(0, a - b) for a, b in zip(counts, opening))
            for opening in product(*possible)
            if sum(opening) == sum(counts)
        ),
        default=None,
    )


class Inventory(unittest.TestCase):
    def test_exhaustive_opening_and_per_minute_replay(self):
        rng = random.Random(310)
        for _ in range(160):
            stop = 12
            stations = [
                (key, rng.randint(0, cap), cap)
                for key, cap in zip("abc", rng.choices(range(1, 6), k=3))
            ]
            rides = []
            for j in range(rng.randrange(12)):
                start, finish = sorted(rng.choices(range(1, stop), k=2))
                rides.append(
                    (str(j), rng.choice("abc"), rng.choice("abc"), start, finish)
                )
            intervals, events = replay(stations, rides, stop)
            with closing(sqlite3.connect(":memory:")) as db:
                build(db, stations, rides, stop)
                data = report(db)
                self.assertEqual(
                    intervals,
                    {r["dock"]: (r["low"], r["high"]) for r in data["stations"]},
                )
                self.assertEqual(
                    events, sorted(tuple(row.values()) for row in data["incidents"])
                )
                self.assertEqual(
                    fewest_moves(stations, intervals), data["plan"].get("moves")
                )

    def test_replay_does_not_change_opening(self):
        with closing(sqlite3.connect(":memory:")) as db:
            load(db, Path("recordings/stations.csv"), Path("recordings/rides.csv"), 30)
            first = report(db)
            self.assertEqual(first["plan"]["moves"], 2)
            self.assertEqual(report(db), first)
            self.assertEqual(first["incidents"][0]["bike_minutes"], 18)
            self.assertEqual(first["stations"][2]["full_minutes"], 0)

    def test_bad_trip(self):
        for row, error in [
            (("a", "z", "m", 1, 2), sqlite3.IntegrityError),
            (("a", "m", "m", 3, 2), sqlite3.IntegrityError),
            (("a", "m", "m", 1, 4), ValueError),
        ]:
            with closing(sqlite3.connect(":memory:")) as db, self.assertRaises(error):
                build(db, [("m", 2, 3)], [row], 4)

    def test_json(self):
        run = subprocess.run(
            [
                sys.executable,
                "audit.py",
                "recordings/stations.csv",
                "recordings/surge.csv",
                "--stop",
                "30",
                "--json",
            ],
            text=True,
            capture_output=True,
            check=True,
        )
        self.assertEqual(
            json.loads(run.stdout)["plan"]["extra_slots"], {"Canal": 1, "Museum": 1}
        )
