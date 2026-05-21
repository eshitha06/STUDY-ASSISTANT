"""
StudyMind - User Profile Module
Phase 6: User Profile & Personalization
"""

import os
import sys
from datetime import datetime
from typing import Dict, Any, Optional

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import PROFILE_PATH
from modules.storage import load_json, save_json

DEFAULT_PROFILE = {
    "name": "Student",
    "age": 20,
    "occupation": "Student",
    "field_of_study": "General",
    "institution": "",
    "preferences": {
        "preferred_study_time": "morning",   # morning | afternoon | evening | night
        "session_length_minutes": 50,
        "break_length_minutes": 10,
        "daily_study_goal_hours": 6,
        "tts_speed": "normal",               # slow | normal | fast
        "voice_feedback": True,
        "emotion_detection": True,
        "notification_frequency": "medium"   # low | medium | high
    },
    "learning_style": "mixed",               # visual | auditory | kinesthetic | mixed
    "weak_subjects": [],
    "strong_subjects": [],
    "created_at": datetime.now().isoformat(),
    "last_updated": datetime.now().isoformat(),
    # Adaptive learning data
    "adaptive": {
        "avg_productive_hour": 10,
        "avg_session_duration": 50,
        "common_emotion": "neutral",
        "break_compliance_rate": 0.7,
        "total_sessions": 0,
        "total_study_hours": 0.0
    }
}


class UserProfile:
    def __init__(self):
        self._data = load_json(PROFILE_PATH, DEFAULT_PROFILE.copy())
        # Ensure all keys exist (upgrade old profiles)
        self._merge_defaults()

    def _merge_defaults(self):
        """Ensure new keys are added to existing profiles."""
        def deep_merge(base, update):
            for key, val in base.items():
                if key not in update:
                    update[key] = val
                elif isinstance(val, dict) and isinstance(update[key], dict):
                    deep_merge(val, update[key])
        deep_merge(DEFAULT_PROFILE, self._data)
        self.save()

    def save(self):
        self._data["last_updated"] = datetime.now().isoformat()
        save_json(PROFILE_PATH, self._data)

    def get(self, key: str, default=None):
        return self._data.get(key, default)

    def set(self, key: str, value: Any):
        self._data[key] = value
        self.save()

    def get_preference(self, key: str, default=None):
        return self._data.get("preferences", {}).get(key, default)

    def set_preference(self, key: str, value: Any):
        if "preferences" not in self._data:
            self._data["preferences"] = {}
        self._data["preferences"][key] = value
        self.save()

    def update_adaptive(self, key: str, value: Any):
        if "adaptive" not in self._data:
            self._data["adaptive"] = {}
        self._data["adaptive"][key] = value
        self.save()

    def increment_sessions(self, duration_minutes: float):
        adaptive = self._data.get("adaptive", {})
        adaptive["total_sessions"] = adaptive.get("total_sessions", 0) + 1
        adaptive["total_study_hours"] = round(
            adaptive.get("total_study_hours", 0) + duration_minutes / 60, 2
        )
        # Rolling average session duration
        n = adaptive["total_sessions"]
        old_avg = adaptive.get("avg_session_duration", 50)
        adaptive["avg_session_duration"] = round(
            (old_avg * (n - 1) + duration_minutes) / n, 1
        )
        self._data["adaptive"] = adaptive
        self.save()

    def update_common_emotion(self, emotion: str):
        """Simple frequency tracking of emotions."""
        adaptive = self._data.get("adaptive", {})
        freq = adaptive.get("emotion_freq", {})
        freq[emotion] = freq.get(emotion, 0) + 1
        adaptive["emotion_freq"] = freq
        # Update most common emotion
        adaptive["common_emotion"] = max(freq, key=freq.get)
        self._data["adaptive"] = adaptive
        self.save()

    def get_summary(self) -> str:
        """Return a human-readable profile summary."""
        p = self._data
        a = p.get("adaptive", {})
        pref = p.get("preferences", {})
        return (
            f"Name: {p.get('name')}, Age: {p.get('age')}, "
            f"Field: {p.get('field_of_study')}, "
            f"Preferred time: {pref.get('preferred_study_time', 'morning')}, "
            f"Total sessions: {a.get('total_sessions', 0)}, "
            f"Total hours: {a.get('total_study_hours', 0)}"
        )

    def is_setup_complete(self) -> bool:
        return self._data.get("name", "Student") != "Student"

    @property
    def data(self) -> Dict:
        return self._data


# Singleton instance
_profile_instance: Optional[UserProfile] = None

def get_profile() -> UserProfile:
    global _profile_instance
    if _profile_instance is None:
        _profile_instance = UserProfile()
    return _profile_instance


def setup_profile_interactive() -> UserProfile:
    """CLI-based profile setup for first-time users."""
    print("\n🎓 Welcome to StudyMind! Let's set up your profile.\n")
    profile = get_profile()

    name = input("Your name: ").strip() or "Student"
    age = input("Your age: ").strip()
    field = input("Field of study (e.g., Computer Science, Medicine): ").strip() or "General"
    institution = input("Institution/University (optional): ").strip()

    print("\nPreferred study time:")
    print("  1. Morning (6am-12pm)")
    print("  2. Afternoon (12pm-6pm)")
    print("  3. Evening (6pm-10pm)")
    print("  4. Night (10pm-2am)")
    time_choice = input("Choice (1-4): ").strip()
    time_map = {"1": "morning", "2": "afternoon", "3": "evening", "4": "night"}
    preferred_time = time_map.get(time_choice, "morning")

    session_len = input("Preferred session length in minutes (default 50): ").strip()
    session_len = int(session_len) if session_len.isdigit() else 50

    profile.set("name", name)
    profile.set("age", int(age) if age.isdigit() else 20)
    profile.set("field_of_study", field)
    profile.set("institution", institution)
    profile.set_preference("preferred_study_time", preferred_time)
    profile.set_preference("session_length_minutes", session_len)

    print(f"\n✅ Profile created for {name}! Let's start studying.\n")
    return profile