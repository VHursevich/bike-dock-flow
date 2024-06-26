CREATE TABLE docks(id TEXT PRIMARY KEY,opening INTEGER,capacity INTEGER);
CREATE TABLE rides(src TEXT,dst TEXT,depart INT,arrive INT CHECK(arrive>=depart));
INSERT INTO docks VALUES('north',2,3),('east',1,2);
INSERT INTO rides VALUES ('north','east',1,2),('north','east',3,4),
 ('east','north',4,8),('north','east',6,7);
