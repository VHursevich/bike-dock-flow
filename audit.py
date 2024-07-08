"""Audit dock inventory over [0, stop) and try another opening allocation."""

import argparse
import csv
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from inventory import load, report


def explain(data):
    for event in data["incidents"]:
        print(
            f"{event['dock']} {event['state']} [{event['start']}, {event['stop']})  "
            f"peak {event['peak']}  exposure {event['bike_minutes']} bike-min"
        )
    if not data["incidents"]:
        print("All balances fit.")
    print()
    plan = data["plan"]
    for row in data["stations"]:
        print(
            f"{row['dock']}  open {row['opening']}  feasible [{row['low']}, {row['high']}]  "
            f"empty {row['empty_minutes']} min  full {row['full_minutes']} min"
        )
    print()
    if plan["status"] == "feasible":
        print(f"Relocate {plan['moves']} bikes before opening.")
        for row in data["stations"]:
            name = row["dock"]
            target = plan["opening"][name]
            if target != row["opening"]:
                print(f"  {name}  {row['opening']} -> {target}")
    elif plan["status"] == "capacity":
        for name, n in plan["extra_slots"].items():
            print(f"{name} minimum capacity increase   +{n}")
    elif plan["status"] == "too few bikes":
        print(f"At least {plan['missing']} additional bikes required.")
    else:
        print(f"At least {plan['excess']} bikes must start outside these docks.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stations", type=Path)
    parser.add_argument("rides", type=Path)
    parser.add_argument(
        "--stop", type=int, required=True, help="end of recording, in minutes"
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="emit all metrics and the proposed allocation",
    )
    args = parser.parse_args()
    try:
        with closing(sqlite3.connect(":memory:")) as db:
            load(db, args.stations, args.rides, args.stop)
            data = report(db)
    except (OSError, csv.Error, ValueError, sqlite3.Error) as err:
        parser.error(str(err))
    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
    else:
        explain(data)


if __name__ == "__main__":
    main()
