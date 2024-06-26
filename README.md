# Where did the bikes go?

The fixture starts the north dock with two bikes. Departures eventually push the balance below zero, suggesting an unrecorded arrival or an incorrect opening count.

`balance.sql` reports only impossible balances. It groups changes at the same instant before computing a running total, so a simultaneous swap cannot create a transient overflow. A timestamp of zero represents opening inventory. Trip timestamps must be positive.

Use Python 3 with SQLite window functions to run `python3 check.py`. Output fields are dock, time, inferred count and violation.
