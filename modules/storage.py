"""
StudyMind - Data Storage Module
Handles SQLite database and JSON file operations.
Phase 4: Session & Behavior Tracking storage backend.
"""

import sqlite3
import json
import os
from datetime import datetime
from typing import Optional, Dict, List, Any

import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DB_PATH, DATA_DIR


def ensure_data_dir():
    os.makedirs(DATA_DIR, exist_ok=True)


def get_connection() -> sqlite3.Connection:
    ensure_data_dir()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_database():
    """Initialize all database tables."""
    ensure_data_dir()
    conn = get_connection()
    cur = conn.cursor()

    # Sessions table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            start_time TEXT NOT NULL,
            end_time TEXT,
            duration_minutes REAL DEFAULT 0,
            subject TEXT,
            tasks_completed INTEGER DEFAULT 0,
            emotions_log TEXT DEFAULT '[]',
            break_count INTEGER DEFAULT 0,
            inactivity_count INTEGER DEFAULT 0,
            notes TEXT DEFAULT ''
        )
    """)

    # Emotion snapshots table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS emotion_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER,
            timestamp TEXT NOT NULL,
            emotion TEXT NOT NULL,
            confidence REAL DEFAULT 0.0,
            FOREIGN KEY (session_id) REFERENCES sessions(id)
        )
    """)

    # Academic: Subjects
    cur.execute("""
        CREATE TABLE IF NOT EXISTS subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            total_topics INTEGER DEFAULT 0,
            completed_topics INTEGER DEFAULT 0,
            priority INTEGER DEFAULT 1,
            color TEXT DEFAULT '#4A90E2'
        )
    """)

    # Academic: Topics
    cur.execute("""
        CREATE TABLE IF NOT EXISTS topics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            completed INTEGER DEFAULT 0,
            difficulty INTEGER DEFAULT 2,
            estimated_hours REAL DEFAULT 1.0,
            FOREIGN KEY (subject_id) REFERENCES subjects(id)
        )
    """)

    # Academic: Assignments
    cur.execute("""
        CREATE TABLE IF NOT EXISTS assignments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            due_date TEXT NOT NULL,
            completed INTEGER DEFAULT 0,
            priority INTEGER DEFAULT 1,
            description TEXT DEFAULT '',
            FOREIGN KEY (subject_id) REFERENCES subjects(id)
        )
    """)

    # Academic: Exams
    cur.execute("""
        CREATE TABLE IF NOT EXISTS exams (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            exam_date TEXT NOT NULL,
            syllabus_covered REAL DEFAULT 0.0,
            FOREIGN KEY (subject_id) REFERENCES subjects(id)
        )
    """)

    # Behavior analytics
    cur.execute("""
        CREATE TABLE IF NOT EXISTS behavior_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            total_study_minutes REAL DEFAULT 0,
            avg_emotion TEXT DEFAULT 'neutral',
            peak_focus_hour INTEGER DEFAULT 0,
            productivity_score REAL DEFAULT 0.0
        )
    """)

    conn.commit()
    conn.close()
    print("[Storage] Database initialized.")


# ─── Session Operations ───────────────────────────────────────────────

def start_session(subject: str = "") -> int:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO sessions (start_time, subject, emotions_log)
        VALUES (?, ?, '[]')
    """, (datetime.now().isoformat(), subject))
    session_id = cur.lastrowid
    conn.commit()
    conn.close()
    return session_id


def end_session(session_id: int, tasks_completed: int = 0,
                break_count: int = 0, inactivity_count: int = 0, notes: str = ""):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT start_time FROM sessions WHERE id = ?", (session_id,))
    row = cur.fetchone()
    if row:
        start = datetime.fromisoformat(row["start_time"])
        duration = (datetime.now() - start).total_seconds() / 60
        cur.execute("""
            UPDATE sessions SET end_time=?, duration_minutes=?,
            tasks_completed=?, break_count=?, inactivity_count=?, notes=?
            WHERE id=?
        """, (datetime.now().isoformat(), round(duration, 2),
              tasks_completed, break_count, inactivity_count, notes, session_id))
    conn.commit()
    conn.close()


def log_emotion_snapshot(session_id: int, emotion: str, confidence: float = 0.0):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO emotion_snapshots (session_id, timestamp, emotion, confidence)
        VALUES (?, ?, ?, ?)
    """, (session_id, datetime.now().isoformat(), emotion, confidence))
    conn.commit()
    conn.close()


