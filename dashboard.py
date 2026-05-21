"""
StudyMind - Streamlit Dashboard
Phase 9: Visual analytics dashboard with voice command interface.
"""

import os
import sys
import json
import time
from datetime import datetime, timedelta

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import streamlit as st

# ─── Page Config (MUST be first Streamlit call) ──────────────────────
st.set_page_config(
    page_title="StudyMind AI",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded"
)

from config import APP_NAME, APP_VERSION
from modules.storage import (
    init_database, get_today_stats, get_session_history,
    get_subjects, get_pending_assignments, get_upcoming_exams,
    get_pending_topics, add_subject, add_topic, add_assignment, add_exam,
    mark_topic_complete, complete_assignment
)
from modules.user_profile import get_profile
from modules.academic import AcademicTracker
from modules.session_tracker import SessionTracker
from modules.decision_engine import DecisionEngine

# ─── Initialize ───────────────────────────────────────────────────────
init_database()
profile = get_profile()
academic = AcademicTracker()

if "session" not in st.session_state:
    st.session_state.session = SessionTracker()
if "active_session_id" not in st.session_state:
    st.session_state.active_session_id = None
if "log" not in st.session_state:
    st.session_state.log = []
if "emotion_mock" not in st.session_state:
    st.session_state.emotion_mock = "neutral"
if "last_suggestion" not in st.session_state:
    st.session_state.last_suggestion = ""

session: SessionTracker = st.session_state.session
decision_engine = DecisionEngine(profile=profile, academic=academic, session=session)


# ─── Styling ──────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');

/* === ROOT VARIABLES === */
:root {
    --bg-primary: #0D0F14;
    --bg-secondary: #141720;
    --bg-card: #1A1E2A;
    --bg-card-hover: #1F2435;
    --border: #252A3A;
    --accent-blue: #4F8EF7;
    --accent-purple: #9B59E8;
    --accent-green: #27C98F;
    --accent-orange: #F5873A;
    --accent-red: #E8505B;
    --accent-yellow: #F5C842;
    --text-primary: #F0F2F8;
    --text-secondary: #8892A4;
    --text-muted: #4A5568;
}

/* === BASE === */
.stApp { background: var(--bg-primary); font-family: 'Space Grotesk', sans-serif; }
.main .block-container { padding: 1.5rem 2rem; max-width: 1400px; }

/* === SIDEBAR === */
[data-testid="stSidebar"] {
    background: var(--bg-secondary);
    border-right: 1px solid var(--border);
}
[data-testid="stSidebar"] .stMarkdown h1,
[data-testid="stSidebar"] .stMarkdown h2,
[data-testid="stSidebar"] .stMarkdown h3 {
    color: var(--text-primary);
}

/* === HIDE STREAMLIT ELEMENTS === */
#MainMenu, footer, header { visibility: hidden; }

/* === METRIC CARDS === */
.metric-card {
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 1.2rem 1.4rem;
    margin-bottom: 0.75rem;
    transition: border-color 0.2s;
}
.metric-card:hover { border-color: var(--accent-blue); }
.metric-label {
    color: var(--text-secondary);
    font-size: 0.72rem;
    font-weight: 500;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    margin-bottom: 0.3rem;
}
.metric-value {
    color: var(--text-primary);
    font-size: 2rem;
    font-weight: 700;
    line-height: 1;
}
.metric-sub {
    color: var(--text-muted);
    font-size: 0.75rem;
    margin-top: 0.3rem;
}

/* === SECTION HEADERS === */
.section-header {
    color: var(--text-primary);
    font-size: 1.1rem;
    font-weight: 600;
    margin: 1.5rem 0 0.75rem;
    padding-bottom: 0.5rem;
    border-bottom: 1px solid var(--border);
}

