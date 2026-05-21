"""
StudyMind - Voice Processing Module (Updated)
1. True voice output via pyttsx3 (speaks through speakers)
2. Voice selection — list, preview, switch system voices
3. Settings persisted to user profile JSON
"""

import os
import sys
import time
import threading
from typing import Optional, Callable, List, Dict

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import TTS_RATE, TTS_VOLUME


def get_available_voices() -> List[Dict]:
    try:
        import pyttsx3
        engine = pyttsx3.init()
        raw = engine.getProperty('voices')
        engine.stop()
        voices = []
        for i, v in enumerate(raw):
            name = v.name or f"Voice {i}"
            lang = ""
            if v.languages:
                try:
                    lang = v.languages[0].decode("utf-8", errors="ignore") if isinstance(v.languages[0], bytes) else str(v.languages[0])
                except:
                    lang = "en"
            female_kw = ["zira","victoria","samantha","karen","moira","fiona","veena","hazel","susan"]
            gender = "Female" if any(k in name.lower() for k in female_kw) else "Male"
            short = name.split(" - ")[-1] if " - " in name else name
            voices.append({"index": i, "id": v.id, "name": name, "lang": lang, "gender": gender, "short_name": short})
        return voices
    except Exception as e:
        print(f"[Voice Registry] {e}")
        return []


class TTSEngine:
    def __init__(self, profile=None):
        self._engine = None
        self._lock = threading.Lock()
        self._profile = profile
        self._current_voice_id = None
        self._rate = TTS_RATE
        self._volume = TTS_VOLUME
        self._backend = "none"
        self._init_engine()
        self._load_settings()

    def _init_engine(self):
        try:
            import pyttsx3
            self._engine = pyttsx3.init()
            self._backend = "pyttsx3"
            print("[TTS] pyttsx3 ready — voice output active.")
        except Exception as e:
            print(f"[TTS] pyttsx3 unavailable ({e}), using gTTS fallback.")
            self._backend = "gtts"

    def _load_settings(self):
        if self._profile:
            s = self._profile.data.get("tts_settings", {})
            self._rate = s.get("rate", TTS_RATE)
            self._volume = s.get("volume", TTS_VOLUME)
            self._current_voice_id = s.get("voice_id", None)
        self._apply_settings()

    def _apply_settings(self):
        if self._backend != "pyttsx3" or not self._engine:
            return
        try:
            self._engine.setProperty('rate', self._rate)
            self._engine.setProperty('volume', self._volume)
            if self._current_voice_id:
                self._engine.setProperty('voice', self._current_voice_id)
        except Exception as e:
            print(f"[TTS] apply error: {e}")

    def _save_settings(self):
        if self._profile:
            self._profile.set("tts_settings", {"rate": self._rate, "volume": self._volume, "voice_id": self._current_voice_id})

    def speak(self, text: str, block: bool = True):
        if not text:
            return
        print(f"[Assistant speaks] {text}")
        if self._backend == "pyttsx3" and self._engine:
            try:
                with self._lock:
                    self._engine.say(text)
                    self._engine.runAndWait()
                return
            except Exception as e:
                print(f"[TTS] speak error: {e}")
        self._speak_gtts(text)

    def _speak_gtts(self, text: str):
        try:
            from gtts import gTTS
            import tempfile, subprocess, platform
            tts = gTTS(text=text, lang='en', slow=False)
            with tempfile.NamedTemporaryFile(suffix='.mp3', delete=False) as f:
                fname = f.name
            tts.save(fname)
            system = platform.system()
            if system == "Darwin":   subprocess.call(["afplay", fname])
            elif system == "Linux":  subprocess.call(["mpg123", "-q", fname])
            else:                    os.startfile(fname)
            try: os.unlink(fname)
            except: pass
        except Exception as e:
            print(f"[TTS] gTTS error: {e}")

    def set_voice_by_index(self, index: int) -> bool:
        voices = get_available_voices()
        if 0 <= index < len(voices):
            self._current_voice_id = voices[index]["id"]
            self._apply_settings()
            self._save_settings()
            print(f"[TTS] Voice -> {voices[index]['name']}")
            return True
        return False

    def set_voice_by_id(self, voice_id: str) -> bool:
        self._current_voice_id = voice_id
        self._apply_settings()
        self._save_settings()
        return True

    def preview_voice(self, voice_id: str, text: str = "Hello! I am your StudyMind assistant."):
        old_id = self._current_voice_id
        self.set_voice_by_id(voice_id)
        self.speak(text)
        if old_id:
            self.set_voice_by_id(old_id)

    def get_current_voice_info(self) -> Optional[Dict]:
        voices = get_available_voices()
        for v in voices:
            if v["id"] == self._current_voice_id:
                return v
        return voices[0] if voices else None

    def set_rate(self, rate: int):
        self._rate = max(80, min(300, rate))
        if self._backend == "pyttsx3" and self._engine:
            self._engine.setProperty('rate', self._rate)
        self._save_settings()

    def set_volume(self, volume: float):
        self._volume = max(0.0, min(1.0, volume))
        if self._backend == "pyttsx3" and self._engine:
            self._engine.setProperty('volume', self._volume)
        self._save_settings()

    @property
    def rate(self): return self._rate
    @property
    def volume(self): return self._volume
    @property
    def backend(self): return self._backend

    def stop(self):
        if self._backend == "pyttsx3" and self._engine:
            try: self._engine.stop()
            except: pass


