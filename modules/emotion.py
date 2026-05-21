"""
StudyMind - Emotion Detection Module (Fixed)
Fix: Persistent camera capture instead of open/close per frame
Fix: Better permission handling and warmup time
Fix: Focus scoring and timeline tracking
"""

import os
import sys
import time
import threading
from datetime import datetime
from typing import Optional, Dict, Callable, List

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import EMOTION_CHECK_INTERVAL, EMOTION_CONFIDENCE_THRESHOLD

DEEPFACE_TO_STUDYMIND = {
    "happy":   "happy",
    "neutral": "neutral",
    "sad":     "tired",
    "fear":    "stressed",
    "angry":   "stressed",
    "surprise":"focused",
    "disgust": "distracted"
}

# Focus score per emotion (0-100)
FOCUS_SCORES = {
    "focused":    95,
    "happy":      75,
    "neutral":    60,
    "tired":      25,
    "stressed":   30,
    "distracted": 15,
}


class EmotionDetector:
    """
    Persistent-camera emotion detector.
    Keeps VideoCapture open across frames to avoid permission/warmup issues.
    """

    def __init__(self, on_emotion: Optional[Callable[[str, float], None]] = None):
        self.on_emotion   = on_emotion
        self._current_emotion     = "neutral"
        self._current_confidence  = 0.0
        self._running     = False
        self._thread: Optional[threading.Thread] = None
        self._cap         = None          # persistent VideoCapture
        self._cap_lock    = threading.Lock()
        self._interval    = EMOTION_CHECK_INTERVAL
        self._last_check  = 0.0
        self._backend     = self._detect_backend()
        # Timeline: list of {emotion, confidence, focus_score, timestamp, minute}
        self._timeline: List[Dict] = []

    # ── Backend detection ──────────────────────────────────────────────
    def _detect_backend(self) -> str:
        try:
            from deepface import DeepFace   # noqa
            print("[Emotion] DeepFace backend available.")
            return "deepface"
        except ImportError:
            pass
        try:
            import mediapipe                # noqa
            import cv2                      # noqa
            print("[Emotion] MediaPipe backend available.")
            return "mediapipe"
        except ImportError:
            pass
        print("[Emotion] No CV backend — using mock mode.")
        return "mock"

    # ── Camera lifecycle ───────────────────────────────────────────────
    def _open_camera(self) -> bool:
        """Open and warm up the camera. Returns True on success."""
        import cv2
        with self._cap_lock:
            if self._cap and self._cap.isOpened():
                return True
            print("[Emotion] Opening camera...")
            cap = cv2.VideoCapture(0)
            if not cap.isOpened():
                # Try camera index 1 (external webcam)
                cap = cv2.VideoCapture(1)
            if not cap.isOpened():
                print("[Emotion] ERROR: Cannot open camera. Check permissions.")
                return False
            # Warm up — read a few frames and discard
            for _ in range(5):
                cap.read()
                time.sleep(0.05)
            self._cap = cap
            print("[Emotion] Camera ready.")
            return True

    def _release_camera(self):
        with self._cap_lock:
            if self._cap:
                self._cap.release()
                self._cap = None
                print("[Emotion] Camera released.")

    def _grab_frame(self):
        """Grab a frame from the persistent camera."""
        with self._cap_lock:
            if not self._cap or not self._cap.isOpened():
                return None
            ret, frame = self._cap.read()
            return frame if ret else None

    # ── Public API ─────────────────────────────────────────────────────
    def start(self, interval: int = EMOTION_CHECK_INTERVAL):
        if self._running:
            return
        self._interval = interval
        self._timeline = []

        if self._backend in ("deepface", "mediapipe"):
            try:
                import cv2
                if not self._open_camera():
                    print("[Emotion] Camera failed — falling back to mock.")
                    self._backend = "mock"
            except ImportError:
                self._backend = "mock"

        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        print(f"[Emotion] Started (interval={interval}s, backend={self._backend}).")

    def stop(self):
        self._running = False
        self._release_camera()
        if self._thread:
            self._thread.join(timeout=5)
        print("[Emotion] Stopped.")

    def get_current(self) -> Dict:
        return {
            "emotion":     self._current_emotion,
            "confidence":  self._current_confidence,
            "focus_score": FOCUS_SCORES.get(self._current_emotion, 50),
            "timestamp":   datetime.now().isoformat()
        }

    def get_timeline(self) -> List[Dict]:
        return list(self._timeline)

    def get_focus_report(self) -> Dict:
        """Full focus analytics for session-end report."""
        if not self._timeline:
            return {"available": False}

        scores = [t["focus_score"] for t in self._timeline]
        avg_focus = round(sum(scores) / len(scores), 1)

        # Frequency count
        freq: Dict[str, int] = {}
        for t in self._timeline:
            e = t["emotion"]
            freq[e] = freq.get(e, 0) + 1
        dominant = max(freq, key=freq.get)

        # Peak focus windows (consecutive minutes with score >= 70)
        peaks = []
        window_start = None
        for snap in self._timeline:
            if snap["focus_score"] >= 70:
                if window_start is None:
                    window_start = snap["timestamp"]
            else:
                if window_start is not None:
                    peaks.append({"start": window_start, "end": snap["timestamp"]})
                    window_start = None
        if window_start is not None:
            peaks.append({"start": window_start, "end": self._timeline[-1]["timestamp"]})

        # Worst moments
        worst = sorted(self._timeline, key=lambda t: t["focus_score"])[:3]

        return {
            "available":      True,
            "avg_focus":      avg_focus,
            "dominant":       dominant,
            "frequency":      freq,
            "peak_windows":   peaks,
            "worst_moments":  worst,
            "total_snapshots":len(self._timeline),
            "timeline":       self._timeline,
            "grade": (
                "Excellent" if avg_focus >= 80 else
                "Good"      if avg_focus >= 65 else
                "Fair"      if avg_focus >= 45 else
                "Needs Work"
            )
        }

    # ── Detection loop ─────────────────────────────────────────────────
    def _loop(self):
        while self._running:
            now = time.time()
            if now - self._last_check >= self._interval:
                result = self._detect_once()
                if result:
                    emotion, confidence = result
                    self._current_emotion    = emotion
                    self._current_confidence = confidence
                    snap = {
                        "emotion":     emotion,
                        "confidence":  round(confidence, 2),
                        "focus_score": FOCUS_SCORES.get(emotion, 50),
                        "timestamp":   datetime.now().isoformat(),
                        "minute":      int((now - (self._last_check or now)) / 60)
                    }
                    self._timeline.append(snap)
                    if self.on_emotion:
                        self.on_emotion(emotion, confidence)
                self._last_check = now
            time.sleep(2)

    def _detect_once(self) -> Optional[tuple]:
        if self._backend == "deepface":
            return self._detect_deepface()
        elif self._backend == "mediapipe":
            return self._detect_mediapipe()
        return self._detect_mock()

    # ── DeepFace ───────────────────────────────────────────────────────
    def _detect_deepface(self) -> Optional[tuple]:
        try:
            from deepface import DeepFace
            frame = self._grab_frame()
            if frame is None:
                print("[Emotion] No frame from camera.")
                return self._detect_mock()

            result = DeepFace.analyze(
                frame, actions=["emotion"],
                enforce_detection=False, silent=True
            )
            if isinstance(result, list):
                result = result[0]

            dominant   = result.get("dominant_emotion", "neutral")
            emotions   = result.get("emotion", {})
            confidence = emotions.get(dominant, 50) / 100.0
            mapped     = DEEPFACE_TO_STUDYMIND.get(dominant, "neutral")
            print(f"[Emotion] DeepFace: {dominant} → {mapped} ({confidence:.0%})")
            return (mapped, confidence)

        except Exception as e:
            print(f"[Emotion] DeepFace error: {e}")
            return self._detect_mock()

    # ── MediaPipe ──────────────────────────────────────────────────────
    def _detect_mediapipe(self) -> Optional[tuple]:
        try:
            import mediapipe as mp
            import numpy as np

            frame = self._grab_frame()
            if frame is None:
                return self._detect_mock()

            import cv2
            h, w = frame.shape[:2]
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

            mp_fm = mp.solutions.face_mesh
            with mp_fm.FaceMesh(
                static_image_mode=True,
                max_num_faces=1,
                min_detection_confidence=0.5
            ) as fm:
                results = fm.process(rgb)

            if not results.multi_face_landmarks:
                return ("neutral", 0.5)

            lm = results.multi_face_landmarks[0].landmark

            def pt(idx):
                return (lm[idx].x * w, lm[idx].y * h)

            def dist(a, b):
                return np.linalg.norm(np.array(a) - np.array(b))

            # Eye Aspect Ratio
            left_ear  = dist(pt(159), pt(145)) / (dist(pt(33), pt(133)) + 1e-6)
            right_ear = dist(pt(386), pt(374)) / (dist(pt(362), pt(263)) + 1e-6)
            avg_ear   = (left_ear + right_ear) / 2

            # Mouth Aspect Ratio
            mar = dist(pt(13), pt(14)) / (dist(pt(78), pt(308)) + 1e-6)

            # Brow lowering (stress/concentration)
            brow_y = (lm[70].y + lm[300].y) / 2

            if avg_ear < 0.18:
                emotion, conf = "tired", 0.80
            elif mar > 0.55:
                emotion, conf = "tired", 0.70
            elif brow_y < 0.32:
                emotion, conf = "stressed", 0.65
            elif avg_ear > 0.28 and mar < 0.25:
                emotion, conf = "focused", 0.72
            else:
                emotion, conf = "neutral", 0.60

            print(f"[Emotion] MediaPipe: EAR={avg_ear:.2f} MAR={mar:.2f} → {emotion}")
            return (emotion, conf)

        except Exception as e:
            print(f"[Emotion] MediaPipe error: {e}")
            return self._detect_mock()

    # ── Mock ───────────────────────────────────────────────────────────
    def _detect_mock(self) -> tuple:
        import random
        emotions = ["neutral", "focused", "tired", "happy", "stressed"]
        weights  = [0.30, 0.35, 0.15, 0.15, 0.05]
        emotion  = random.choices(emotions, weights=weights)[0]
        conf     = round(random.uniform(0.60, 0.92), 2)
        print(f"[Emotion] Mock: {emotion} ({conf:.0%})")
        return (emotion, conf)