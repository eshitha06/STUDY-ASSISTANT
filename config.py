"""
StudyMind AI Assistant - Configuration
"""

import os

# Paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "studymind.db")
PROFILE_PATH = os.path.join(DATA_DIR, "user_profile.json")
ACADEMIC_PATH = os.path.join(DATA_DIR, "academic_data.json")
SESSION_LOG_PATH = os.path.join(DATA_DIR, "session_logs.json")

# Voice Settings
TTS_RATE = 160          # Words per minute
TTS_VOLUME = 1.0
TTS_VOICE_INDEX = 0     # 0 = first available voice

# Emotion Detection
EMOTION_CHECK_INTERVAL = 30    # seconds between emotion checks
EMOTION_CONFIDENCE_THRESHOLD = 0.4

# Session Settings
INACTIVITY_THRESHOLD = 300     # 5 minutes before inactivity alert
BREAK_SUGGESTION_INTERVAL = 50 # minutes of study before suggesting break
SHORT_BREAK_DURATION = 10      # minutes
LONG_BREAK_DURATION = 30       # minutes

# Decision Engine Weights
WEIGHT_EMOTION = 0.35
WEIGHT_TIME = 0.30
WEIGHT_ACADEMIC = 0.25
WEIGHT_PROFILE = 0.10

# Emotion Labels (DeepFace / rule-based fallback)
EMOTION_LABELS = ["happy", "neutral", "tired", "stressed", "focused", "distracted"]

# App Info
APP_NAME = "StudyMind"
APP_VERSION = "1.0.0"