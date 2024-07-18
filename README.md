# Where did the bikes go?

At minute 3 somebody checks out a bike from an empty dock. Two minutes later a second rider does the same. Were two returns missing, or was the opening count wrong?

```sh
python3 audit.py recordings/stations.csv recordings/rides.csv --stop 30
```

The sample contains two impossible intervals. An interval includes its start and excludes its end.

| Dock | Interval | Problem | Peak | Bike-minutes |
| --- | --- | --- | ---: | ---: |
| Museum | [3, 16) | missing bikes | 2 | 18 |
| Canal | [8, 13) | missing slots | 1 | 5 |

The Museum deficit is one bike for two minutes, two bikes for five minutes and one bike for another six minutes. Recording each bad event separately would miss how long the shortages persisted.

Starting Museum with three bikes and Canal with one fixes the entire log while preserving fleet size. The tool checks this suggestion by replaying the SQL views under a savepoint, then restores the original counts. The log alone cannot prove that the proposed opening inventory actually occurred.

## When moving bikes cannot fix the log

```sh
python3 audit.py recordings/stations.csv recordings/surge.csv --stop 30 --json
```

Five rides leave Museum before any bike returns. The dock has only four slots. Each of Museum and Canal needs at least one additional slot to make the movements locally feasible. Other logs can fail because the fleet has too few or too many bikes even when every individual dock has room.

## Recording conventions

- Provide UTF-8 CSV files with the same headers as [stations](recordings/stations.csv) and [rides](recordings/rides.csv). Use unique station identifiers and unique trip tickets. Both endpoints must exist.
- Opening counts at minute 0 must be within capacity. Use positive whole minutes with departure ≤ arrival. The exclusive stop must be later than the final event.
- Simultaneous events are batched. At Library in minute 20 a return and a pickup cancel. An empty or full dock is allowed. Only negative stock and over-capacity stock count as incidents.
- The report assumes the recording starts with no bikes in transit. It models recorded rides only, with constant dock capacities.

[The SQL views](intervals.sql) compute net movement, construct time intervals with `LEAD` and merge adjacent violations with a change counter. Empty and full minutes exclude time outside the valid range. A dock with no rides still contributes the whole observation window.

If cumulative net movement is M(t), a legal opening lies in **[−min M, capacity − max M]**. [The allocation step](inventory.py) clamps every opening to that interval, then distributes any imbalance in station order. The larger of total forced increases and decreases is a lower bound on relocations. The second pass moves in only one direction and attains that bound. It ignores travel distance.

Python 3.10+ and SQLite 3.25+ are sufficient. Run `python3 -m unittest -v` for 160 generated recordings checked minute by minute against an independent simulator and all feasible starting allocations. `python3 check.py` runs the original [one-query example](balance.sql) and compares it with [the expected rows](expected.tsv).
