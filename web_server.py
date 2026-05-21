"""
StudyMind - Flask API Backend (Updated)
- Fixed emotion detection (persistent camera)
- Focus report at session end
- Sound effect trigger endpoint
"""

import os
import sys
import json
import threading
from datetime import datetime
from flask import Flask, jsonify, request, send_file

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import APP_NAME, APP_VERSION
from modules.storage import (
    init_database, get_today_stats, get_session_history,
    get_subjects, get_pending_assignments, get_upcoming_exams,
    get_pending_topics, get_all_topics, get_all_assignments, get_all_exams,
    add_subject, add_topic, add_assignment, add_exam,
    mark_topic_complete, complete_assignment,
    delete_subject, delete_topic, delete_assignment, delete_exam
)
from modules.user_profile import get_profile
from modules.academic import AcademicTracker
from modules.session_tracker import SessionTracker
from modules.decision_engine import DecisionEngine
from modules.voice import TTSEngine, get_available_voices
from modules.emotion import EmotionDetector

app = Flask(__name__, static_folder='web', static_url_path='')

# ─── Global State ─────────────────────────────────────────────────────
init_database()
profile  = get_profile()
academic = AcademicTracker()
session  = SessionTracker()
tts      = TTSEngine(profile=profile)
decision_engine = DecisionEngine(profile=profile, academic=academic, session=session)

# Emotion state
_last_emotion = {"emotion": "neutral", "confidence": 0.0, "timestamp": "", "focus_score": 60}
_last_focus_report = {}   # stored when session ends

def _on_emotion(emotion: str, confidence: float):
    from modules.emotion import FOCUS_SCORES
    _last_emotion["emotion"]     = emotion
    _last_emotion["confidence"]  = confidence
    _last_emotion["timestamp"]   = datetime.now().isoformat()
    _last_emotion["focus_score"] = FOCUS_SCORES.get(emotion, 50)
    if session.is_active:
        session.log_emotion(emotion, confidence)
    profile.update_common_emotion(emotion)
    log(f"Emotion: {emotion} ({confidence:.0%})")

emotion_detector = EmotionDetector(on_emotion=_on_emotion)

_log = []

def log(msg: str):
    _log.insert(0, {"time": datetime.now().strftime("%H:%M:%S"), "msg": msg})
    if len(_log) > 50:
        _log.pop()

def speak(text: str):
    t = threading.Thread(target=tts.speak, args=(text,), daemon=True)
    t.start()


# ─── Frontend ─────────────────────────────────────────────────────────
@app.route('/')
def index():
    return send_file(os.path.join(app.static_folder, 'index.html'))


# ─── Profile ──────────────────────────────────────────────────────────
@app.route('/api/profile', methods=['GET'])
def get_profile_api():
    return jsonify(profile.data)

@app.route('/api/profile', methods=['POST'])
def update_profile():
    data = request.json
    for key in ['name', 'age', 'occupation', 'field_of_study', 'institution', 'learning_style']:
        if key in data:
            profile.set(key, data[key])
    if 'preferences' in data:
        for k, v in data['preferences'].items():
            profile.set_preference(k, v)
    log("Profile updated")
    return jsonify({"ok": True})


# ─── Session ──────────────────────────────────────────────────────────
@app.route('/api/session/start', methods=['POST'])
def start_session():
    data = request.json or {}
    subject = data.get('subject', '')
    if session.is_active:
        return jsonify({"ok": False, "msg": "Session already active"})
    global _last_focus_report
    _last_focus_report = {}
    sid = session.start(subject=subject)
    msg = f"Session started{', working on ' + subject if subject else ''}. Good luck!"
    speak(msg)
    log(f"Session started: {subject or 'General'}")
    return jsonify({"ok": True, "session_id": sid})

