"""
Shared schema + dummy seed data for the device intelligence SQLite DB.

Schema mirrors the real PostgreSQL data model from the platform's SAD
(Section 5.4 — devices / rooms / events), trimmed to SQLite-friendly types
and flattened JSONB fields (before_state/after_state -> field_name/
before_value/after_value) since this is a demo, not the production schema.

Used by both:
  - MockDatabase in sql_engine.py (in-memory, zero-config fallback)
  - scripts/build_device_db.py (persistent file at DATABASE_URL)
so the two paths never drift out of sync with each other.
"""

SCHEMA_SQL = """
CREATE TABLE rooms (
    "room_id" TEXT PRIMARY KEY,
    "name" TEXT NOT NULL,
    "site_id" TEXT NOT NULL,
    "building" TEXT,
    "floor" TEXT,
    "room_type" TEXT NOT NULL
);

CREATE TABLE devices (
    "mac_address" TEXT PRIMARY KEY,
    "model" TEXT NOT NULL,
    "manufacturer" TEXT NOT NULL,
    "device_class" TEXT NOT NULL,
    "room_id" TEXT NOT NULL REFERENCES rooms(room_id),
    "status" TEXT NOT NULL,
    "last_seen" TEXT NOT NULL,
    "firmware_version" TEXT,
    "baseline_firmware_version" TEXT,
    "risk_score" INTEGER
);

CREATE TABLE events (
    "event_id" TEXT PRIMARY KEY,
    "device_mac" TEXT NOT NULL REFERENCES devices(mac_address),
    "event_type" TEXT NOT NULL,
    "field_name" TEXT,
    "before_value" TEXT,
    "after_value" TEXT,
    "outcome" TEXT NOT NULL,
    "servicenow_ticket_id" TEXT,
    "created_at" TEXT NOT NULL
);
"""

# room_id, name, site_id, building, floor, room_type
ROOMS = [
    ("room-101", "Room 101", "boise-hq", "HQ-1", "1", "standard"),
    ("room-3b", "Room 3B", "boise-hq", "HQ-1", "3", "standard"),
    ("room-205", "Room 205", "boise-hq", "HQ-2", "2", "standard"),
    ("boardroom-a", "Boardroom A", "boise-hq", "HQ-1", "1", "vip"),
    ("huddle-12", "Huddle 12", "boise-hq", "HQ-2", "2", "huddle"),
]

# mac_address, model, manufacturer, device_class, room_id, status,
# last_seen, firmware_version, baseline_firmware_version, risk_score
DEVICES = [
    ("AA:BB:01:00:00:01", "Neat Bar Gen 2", "Neat", "video_bar", "room-101",
     "online", "2026-07-19T07:55:00Z", "2.4.1", "2.4.1", 5),
    ("AA:BB:01:00:00:02", "Neat Pad", "Neat", "scheduler", "room-101",
     "online", "2026-07-19T07:55:00Z", "1.9.0", "1.9.0", 3),
    ("AA:BB:02:00:00:01", "Poly Studio X50", "Poly", "video_bar", "room-3b",
     "error", "2026-07-18T22:10:00Z", "3.2.0", "3.4.1", 42),
    ("AA:BB:02:00:00:02", "Poly TC8", "Poly", "controller", "room-3b",
     "online", "2026-07-19T07:50:00Z", "1.4.2", "1.4.2", 8),
    ("AA:BB:03:00:00:01", "Crestron TSW-1070", "Crestron", "controller", "room-205",
     "online", "2026-07-19T07:40:00Z", "4.0.3", "4.0.3", 6),
    ("AA:BB:03:00:00:02", "Crestron TSS-770", "Crestron", "scheduler", "room-205",
     "offline", "2026-07-17T14:20:00Z", "2.1.0", "2.2.0", 65),
    ("AA:BB:01:00:00:03", "Neat Board Pro", "Neat", "display", "boardroom-a",
     "online", "2026-07-19T07:58:00Z", "2.5.0", "2.5.0", 4),
    ("AA:BB:02:00:00:03", "Poly Studio X70", "Poly", "video_bar", "boardroom-a",
     "online", "2026-07-19T07:57:00Z", "3.4.1", "3.4.1", 5),
    ("AA:BB:02:00:00:04", "Poly Trio C60", "Poly", "speakerphone", "boardroom-a",
     "online", "2026-07-19T07:56:00Z", "1.1.5", "1.1.5", 3),
    ("AA:BB:01:00:00:04", "Neat Bar Gen 2", "Neat", "video_bar", "huddle-12",
     "degraded", "2026-07-19T06:30:00Z", "2.3.0", "2.4.1", 28),
]

# event_id, device_mac, event_type, field_name, before_value, after_value,
# outcome, servicenow_ticket_id, created_at
EVENTS = [
    ("evt-0001", "AA:BB:01:00:00:01", "drift_detected", "ntp_server",
     "pool.ntp.org", "ntp.micron.com", "healed", None, "2026-06-23T08:14:02Z"),
    ("evt-0002", "AA:BB:02:00:00:01", "drift_detected", "firmware_version",
     "3.2.0", "3.4.1", "human_required", "INC0045213", "2026-07-18T21:05:00Z"),
    ("evt-0003", "AA:BB:02:00:00:01", "heal_failed", "call_state",
     None, None, "failed", "INC0045213", "2026-07-18T22:10:00Z"),
    ("evt-0004", "AA:BB:03:00:00:02", "drift_detected", "status",
     "online", "offline", "human_required", "INC0045240", "2026-07-17T14:25:00Z"),
    ("evt-0005", "AA:BB:01:00:00:04", "drift_detected", "firmware_version",
     "2.3.0", "2.4.1", "skipped", None, "2026-07-19T06:31:00Z"),
    ("evt-0006", "AA:BB:02:00:00:02", "drift_detected", "timezone",
     "UTC", "America/Denver", "healed", None, "2026-07-18T09:12:00Z"),
    ("evt-0007", "AA:BB:01:00:00:01", "reboot", None,
     None, None, "resolved", None, "2026-06-20T03:00:00Z"),
    ("evt-0008", "AA:BB:02:00:00:01", "drift_detected", "auto_wake",
     "06:30", "07:00", "healed", None, "2026-07-15T05:00:00Z"),
]


def populate(conn) -> None:
    """Creates the schema and inserts seed data into a sqlite3 connection."""
    cursor = conn.cursor()
    cursor.executescript(SCHEMA_SQL)
    cursor.executemany("INSERT INTO rooms VALUES (?, ?, ?, ?, ?, ?)", ROOMS)
    cursor.executemany("INSERT INTO devices VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", DEVICES)
    cursor.executemany("INSERT INTO events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", EVENTS)
    conn.commit()
