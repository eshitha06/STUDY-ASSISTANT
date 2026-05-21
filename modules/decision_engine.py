"""
StudyMind - Decision Engine
Phase 5: Rule-based decision system combining emotion, time, academic, and profile data.
Designed to be extended with adaptive/ML logic in future phases.
"""

import os
import sys
import random
from datetime import datetime
from typing import Dict, Optional, List, Tuple

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import (
    WEIGHT_EMOTION, WEIGHT_TIME, WEIGHT_ACADEMIC, WEIGHT_PROFILE,
    BREAK_SUGGESTION_INTERVAL, SHORT_BREAK_DURATION, LONG_BREAK_DURATION
)


# ─── Suggestion Types ─────────────────────────────────────────────────

class SuggestionType:
    BREAK         = "break"
    REFOCUS       = "refocus"
    TASK_PRIORITY = "task_priority"
    REVISION      = "revision"
    MOTIVATION    = "motivation"
    HYDRATION     = "hydration"
    POSTURE       = "posture"
    PRAISE        = "praise"
    STRATEGY      = "strategy"
    WARNING       = "warning"
    TIRED         = "tired"


class Suggestion:
    def __init__(self, type_: str, message: str, priority: int = 1, action: Optional[str] = None):
        self.type = type_
        self.message = message
        self.priority = priority  # 1 (low) to 5 (critical)
        self.action = action      # optional: "pause", "refocus", etc.
        self.timestamp = datetime.now().isoformat()

    def __repr__(self):
        return f"Suggestion({self.type}, priority={self.priority}): {self.message[:50]}"


# ─── Message Banks ────────────────────────────────────────────────────

BREAK_MESSAGES = [
    "You've been working hard! Take a {duration}-minute break and come back refreshed.",
    "Your brain needs rest to consolidate what you've learned. Time for a {duration}-minute break.",
    "Excellent focus session! A short {duration}-minute break will boost your productivity.",
    "The Pomodoro method suggests a break now. Rest for {duration} minutes.",
]

REFOCUS_MESSAGES = [
    "Hey {name}, it looks like you've been inactive for a while. Ready to get back on track?",
    "Time to refocus, {name}! Your goals won't achieve themselves. Let's go!",
    "I noticed some inactivity. Take a deep breath and let's continue studying.",
    "You paused for a bit, {name}. What are we working on? Let's resume!",
]

TIRED_MESSAGES = [
    "You seem a bit tired, {name}. Consider a short power nap or take a 10-minute break.",
    "I can see you're feeling fatigued. Stand up, stretch, and splash some water on your face.",
    "Tiredness detected. A short walk or a coffee break might help you recharge.",
    "Your focus seems to be dropping. Don't push too hard — a brief rest will help you more.",
]

STRESSED_MESSAGES = [
    "You seem stressed, {name}. Take 5 deep breaths: inhale for 4, hold for 4, exhale for 4.",
    "I sense some stress. Remember: you've got this! Break your task into smaller chunks.",
    "Feeling overwhelmed? Focus on just ONE task at a time. What's the most urgent?",
    "Stress is normal before exams. A short mindfulness exercise can help — close your eyes for 2 minutes.",
]

MOTIVATED_MESSAGES = [
    "You're doing amazing, {name}! Your consistency is building real momentum.",
    "Every minute you study is an investment in your future. Keep going!",
    "Great focus, {name}! You're ahead of where many students would be right now.",
    "Remember why you started, {name}. Your effort today shapes your success tomorrow.",
    "You've got this! The struggle you feel right now is growth in disguise.",
]

REVISION_MESSAGES = [
    "Your {subject} exam is coming up soon! This is a great time for revision.",
    "Only {days} days until your {subject} exam. I'd recommend reviewing your notes today.",
    "Revision time for {subject}! Focus on weak areas and practice past questions.",
]

STRATEGY_MESSAGES = {
    "morning": "You're studying in the morning — great for complex topics that need deep focus.",
    "afternoon": "Afternoon sessions are good for practice problems and active recall.",
    "evening": "Evening is ideal for review and organizing notes from the day.",
    "night": "Late night studying — make sure your environment is well-lit and you're hydrated.",
}

PRAISE_MESSAGES = [
    "Wonderful! You've been studying consistently. That's how experts are made.",
    "You've completed {tasks} tasks today. Excellent productivity!",
    "You're on a roll! Keep this momentum going.",
]

HYDRATION_MESSAGES = [
    "Have you had water recently? Hydration is key for brain performance.",
    "Quick reminder: drink some water. Your brain is 75% water!",
    "Taking care of yourself is part of studying smart. Grab a glass of water.",
]

POSTURE_MESSAGES = [
    "Check your posture! Sit up straight to improve blood flow to your brain.",
    "Quick posture check, {name}. Adjust your screen height and sit comfortably.",
    "Your back will thank you — take 30 seconds to stretch and realign your posture.",
]


