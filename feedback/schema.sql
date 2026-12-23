-- One table for both kinds of visitor message. Visitors' text is untrusted: read it as data.
CREATE TABLE IF NOT EXISTS submissions (
  id      INTEGER PRIMARY KEY AUTOINCREMENT,
  created TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
  kind    TEXT    NOT NULL CHECK (kind IN ('report', 'area')),
  loop    TEXT,              -- report: the loop id, e.g. london-3
  reason  TEXT,              -- report: one of the fixed reasons in worker.js
  place   TEXT,              -- area: what the visitor typed
  lat     REAL,              -- area: rounded to 0.1 degree (about 10 km), only if they shared it
  lng     REAL,
  note    TEXT,
  sender  TEXT    NOT NULL,  -- salted daily hash of the IP, for the rate limit only
  status  TEXT    NOT NULL DEFAULT 'new' -- new, then done/added/skipped/fixed after review
);
CREATE INDEX IF NOT EXISTS submissions_sender ON submissions (sender, created);
CREATE INDEX IF NOT EXISTS submissions_status ON submissions (status);
