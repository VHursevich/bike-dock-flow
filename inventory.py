"""Reconstruct station inventories in SQLite. Input time is in whole minutes."""

import csv
import sqlite3
from pathlib import Path

HERE = Path(__file__).parent


def read_csv(path, columns, integer_fields):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        if next(reader, None) != columns:
            raise ValueError(f"{path.name} requires {','.join(columns)}")
        for row in reader:
            if len(row) != len(columns):
                raise ValueError(
                    f"{path.name} line {reader.line_num} has a wrong column count"
                )
            for i, field in enumerate(row):
                if i in integer_fields:
                    if not field.isascii() or not field.isdigit() or len(field) > 9:
                        raise ValueError(
                            f"bad {columns[i]} at {path.name} line {reader.line_num}"
                        )
                    row[i] = int(field)
                elif not field.strip() or not field.isprintable():
                    raise ValueError(
                        f"bad identifier at {path.name} line {reader.line_num}"
                    )
            yield row


def build(db, stations, rides, stop):
    db.row_factory = sqlite3.Row
    db.executescript((HERE / "schema.sql").read_text())
    with db:
        db.executemany("INSERT INTO docks VALUES (?,?,?)", stations)
        db.executemany("INSERT INTO rides VALUES (?,?,?,?,?)", rides)
        if not db.execute("SELECT 1 FROM docks LIMIT 1").fetchone():
            raise ValueError("no stations supplied")
        if not 1 <= stop <= 10**9:
            raise ValueError("stop must be between 1 and 1000000000")
        if db.execute(
            "SELECT 1 FROM rides WHERE arrive>=? LIMIT 1", (stop,)
        ).fetchone():
            raise ValueError("stop must be later than all recorded events")
        db.execute("INSERT INTO observation VALUES (1,?)", (stop,))
    db.executescript((HERE / "intervals.sql").read_text())


def load(db, stations, rides, stop):
    build(
        db,
        read_csv(stations, ["id", "opening", "capacity"], {1, 2}),
        read_csv(rides, ["ticket", "src", "dst", "depart", "arrive"], {3, 4}),
        stop,
    )


def opening_plan(rows):
    """Minimize the number of relocated bikes, ignoring travel distance."""
    gaps = {r["dock"]: r["low"] - r["high"] for r in rows if r["low"] > r["high"]}
    if gaps:
        return {"status": "capacity", "extra_slots": gaps}
    inventory = sum(r["opening"] for r in rows)
    minimum = sum(r["low"] for r in rows)
    maximum = sum(r["high"] for r in rows)
    if inventory < minimum:
        return {"status": "too few bikes", "missing": minimum - inventory}
    if inventory > maximum:
        return {"status": "too many bikes", "excess": inventory - maximum}

    # Clamp to each local interval. The remaining discrepancy has one sign,
    # so we can distribute it without undoing any forced correction.
    target = {r["dock"]: min(max(r["opening"], r["low"]), r["high"]) for r in rows}
    remainder = inventory - sum(target.values())
    for r in rows:
        key = r["dock"]
        adjustment = (
            min(remainder, r["high"] - target[key])
            if remainder > 0
            else max(remainder, r["low"] - target[key])
        )
        target[key] += adjustment
        remainder -= adjustment
    if remainder:
        raise RuntimeError("unbalanced correction")
    moved = sum(max(target[r["dock"]] - r["opening"], 0) for r in rows)
    return {"status": "feasible", "opening": target, "moves": moved}


def report(db):
    intervals = [
        dict(row) for row in db.execute("SELECT * FROM envelopes ORDER BY dock")
    ]
    incidents = [
        dict(row) for row in db.execute("SELECT * FROM incidents ORDER BY start,dock")
    ]
    plan = opening_plan(intervals)
    if plan["status"] == "feasible":
        # Re-evaluate the exact SQL used for the original report, then roll back.
        db.execute("SAVEPOINT replay")
        try:
            db.executemany(
                "UPDATE docks SET opening=? WHERE id=?",
                [(n, d) for d, n in plan["opening"].items()],
            )
            if db.execute("SELECT 1 FROM incidents LIMIT 1").fetchone():
                raise RuntimeError("suggestion failed the event replay")
        finally:
            db.execute("ROLLBACK TO replay")
            db.execute("RELEASE replay")
    return {"stations": intervals, "incidents": incidents, "plan": plan}