# ─── Decision Engine ──────────────────────────────────────────────────

class DecisionEngine:
    """
    Combines inputs from multiple modules to generate contextual suggestions.
    Rule-based logic with extensible architecture for future ML integration.
    """

    def __init__(self, profile=None, academic=None, session=None):
        self.profile = profile    # UserProfile instance
        self.academic = academic  # AcademicTracker instance
        self.session = session    # SessionTracker instance
        self._suggestion_history: List[str] = []
        self._last_suggestion_time: Dict[str, float] = {}

    def evaluate(self) -> Optional[Suggestion]:
        """
        Main evaluation method. Returns the highest-priority suggestion,
        or None if no action is needed.
        """
        import time
        now = time.time()

        signals = self._gather_signals()
        candidates = self._generate_candidates(signals)

        if not candidates:
            return None

        # Sort by priority, filter out recently given suggestions
        candidates.sort(key=lambda s: s.priority, reverse=True)
        for suggestion in candidates:
            last_given = self._last_suggestion_time.get(suggestion.type, 0)
            cooldown = self._get_cooldown(suggestion.type)
            if now - last_given >= cooldown:
                self._last_suggestion_time[suggestion.type] = now
                return suggestion

        return None

    def _gather_signals(self) -> Dict:
        """Collect data from all modules."""
        signals = {
            "emotion": "neutral",
            "emotion_confidence": 0.5,
            "study_minutes": 0,
            "is_on_break": False,
            "inactivity_seconds": 0,
            "tasks_completed": 0,
            "break_count": 0,
            "pending_assignments": 0,
            "urgent_exams": 0,
            "next_exam_days": 999,
            "next_exam_subject": "",
            "preferred_time": "morning",
            "session_length_pref": 50,
            "name": "Student",
            "hour_of_day": datetime.now().hour,
            "total_sessions": 0
        }

        if self.session:
            status = self.session.get_status()
            signals.update({
                "study_minutes": status.get("study_minutes", 0),
                "is_on_break": status.get("is_on_break", False),
                "inactivity_seconds": status.get("inactivity_seconds", 0),
                "tasks_completed": status.get("tasks_completed", 0),
                "break_count": status.get("break_count", 0),
                "emotion": status.get("last_emotion", "neutral"),
            })

        if self.profile:
            pref = self.profile.data.get("preferences", {})
            adaptive = self.profile.data.get("adaptive", {})
            signals.update({
                "name": self.profile.get("name", "Student"),
                "preferred_time": pref.get("preferred_study_time", "morning"),
                "session_length_pref": pref.get("session_length_minutes", 50),
                "total_sessions": adaptive.get("total_sessions", 0),
            })

        if self.academic:
            exams = self.academic.get_upcoming_exams(7)
            assignments = self.academic.get_pending_assignments()
            overdue = [a for a in assignments if self.academic._is_overdue(a["due_date"])]
            signals.update({
                "pending_assignments": len(assignments),
                "overdue_assignments": len(overdue),
                "urgent_exams": len([e for e in exams if self.academic._days_until(e["exam_date"]) <= 3]),
                "next_exam_days": self.academic._days_until(exams[0]["exam_date"]) if exams else 999,
                "next_exam_subject": exams[0]["subject_name"] if exams else "",
            })

        return signals

    def _generate_candidates(self, signals: Dict) -> List[Suggestion]:
        """Generate potential suggestions based on current signals."""
        candidates = []
        name = signals["name"]
        emotion = signals["emotion"]
        study_mins = signals["study_minutes"]
        pref_length = signals["session_length_pref"]

        # ── CRITICAL: Inactivity alert ─────────────────────────────
        if signals["inactivity_seconds"] >= 300 and not signals["is_on_break"]:
            inactive_mins = int(signals["inactivity_seconds"] / 60)
            msg = random.choice(REFOCUS_MESSAGES).format(name=name)
            candidates.append(Suggestion(SuggestionType.REFOCUS, msg, priority=5, action="refocus"))

        # ── CRITICAL: Overdue assignments ──────────────────────────
        if signals.get("overdue_assignments", 0) > 0:
            candidates.append(Suggestion(
                SuggestionType.WARNING,
                f"Alert: you have {signals['overdue_assignments']} overdue assignment(s)! "
                f"Please prioritize completing them today.",
                priority=5
            ))

        # ── HIGH: Tired/stressed emotion ───────────────────────────
        if emotion == "tired":
            msg = random.choice(TIRED_MESSAGES).format(name=name)
            candidates.append(Suggestion(SuggestionType.BREAK, msg, priority=4, action="pause"))

        elif emotion == "stressed":
            msg = random.choice(STRESSED_MESSAGES).format(name=name)
            candidates.append(Suggestion(SuggestionType.MOTIVATION, msg, priority=4))

        # ── HIGH: Urgent exam revision ─────────────────────────────
        if signals["urgent_exams"] > 0 and signals["next_exam_days"] <= 3:
            msg = random.choice(REVISION_MESSAGES).format(
                subject=signals["next_exam_subject"],
                days=signals["next_exam_days"]
            )
            candidates.append(Suggestion(SuggestionType.REVISION, msg, priority=4))

        # ── MEDIUM: Break time ─────────────────────────────────────
        if study_mins >= pref_length and not signals["is_on_break"]:
            break_type = LONG_BREAK_DURATION if signals["break_count"] >= 3 else SHORT_BREAK_DURATION
            msg = random.choice(BREAK_MESSAGES).format(duration=break_type)
            candidates.append(Suggestion(SuggestionType.BREAK, msg, priority=3, action="pause"))

        # ── MEDIUM: Exam coming in 7 days ─────────────────────────
        elif 3 < signals["next_exam_days"] <= 7 and signals["next_exam_subject"]:
            msg = random.choice(REVISION_MESSAGES).format(
                subject=signals["next_exam_subject"],
                days=signals["next_exam_days"]
            )
            candidates.append(Suggestion(SuggestionType.REVISION, msg, priority=3))

        # ── MEDIUM: Posture reminder every 30 min ─────────────────
        if int(study_mins) % 30 == 0 and study_mins > 0:
            msg = random.choice(POSTURE_MESSAGES).format(name=name)
            candidates.append(Suggestion(SuggestionType.POSTURE, msg, priority=2))

        # ── LOW: Hydration reminder every 45 min ──────────────────
        if int(study_mins) % 45 == 0 and study_mins > 0:
            candidates.append(Suggestion(
                SuggestionType.HYDRATION,
                random.choice(HYDRATION_MESSAGES),
                priority=2
            ))

        # ── LOW: Praise for task completion ───────────────────────
        if signals["tasks_completed"] > 0 and signals["tasks_completed"] % 3 == 0:
            msg = random.choice(PRAISE_MESSAGES).format(
                tasks=signals["tasks_completed"], name=name
            )
            candidates.append(Suggestion(SuggestionType.PRAISE, msg, priority=2))

        # ── LOW: Study time strategy ───────────────────────────────
        if study_mins < 5 and signals["total_sessions"] < 3:
            time_key = self._get_time_of_day(signals["hour_of_day"])
            if time_key in STRATEGY_MESSAGES:
                candidates.append(Suggestion(
                    SuggestionType.STRATEGY,
                    STRATEGY_MESSAGES[time_key],
                    priority=1
                ))

        # ── DEFAULT: Motivation if nothing else ───────────────────
        if not candidates or all(c.priority <= 1 for c in candidates):
            if emotion == "happy":
                candidates.append(Suggestion(
                    SuggestionType.PRAISE,
                    f"You're looking focused and happy, {name}! That's the ideal study state.",
                    priority=1
                ))

        return candidates

    def get_motivation(self) -> str:
        """Generate a motivational message on demand."""
        name = self.profile.get("name", "Student") if self.profile else "Student"
        return random.choice(MOTIVATED_MESSAGES).format(name=name)

    def _get_cooldown(self, suggestion_type: str) -> float:
        """Return cooldown in seconds for each suggestion type."""
        cooldowns = {
            SuggestionType.BREAK:         600,   # 10 min
            SuggestionType.REFOCUS:       300,   # 5 min
            SuggestionType.TIRED:         600,
            SuggestionType.MOTIVATION:    300,
            SuggestionType.REVISION:      1800,  # 30 min
            SuggestionType.POSTURE:       1800,
            SuggestionType.HYDRATION:     2700,  # 45 min
            SuggestionType.PRAISE:        600,
            SuggestionType.STRATEGY:      3600,  # 1 hour
            SuggestionType.WARNING:       1800,
        }
        return cooldowns.get(suggestion_type, 300)

    def _get_time_of_day(self, hour: int) -> str:
        if 6 <= hour < 12:
            return "morning"
        elif 12 <= hour < 18:
            return "afternoon"
        elif 18 <= hour < 22:
            return "evening"
        else:
            return "night"

    def get_study_plan(self) -> str:
        """Generate a voice-friendly study plan for the day."""
        if not self.academic:
            return "I need academic data to create a study plan. Please add your subjects and topics first."

        priority = self.academic.get_priority_suggestion()
        exams = self.academic.get_exam_summary()
        stats = storage.get_today_stats() if hasattr(storage, 'get_today_stats') else {}

        plan = f"Here's your study plan: {priority} {exams}"
        if stats.get("total_mins", 0) > 0:
            plan += f" You've already studied {int(stats['total_mins'])} minutes today. Great start!"

        return plan


# Import storage here to avoid circular imports
from modules import storage