@app.route('/api/session/end', methods=['POST'])
def end_session():
    global _last_focus_report
    if not session.is_active:
        return jsonify({"ok": False, "msg": "No active session"})
    summary = session.end()
    mins = summary.get('duration_minutes', 0)
    profile.increment_sessions(mins)

    # Build focus report from emotion detector timeline
    focus_report = emotion_detector.get_focus_report()
    _last_focus_report = focus_report

    grade = focus_report.get("grade", "Good") if focus_report.get("available") else "Good"
    avg   = focus_report.get("avg_focus", 0) if focus_report.get("available") else 0

    msg = (f"Great session! You studied for {int(mins)} minutes. "
           f"Your focus grade was {grade}" +
           (f" with an average focus score of {int(avg)} percent." if avg else "."))
    speak(msg)
    log(f"Session ended — {int(mins)}m, grade: {grade}")
    return jsonify({"ok": True, "summary": summary, "focus_report": focus_report})

@app.route('/api/session/pause', methods=['POST'])
def pause_session():
    if not session.is_active:
        return jsonify({"ok": False})
    session.pause()
    speak(f"Break time! Rest for {profile.get_preference('break_length_minutes', 10)} minutes.")
    log("Break started")
    return jsonify({"ok": True})

@app.route('/api/session/resume', methods=['POST'])
def resume_session():
    session.resume()
    speak("Welcome back! Let's continue.")
    log("Resumed")
    return jsonify({"ok": True})

@app.route('/api/session/status', methods=['GET'])
def session_status():
    status = session.get_status()
    status["last_focus_score"] = _last_emotion.get("focus_score", 60)
    return jsonify(status)

@app.route('/api/session/history', methods=['GET'])
def session_history():
    return jsonify(get_session_history(20))

@app.route('/api/session/focus-report', methods=['GET'])
def get_focus_report():
    """Return the focus report from the last completed session."""
    if _last_focus_report:
        return jsonify(_last_focus_report)
    # If session is active, return live report
    if emotion_detector._running:
        return jsonify(emotion_detector.get_focus_report())
    return jsonify({"available": False})

@app.route('/api/today', methods=['GET'])
def today_stats():
    return jsonify(get_today_stats())


# ─── Academic ─────────────────────────────────────────────────────────
@app.route('/api/subjects', methods=['GET'])
def subjects_list():
    return jsonify(get_subjects())

@app.route('/api/subjects', methods=['POST'])
def add_subject_api():
    d = request.json
    name = d.get('name', '').strip()
    if not name:
        return jsonify({"ok": False, "msg": "Name required"})
    sid = add_subject(name, priority=d.get('priority', 1), color=d.get('color', '#4A90E2'))
    log(f"Subject added: {name}")
    speak(f"Subject {name} added.")
    return jsonify({"ok": True, "id": sid})

@app.route('/api/subjects/<int:sid>', methods=['DELETE'])
def delete_subject_api(sid):
    delete_subject(sid)
    log(f"Subject deleted: {sid}")
    return jsonify({"ok": True})

@app.route('/api/topics', methods=['GET'])
def topics_list():
    subject_id = request.args.get('subject_id', type=int)
    return jsonify(get_pending_topics(subject_id) if subject_id else get_all_topics())

@app.route('/api/topics', methods=['POST'])
def add_topic_api():
    d = request.json
    subject_name = d.get('subject_name', '').strip()
    name = d.get('name', '').strip()
    if not name or not subject_name:
        return jsonify({"ok": False, "msg": "subject_name and name required"})
    diff_map = {"Easy": 1, "Medium": 2, "Hard": 3}
    diff = diff_map.get(d.get('difficulty', 'Medium'), 2)
    tid = academic.add_topic(subject_name, name, diff, float(d.get('estimated_hours', 1.0)))
    log(f"Topic added: {name}")
    speak(f"Topic {name} added.")
    return jsonify({"ok": True, "id": tid})

@app.route('/api/topics/<int:tid>', methods=['DELETE'])
def delete_topic_api(tid):
    delete_topic(tid)
    return jsonify({"ok": True})