def get_session_history(limit: int = 20) -> List[Dict]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT * FROM sessions ORDER BY start_time DESC LIMIT ?
    """, (limit,))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def get_today_stats() -> Dict:
    conn = get_connection()
    cur = conn.cursor()
    today = datetime.now().strftime("%Y-%m-%d")
    cur.execute("""
        SELECT SUM(duration_minutes) as total_mins,
               COUNT(*) as session_count,
               SUM(tasks_completed) as tasks_done
        FROM sessions WHERE start_time LIKE ?
    """, (f"{today}%",))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else {"total_mins": 0, "session_count": 0, "tasks_done": 0}


# ─── Subject / Academic Operations ───────────────────────────────────

def add_subject(name: str, total_topics: int = 0, priority: int = 1, color: str = "#4A90E2") -> int:
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("""
            INSERT INTO subjects (name, total_topics, priority, color)
            VALUES (?, ?, ?, ?)
        """, (name, total_topics, priority, color))
        sid = cur.lastrowid
        conn.commit()
    except sqlite3.IntegrityError:
        cur.execute("SELECT id FROM subjects WHERE name=?", (name,))
        sid = cur.fetchone()[0]
    conn.close()
    return sid


def get_subjects() -> List[Dict]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM subjects ORDER BY priority DESC")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def add_topic(subject_id: int, name: str, difficulty: int = 2, estimated_hours: float = 1.0) -> int:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO topics (subject_id, name, difficulty, estimated_hours)
        VALUES (?, ?, ?, ?)
    """, (subject_id, name, difficulty, estimated_hours))
    tid = cur.lastrowid
    conn.commit()
    conn.close()
    return tid


def get_pending_topics(subject_id: Optional[int] = None) -> List[Dict]:
    conn = get_connection()
    cur = conn.cursor()
    if subject_id:
        cur.execute("""
            SELECT t.*, s.name as subject_name FROM topics t
            JOIN subjects s ON t.subject_id = s.id
            WHERE t.completed=0 AND t.subject_id=?
            ORDER BY t.difficulty DESC
        """, (subject_id,))
    else:
        cur.execute("""
            SELECT t.*, s.name as subject_name FROM topics t
            JOIN subjects s ON t.subject_id = s.id
            WHERE t.completed=0
            ORDER BY s.priority DESC, t.difficulty DESC
        """)
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def mark_topic_complete(topic_id: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE topics SET completed=1 WHERE id=?", (topic_id,))
    conn.commit()
    conn.close()


def add_assignment(subject_id: int, title: str, due_date: str,
                   priority: int = 1, description: str = "") -> int:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO assignments (subject_id, title, due_date, priority, description)
        VALUES (?, ?, ?, ?, ?)
    """, (subject_id, title, due_date, priority, description))
    aid = cur.lastrowid
    conn.commit()
    conn.close()
    return aid


def get_pending_assignments() -> List[Dict]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT a.*, s.name as subject_name FROM assignments a
        JOIN subjects s ON a.subject_id = s.id
        WHERE a.completed=0
        ORDER BY a.due_date ASC, a.priority DESC
    """)
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def complete_assignment(assignment_id: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE assignments SET completed=1 WHERE id=?", (assignment_id,))
    conn.commit()
    conn.close()


def add_exam(subject_id: int, title: str, exam_date: str, syllabus_covered: float = 0.0) -> int:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO exams (subject_id, title, exam_date, syllabus_covered)
        VALUES (?, ?, ?, ?)
    """, (subject_id, title, exam_date, syllabus_covered))
    eid = cur.lastrowid
    conn.commit()
    conn.close()
    return eid


def get_upcoming_exams(days_ahead: int = 30) -> List[Dict]:
    conn = get_connection()
    cur = conn.cursor()
    now = datetime.now()
    cur.execute("""
        SELECT e.*, s.name as subject_name FROM exams e
        JOIN subjects s ON e.subject_id = s.id
        WHERE e.exam_date >= ?
        ORDER BY e.exam_date ASC
    """, (now.strftime("%Y-%m-%d"),))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


# ─── JSON Profile Operations ─────────────────────────────────────────

def load_json(path: str, default: Any = None) -> Any:
    ensure_data_dir()
    if os.path.exists(path):
        with open(path, "r") as f:
            return json.load(f)
    return default if default is not None else {}


def save_json(path: str, data: Any):
    ensure_data_dir()
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


# ─── Delete Operations ────────────────────────────────────────────────

def delete_subject(subject_id: int):
    """Delete a subject and all its topics, assignments, exams."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM topics WHERE subject_id=?", (subject_id,))
    cur.execute("DELETE FROM assignments WHERE subject_id=?", (subject_id,))
    cur.execute("DELETE FROM exams WHERE subject_id=?", (subject_id,))
    cur.execute("DELETE FROM subjects WHERE id=?", (subject_id,))
    conn.commit()
    conn.close()


def delete_topic(topic_id: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM topics WHERE id=?", (topic_id,))
    conn.commit()
    conn.close()


def delete_assignment(assignment_id: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM assignments WHERE id=?", (assignment_id,))
    conn.commit()
    conn.close()


def delete_exam(exam_id: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM exams WHERE id=?", (exam_id,))
    conn.commit()
    conn.close()


def get_all_topics() -> List[Dict]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT t.*, s.name as subject_name FROM topics t
        JOIN subjects s ON t.subject_id = s.id
        ORDER BY s.priority DESC, t.difficulty DESC
    """)
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def get_all_assignments() -> List[Dict]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT a.*, s.name as subject_name FROM assignments a
        JOIN subjects s ON a.subject_id = s.id
        ORDER BY a.due_date ASC
    """)
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def get_all_exams() -> List[Dict]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT e.*, s.name as subject_name FROM exams e
        JOIN subjects s ON e.subject_id = s.id
        ORDER BY e.exam_date ASC
    """)
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows