import datetime as dt
import json
import sqlite3
import time

SENSOR = "SLG-Sensor"
CONTROL = "SLG-Control"
NAMES = (SENSOR, CONTROL)

def millis():
    return time.time_ns() // 1000000

class Store:
    def __init__(self, filename):
        self.db=sqlite3.connect(filename)
        self.db.row_factory=sqlite3.Row
        self.db.executescript("""
          PRAGMA journal_mode=WAL;
          CREATE TABLE IF NOT EXISTS samples(
            ts INTEGER NOT NULL, boot INTEGER NOT NULL, seq INTEGER NOT NULL,
            temperature REAL, humidity REAL, light REAL, ai REAL, PRIMARY KEY(boot,seq));
          CREATE INDEX IF NOT EXISTS sample_time ON samples(ts);
          CREATE TABLE IF NOT EXISTS events(
            id INTEGER PRIMARY KEY, kind TEXT NOT NULL, device TEXT NOT NULL, opened INTEGER NOT NULL,
            value TEXT, closed INTEGER, acknowledged INTEGER);
          CREATE UNIQUE INDEX IF NOT EXISTS active_event ON events(kind,device) WHERE closed IS NULL;
        """)
    def edge(self, kind, device, active, value, ts):
        if active:
            self.db.execute("INSERT OR IGNORE INTO events(kind,device,opened,value) VALUES(?,?,?,?)",
                            (kind,device,ts,json.dumps(value,ensure_ascii=False)))
        else:
            self.db.execute("UPDATE events SET closed=? WHERE kind=? AND device=? AND closed IS NULL",
                            (ts,kind,device))
    def ingest(self, name, state, ts):
        with self.db:
            self.edge("NODE_OFFLINE",name,False,None,ts)
            if name == SENSOR:
                self.db.execute("INSERT OR IGNORE INTO samples VALUES(?,?,?,?,?,?,?)",
                    (ts,state["bootId"],state["seq"],state.get("temperature"),state.get("humidity"),
                     state.get("lightPercent"),state.get("aiScore")))
                t=state.get("temperature")
                if t is not None and (t>=30 or t<=28):
                    self.edge("HIGH_TEMP",name,t>=30,t,ts)
                if "aiAnomaly" in state:
                    self.edge("AI_ANOMALY",name,state["aiAnomaly"],state["aiScore"],ts)
            else:
                self.edge("INTRUSION",name,state.get("alarmActive") is True,state.get("mode"),ts)
                self.edge("RF_OFFLINE",name,state.get("sensorOnline") is False,state.get("sensorAgeMs"),ts)
    def offline(self,name,ts):
        with self.db:
            self.edge("NODE_OFFLINE",name,True,None,ts)
    def ack(self,event_id):
        with self.db:
            cur=self.db.execute("UPDATE events SET acknowledged=coalesce(acknowledged,?) WHERE id=?",
                                (millis(),event_id))
            return cur.rowcount > 0
    def events(self,limit=50):
        return [dict(r) for r in self.db.execute("SELECT * FROM events ORDER BY id DESC LIMIT ?",(limit,))]
    def history(self,limit=150):
        return [dict(r) for r in reversed(self.db.execute(
            "SELECT ts,temperature,humidity,light,ai FROM samples ORDER BY ts DESC LIMIT ?",(limit,)).fetchall())]
    def close(self):
        self.db.close()