class STTEngine:
    def __init__(self):
        self._recognizer = None
        self._microphone = None
        self._init_engine()

    def _init_engine(self):
        try:
            import speech_recognition as sr
            self._recognizer = sr.Recognizer()
            self._microphone = sr.Microphone()
            with self._microphone as source:
                self._recognizer.adjust_for_ambient_noise(source, duration=1)
            self._backend = "google"
            print("[STT] SpeechRecognition ready.")
        except Exception as e:
            print(f"[STT] Failed: {e}")
            self._backend = "none"

    def listen(self, timeout: float = 5.0, phrase_timeout: float = 10.0) -> Optional[str]:
        if self._backend == "none":
            return None
        try:
            import speech_recognition as sr
            with self._microphone as source:
                print("[STT] Listening...")
                audio = self._recognizer.listen(source, timeout=timeout, phrase_time_limit=phrase_timeout)
            text = self._recognizer.recognize_google(audio)
            print(f"[STT] Heard: {text}")
            return text.lower().strip()
        except:
            return None

    def listen_for_wake_word(self, wake_words: list, timeout: float = 3.0) -> bool:
        text = self.listen(timeout=timeout, phrase_timeout=5.0)
        return bool(text and any(w in text for w in wake_words))


COMMAND_MAP = {
    "start_session":  ["start session", "begin session", "start studying", "let's study"],
    "end_session":    ["end session", "stop session", "finish session", "done studying"],
    "pause_session":  ["pause", "take a break", "break time", "i need a break"],
    "resume_session": ["resume", "continue", "i'm back", "back to study"],
    "pending_tasks":  ["what tasks", "pending tasks", "what assignments", "any assignments"],
    "pending_topics": ["what topics", "topics left", "pending topics", "what to study", "what's left"],
    "upcoming_exams": ["upcoming exams", "any exams", "exam schedule", "when is my exam"],
    "priority_task":  ["what should i study", "what to prioritize", "most important", "suggest task"],
    "session_status": ["how long", "session status", "time studied", "how much time"],
    "today_stats":    ["today's stats", "today stats", "how did i do", "daily summary"],
    "emotion_check":  ["how am i doing", "my mood", "am i focused"],
    "list_voices":    ["list voices", "available voices", "change voice", "voice options"],
    "help":           ["help", "what can you do", "commands"],
    "motivation":     ["motivate me", "i'm tired", "encourage me", "feeling low"],
}


def parse_command(text: str) -> Optional[str]:
    if not text:
        return None
    text = text.lower().strip()
    for command, phrases in COMMAND_MAP.items():
        for phrase in phrases:
            if phrase in text:
                return command
    return None


def get_command_help() -> str:
    return (
        "Here are things you can say: Start session, End session, Pause, Resume. "
        "What tasks are pending, What topics are left, Upcoming exams. "
        "What should I study, Session status, Today stats. "
        "List voices to see voice options. Motivate me. Help."
    )


class VoiceLoop:
    WAKE_WORDS = ["hey study", "study mind", "assistant"]

    def __init__(self, tts: TTSEngine, stt: STTEngine, command_handler: Callable):
        self.tts = tts
        self.stt = stt
        self.command_handler = command_handler
        self._running = False

    def run(self, use_wake_word: bool = False):
        self._running = True
        self.tts.speak("StudyMind is ready. Say help to hear available commands.")
        while self._running:
            try:
                if use_wake_word:
                    if not self.stt.listen_for_wake_word(self.WAKE_WORDS):
                        continue
                    self.tts.speak("Yes?")
                text = self.stt.listen()
                if not text:
                    continue
                command = parse_command(text)
                self.command_handler(command or "free_text", text)
            except KeyboardInterrupt:
                self._running = False
            except Exception as e:
                print(f"[VoiceLoop] {e}")
                time.sleep(1)

    def stop(self):
        self._running = False