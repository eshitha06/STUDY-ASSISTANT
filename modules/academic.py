"""
StudyMind - Academic Tracker Module
Phase 2: Academic data management and intelligent querying.
"""

import os
import sys
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from modules import storage


class AcademicTracker:
    """
    Manages subjects, topics, assignments, and exams.
    Provides voice-friendly query methods.
    """

    def __init__(self):
        storage.init_database()

    # ─── Subjects ─────────────────────────────────────────────────────

    def add_subject(self, name: str, total_topics: int = 0,
                    priority: int = 1, color: str = "#4A90E2") -> int:
        return storage.add_subject(name, total_topics, priority, color)

    def get_subjects(self) -> List[Dict]:
        return storage.get_subjects()

    # ─── Topics ───────────────────────────────────────────────────────

    def add_topic(self, subject_name: str, topic_name: str,
                  difficulty: int = 2, estimated_hours: float = 1.0) -> Optional[int]:
        subjects = {s["name"].lower(): s["id"] for s in self.get_subjects()}
        sid = subjects.get(subject_name.lower())
        if not sid:
            sid = self.add_subject(subject_name)
        return storage.add_topic(sid, topic_name, difficulty, estimated_hours)

    def get_pending_topics(self, subject_name: Optional[str] = None) -> List[Dict]:
        if subject_name:
            subjects = {s["name"].lower(): s["id"] for s in self.get_subjects()}
            sid = subjects.get(subject_name.lower())
            return storage.get_pending_topics(sid)
        return storage.get_pending_topics()

    def complete_topic(self, topic_id: int):
        storage.mark_topic_complete(topic_id)

    # ─── Assignments ──────────────────────────────────────────────────

    def add_assignment(self, subject_name: str, title: str,
                       due_date: str, priority: int = 1, description: str = "") -> int:
        subjects = {s["name"].lower(): s["id"] for s in self.get_subjects()}
        sid = subjects.get(subject_name.lower())
        if not sid:
            sid = self.add_subject(subject_name)
        return storage.add_assignment(sid, title, due_date, priority, description)

    def get_pending_assignments(self) -> List[Dict]:
        return storage.get_pending_assignments()

    def complete_assignment(self, assignment_id: int):
        storage.complete_assignment(assignment_id)

    # ─── Exams ────────────────────────────────────────────────────────

    def add_exam(self, subject_name: str, title: str,
                 exam_date: str, syllabus_covered: float = 0.0) -> int:
        subjects = {s["name"].lower(): s["id"] for s in self.get_subjects()}
        sid = subjects.get(subject_name.lower())
        if not sid:
            sid = self.add_subject(subject_name)
        return storage.add_exam(sid, title, exam_date, syllabus_covered)

    def get_upcoming_exams(self, days_ahead: int = 30) -> List[Dict]:
        return storage.get_upcoming_exams(days_ahead)

    # ─── Smart Queries (voice-friendly) ───────────────────────────────

    def get_pending_tasks_summary(self) -> str:
        """Return a voice-friendly summary of all pending tasks."""
        assignments = self.get_pending_assignments()
        topics = self.get_pending_topics()
        exams = self.get_upcoming_exams(14)

        parts = []
        if assignments:
            overdue = [a for a in assignments if self._is_overdue(a["due_date"])]
            if overdue:
                parts.append(f"{len(overdue)} overdue assignment{'s' if len(overdue)>1 else ''}: "
                             f"{', '.join(a['title'] for a in overdue[:2])}")
            upcoming = [a for a in assignments if not self._is_overdue(a["due_date"])]
            if upcoming:
                parts.append(f"{len(upcoming)} upcoming assignment{'s' if len(upcoming)>1 else ''}")
        else:
            parts.append("no pending assignments")

        if topics:
            parts.append(f"{len(topics)} topic{'s' if len(topics)>1 else ''} left to study")
        else:
            parts.append("all topics covered")

        if exams:
            next_exam = exams[0]
            days_left = self._days_until(next_exam["exam_date"])
            parts.append(
                f"your next exam is {next_exam['title']} in {next_exam['subject_name']} "
                f"{'tomorrow' if days_left == 1 else f'in {days_left} days'}"
            )

        return "Here's your task summary: " + "; ".join(parts) + "."

    def get_topic_summary(self, subject_name: Optional[str] = None) -> str:
        """Voice-friendly topic summary."""
        topics = self.get_pending_topics(subject_name)
        if not topics:
            if subject_name:
                return f"Great news! You've completed all topics in {subject_name}."
            return "Amazing! You've completed all topics across all subjects."

        if subject_name:
            return (f"You have {len(topics)} pending topics in {subject_name}. "
                    f"Starting with: {topics[0]['name']}, which is rated "
                    f"{'difficult' if topics[0]['difficulty'] == 3 else 'moderate' if topics[0]['difficulty'] == 2 else 'easy'}.")

        # Group by subject
        by_subject = {}
        for t in topics:
            s = t["subject_name"]
            by_subject[s] = by_subject.get(s, 0) + 1

        parts = [f"{count} in {subj}" for subj, count in list(by_subject.items())[:3]]
        return (f"You have {len(topics)} pending topics total: {', '.join(parts)}.")

    def get_priority_suggestion(self) -> str:
        """Suggest what to study based on urgency and difficulty."""
        assignments = self.get_pending_assignments()
        exams = self.get_upcoming_exams(7)
        topics = self.get_pending_topics()

        # Priority logic
        # 1. Overdue assignments
        overdue = [a for a in assignments if self._is_overdue(a["due_date"])]
        if overdue:
            a = overdue[0]
            return (f"You have an overdue assignment: {a['title']} for {a['subject_name']}. "
                    f"I strongly recommend completing this first.")

        # 2. Exams within 3 days
        urgent_exams = [e for e in exams if self._days_until(e["exam_date"]) <= 3]
        if urgent_exams:
            e = urgent_exams[0]
            days = self._days_until(e["exam_date"])
            return (f"Your {e['subject_name']} exam is {'tomorrow' if days == 1 else f'in {days} days'}! "
                    f"Focus on revision right now.")

        # 3. Assignments due soon
        due_soon = [a for a in assignments if 0 < self._days_until(a["due_date"]) <= 2]
        if due_soon:
            a = due_soon[0]
            days = self._days_until(a["due_date"])
            return (f"You have an assignment '{a['title']}' due "
                    f"{'tomorrow' if days == 1 else 'in 2 days'}. "
                    f"Consider working on that after this session.")

        # 4. Hardest pending topic
        hard_topics = [t for t in topics if t["difficulty"] == 3]
        if hard_topics:
            t = hard_topics[0]
            return (f"I suggest studying '{t['name']}' in {t['subject_name']}. "
                    f"It's marked as difficult and will take approximately "
                    f"{t['estimated_hours']} hour{'s' if t['estimated_hours'] != 1 else ''}.")

        # 5. Any topic
        if topics:
            t = topics[0]
            return (f"You could study '{t['name']}' in {t['subject_name']}. "
                    f"Estimated time: {t['estimated_hours']} hour{'s' if t['estimated_hours'] != 1 else ''}.")

        return "You're all caught up! Great work. Consider reviewing previously completed topics."

    def get_exam_summary(self) -> str:
        """Voice-friendly exam schedule."""
        exams = self.get_upcoming_exams(30)
        if not exams:
            return "You have no upcoming exams in the next 30 days. Keep up the good work!"

        summaries = []
        for e in exams[:3]:
            days = self._days_until(e["exam_date"])
            if days == 0:
                when = "today"
            elif days == 1:
                when = "tomorrow"
            else:
                when = f"in {days} days"
            summaries.append(f"{e['subject_name']} exam {when}")

        return f"Upcoming exams: {'; '.join(summaries)}."

    def get_progress_percentage(self, subject_name: Optional[str] = None) -> Dict:
        """Calculate completion percentage per subject."""
        conn = storage.get_connection()
        cur = conn.cursor()
        if subject_name:
            cur.execute("""
                SELECT s.name,
                       COUNT(t.id) as total,
                       SUM(t.completed) as done
                FROM subjects s LEFT JOIN topics t ON s.id = t.subject_id
                WHERE s.name LIKE ?
                GROUP BY s.id
            """, (f"%{subject_name}%",))
        else:
            cur.execute("""
                SELECT s.name,
                       COUNT(t.id) as total,
                       SUM(t.completed) as done
                FROM subjects s LEFT JOIN topics t ON s.id = t.subject_id
                GROUP BY s.id
            """)
        rows = cur.fetchall()
        conn.close()

        result = {}
        for row in rows:
            total = row["total"] or 0
            done = row["done"] or 0
            pct = round((done / total * 100) if total > 0 else 0, 1)
            result[row["name"]] = {"total": total, "done": done, "percent": pct}
        return result

    # ─── Helpers ──────────────────────────────────────────────────────

    def _is_overdue(self, date_str: str) -> bool:
        try:
            due = datetime.strptime(date_str, "%Y-%m-%d")
            return due.date() < datetime.now().date()
        except:
            return False

    def _days_until(self, date_str: str) -> int:
        try:
            target = datetime.strptime(date_str, "%Y-%m-%d").date()
            delta = target - datetime.now().date()
            return delta.days
        except:
            return 999

    def seed_sample_data(self):
        """Add sample data for demonstration."""
        today = datetime.now()
        fmt = "%Y-%m-%d"

        # Subjects
        cs_id = self.add_subject("Computer Science", priority=3, color="#4A90E2")
        math_id = self.add_subject("Mathematics", priority=2, color="#E85D75")
        phys_id = self.add_subject("Physics", priority=2, color="#F5A623")
        eng_id = self.add_subject("English", priority=1, color="#7ED321")

        # Topics
        cs_topics = [
            ("Data Structures", 3, 2.0), ("Algorithms", 3, 3.0),
            ("Operating Systems", 2, 2.5), ("Computer Networks", 2, 2.0),
            ("Database Management", 2, 1.5), ("Machine Learning Basics", 3, 3.0),
        ]
        for name, diff, hrs in cs_topics:
            storage.add_topic(cs_id, name, diff, hrs)

        math_topics = [
            ("Linear Algebra", 3, 3.0), ("Calculus II", 3, 2.5),
            ("Probability", 2, 2.0), ("Statistics", 2, 1.5),
        ]
        for name, diff, hrs in math_topics:
            storage.add_topic(math_id, name, diff, hrs)

        phys_topics = [
            ("Quantum Mechanics", 3, 4.0), ("Thermodynamics", 2, 2.0),
            ("Electromagnetism", 3, 3.0),
        ]
        for name, diff, hrs in phys_topics:
            storage.add_topic(phys_id, name, diff, hrs)

        # Mark some complete
        storage.mark_topic_complete(1)  # Data Structures done
        storage.mark_topic_complete(3)  # OS done

        # Assignments
        storage.add_assignment(cs_id, "Algorithm Analysis Report",
                               (today + timedelta(days=2)).strftime(fmt), priority=3,
                               description="Time complexity analysis of sorting algorithms")
        storage.add_assignment(math_id, "Linear Algebra Problem Set",
                               (today + timedelta(days=5)).strftime(fmt), priority=2)
        storage.add_assignment(cs_id, "OS Lab Report",
                               (today - timedelta(days=1)).strftime(fmt), priority=3,
                               description="Overdue! Submit ASAP")
        storage.add_assignment(eng_id, "Essay: Technology and Society",
                               (today + timedelta(days=10)).strftime(fmt), priority=1)

        # Exams
        storage.add_exam(cs_id, "Mid-Term Exam",
                         (today + timedelta(days=7)).strftime(fmt), 40.0)
        storage.add_exam(math_id, "Calculus Test",
                         (today + timedelta(days=14)).strftime(fmt), 60.0)
        storage.add_exam(phys_id, "Physics Quiz",
                         (today + timedelta(days=3)).strftime(fmt), 30.0)

        print("[Academic] Sample data seeded successfully.")