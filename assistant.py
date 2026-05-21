"""
StudyMind - Main Assistant Core
Phase 8: Integration — ties all modules together into the unified system loop.
"""

import os
import sys
import time
import threading
from datetime import datetime
from typing import Optional

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from config import (
    APP_NAME, APP_VERSION, EMOTION_CHECK_INTERVAL, DATA_DIR
)
from modules.storage import init_database, get_today_stats
from modules.user_profile import get_profile, setup_profile_interactive
from modules.voice import TTSEngine, STTEngine, VoiceLoop, parse_command, get_command_help
from modules.emotion import EmotionDetector, EmotionHistory
from modules.academic import AcademicTracker
from modules.session_tracker import SessionTracker
from modules.decision_engine import DecisionEngine


class StudyMindAssistant:
    """
    Central coordinator for the StudyMind AI Assistant.
    Manages all modules and the real-time interaction loop.
    """

    def __init__(self, voice_enabled: bool = True, emotion_enabled: bool = True):
        print(f"\n{'='*50}")
        print(f"  {APP_NAME} AI Assistant v{APP_VERSION}")
        print(f"{'='*50}\n")

        # Initialize storage first
        init_database()

        # Core modules
        self.profile = get_profile()
        self.academic = AcademicTracker()
        self.session = SessionTracker()
        self.emotion_history = EmotionHistory()

        # Voice modules (optional in Streamlit mode)
        self.voice_enabled = voice_enabled
        self.tts: Optional[TTSEngine] = None
        self.stt: Optional[STTEngine] = None
        self.voice_loop: Optional[VoiceLoop] = None

        if voice_enabled:
            self.tts = TTSEngine()
            self.stt = STTEngine()

        # Emotion detection
        self.emotion_enabled = emotion_enabled
        self.emotion_detector: Optional[EmotionDetector] = None
        if emotion_enabled:
            self.emotion_detector = EmotionDetector(
                on_emotion=self._on_emotion_detected
            )

        # Decision engine
        self.decision_engine = DecisionEngine(
            profile=self.profile,
            academic=self.academic,
            session=self.session
        )

        # Session callbacks
        self.session.on_inactivity = self._on_inactivity
        self.session.on_break_suggestion = self._on_break_suggestion

        # Proactive suggestion thread
        self._suggestion_thread: Optional[threading.Thread] = None
        self._running = False

        print(f"[{APP_NAME}] Ready. Welcome back, {self.profile.get('name')}!")

    def speak(self, text: str):
        """Speak text (if TTS enabled) and always print."""
        if self.tts and self.voice_enabled:
            self.tts.speak(text)
        else:
            print(f"[{APP_NAME}] {text}")

    def start_voice_loop(self, use_wake_word: bool = False):
        """Start the voice interaction loop (blocking)."""
        if not self.voice_enabled or not self.stt or not self.tts:
            print("[Assistant] Voice not available. Use Streamlit UI instead.")
            return

        self._running = True

        # Start emotion detection
        if self.emotion_detector:
            self.emotion_detector.start(interval=EMOTION_CHECK_INTERVAL)

        # Start proactive suggestion loop
        self._suggestion_thread = threading.Thread(
            target=self._proactive_loop, daemon=True
        )
        self._suggestion_thread.start()

        # Start voice loop
        self.voice_loop = VoiceLoop(
            tts=self.tts,
            stt=self.stt,
            command_handler=self.handle_command
        )
        self.voice_loop.run(use_wake_word=use_wake_word)

    def handle_command(self, command: str, raw_text: str = "") -> str:
        """
        Process a command and return the response text.
        Works for both voice and Streamlit UI.
        """
        self.session.record_activity()
        response = ""

        if command == "start_session":
            subject = self._extract_subject(raw_text) or ""
            self.session.start(subject=subject)
            name = self.profile.get("name", "Student")
            response = (
                f"Session started{', focusing on ' + subject if subject else ''}! "
                f"Good luck, {name}. I'll be monitoring your progress. "
                f"You can say 'end session' when you're done."
            )

        elif command == "end_session":
            if self.session.is_active:
                summary = self.session.end()
                duration = summary.get("duration_minutes", 0)
                self.profile.increment_sessions(duration)
                response = self.session.get_voice_summary()
            else:
                response = "No active session to end. Say 'start session' to begin studying."

        elif command == "pause_session":
            if self.session.is_active:
                self.session.pause()
                pref = self.profile.get_preference("break_length_minutes", 10)
                response = f"Break time! Relax for {pref} minutes and come back refreshed."
            else:
                response = "Start a session first to take breaks."

        elif command == "resume_session":
            if self.session.is_active and self.session.is_on_break:
                self.session.resume()
                response = "Welcome back! Let's continue where we left off."
            else:
                response = "You're not currently on a break."

        elif command == "pending_tasks":
            response = self.academic.get_pending_tasks_summary()

        elif command == "pending_topics":
            subject = self._extract_subject(raw_text)
            response = self.academic.get_topic_summary(subject)

        elif command == "upcoming_exams":
            response = self.academic.get_exam_summary()

        elif command == "priority_task":
            response = self.academic.get_priority_suggestion()

        elif command == "session_status":
            if self.session.is_active:
                response = self.session.get_voice_status()
            else:
                stats = get_today_stats()
                mins = stats.get("total_mins", 0) or 0
                sessions = stats.get("session_count", 0) or 0
                response = (
                    f"No active session right now. "
                    f"Today you've studied for {int(mins)} minutes across {sessions} session{'s' if sessions != 1 else ''}."
                )

        elif command == "today_stats":
            stats = get_today_stats()
            mins = stats.get("total_mins", 0) or 0
            sessions = stats.get("session_count", 0) or 0
            tasks = stats.get("tasks_done", 0) or 0
            response = (
                f"Today's summary: {int(mins)} minutes of study, "
                f"{sessions} session{'s' if sessions != 1 else ''} completed, "
                f"{tasks} task{'s' if tasks != 1 else ''} finished. "
            )
            if mins >= self.profile.get_preference("daily_study_goal_hours", 6) * 60:
                response += "You've hit your daily goal! Fantastic work!"
            elif mins > 0:
                goal_mins = self.profile.get_preference("daily_study_goal_hours", 6) * 60
                left = goal_mins - mins
                response += f"You need {int(left)} more minutes to hit your daily goal."

        elif command == "emotion_check":
            if self.emotion_detector:
                result = self.emotion_detector.get_current()
                emotion = result["emotion"]
                response = (
                    f"Based on what I can observe, you seem {emotion}. "
                    + self._emotion_tip(emotion)
                )
            else:
                response = "Emotion detection is not active. Enable your webcam to use this feature."

        elif command == "motivation":
            response = self.decision_engine.get_motivation()

        elif command == "help":
            response = get_command_help()

        elif command == "free_text":
            response = self._handle_free_text(raw_text)

        else:
            response = f"I heard '{raw_text}' but I'm not sure what to do with that. Try saying 'help'."

        self.speak(response)
        return response

    def _handle_free_text(self, text: str) -> str:
        """Handle unrecognized speech — try to extract meaning."""
        text = text.lower()

        # Subject extraction attempts
        if any(w in text for w in ["how many", "how much", "count"]):
            return self.academic.get_pending_tasks_summary()

        if any(w in text for w in ["tired", "exhausted", "sleepy", "fatigue"]):
            return self.decision_engine.get_motivation()

        if any(w in text for w in ["what", "suggest", "recommend", "should"]):
            return self.academic.get_priority_suggestion()

        return (
            "I didn't quite catch that. You can say things like: "
            "start session, end session, what tasks are pending, "
            "what should I study, or help."
        )

    def _extract_subject(self, text: str) -> Optional[str]:
        """Try to extract a subject name from raw command text."""
        text = text.lower()
        subjects = {s["name"].lower(): s["name"] for s in self.academic.get_subjects()}

        # Check if any known subject is mentioned
        for key, name in subjects.items():
            if key in text:
                return name

        # Common subject keywords
        subject_keywords = {
            "math": "Mathematics", "maths": "Mathematics",
            "physics": "Physics", "chemistry": "Chemistry",
            "cs": "Computer Science", "programming": "Computer Science",
            "english": "English", "history": "History",
            "biology": "Biology", "economics": "Economics"
        }
        for kw, subj in subject_keywords.items():
            if kw in text:
                return subj

        return None

    def _on_emotion_detected(self, emotion: str, confidence: float):
        """Callback when emotion is detected."""
        self.emotion_history.add(emotion, confidence)
        if self.session.is_active:
            self.session.log_emotion(emotion, confidence)
        self.profile.update_common_emotion(emotion)

    def _on_inactivity(self, inactive_minutes: int):
        """Callback when inactivity is detected."""
        name = self.profile.get("name", "Student")
        msg = (
            f"Hey {name}, you've been inactive for {inactive_minutes} minutes. "
            f"Ready to get back to studying?"
        )
        self.speak(msg)

    def _on_break_suggestion(self, study_minutes: int):
        """Callback when it's time for a break."""
        pref = self.profile.get_preference("break_length_minutes", 10)
        msg = (
            f"You've been studying for {study_minutes} minutes. "
            f"Great work! Consider taking a {pref}-minute break."
        )
        self.speak(msg)

    def _proactive_loop(self):
        """Background loop for proactive suggestions."""
        import time
        while self._running:
            time.sleep(60)  # Check every minute
            if self.session.is_active and not self.session.is_on_break:
                suggestion = self.decision_engine.evaluate()
                if suggestion:
                    self.speak(suggestion.message)

    def _emotion_tip(self, emotion: str) -> str:
        tips = {
            "happy":      "Great emotional state for studying! Keep it up.",
            "focused":    "Excellent! You're in the zone.",
            "neutral":    "Steady state — good for methodical work.",
            "tired":      "Consider taking a short break to recharge.",
            "stressed":   "Try some deep breathing before continuing.",
            "distracted": "Minimize distractions and refocus on one task.",
        }
        return tips.get(emotion, "Keep going!")

    def cleanup(self):
        """Clean up resources."""
        self._running = False
        if self.session.is_active:
            self.session.end()
        if self.emotion_detector:
            self.emotion_detector.stop()
        if self.tts:
            self.tts.stop()
        print(f"[{APP_NAME}] Goodbye!")


# ─── CLI Entry Point ──────────────────────────────────────────────────

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="StudyMind AI Assistant")
    parser.add_argument("--no-voice", action="store_true", help="Disable voice I/O")
    parser.add_argument("--no-emotion", action="store_true", help="Disable emotion detection")
    parser.add_argument("--seed", action="store_true", help="Seed sample academic data")
    parser.add_argument("--setup", action="store_true", help="Run profile setup")
    args = parser.parse_args()

    if args.setup:
        setup_profile_interactive()

    assistant = StudyMindAssistant(
        voice_enabled=not args.no_voice,
        emotion_enabled=not args.no_emotion
    )

    if args.seed:
        assistant.academic.seed_sample_data()
        print("[Assistant] Sample data loaded!")

    try:
        if not args.no_voice:
            assistant.start_voice_loop()
        else:
            print("Voice disabled. Use: python dashboard.py for the Streamlit UI")
    except KeyboardInterrupt:
        assistant.cleanup()