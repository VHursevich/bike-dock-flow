WITH changes(dock,t,delta) AS (
 SELECT id,0,opening FROM docks
 UNION ALL SELECT src,depart,-1 FROM rides
 UNION ALL SELECT dst,arrive,1 FROM rides
), balance AS (
 SELECT dock,t,sum(sum(delta)) OVER (PARTITION BY dock ORDER BY t) AS bikes
 FROM changes GROUP BY dock,t
)
SELECT dock,t,bikes,CASE WHEN bikes<0 THEN 'short' ELSE 'full' END
FROM balance JOIN docks ON dock=id
WHERE bikes NOT BETWEEN 0 AND capacity ORDER BY t,dock;