@app.route('/api/topics/<int:tid>/complete', methods=['POST'])
def complete_topic_api(tid):
    mark_topic_complete(tid)
    session.complete_task()
    speak("Topic marked complete. Great work!")
    log(f"Topic completed: {tid}")
    return jsonify({"ok": True})

@app.route('/api/assignments', methods=['GET'])
def assignments_list():
    show_all = request.args.get('all', 'false') == 'true'
    return jsonify(get_all_assignments() if show_all else get_pending_assignments())

@app.route('/api/assignments', methods=['POST'])
def add_assignment_api():
    d = request.json
    subject_name = d.get('subject_name', '').strip()
    title = d.get('title', '').strip()
    due_date = d.get('due_date', '')
    if not title or not subject_name or not due_date:
        return jsonify({"ok": False, "msg": "Required fields missing"})
    aid = academic.add_assignment(subject_name, title, due_date,
                                  priority=d.get('priority', 1),
                                  description=d.get('description', ''))
    log(f"Assignment added: {title}")
    speak(f"Assignment {title} added, due {due_date}.")
    return jsonify({"ok": True, "id": aid})

@app.route('/api/assignments/<int:aid>', methods=['DELETE'])
def delete_assignment_api(aid):
    delete_assignment(aid)
    return jsonify({"ok": True})

@app.route('/api/assignments/<int:aid>/complete', methods=['POST'])
def complete_assignment_api(aid):
    complete_assignment(aid)
    session.complete_task()
    speak("Assignment complete. Well done!")
    return jsonify({"ok": True})

@app.route('/api/exams', methods=['GET'])
def exams_list():
    show_all = request.args.get('all', 'false') == 'true'
    return jsonify(get_all_exams() if show_all else get_upcoming_exams())

@app.route('/api/exams', methods=['POST'])
def add_exam_api():
    d = request.json
    subject_name = d.get('subject_name', '').strip()
    title = d.get('title', '').strip()
    exam_date = d.get('exam_date', '')
    if not title or not subject_name or not exam_date:
        return jsonify({"ok": False, "msg": "Required fields missing"})
    eid = academic.add_exam(subject_name, title, exam_date,
                            syllabus_covered=float(d.get('syllabus_covered', 0)))
    log(f"Exam added: {title}")
    speak(f"Exam {title} scheduled for {exam_date}.")
    return jsonify({"ok": True, "id": eid})

@app.route('/api/exams/<int:eid>', methods=['DELETE'])
def delete_exam_api(eid):
    delete_exam(eid)
    return jsonify({"ok": True})

@app.route('/api/academic/summary', methods=['GET'])
def academic_summary():
    return jsonify({
        "tasks": academic.get_pending_tasks_summary(),
        "priority": academic.get_priority_suggestion(),
        "exams": academic.get_exam_summary(),
        "progress": academic.get_progress_percentage()
    })

@app.route('/api/academic/seed', methods=['POST'])
def seed_data():
    academic.seed_sample_data()
    log("Sample data seeded")
    return jsonify({"ok": True})


# ─── Decision / AI ────────────────────────────────────────────────────
@app.route('/api/suggestion', methods=['GET'])
def get_suggestion():
    s = decision_engine.evaluate()
    if s:
        return jsonify({"type": s.type, "message": s.message, "priority": s.priority})
    return jsonify({"type": None, "message": None})

@app.route('/api/motivate', methods=['GET'])
def motivate():
    msg = decision_engine.get_motivation()
    speak(msg)
    return jsonify({"message": msg})


# ─── Voice ────────────────────────────────────────────────────────────
@app.route('/api/voices', methods=['GET'])
def list_voices():
    return jsonify(get_available_voices())

@app.route('/api/voices/current', methods=['GET'])
def current_voice():
    return jsonify(tts.get_current_voice_info() or {})

