-- An event changes the interval starting at its own timestamp. Collapse
-- simultaneous departures and arrivals before applying the running sum.
CREATE TEMP VIEW inventory AS
WITH events(dock,minute,delta) AS (
    SELECT id, 0, 0 FROM docks
    UNION ALL SELECT src, depart, -1 FROM rides
    UNION ALL SELECT dst, arrive, 1 FROM rides
), batch AS (
    SELECT dock, minute, SUM(delta) AS change
    FROM events
    GROUP BY dock,minute
), movement AS (
    SELECT dock, minute AS begin_min,
           LEAD(minute,1,stop) OVER seq AS end_min,
           SUM(change) OVER seq AS net
    FROM batch CROSS JOIN observation
    WINDOW seq AS (PARTITION BY dock ORDER BY minute)
)
SELECT dock, begin_min, end_min, net, opening+net AS bikes, capacity
FROM movement JOIN docks ON dock=id;

-- Group consecutive intervals even when the magnitude changes.
CREATE TEMP VIEW incidents AS
WITH classified AS (
    SELECT *,
        CASE WHEN bikes<0 THEN 'short'
             WHEN bikes>capacity THEN 'overflow'
             ELSE 'ok' END AS state
    FROM inventory
), edges AS (
    SELECT *, state<>LAG(state,1,'ok') OVER seq AS changed
    FROM classified
    WINDOW seq AS (PARTITION BY dock ORDER BY begin_min)
), islands AS (
    SELECT *, SUM(changed) OVER (PARTITION BY dock ORDER BY begin_min) AS run
    FROM edges
)
SELECT dock, state, MIN(begin_min) AS start, MAX(end_min) AS stop,
       MAX(MAX(-bikes,bikes-capacity)) AS peak,
       SUM((end_min-begin_min)*MAX(-bikes,bikes-capacity)) AS bike_minutes
FROM islands
WHERE state<>'ok'
GROUP BY dock,state,run;

-- The inventory curve is opening + net(t). Intersect the interval of
-- admissible opening counts across all recorded instants.
CREATE TEMP VIEW envelopes AS
SELECT dock, opening, i.capacity,
       -MIN(net) AS low, i.capacity-MAX(net) AS high,
       MAX(net)-MIN(net) AS minimum_capacity,
       SUM(CASE WHEN bikes=0 THEN end_min-begin_min ELSE 0 END) AS empty_minutes,
       SUM(CASE WHEN bikes=i.capacity THEN end_min-begin_min ELSE 0 END) AS full_minutes
FROM inventory AS i JOIN docks ON dock=id
GROUP BY dock,opening,i.capacity;
