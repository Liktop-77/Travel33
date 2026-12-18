CREATE TABLE IF NOT EXISTS trips(id INTEGER PRIMARY KEY, title TEXT NOT NULL, place TEXT NOT NULL, start TEXT NOT NULL, end TEXT NOT NULL CHECK(end>=start), cap INTEGER NOT NULL CHECK(cap>=0), sample TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS categories(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL);
INSERT OR IGNORE INTO categories VALUES(1,'Транспорт'),(2,'Жильё'),(3,'Питание'),(4,'Досуг'),(5,'Прочее');
CREATE TABLE IF NOT EXISTS plan(id INTEGER PRIMARY KEY, trip INTEGER NOT NULL REFERENCES trips ON DELETE CASCADE, category INTEGER NOT NULL REFERENCES categories, amount INTEGER NOT NULL CHECK(amount>=0));
CREATE TABLE IF NOT EXISTS expenses(id INTEGER PRIMARY KEY, trip INTEGER NOT NULL REFERENCES trips ON DELETE CASCADE, day TEXT NOT NULL, category INTEGER NOT NULL REFERENCES categories, amount INTEGER NOT NULL CHECK(amount>0), comment TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS route(id INTEGER PRIMARY KEY, trip INTEGER NOT NULL REFERENCES trips ON DELETE CASCADE, day TEXT NOT NULL, place TEXT NOT NULL, note TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS guide_plan(
 plan_id INTEGER PRIMARY KEY REFERENCES plan(id) ON DELETE CASCADE,
 place TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS destinations(
 trip INTEGER PRIMARY KEY REFERENCES trips(id) ON DELETE CASCADE,
 country TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS schedule(
 item INTEGER PRIMARY KEY REFERENCES route ON DELETE CASCADE,
 clock TEXT NOT NULL, estimate INTEGER);
CREATE TABLE IF NOT EXISTS organizer(
 id INTEGER PRIMARY KEY, trip INTEGER NOT NULL REFERENCES trips ON DELETE CASCADE,
 kind TEXT NOT NULL, title TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '',
 day TEXT, clock TEXT, category INTEGER, amount INTEGER, done INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS alternative(
 trip INTEGER NOT NULL REFERENCES trips ON DELETE CASCADE,
 category INTEGER REFERENCES categories, amount INTEGER NOT NULL, PRIMARY KEY(trip,category));
CREATE TABLE IF NOT EXISTS route_lane(
 item INTEGER PRIMARY KEY REFERENCES route ON DELETE CASCADE,
 lane TEXT NOT NULL CHECK(lane IN ('a','b','both')));
CREATE TABLE IF NOT EXISTS route_options(
 trip INTEGER PRIMARY KEY REFERENCES trips ON DELETE CASCADE,
 a TEXT NOT NULL,b TEXT NOT NULL, chosen TEXT NOT NULL CHECK(chosen IN ('a','b')));
CREATE TABLE IF NOT EXISTS route_charge(
 item INTEGER PRIMARY KEY REFERENCES route ON DELETE CASCADE,
 plan_id INTEGER UNIQUE NOT NULL REFERENCES plan ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS upgrades(name TEXT PRIMARY KEY);
BEGIN IMMEDIATE;
INSERT OR IGNORE INTO route_charge(item,plan_id)
 SELECT r.id,p.id FROM route r JOIN plan p ON p.trip=r.trip JOIN guide_plan g ON g.plan_id=p.id AND g.place=r.place
 LEFT JOIN schedule s ON s.item=r.id
 WHERE NOT EXISTS(SELECT 1 FROM upgrades WHERE name='guide-links')
 AND (s.estimate IS NULL OR s.estimate=p.amount)
 AND (SELECT count(*) FROM route WHERE trip=r.trip AND place=r.place)=1
 AND (SELECT count(*) FROM plan p2 JOIN guide_plan g2 ON p2.id=g2.plan_id WHERE p2.trip=r.trip AND g2.place=r.place)=1;
INSERT OR IGNORE INTO schedule(item,clock,estimate)
 SELECT item,'',amount FROM route_charge JOIN plan ON plan.id=plan_id
 WHERE NOT EXISTS(SELECT 1 FROM upgrades WHERE name='guide-links');
UPDATE schedule SET estimate=(SELECT amount FROM route_charge JOIN plan ON plan.id=plan_id WHERE route_charge.item=schedule.item)
 WHERE estimate IS NULL AND item IN (SELECT item FROM route_charge)
 AND NOT EXISTS(SELECT 1 FROM upgrades WHERE name='guide-links');
INSERT OR IGNORE INTO upgrades VALUES('guide-links');
COMMIT;