@app.route('/api/voices/set', methods=['POST'])
def set_voice():
    d = request.json
    voice_id = d.get('voice_id')
    if voice_id:
        tts.set_voice_by_id(voice_id)
        speak("Voice updated. This is how I sound now.")
        return jsonify({"ok": True})
    return jsonify({"ok": False})

@app.route('/api/voices/preview', methods=['POST'])
def preview_voice():
    d = request.json
    voice_id = d.get('voice_id')
    if voice_id:
        threading.Thread(target=tts.preview_voice, args=(voice_id,), daemon=True).start()
        return jsonify({"ok": True})
    return jsonify({"ok": False})

@app.route('/api/voices/settings', methods=['POST'])
def voice_settings():
    d = request.json
    if 'rate' in d:
        tts.set_rate(int(d['rate']))
    if 'volume' in d:
        tts.set_volume(float(d['volume']))
    return jsonify({"ok": True, "rate": tts.rate, "volume": tts.volume})

@app.route('/api/speak', methods=['POST'])
def speak_api():
    d = request.json
    text = d.get('text', '')
    if text:
        speak(text)
    return jsonify({"ok": True})


# ─── Emotion ──────────────────────────────────────────────────────────
@app.route('/api/emotion/status', methods=['GET'])
def emotion_status():
    return jsonify({
        "running":  emotion_detector._running,
        "backend":  emotion_detector._backend,
        **_last_emotion
    })

@app.route('/api/emotion/start', methods=['POST'])
def emotion_start():
    if not emotion_detector._running:
        emotion_detector.start(interval=30)
        log("Emotion detection started")
        speak("Emotion detection is now active. I will monitor your focus.")
    return jsonify({"ok": True, "backend": emotion_detector._backend})

@app.route('/api/emotion/stop', methods=['POST'])
def emotion_stop():
    emotion_detector.stop()
    log("Emotion detection stopped")
    return jsonify({"ok": True})

@app.route('/api/emotion/timeline', methods=['GET'])
def emotion_timeline():
    return jsonify(emotion_detector.get_timeline())


# ─── Command ──────────────────────────────────────────────────────────
@app.route('/api/command', methods=['POST'])
def handle_command():
    d = request.json
    text = d.get('text', '').lower().strip()
    from modules.voice import parse_command
    command = parse_command(text)

    responses = {
        "pending_tasks":  lambda: academic.get_pending_tasks_summary(),
        "pending_topics": lambda: academic.get_topic_summary(),
        "upcoming_exams": lambda: academic.get_exam_summary(),
        "priority_task":  lambda: academic.get_priority_suggestion(),
        "session_status": lambda: session.get_voice_status() if session.is_active else "No active session.",
        "today_stats":    lambda: _today_text(),
        "motivation":     lambda: decision_engine.get_motivation(),
        "list_voices":    lambda: f"Found {len(get_available_voices())} voices. Go to Voice Settings to change.",
        "help":           lambda: "Say: start session, end session, what tasks are pending, what should I study, upcoming exams, session status, motivate me.",
    }

    response = responses.get(command, lambda: "I'm not sure about that. Try saying help.")()
    speak(response)
    log(f"CMD: {text}")
    return jsonify({"command": command, "response": response})

def _today_text():
    s = get_today_stats()
    return f"Today: {int(s.get('total_mins',0) or 0)} minutes studied across {s.get('session_count',0) or 0} sessions."


# ─── Log ──────────────────────────────────────────────────────────────
@app.route('/api/log', methods=['GET'])
def get_log():
    return jsonify(_log[:20])


# ─── Main ─────────────────────────────────────────────────────────────
if __name__ == '__main__':
    print(f"\n{'='*50}")
    print(f"  {APP_NAME}  —  open http://localhost:5000")
    print(f"{'='*50}\n")
    speak("StudyMind is ready. Open your browser to get started.")
    app.run(debug=False, port=5000, threaded=True)