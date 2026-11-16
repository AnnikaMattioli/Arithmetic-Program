"""Local attempt history and session summaries."""
from collections import defaultdict
from pathlib import Path
import sqlite3
from statistics import mean, median

DEFAULT_PATH = Path.home() / ".quant-arithmetic" / "progress.sqlite3"

def summarize(rows):
    times = [row["seconds"] for row in rows]
    count = len(times)
    return (count, sum(row["correct"] for row in rows) / count if count else 0,
            mean(times) if times else 0, median(times) if times else 0)

class Storage:
    def __init__(self, path=DEFAULT_PATH):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            PRAGMA foreign_keys = ON;
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY,
                mode TEXT NOT NULL,
                mode_key TEXT NOT NULL,
                adaptive INTEGER NOT NULL,
                started TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                status TEXT NOT NULL DEFAULT 'in progress',
                score INTEGER
            );
            CREATE TABLE IF NOT EXISTS attempts (
                id INTEGER PRIMARY KEY,
                session_id INTEGER NOT NULL REFERENCES sessions(id),
                category TEXT NOT NULL,
                level INTEGER NOT NULL,
                prompt TEXT NOT NULL,
                expected TEXT NOT NULL,
                answer TEXT NOT NULL,
                explanation TEXT NOT NULL,
                correct INTEGER NOT NULL,
                seconds REAL NOT NULL
            );
            CREATE INDEX IF NOT EXISTS attempts_session ON attempts(session_id);
        """)

    def start(self, mode):
        with self.db:
            cursor = self.db.execute(
                "INSERT INTO sessions (mode, mode_key, adaptive) VALUES (?, ?, ?)",
                (mode.name, mode.key, mode.adaptive))
        return cursor.lastrowid

    def record(self, session, question, raw, correct, seconds):
        with self.db:
            self.db.execute("""
                INSERT INTO attempts
                    (session_id, category, level, prompt, expected, answer, explanation, correct, seconds)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (session, question.category, question.level, question.prompt,
                  question.answer_text, raw, question.explanation, correct, seconds))

    def finish(self, session, status, score):
        with self.db:
            self.db.execute(
                "UPDATE sessions SET status = ?, score = ? WHERE id = ? AND status = 'in progress'",
                (status, score, session))

    def attempts(self, adaptive_only=False, session=None):
        return self.db.execute("""
            SELECT a.* FROM attempts a JOIN sessions s ON a.session_id = s.id
            WHERE (? = 0 OR s.adaptive = 1) AND (? IS NULL OR a.session_id = ?)
            ORDER BY a.id
        """, (adaptive_only, session, session)).fetchall()

    def sessions(self, limit=18):
        return self.db.execute("""
            SELECT s.*, COUNT(a.id) AS attempted, COALESCE(SUM(a.correct), 0) AS correct,
                   COALESCE(AVG(a.seconds), 0) AS pace
            FROM sessions s LEFT JOIN attempts a ON a.session_id = s.id
            GROUP BY s.id ORDER BY s.id DESC LIMIT ?
        """, (limit,)).fetchall()

    def bests(self):
        return self.db.execute("""
            SELECT mode, mode_key, MAX(score) AS best, COUNT(*) AS runs FROM sessions
            WHERE adaptive = 0 AND status = 'completed' GROUP BY mode_key
            ORDER BY mode, mode_key
        """).fetchall()

    def mistakes(self):
        rows = self.attempts()
        misses = [row for row in rows if not row["correct"]]
        groups = defaultdict(list)
        frequencies = defaultdict(int)
        for row in rows:
            key = row["category"], row["level"]
            groups[key].append(row["seconds"])
            frequencies[key] += int(not row["correct"])
        baselines = {key: median(times) for key, times in groups.items()}

        def priority(row):
            key = row["category"], row["level"]
            slow = row["seconds"] / max(1, baselines[key])
            return frequencies[key] + min(slow, 5), row["id"]

        return sorted(misses, key=priority, reverse=True)