/* === STATUS BADGES === */
.badge {
    display: inline-block;
    padding: 2px 10px;
    border-radius: 20px;
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.05em;
}
.badge-green  { background: #0f2e22; color: var(--accent-green); border: 1px solid #1a5c3e; }
.badge-red    { background: #2e0f14; color: var(--accent-red);   border: 1px solid #5c1a22; }
.badge-orange { background: #2e1a0f; color: var(--accent-orange);border: 1px solid #5c3a1a; }
.badge-blue   { background: #0f1e3a; color: var(--accent-blue);  border: 1px solid #1a3a6e; }
.badge-yellow { background: #2e270f; color: var(--accent-yellow);border: 1px solid #5c4e1a; }

/* === SUGGESTION BOX === */
.suggestion-box {
    background: linear-gradient(135deg, #1a1e2a 0%, #1e2236 100%);
    border: 1px solid var(--accent-blue);
    border-left: 4px solid var(--accent-blue);
    border-radius: 10px;
    padding: 1rem 1.2rem;
    margin: 0.75rem 0;
    color: var(--text-primary);
    font-size: 0.9rem;
    line-height: 1.5;
}
.suggestion-box.urgent {
    border-color: var(--accent-red);
    border-left-color: var(--accent-red);
}
.suggestion-box.success {
    border-color: var(--accent-green);
    border-left-color: var(--accent-green);
}

/* === PROGRESS BAR === */
.progress-wrap {
    background: var(--bg-secondary);
    border-radius: 4px;
    height: 8px;
    overflow: hidden;
    margin: 4px 0 8px;
}
.progress-bar {
    height: 100%;
    border-radius: 4px;
    transition: width 0.5s ease;
}

/* === TASK ITEMS === */
.task-item {
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 0.75rem 1rem;
    margin-bottom: 0.5rem;
    display: flex;
    align-items: flex-start;
    gap: 0.75rem;
}
.task-title { color: var(--text-primary); font-size: 0.9rem; font-weight: 500; }
.task-meta  { color: var(--text-secondary); font-size: 0.75rem; margin-top: 2px; }

/* === EMOTION DISPLAY === */
.emotion-display {
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 1rem;
    text-align: center;
}
.emotion-icon { font-size: 2.5rem; margin-bottom: 0.5rem; }
.emotion-label {
    color: var(--text-primary);
    font-size: 1rem;
    font-weight: 600;
    text-transform: capitalize;
}

/* === SESSION LIVE INDICATOR === */
.live-dot {
    display: inline-block;
    width: 8px;
    height: 8px;
    background: var(--accent-green);
    border-radius: 50%;
    animation: pulse 1.5s infinite;
    margin-right: 6px;
}
@keyframes pulse {
    0%   { box-shadow: 0 0 0 0 rgba(39,201,143,0.5); }
    70%  { box-shadow: 0 0 0 8px rgba(39,201,143,0); }
    100% { box-shadow: 0 0 0 0 rgba(39,201,143,0); }
}

/* === COMMAND INPUT === */
.stTextInput input {
    background: var(--bg-card) !important;
    border: 1px solid var(--border) !important;
    color: var(--text-primary) !important;
    border-radius: 8px !important;
    font-family: 'Space Grotesk', sans-serif !important;
}
.stTextInput input:focus {
    border-color: var(--accent-blue) !important;
    box-shadow: 0 0 0 2px rgba(79,142,247,0.2) !important;
}

/* === BUTTONS === */
.stButton button {
    background: var(--bg-card) !important;
    border: 1px solid var(--border) !important;
    color: var(--text-primary) !important;
    border-radius: 8px !important;
    font-weight: 500 !important;
    transition: all 0.2s !important;
    font-family: 'Space Grotesk', sans-serif !important;
}
.stButton button:hover {
    border-color: var(--accent-blue) !important;
    color: var(--accent-blue) !important;
}

/* === LOG ITEMS === */
.log-item {
    background: var(--bg-card);
    border-left: 3px solid var(--accent-blue);
    padding: 0.5rem 0.75rem;
    margin-bottom: 0.4rem;
    border-radius: 0 6px 6px 0;
    font-size: 0.82rem;
    color: var(--text-secondary);
    font-family: 'JetBrains Mono', monospace;
}
.log-time { color: var(--text-muted); margin-right: 8px; }
.log-text { color: var(--text-primary); }

/* === OVERDUE === */
.overdue { border-left-color: var(--accent-red) !important; }

/* Headers */
h1, h2, h3 { color: var(--text-primary) !important; }
p { color: var(--text-secondary); }
label { color: var(--text-secondary) !important; }
</style>
""", unsafe_allow_html=True)


# ─── Helper Functions ─────────────────────────────────────────────────

EMOTION_ICONS = {
    "happy": "😊", "neutral": "😐", "tired": "😴",
    "stressed": "😰", "focused": "🎯", "distracted": "😵"
}
EMOTION_COLORS = {
    "happy": "#27C98F", "neutral": "#8892A4", "tired": "#F5C842",
    "stressed": "#E8505B", "focused": "#4F8EF7", "distracted": "#F5873A"
}
SUBJECT_COLORS = ["#4F8EF7", "#E8505B", "#27C98F", "#F5873A", "#9B59E8", "#F5C842"]


def add_log(message: str):
    ts = datetime.now().strftime("%H:%M:%S")
    st.session_state.log.insert(0, (ts, message))
    if len(st.session_state.log) > 50:
        st.session_state.log = st.session_state.log[:50]


def days_until(date_str: str) -> int:
    try:
        target = datetime.strptime(date_str, "%Y-%m-%d").date()
        return (target - datetime.now().date()).days
    except:
        return 999


def is_overdue(date_str: str) -> bool:
    return days_until(date_str) < 0


def format_duration(minutes: float) -> str:
    if minutes < 60:
        return f"{int(minutes)}m"
    h = int(minutes // 60)
    m = int(minutes % 60)
    return f"{h}h {m}m" if m else f"{h}h"


# ─── SIDEBAR ──────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown(f"""
    <div style="padding: 0.5rem 0 1.5rem">
        <div style="font-size:1.6rem; font-weight:700; color:#F0F2F8; letter-spacing:-0.02em;">
            🎓 StudyMind
        </div>
        <div style="color:#4A5568; font-size:0.75rem; margin-top:2px;">
            AI Study Assistant v{APP_VERSION}
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Profile
    st.markdown("**Profile**")
    pname = profile.get("name", "Student")
    pfield = profile.get("field_of_study", "General")
    padaptive = profile.data.get("adaptive", {})

    st.markdown(f"""
    <div class="metric-card" style="margin-bottom:1rem">
        <div style="color:#F0F2F8; font-weight:600; font-size:1rem;">{pname}</div>
        <div style="color:#8892A4; font-size:0.8rem;">{pfield}</div>
        <div style="display:flex; gap:1rem; margin-top:0.75rem">
            <div>
                <div class="metric-label">Sessions</div>
                <div style="color:#4F8EF7; font-weight:700">{padaptive.get('total_sessions', 0)}</div>
            </div>
            <div>
                <div class="metric-label">Hours</div>
                <div style="color:#27C98F; font-weight:700">{padaptive.get('total_study_hours', 0):.1f}</div>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Session Control
    st.markdown("**Session Control**")

    if not session.is_active:
        subject_input = st.selectbox(
            "Subject",
            [""] + [s["name"] for s in get_subjects()],
            label_visibility="collapsed"
        )
        if st.button("▶  Start Session", use_container_width=True):
            session.start(subject=subject_input)
            add_log(f"Session started{'  —  ' + subject_input if subject_input else ''}")
            st.rerun()
    else:
        status = session.get_status()
        st.markdown(f"""
        <div class="metric-card">
            <div><span class="live-dot"></span>
            <span style="color:#27C98F; font-size:0.8rem; font-weight:600;">LIVE SESSION</span></div>
            <div style="color:#F0F2F8; font-size:1.5rem; font-weight:700; margin:0.4rem 0;">
                {format_duration(status.get('study_minutes', 0))}
            </div>
            <div style="color:#8892A4; font-size:0.78rem;">{status.get('subject', 'General Study')}</div>
        </div>
        """, unsafe_allow_html=True)

        col1, col2 = st.columns(2)
        with col1:
            if session.is_on_break:
                if st.button("▶ Resume", use_container_width=True):
                    session.resume()
                    add_log("Session resumed")
                    st.rerun()
            else:
                if st.button("⏸ Break", use_container_width=True):
                    session.pause()
                    add_log("Break started")
                    st.rerun()
        with col2:
            if st.button("⏹ End", use_container_width=True):
                summary = session.end()
                mins = summary.get("duration_minutes", 0)
                profile.increment_sessions(mins)
                add_log(f"Session ended — {format_duration(mins)} studied")
                st.rerun()

    # Emotion Simulation (since webcam needs runtime env)
    st.markdown("---")
    st.markdown("**Emotion Detector**")
    emotion_options = list(EMOTION_ICONS.keys())
    sel_emotion = st.select_slider(
        "Current emotion",
        options=emotion_options,
        value=st.session_state.emotion_mock,
        label_visibility="collapsed"
    )
    st.session_state.emotion_mock = sel_emotion
    if session.is_active:
        session.log_emotion(sel_emotion, 0.8)

    icon = EMOTION_ICONS.get(sel_emotion, "😐")
    color = EMOTION_COLORS.get(sel_emotion, "#8892A4")
    st.markdown(f"""
    <div class="emotion-display">
        <div class="emotion-icon">{icon}</div>
        <div class="emotion-label" style="color:{color};">{sel_emotion}</div>
    </div>
    """, unsafe_allow_html=True)

    # Navigation
    st.markdown("---")
    nav = st.radio(
        "Navigate",
        ["📊 Dashboard", "📚 Academic", "⚡ Commands", "⚙️ Profile", "📈 History"],
        label_visibility="collapsed"
    )


# ─── MAIN CONTENT ─────────────────────────────────────────────────────

page = nav.split(" ", 1)[1]

if page == "Dashboard":
    # Header
    today_stats = get_today_stats()
    total_mins = today_stats.get("total_mins") or 0
    session_count = today_stats.get("session_count") or 0
    tasks_done = today_stats.get("tasks_done") or 0

    st.markdown(f"""
    <div style="display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:1.5rem">
        <div>
            <h1 style="font-size:1.8rem; font-weight:700; margin:0; color:#F0F2F8;">
                Good {('morning' if datetime.now().hour < 12 else 'afternoon' if datetime.now().hour < 18 else 'evening')},
                {profile.get('name', 'Student')} 👋
            </h1>
            <p style="color:#8892A4; margin:0.25rem 0 0; font-size:0.9rem;">
                {datetime.now().strftime('%A, %B %d, %Y')}
            </p>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ─── AI Suggestion ────────────────────────────────────────────
    suggestion = decision_engine.evaluate()
    if suggestion:
        urgency_class = "urgent" if suggestion.priority >= 4 else ("success" if suggestion.priority <= 1 else "")
        icons = {"break": "☕", "refocus": "🎯", "task_priority": "📋",
                 "revision": "📖", "motivation": "💪", "hydration": "💧",
                 "posture": "🪑", "praise": "⭐", "strategy": "🧠", "warning": "⚠️"}
        icon = icons.get(suggestion.type, "💡")
        st.markdown(f"""
        <div class="suggestion-box {urgency_class}">
            <div style="font-size:0.72rem; color:#8892A4; text-transform:uppercase;
                        letter-spacing:0.1em; margin-bottom:0.4rem;">
                {icon} AI Suggestion
            </div>
            {suggestion.message}
        </div>
        """, unsafe_allow_html=True)

    # ─── Top Metrics ──────────────────────────────────────────────
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-label">📚 Study Time Today</div>
            <div class="metric-value" style="color:#4F8EF7;">{format_duration(total_mins)}</div>
            <div class="metric-sub">{session_count} session{'s' if session_count!=1 else ''}</div>
        </div>""", unsafe_allow_html=True)
    with m2:
        pending = get_pending_assignments()
        overdue = [a for a in pending if is_overdue(a["due_date"])]
        color = "#E8505B" if overdue else "#27C98F"
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-label">📋 Assignments</div>
            <div class="metric-value" style="color:{color};">{len(pending)}</div>
            <div class="metric-sub">{len(overdue)} overdue</div>
        </div>""", unsafe_allow_html=True)
    with m3:
        exams = get_upcoming_exams()
        next_days = days_until(exams[0]["exam_date"]) if exams else None
        exam_color = "#E8505B" if next_days is not None and next_days <= 3 else "#F5C842" if next_days is not None and next_days <= 7 else "#27C98F"
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-label">📝 Next Exam</div>
            <div class="metric-value" style="color:{exam_color};">
                {f'{next_days}d' if next_days is not None else '—'}
            </div>
            <div class="metric-sub">{exams[0]['subject_name'] if exams else 'None scheduled'}</div>
        </div>""", unsafe_allow_html=True)
    with m4:
        topics = get_pending_topics()
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-label">📖 Pending Topics</div>
            <div class="metric-value" style="color:#9B59E8;">{len(topics)}</div>
            <div class="metric-sub">Across all subjects</div>
        </div>""", unsafe_allow_html=True)

    # ─── Middle Row ───────────────────────────────────────────────
    left_col, right_col = st.columns([3, 2])

    with left_col:
        st.markdown('<div class="section-header">Subject Progress</div>', unsafe_allow_html=True)
        subjects = get_subjects()
        progress_data = academic.get_progress_percentage()

        if subjects:
            for i, subj in enumerate(subjects):
                p = progress_data.get(subj["name"], {"percent": 0, "done": 0, "total": 0})
                pct = p["percent"]
                color = SUBJECT_COLORS[i % len(SUBJECT_COLORS)]
                st.markdown(f"""
                <div style="margin-bottom:1rem">
                    <div style="display:flex; justify-content:space-between; margin-bottom:4px">
                        <span style="color:#F0F2F8; font-size:0.88rem; font-weight:500;">{subj['name']}</span>
                        <span style="color:#8892A4; font-size:0.78rem;">{p['done']}/{p['total']} topics · {pct}%</span>
                    </div>
                    <div class="progress-wrap">
                        <div class="progress-bar" style="width:{pct}%; background:{color};"></div>
                    </div>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.markdown('<p style="color:#4A5568; font-size:0.85rem;">No subjects added yet. Go to Academic tab to add subjects.</p>', unsafe_allow_html=True)

        # Upcoming Exams
        st.markdown('<div class="section-header">Upcoming Exams</div>', unsafe_allow_html=True)
        exams = get_upcoming_exams()[:4]
        if exams:
            for exam in exams:
                d = days_until(exam["exam_date"])
                if d <= 3:
                    badge = f'<span class="badge badge-red">🔥 {d}d left</span>'
                elif d <= 7:
                    badge = f'<span class="badge badge-orange">⚡ {d}d left</span>'
                else:
                    badge = f'<span class="badge badge-blue">{d}d left</span>'
                covered = exam.get("syllabus_covered", 0)
                st.markdown(f"""
                <div class="task-item">
                    <div style="flex:1">
                        <div class="task-title">{exam['title']}</div>
                        <div class="task-meta">{exam['subject_name']} · {exam['exam_date']}</div>
                    </div>
                    <div style="display:flex; flex-direction:column; align-items:flex-end; gap:4px">
                        {badge}
                        <span style="color:#4A5568; font-size:0.7rem;">{covered}% covered</span>
                    </div>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.markdown('<p style="color:#4A5568; font-size:0.85rem;">No upcoming exams.</p>', unsafe_allow_html=True)

    with right_col:
        # Pending Assignments
        st.markdown('<div class="section-header">Pending Assignments</div>', unsafe_allow_html=True)
        assignments = get_pending_assignments()[:5]
        if assignments:
            for a in assignments:
                d = days_until(a["due_date"])
                overdue_flag = d < 0
                badge_class = "badge-red" if overdue_flag else ("badge-orange" if d <= 2 else "badge-green")
                badge_text = f"{'⚠️ ' if overdue_flag else ''}{abs(d)}d {'ago' if overdue_flag else 'left'}"
                item_class = " overdue" if overdue_flag else ""
                st.markdown(f"""
                <div class="task-item{item_class}">
                    <div style="flex:1">
                        <div class="task-title">{a['title']}</div>
                        <div class="task-meta">{a['subject_name']}</div>
                    </div>
                    <span class="badge {badge_class}">{badge_text}</span>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.markdown("""
            <div class="suggestion-box success">
                ✅ All assignments completed! Great work.
            </div>
            """, unsafe_allow_html=True)

        # Activity Log
        st.markdown('<div class="section-header">Activity Log</div>', unsafe_allow_html=True)
        if st.session_state.log:
            for ts, msg in st.session_state.log[:8]:
                st.markdown(f"""
                <div class="log-item">
                    <span class="log-time">{ts}</span>
                    <span class="log-text">{msg}</span>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.markdown('<p style="color:#4A5568; font-size:0.82rem;">No activity yet this session.</p>', unsafe_allow_html=True)


elif page == "Academic":
    st.markdown('<h2 style="font-size:1.5rem; font-weight:700; margin-bottom:1.5rem;">📚 Academic Manager</h2>', unsafe_allow_html=True)

    tab1, tab2, tab3, tab4 = st.tabs(["Subjects & Topics", "Assignments", "Exams", "Quick Add"])

    with tab1:
        subjects = get_subjects()
        if not subjects:
            st.info("No subjects yet. Use Quick Add to add your first subject.")
        for subj in subjects:
            with st.expander(f"**{subj['name']}**", expanded=False):
                topics = get_pending_topics(subj["id"])
                if topics:
                    for t in topics:
                        col1, col2, col3 = st.columns([4, 2, 1])
                        col1.write(t["name"])
                        diff = ["Easy", "Medium", "Hard"][t["difficulty"]-1]
                        col2.write(f"{'🟢' if t['difficulty']==1 else '🟡' if t['difficulty']==2 else '🔴'} {diff}")
                        if col3.button("✓", key=f"topic_{t['id']}"):
                            mark_topic_complete(t["id"])
                            add_log(f"Completed topic: {t['name']}")
                            st.rerun()
                else:
                    st.success("All topics completed!")

    with tab2:
        assignments = get_pending_assignments()
        for a in assignments:
            d = days_until(a["due_date"])
            col1, col2, col3, col4 = st.columns([3, 2, 1, 1])
            col1.write(f"**{a['title']}**")
            col2.write(a["subject_name"])
            badge = "🔴 OVERDUE" if d < 0 else f"{'🟠' if d <= 2 else '🟢'} {d}d"
            col3.write(badge)
            if col4.button("Done", key=f"assign_{a['id']}"):
                complete_assignment(a["id"])
                session.complete_task()
                add_log(f"Completed: {a['title']}")
                st.rerun()

    with tab3:
        exams = get_upcoming_exams()
        if exams:
            for e in exams:
                d = days_until(e["exam_date"])
                st.markdown(f"""
                <div class="task-item">
                    <div style="flex:1">
                        <div class="task-title">{e['title']} — {e['subject_name']}</div>
                        <div class="task-meta">📅 {e['exam_date']} · {d}d away · {e.get('syllabus_covered', 0)}% covered</div>
                    </div>
                </div>
                """, unsafe_allow_html=True)

    with tab4:
        st.markdown("**Add Subject**")
        c1, c2 = st.columns(2)
        with c1:
            new_subj = st.text_input("Subject name")
        with c2:
            new_prio = st.slider("Priority", 1, 3, 2)
        if st.button("Add Subject") and new_subj:
            academic.add_subject(new_subj, priority=new_prio)
            add_log(f"Added subject: {new_subj}")
            st.rerun()

        st.markdown("**Add Topic**")
        c1, c2, c3 = st.columns(3)
        subj_names = [s["name"] for s in get_subjects()]
        with c1:
            t_subj = st.selectbox("Subject", subj_names, key="t_subj")
        with c2:
            t_name = st.text_input("Topic name", key="t_name")
        with c3:
            t_diff = st.select_slider("Difficulty", ["Easy", "Medium", "Hard"], value="Medium", key="t_diff")
        t_hrs = st.number_input("Estimated hours", min_value=0.5, max_value=10.0, value=1.0, step=0.5)
        if st.button("Add Topic") and t_name and t_subj:
            diff_map = {"Easy": 1, "Medium": 2, "Hard": 3}
            academic.add_topic(t_subj, t_name, diff_map[t_diff], t_hrs)
            add_log(f"Added topic: {t_name} ({t_subj})")
            st.rerun()

        st.markdown("**Add Assignment**")
        c1, c2 = st.columns(2)
        with c1:
            a_subj = st.selectbox("Subject", subj_names, key="a_subj")
            a_title = st.text_input("Assignment title")
        with c2:
            a_date = st.date_input("Due date")
            a_prio = st.slider("Priority", 1, 3, 2, key="a_prio")
        if st.button("Add Assignment") and a_title and a_subj:
            academic.add_assignment(a_subj, a_title, str(a_date), a_prio)
            add_log(f"Added assignment: {a_title}")
            st.rerun()

        st.markdown("**Add Exam**")
        c1, c2 = st.columns(2)
        with c1:
            e_subj = st.selectbox("Subject", subj_names, key="e_subj")
            e_title = st.text_input("Exam title")
        with c2:
            e_date = st.date_input("Exam date", key="e_date")
            e_cov = st.slider("Syllabus covered %", 0, 100, 0)
        if st.button("Add Exam") and e_title and e_subj:
            academic.add_exam(e_subj, e_title, str(e_date), float(e_cov))
            add_log(f"Added exam: {e_title}")
            st.rerun()

        st.markdown("---")
        if st.button("🌱 Load Sample Data (Demo)", use_container_width=True):
            academic.seed_sample_data()
            add_log("Sample academic data loaded")
            st.rerun()


elif page == "Commands":
    st.markdown('<h2 style="font-size:1.5rem; font-weight:700; margin-bottom:1.5rem;">⚡ Voice Command Center</h2>', unsafe_allow_html=True)

    from modules.voice import parse_command

    st.markdown("""
    <div class="suggestion-box">
        💡 Type any command below as you would speak it, or use the quick command buttons.
        In voice mode, these same phrases trigger actions automatically.
    </div>
    """, unsafe_allow_html=True)

    from assistant import StudyMindAssistant
    if "assistant" not in st.session_state:
        st.session_state.assistant = StudyMindAssistant(voice_enabled=False, emotion_enabled=False)
        st.session_state.assistant.session = session
        st.session_state.assistant.decision_engine = decision_engine

    assistant_inst = st.session_state.assistant

    cmd_input = st.text_input("Type a command:", placeholder="e.g. 'what tasks are pending'", key="cmd_input")
    if st.button("Send Command", use_container_width=True) and cmd_input:
        command = parse_command(cmd_input)
        response = assistant_inst.handle_command(command or "free_text", cmd_input)
        add_log(f"CMD: {cmd_input}")
        st.markdown(f"""
        <div class="suggestion-box success">
            🤖 {response}
        </div>
        """, unsafe_allow_html=True)

    st.markdown('<div class="section-header">Quick Commands</div>', unsafe_allow_html=True)

    quick_cmds = [
        ("📋 Pending Tasks", "what tasks are pending"),
        ("📖 Pending Topics", "what topics are left"),
        ("📝 Upcoming Exams", "upcoming exams"),
        ("🎯 What to Study", "what should I study"),
        ("⏱ Session Status", "session status"),
        ("📊 Today's Stats", "today stats"),
        ("💪 Motivate Me", "motivate me"),
        ("❓ Help", "help"),
    ]

    cols = st.columns(4)
    for i, (label, cmd_text) in enumerate(quick_cmds):
        with cols[i % 4]:
            if st.button(label, use_container_width=True, key=f"qcmd_{i}"):
                command = parse_command(cmd_text)
                response = assistant_inst.handle_command(command or "free_text", cmd_text)
                add_log(f"Quick: {cmd_text}")
                st.markdown(f"""
                <div class="suggestion-box success" style="margin-top:0.5rem">
                    🤖 {response}
                </div>
                """, unsafe_allow_html=True)

    st.markdown('<div class="section-header">Command Reference</div>', unsafe_allow_html=True)
    from modules.voice import COMMAND_MAP
    for cmd, phrases in COMMAND_MAP.items():
        with st.expander(f"`{cmd}`"):
            st.markdown(", ".join(f'"{p}"' for p in phrases))


elif page == "Profile":
    st.markdown('<h2 style="font-size:1.5rem; font-weight:700; margin-bottom:1.5rem;">⚙️ User Profile</h2>', unsafe_allow_html=True)

    with st.form("profile_form"):
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("**Personal Info**")
            name = st.text_input("Name", value=profile.get("name", ""))
            age = st.number_input("Age", min_value=10, max_value=100, value=profile.get("age", 20))
            occupation = st.text_input("Occupation", value=profile.get("occupation", "Student"))
            field = st.text_input("Field of Study", value=profile.get("field_of_study", ""))
            institution = st.text_input("Institution", value=profile.get("institution", ""))

        with col2:
            st.markdown("**Preferences**")
            pref = profile.data.get("preferences", {})
            study_time = st.selectbox(
                "Preferred study time",
                ["morning", "afternoon", "evening", "night"],
                index=["morning", "afternoon", "evening", "night"].index(
                    pref.get("preferred_study_time", "morning")
                )
            )
            session_len = st.slider("Session length (min)", 20, 120, pref.get("session_length_minutes", 50))
            break_len = st.slider("Break length (min)", 5, 30, pref.get("break_length_minutes", 10))
            daily_goal = st.slider("Daily study goal (hours)", 1, 12, pref.get("daily_study_goal_hours", 6))
            learning_style = st.selectbox(
                "Learning style",
                ["visual", "auditory", "kinesthetic", "mixed"],
                index=["visual", "auditory", "kinesthetic", "mixed"].index(
                    profile.get("learning_style", "mixed")
                )
            )

        submitted = st.form_submit_button("💾 Save Profile", use_container_width=True)
        if submitted:
            profile.set("name", name)
            profile.set("age", int(age))
            profile.set("occupation", occupation)
            profile.set("field_of_study", field)
            profile.set("institution", institution)
            profile.set("learning_style", learning_style)
            profile.set_preference("preferred_study_time", study_time)
            profile.set_preference("session_length_minutes", session_len)
            profile.set_preference("break_length_minutes", break_len)
            profile.set_preference("daily_study_goal_hours", daily_goal)
            add_log("Profile updated")
            st.success("Profile saved!")

    # Adaptive Stats
    st.markdown('<div class="section-header">Adaptive Learning Stats</div>', unsafe_allow_html=True)
    adaptive = profile.data.get("adaptive", {})
    a1, a2, a3, a4 = st.columns(4)
    a1.metric("Total Sessions", adaptive.get("total_sessions", 0))
    a2.metric("Total Hours", f"{adaptive.get('total_study_hours', 0):.1f}")
    a3.metric("Avg Session", f"{adaptive.get('avg_session_duration', 0):.0f}m")
    a4.metric("Common Emotion", adaptive.get("common_emotion", "neutral").capitalize())


elif page == "History":
    st.markdown('<h2 style="font-size:1.5rem; font-weight:700; margin-bottom:1.5rem;">📈 Session History</h2>', unsafe_allow_html=True)

    history = get_session_history(20)
    if not history:
        st.info("No sessions recorded yet. Start studying to see your history!")
    else:
        # Summary metrics
        total_sessions = len(history)
        total_mins = sum(s.get("duration_minutes", 0) or 0 for s in history)
        avg_mins = total_mins / total_sessions if total_sessions > 0 else 0

        c1, c2, c3 = st.columns(3)
        c1.metric("Total Sessions", total_sessions)
        c2.metric("Total Study Time", format_duration(total_mins))
        c3.metric("Avg Session Length", format_duration(avg_mins))

        st.markdown('<div class="section-header">Recent Sessions</div>', unsafe_allow_html=True)
        for s in history[:15]:
            dur = s.get("duration_minutes", 0) or 0
            start = s.get("start_time", "")[:16].replace("T", " ")
            emotion_icon = EMOTION_ICONS.get("neutral", "😐")
            st.markdown(f"""
            <div class="task-item">
                <div style="flex:1">
                    <div class="task-title">{s.get('subject', 'General Study') or 'General Study'}</div>
                    <div class="task-meta">🕐 {start} · ⏱ {format_duration(dur)} · {s.get('break_count', 0)} breaks · {s.get('tasks_completed', 0)} tasks</div>
                </div>
                <span style="font-size:1.2rem">{emotion_icon}</span>
            </div>
            """, unsafe_allow_html=True)

# ─── Auto-refresh for live session ───────────────────────────────────
if session.is_active:
    time.sleep(0.1)
    st.rerun()