"""
StudyMind - Session & Behavior Tracker
Phase 4: Tracks study sessions, breaks, activity, and behavior patterns.
"""

import os
import sys
import time
import threading
from datetime import datetime
from typing import Optional, Dict, List

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import INACTIVITY_THRESHOLD, BREAK_SUGGESTION_INTERVAL
from modules import storage


class SessionTracker:
   

    def __init__(self):
        self.session_id: Optional[int] = None
        self.start_time: Optional[datetime] = None
        self.is_active: bool = False
        self.is_on_break: bool = False

        self._study_seconds: float = 0.0     # Accumulated active study time
        self._break_seconds: float = 0.0     # Accumulated break time
        self._last_activity: float = time.time()
        self._break_count: int = 0
        self._inactivity_count: int = 0
        self._tasks_completed: int = 0
        self._subject: str = ""

        self._emotion_history: List[Dict] = []
        self._timer_thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

        # Callbacks
        self.on_inactivity: Optional[callable] = None
        self.on_break_suggestion: Optional[callable] = None

    def start(self, subject: str = "") -> int:
        """Start a new session."""
        with self._lock:
            if self.is_active:
                return self.session_id

            self._subject = subject
            self.start_time = datetime.now()
            self.is_active = True
            self.is_on_break = False
            self._study_seconds = 0.0
            self._break_seconds = 0.0
            self._break_count = 0
            self._inactivity_count = 0
            self._tasks_completed = 0
            self._emotion_history = []
            self._last_activity = time.time()

            self.session_id = storage.start_session(subject)
            print(f"[Session] Started (ID: {self.session_id}) for '{subject}'")

            # Start background timer
            self._timer_thread = threading.Thread(
                target=self._timer_loop, daemon=True
            )
            self._timer_thread.start()

            return self.session_id

    def end(self) -> Dict:
        """End the current session and return summary."""
        with self._lock:
            if not self.is_active:
                return {}

            self.is_active = False
            duration_mins = self._study_seconds / 60

            storage.end_session(
                self.session_id,
                tasks_completed=self._tasks_completed,
                break_count=self._break_count,
                inactivity_count=self._inactivity_count
            )

            summary = self._build_summary()
            print(f"[Session] Ended. Duration: {duration_mins:.1f} min")
            return summary

    def pause(self):
        """Start a break period."""
        if not self.is_active or self.is_on_break:
            return
        self.is_on_break = True
        self._break_count += 1
        self._break_start = time.time()
        print("[Session] Break started.")

    def resume(self):
        """End break, return to study."""
        if not self.is_on_break:
            return
        self.is_on_break = False
        break_elapsed = time.time() - getattr(self, '_break_start', time.time())
        self._break_seconds += break_elapsed
        self._last_activity = time.time()
        print(f"[Session] Resumed after {break_elapsed/60:.1f} min break.")

    def record_activity(self):
        """Call when user performs an action (voice command, etc.)."""
        self._last_activity = time.time()

    def log_emotion(self, emotion: str, confidence: float):
        """Log an emotion snapshot to this session."""
        if not self.is_active:
            return
        snap = {
            "emotion": emotion,
            "confidence": confidence,
            "timestamp": datetime.now().isoformat(),
            "study_minute": int(self._study_seconds / 60)
        }
        self._emotion_history.append(snap)
        if self.session_id:
            storage.log_emotion_snapshot(self.session_id, emotion, confidence)

    def complete_task(self):
        """Record a completed task."""
        self._tasks_completed += 1
        self.record_activity()

    def get_status(self) -> Dict:
        """Get real-time session status."""
        if not self.is_active:
            return {"active": False}

        study_mins = self._study_seconds / 60
        break_mins = self._break_seconds / 60
        inactive_secs = time.time() - self._last_activity

        return {
            "active": True,
            "session_id": self.session_id,
            "subject": self._subject,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "study_minutes": round(study_mins, 1),
            "break_minutes": round(break_mins, 1),
            "break_count": self._break_count,
            "tasks_completed": self._tasks_completed,
            "inactivity_seconds": round(inactive_secs, 0),
            "is_on_break": self.is_on_break,
            "emotion_snapshots": len(self._emotion_history),
            "last_emotion": self._emotion_history[-1]["emotion"] if self._emotion_history else "unknown"
        }

    def get_voice_status(self) -> str:
        """Return a voice-friendly status string."""
        status = self.get_status()
        if not status.get("active"):
            return "No active session right now."

        mins = status["study_minutes"]
        if mins < 1:
            time_str = "just started"
        elif mins < 60:
            time_str = f"{int(mins)} minute{'s' if mins != 1 else ''}"
        else:
            hours = int(mins // 60)
            rem = int(mins % 60)
            time_str = f"{hours} hour{'s' if hours != 1 else ''} and {rem} minutes"

        parts = [f"You've been studying for {time_str}"]
        if status["subject"]:
            parts[0] += f", working on {status['subject']}"
        if status["break_count"] > 0:
            parts.append(f"you've taken {status['break_count']} break{'s' if status['break_count']!=1 else ''}")
        if status["tasks_completed"] > 0:
            parts.append(f"completed {status['tasks_completed']} task{'s' if status['tasks_completed']!=1 else ''}")
        if status["last_emotion"] not in ("unknown", "neutral"):
            parts.append(f"you seem {status['last_emotion']}")

        return ". ".join(parts) + "."

    def _timer_loop(self):
        """Background loop updating study/break time."""
        last_tick = time.time()
        last_break_suggestion = time.time()

        while self.is_active:
            time.sleep(1)
            now = time.time()
            elapsed = now - last_tick
            last_tick = now

            if self.is_on_break:
                self._break_seconds += elapsed
            else:
                self._study_seconds += elapsed

            # Inactivity check
            inactive = now - self._last_activity
            if inactive >= INACTIVITY_THRESHOLD and not self.is_on_break:
                self._inactivity_count += 1
                self._last_activity = now  # reset to avoid spamming
                if self.on_inactivity:
                    self.on_inactivity(int(inactive / 60))

            # Break suggestion (every N minutes of study)
            study_mins = self._study_seconds / 60
            if (study_mins >= BREAK_SUGGESTION_INTERVAL and
                    not self.is_on_break and
                    now - last_break_suggestion > BREAK_SUGGESTION_INTERVAL * 60):
                last_break_suggestion = now
                if self.on_break_suggestion:
                    self.on_break_suggestion(int(study_mins))

    def _build_summary(self) -> Dict:
        study_mins = self._study_seconds / 60
        # Dominant emotion
        if self._emotion_history:
            freq = {}
            for snap in self._emotion_history:
                e = snap["emotion"]
                freq[e] = freq.get(e, 0) + 1
            dominant_emotion = max(freq, key=freq.get)
        else:
            dominant_emotion = "neutral"

        return {
            "session_id": self.session_id,
            "subject": self._subject,
            "duration_minutes": round(study_mins, 1),
            "break_minutes": round(self._break_seconds / 60, 1),
            "break_count": self._break_count,
            "tasks_completed": self._tasks_completed,
            "inactivity_count": self._inactivity_count,
            "dominant_emotion": dominant_emotion,
            "emotion_snapshots": len(self._emotion_history)
        }

    def get_voice_summary(self) -> str:
        """Voice-friendly session summary."""
        summary = self._build_summary()
        mins = summary["duration_minutes"]
        if mins < 60:
            duration_str = f"{int(mins)} minutes"
        else:
            hours = int(mins // 60)
            rem = int(mins % 60)
            duration_str = f"{hours} hour{'s' if hours>1 else ''}" + (
                f" and {rem} minutes" if rem > 0 else ""
            )

        parts = [
            f"Great session! You studied for {duration_str}",
            f"took {summary['break_count']} break{'s' if summary['break_count']!=1 else ''}",
        ]
        if summary["tasks_completed"] > 0:
            parts.append(f"completed {summary['tasks_completed']} task{'s' if summary['tasks_completed']!=1 else ''}")
        if summary["dominant_emotion"] not in ("neutral",):
            parts.append(f"and your overall mood was {summary['dominant_emotion']}")

        return ". ".join(parts) + ". Keep it up!"