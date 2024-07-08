PRAGMA foreign_keys=ON;
CREATE TABLE docks (
    id TEXT PRIMARY KEY NOT NULL,
    opening INTEGER NOT NULL CHECK (opening BETWEEN 0 AND capacity),
    capacity INTEGER NOT NULL CHECK (capacity > 0)
);

CREATE TABLE rides (
    ticket TEXT PRIMARY KEY NOT NULL,
    src TEXT NOT NULL REFERENCES docks(id),
    dst TEXT NOT NULL REFERENCES docks(id),
    depart INTEGER NOT NULL CHECK (depart > 0),
    arrive INTEGER NOT NULL CHECK (arrive >= depart)
);

CREATE TABLE observation (
    singleton INTEGER PRIMARY KEY CHECK (singleton=1),
    stop INTEGER NOT NULL CHECK (stop > 0)
);
