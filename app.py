"""
Prompt Doctor — Streamlit Application

The main user interface for the Prompt Engineering Dojo.  Users select a
domain, receive a challenge, write a prompt, see it executed, and receive
structured feedback from the AI Examiner.
"""

import streamlit as st
import logging
from typing import Any, Dict, Optional

# Local imports
from examiner import examine_prompt, load_api_key
from levels import (
    DOMAINS,
    get_level_name,
    get_level_description,
    get_task,
)
from runner import run_prompt

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Page configuration
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="Prompt Doctor",
    page_icon="🩺",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Custom CSS
# ---------------------------------------------------------------------------

CUSTOM_CSS = """
<style>
    /* Main background */
    .stApp {
        background: linear-gradient(135deg, #0f0c29 0%, #302b63 50%, #24243e 100%);
    }

    /* Text colors */
    .stApp, .stMarkdown, .stText, p, h1, h2, h3, h4, h5, h6, label, .st-bd, .st-at {
        color: #e0e0e0 !important;
    }

    /* Sidebar */
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #1a1a3e 0%, #0f0c29 100%);
        border-right: 1px solid rgba(255, 255, 255, 0.1);
    }

    section[data-testid="stSidebar"] .stMarkdown {
        color: #c0c0e0 !important;
    }

    /* Cards */
    div[data-testid="stVerticalBlock"] > div {
        background: rgba(255, 255, 255, 0.05);
        border-radius: 12px;
        padding: 1rem;
        margin: 0.5rem 0;
        border: 1px solid rgba(255, 255, 255, 0.1);
        backdrop-filter: blur(10px);
    }

    /* Buttons */
    .stButton > button {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%) !important;
        color: white !important;
        border: none !important;
        border-radius: 8px !important;
        padding: 0.5rem 1.5rem !important;
        font-weight: 600 !important;
        transition: all 0.3s ease !important;
        box-shadow: 0 4px 15px rgba(102, 126, 234, 0.4) !important;
    }

    .stButton > button:hover {
        transform: translateY(-2px) !important;
        box-shadow: 0 6px 20px rgba(102, 126, 234, 0.6) !important;
    }

    .stButton > button:active {
        transform: translateY(0) !important;
    }

    /* Text areas */
    .stTextArea textarea {
        background: rgba(255, 255, 255, 0.08) !important;
        color: #e0e0e0 !important;
        border: 1px solid rgba(255, 255, 255, 0.2) !important;
        border-radius: 8px !important;
        font-family: 'Courier New', monospace !important;
    }

    .stTextArea textarea:focus {
        border-color: #667eea !important;
        box-shadow: 0 0 0 2px rgba(102, 126, 234, 0.3) !important;
    }

    /* Code blocks */
    .stCodeBlock {
        background: rgba(0, 0, 0, 0.4) !important;
        border-radius: 8px !important;
        border: 1px solid rgba(255, 255, 255, 0.1) !important;
    }

    /* Info boxes */
    .stAlert {
        background: rgba(102, 126, 234, 0.15) !important;
        border: 1px solid rgba(102, 126, 234, 0.3) !important;
        border-radius: 8px !important;
        color: #e0e0e0 !important;
    }

    /* Success boxes */
    .stAlert[data-baseweb="notification"][kind="success"] {
        background: rgba(0, 200, 83, 0.15) !important;
        border: 1px solid rgba(0, 200, 83, 0.3) !important;
    }

    /* Error boxes */
    .stAlert[data-baseweb="notification"][kind="error"] {
        background: rgba(255, 82, 82, 0.15) !important;
        border: 1px solid rgba(255, 82, 82, 0.3) !important;
    }

    /* Expander */
    .streamlit-expanderHeader {
        background: rgba(255, 255, 255, 0.05) !important;
        border-radius: 8px !important;
        color: #e0e0e0 !important;
    }

    /* Select box */
    .stSelectbox > div > div {
        background: rgba(255, 255, 255, 0.08) !important;
        color: #e0e0e0 !important;
        border: 1px solid rgba(255, 255, 255, 0.2) !important;
        border-radius: 8px !important;
    }

    /* Divider */
    hr {
        border-color: rgba(255, 255, 255, 0.1) !important;
    }

    /* Level badges */
    .level-badge {
        display: inline-block;
        padding: 0.25rem 0.75rem;
        border-radius: 20px;
        font-size: 0.8rem;
        font-weight: 600;
        margin: 0.25rem;
    }
    .level-current { background: linear-gradient(135deg, #667eea, #764ba2); color: white; }
    .level-unlocked { background: rgba(0, 200, 83, 0.2); color: #00c853; border: 1px solid #00c853; }
    .level-locked { background: rgba(255, 255, 255, 0.05); color: #666; border: 1px solid rgba(255, 255, 255, 0.1); }

    /* Principle cards */
    .principle-pass {
        background: rgba(0, 200, 83, 0.1) !important;
        border-left: 4px solid #00c853 !important;
    }
    .principle-fail {
        background: rgba(255, 82, 82, 0.1) !important;
        border-left: 4px solid #ff5252 !important;
    }

    /* Glow effect for pass screen */
    @keyframes glow {
        0% { box-shadow: 0 0 5px rgba(102, 126, 234, 0.5); }
        50% { box-shadow: 0 0 20px rgba(102, 126, 234, 0.8); }
        100% { box-shadow: 0 0 5px rgba(102, 126, 234, 0.5); }
    }
    .glow-card {
        animation: glow 2s ease-in-out infinite;
        border-radius: 12px;
        padding: 2rem;
        background: rgba(102, 126, 234, 0.1) !important;
        border: 1px solid rgba(102, 126, 234, 0.3) !important;
    }

    /* Modal overlay */
    .modal-overlay {
        position: fixed;
        top: 0;
        left: 0;
        right: 0;
        bottom: 0;
        background: rgba(0, 0, 0, 0.7);
        display: flex;
        align-items: center;
        justify-content: center;
        z-index: 9999;
        backdrop-filter: blur(5px);
    }
    .modal-content {
        background: linear-gradient(135deg, #1a1a3e, #302b63);
        border-radius: 20px;
        padding: 2.5rem;
        max-width: 500px;
        width: 90%;
        text-align: center;
        border: 1px solid rgba(102, 126, 234, 0.3);
        box-shadow: 0 20px 60px rgba(0, 0, 0, 0.5);
    }
    .modal-emoji {
        font-size: 4rem;
        margin-bottom: 1rem;
    }
    .modal-title {
        font-size: 1.8rem;
        font-weight: 700;
        background: linear-gradient(135deg, #667eea, #764ba2);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0.5rem;
    }
    .modal-subtitle {
        color: #a0a0c0;
        font-size: 1.1rem;
        margin-bottom: 1.5rem;
    }
    .modal-level-name {
        display: inline-block;
        padding: 0.3rem 1rem;
        background: rgba(102, 126, 234, 0.2);
        border-radius: 20px;
        color: #667eea;
        font-weight: 600;
        margin-bottom: 1rem;
    }
</style>
"""

# ---------------------------------------------------------------------------
# Session state initialisation
# ---------------------------------------------------------------------------

_DEFAULT_STATE: Dict[str, Any] = {
    "api_key_configured": False,
    "domain": "Legal",
    "current_level": 1,
    "highest_unlocked_level": 1,
    "task": "",
    "sample_input": "",
    "user_prompt": "",
    "run_output": None,
    "examiner_feedback": None,
    "stage": "domain_select",
    "show_pass_modal": False,
    "just_passed_level": None,
}

for key, default in _DEFAULT_STATE.items():
    if key not in st.session_state:
        st.session_state[key] = default


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

def render_sidebar() -> None:
    """Render the sidebar with level progression and app info."""
    with st.sidebar:
        st.markdown(
            """
            <div style="text-align: center; padding: 1rem 0;">
                <div style="font-size: 3rem;">🩺</div>
                <h2 style="margin: 0.5rem 0 0 0; background: linear-gradient(135deg, #667eea, #764ba2); -webkit-background-clip: text; -webkit-text-fill-color: transparent;">Prompt Doctor</h2>
                <p style="color: #8888aa; font-size: 0.85rem; margin: 0;">The Escalating Prompt Engineering Dojo</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.divider()

        # Level progression
        st.markdown("### 🎯 Your Progress")
        for level in range(1, 6):
            unlocked = level <= st.session_state["highest_unlocked_level"]
            current = level == st.session_state["current_level"]

            if current:
                badge_class = "level-current"
                icon = "▶"
            elif unlocked:
                badge_class = "level-unlocked"
                icon = "✅"
            else:
                badge_class = "level-locked"
                icon = "🔒"

            st.markdown(
                f'<div class="level-badge {badge_class}" style="display: block; text-align: center; margin: 0.5rem 0;">'
                f'{icon} Level {level}: {get_level_name(level)}'
                f'</div>',
                unsafe_allow_html=True,
            )

        st.divider()

        # Domain info
        st.markdown(
            f"""
            <div style="background: rgba(255,255,255,0.05); border-radius: 8px; padding: 1rem; margin: 0.5rem 0;">
                <p style="margin: 0; color: #8888aa; font-size: 0.8rem;">DOMAIN</p>
                <p style="margin: 0; font-size: 1.1rem; font-weight: 600;">{st.session_state['domain']}</p>
            </div>
            <div style="background: rgba(255,255,255,0.05); border-radius: 8px; padding: 1rem; margin: 0.5rem 0;">
                <p style="margin: 0; color: #8888aa; font-size: 0.8rem;">CURRENT LEVEL</p>
                <p style="margin: 0; font-size: 1.1rem; font-weight: 600;">{st.session_state['current_level']} — {get_level_name(st.session_state['current_level'])}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.divider()

        # Reset button
        if st.button("🔄 Reset Progress", use_container_width=True):
            for key in list(_DEFAULT_STATE.keys()):
                st.session_state[key] = _DEFAULT_STATE[key]
            st.rerun()


# ---------------------------------------------------------------------------
# API key check
# ---------------------------------------------------------------------------


def check_api_key() -> bool:
    """Verify that an OpenRouter API key is available.

    Returns:
        True if the key is configured, False otherwise.
    """
    try:
        load_api_key()
        st.session_state["api_key_configured"] = True
        return True
    except EnvironmentError:
        st.session_state["api_key_configured"] = False
        return False


# ---------------------------------------------------------------------------
# Domain & level selection
# ---------------------------------------------------------------------------


def render_domain_selection() -> None:
    """Render the domain selection screen."""
    col1, col2 = st.columns([1, 1])

    with col1:
        st.markdown(
            """
            <div style="text-align: center; padding: 2rem 0;">
                <div style="font-size: 5rem;">🩺</div>
                <h1 style="font-size: 2.5rem; background: linear-gradient(135deg, #667eea, #764ba2); -webkit-background-clip: text; -webkit-text-fill-color: transparent; margin: 0.5rem 0;">
                    Prompt Doctor
                </h1>
                <p style="color: #8888aa; font-size: 1.1rem; margin: 0;">
                    The Escalating Prompt Engineering Dojo
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown(
            """
            <div style="background: rgba(255,255,255,0.05); border-radius: 12px; padding: 1.5rem; margin: 1rem 0;">
                <h3 style="margin: 0 0 1rem 0;">🎯 Choose Your Domain</h3>
            </div>
            """,
            unsafe_allow_html=True,
        )

        domain = st.selectbox(
            "Domain",
            options=DOMAINS,
            index=DOMAINS.index(st.session_state["domain"]),
            label_visibility="collapsed",
        )

        st.session_state["domain"] = domain

        st.markdown("<br>", unsafe_allow_html=True)

        if st.button("🚀 Start Training", type="primary", use_container_width=True):
            _start_challenge(1)
            st.rerun()

    with col2:
        st.markdown(
            """
            <div style="background: rgba(255,255,255,0.05); border-radius: 12px; padding: 1.5rem;">
                <h3 style="margin: 0 0 1rem 0;">📖 How It Works</h3>
                <div style="margin: 1rem 0;">
                    <div style="display: flex; align-items: center; margin: 0.8rem 0;">
                        <div style="background: linear-gradient(135deg, #667eea, #764ba2); border-radius: 50%; width: 30px; height: 30px; display: flex; align-items: center; justify-content: center; font-weight: bold; margin-right: 1rem; flex-shrink: 0;">1</div>
                        <div><strong>Select a domain</strong><br><span style="color: #8888aa; font-size: 0.9rem;">Legal, Healthcare, Finance, and more</span></div>
                    </div>
                    <div style="display: flex; align-items: center; margin: 0.8rem 0;">
                        <div style="background: linear-gradient(135deg, #667eea, #764ba2); border-radius: 50%; width: 30px; height: 30px; display: flex; align-items: center; justify-content: center; font-weight: bold; margin-right: 1rem; flex-shrink: 0;">2</div>
                        <div><strong>Write a prompt</strong><br><span style="color: #8888aa; font-size: 0.9rem;">Solve the challenge at your current level</span></div>
                    </div>
                    <div style="display: flex; align-items: center; margin: 0.8rem 0;">
                        <div style="background: linear-gradient(135deg, #667eea, #764ba2); border-radius: 50%; width: 30px; height: 30px; display: flex; align-items: center; justify-content: center; font-weight: bold; margin-right: 1rem; flex-shrink: 0;">3</div>
                        <div><strong>Execute & Examine</strong><br><span style="color: #8888aa; font-size: 0.9rem;">See output, get AI professor feedback</span></div>
                    </div>
                    <div style="display: flex; align-items: center; margin: 0.8rem 0;">
                        <div style="background: linear-gradient(135deg, #667eea, #764ba2); border-radius: 50%; width: 30px; height: 30px; display: flex; align-items: center; justify-content: center; font-weight: bold; margin-right: 1rem; flex-shrink: 0;">4</div>
                        <div><strong>Revise & Level Up</strong><br><span style="color: #8888aa; font-size: 0.9rem;">Improve until you pass, then unlock next level</span></div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Level preview
        st.markdown(
            """
            <div style="background: rgba(255,255,255,0.05); border-radius: 12px; padding: 1.5rem; margin-top: 1rem;">
                <h3 style="margin: 0 0 1rem 0;">🏆 The 5 Levels</h3>
            """,
            unsafe_allow_html=True,
        )
        for lvl in range(1, 6):
            st.markdown(
                f"""
                <div style="display: flex; align-items: center; margin: 0.5rem 0;">
                    <span style="color: #667eea; font-weight: bold; margin-right: 0.5rem;">Level {lvl}:</span>
                    <span>{get_level_name(lvl)}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )
        st.markdown("</div>", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Challenge helpers
# ---------------------------------------------------------------------------


def _start_challenge(level: int) -> None:
    """Set up the session state for a new challenge.

    Args:
        level: The level to start (1-5).
    """
    st.session_state["current_level"] = level
    task, sample_input = get_task(st.session_state["domain"], level)
    st.session_state["task"] = task
    st.session_state["sample_input"] = sample_input
    st.session_state["user_prompt"] = ""
    st.session_state["run_output"] = None
    st.session_state["examiner_feedback"] = None
    st.session_state["stage"] = "challenge"


def _handle_submit() -> None:
    """Execute the user's prompt and examine it."""
    user_prompt = st.session_state["user_prompt"].strip()
    if not user_prompt:
        st.warning("Please write a prompt before submitting.")
        return

    if not st.session_state["api_key_configured"]:
        if not check_api_key():
            st.error(
                "OpenRouter API key is not configured. "
                "Please add OPENROUTER_API_KEY to your .env file."
            )
            return

    level = st.session_state["current_level"]
    domain = st.session_state["domain"]
    task = st.session_state["task"]
    sample_input = st.session_state["sample_input"]

    # Step 1: Run the prompt
    with st.spinner("🤖 Executing your prompt..."):
        run_result = run_prompt(user_prompt, sample_input)
    st.session_state["run_output"] = run_result

    if not run_result.get("ran_ok", False):
        st.error(
            "Failed to execute the prompt. Please check your API "
            "configuration and try again."
        )
        return

    # Step 2: Examine the prompt
    with st.spinner("📝 The AI Examiner is evaluating your prompt..."):
        try:
            feedback = examine_prompt(user_prompt, level, domain, task)
            st.session_state["examiner_feedback"] = feedback
        except EnvironmentError as exc:
            st.error(str(exc))
            return
        except Exception as exc:
            st.error(f"Examiner encountered an error: {exc}")
            return

    # Step 3: Check verdict
    if feedback.get("verdict") == "pass":
        new_unlocked = max(
            st.session_state["highest_unlocked_level"],
            level + 1,
        )
        st.session_state["highest_unlocked_level"] = min(new_unlocked, 5)
        st.session_state["just_passed_level"] = level
        st.session_state["show_pass_modal"] = True
        st.session_state["stage"] = "passed"
    else:
        st.session_state["stage"] = "revise"


def _handle_next_level() -> None:
    """Advance to the next level challenge."""
    st.session_state["show_pass_modal"] = False
    next_level = st.session_state["current_level"] + 1
    if next_level <= 5:
        _start_challenge(next_level)
    else:
        st.session_state["stage"] = "domain_select"


# ---------------------------------------------------------------------------
# Pass Modal
# ---------------------------------------------------------------------------


def render_pass_modal() -> None:
    """Render a celebration modal when a level is passed."""
    if not st.session_state.get("show_pass_modal", False):
        return

    level = st.session_state["just_passed_level"]
    level_name = get_level_name(level)
    is_final = level >= 5

    modal_html = f"""
    <div class="modal-overlay">
        <div class="modal-content">
            <div class="modal-emoji">{"🏆" if is_final else "🎉"}</div>
            <div class="modal-title">{"ALL LEVELS COMPLETE!" if is_final else f"LEVEL {level} PASSED!"}</div>
            <div class="modal-level-name">{level_name}</div>
            <div class="modal-subtitle">
                {"You've conquered all five levels of Prompt Doctor. You are a true prompt engineering master!" 
                 if is_final else 
                 f"Outstanding work! You've mastered {level_name} in the {st.session_state['domain']} domain."}
            </div>
    """

    if not is_final:
        next_lvl = level + 1
        next_name = get_level_name(next_lvl)
        modal_html += f"""
            <div style="margin: 1.5rem 0; padding: 1rem; background: rgba(255,255,255,0.05); border-radius: 8px;">
                <p style="margin: 0; color: #8888aa; font-size: 0.9rem;">NEXT CHALLENGE</p>
                <p style="margin: 0; font-size: 1.2rem; font-weight: 600;">Level {next_lvl}: {next_name}</p>
                <p style="margin: 0.5rem 0 0 0; color: #8888aa; font-size: 0.85rem;">{get_level_description(next_lvl)}</p>
            </div>
        """

    modal_html += """
            <br>
        </div>
    </div>
    """

    st.markdown(modal_html, unsafe_allow_html=True)

    # Buttons below the modal
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        if is_final:
            if st.button("🔄 Start Over", use_container_width=True):
                st.session_state["show_pass_modal"] = False
                for key in list(_DEFAULT_STATE.keys()):
                    st.session_state[key] = _DEFAULT_STATE[key]
                st.rerun()
        else:
            if st.button("▶ Continue to Next Level", type="primary", use_container_width=True):
                _handle_next_level()
                st.rerun()


# ---------------------------------------------------------------------------
# Challenge screen
# ---------------------------------------------------------------------------


def render_challenge() -> None:
    """Render the main challenge screen where users write their prompt."""
    level = st.session_state["current_level"]
    domain = st.session_state["domain"]

    # Header
    st.markdown(
        f"""
        <div style="text-align: center; padding: 1rem 0;">
            <h1 style="margin: 0; font-size: 2rem;">
                <span style="background: linear-gradient(135deg, #667eea, #764ba2); -webkit-background-clip: text; -webkit-text-fill-color: transparent;">
                    Level {level}: {get_level_name(level)}
                </span>
            </h1>
            <p style="color: #8888aa; margin: 0.5rem 0 0 0;">{get_level_description(level)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.divider()

    # Task and Sample Input
    col_task, col_input = st.columns([1, 1])

    with col_task:
        st.markdown(
            """
            <div style="background: rgba(102, 126, 234, 0.1); border-radius: 12px; padding: 1.5rem; border: 1px solid rgba(102, 126, 234, 0.2);">
                <h3 style="margin: 0 0 0.5rem 0;">📋 Your Task</h3>
                <p style="margin: 0; color: #c0c0e0; line-height: 1.6;">{}</p>
            </div>
            """.format(st.session_state["task"]),
            unsafe_allow_html=True,
        )

    with col_input:
        st.markdown(
            """
            <div style="background: rgba(255, 255, 255, 0.05); border-radius: 12px; padding: 1.5rem; border: 1px solid rgba(255, 255, 255, 0.1);">
                <h3 style="margin: 0 0 0.5rem 0;">📄 Sample Input</h3>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.code(st.session_state["sample_input"], language="text")

    st.divider()

    # Prompt input
    st.markdown(
        """
        <div style="text-align: center; padding: 0.5rem 0;">
            <h2 style="margin: 0;">✍️ Write Your Prompt</h2>
            <p style="color: #8888aa; margin: 0.5rem 0 0 0;">
                Your prompt will be executed against the sample input, then the AI Examiner will evaluate it.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    prompt = st.text_area(
        "Your Prompt",
        value=st.session_state["user_prompt"],
        height=200,
        placeholder="Write your prompt here...\n\nExample: You are an expert legal analyst. Review the following NDA and identify potential risks...",
        label_visibility="collapsed",
        key="prompt_input",
    )

    st.session_state["user_prompt"] = prompt

    col1, col2, col3 = st.columns([2, 1, 2])
    with col2:
        st.button(
            "🚀 Submit for Examination",
            type="primary",
            on_click=_handle_submit,
            use_container_width=True,
        )

    # Display results if available
    if st.session_state["run_output"] is not None:
        st.divider()
        st.markdown(
            """
            <h3 style="text-align: center;">🤖 Model Output</h3>
            """,
            unsafe_allow_html=True,
        )
        output_text = st.session_state["run_output"].get("output", "")
        st.code(output_text, language="text")

    if st.session_state["examiner_feedback"] is not None:
        render_feedback(st.session_state["examiner_feedback"])


# ---------------------------------------------------------------------------
# Feedback display
# ---------------------------------------------------------------------------


def render_feedback(feedback: Dict[str, Any]) -> None:
    """Render the examiner's feedback in a structured format.

    Args:
        feedback: The feedback dictionary from ``examine_prompt``.
    """
    st.divider()
    st.markdown(
        """
        <h2 style="text-align: center;">📝 AI Examiner Feedback</h2>
        """,
        unsafe_allow_html=True,
    )

    verdict = feedback.get("verdict", "revise")
    principles = feedback.get("principles", [])

    # Verdict badge
    if verdict == "pass":
        st.markdown(
            """
            <div style="text-align: center; padding: 1rem; background: rgba(0, 200, 83, 0.1); border-radius: 12px; border: 1px solid rgba(0, 200, 83, 0.3); margin: 1rem 0;">
                <h3 style="margin: 0; color: #00c853;">✅ PASS — Your prompt meets all criteria!</h3>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            """
            <div style="text-align: center; padding: 1rem; background: rgba(255, 82, 82, 0.1); border-radius: 12px; border: 1px solid rgba(255, 82, 82, 0.3); margin: 1rem 0;">
                <h3 style="margin: 0; color: #ff5252;">🔄 REVISE — Your prompt needs improvement</h3>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Principles breakdown
    for principle in principles:
        name = principle.get("name", "Unknown")
        passed = principle.get("pass", False)
        weakness = principle.get("weakness", "")
        question = principle.get("question", "")

        css_class = "principle-pass" if passed else "principle-fail"
        icon = "✅" if passed else "❌"
        status = "Passed" if passed else "Needs Work"

        st.markdown(
            f"""
            <div class="{css_class}" style="border-radius: 8px; padding: 1rem; margin: 0.5rem 0;">
                <div style="display: flex; align-items: center; margin-bottom: 0.5rem;">
                    <span style="font-size: 1.2rem; margin-right: 0.5rem;">{icon}</span>
                    <strong style="font-size: 1.1rem;">{name.replace('_', ' ').title()}</strong>
                    <span style="margin-left: auto; font-size: 0.8rem; padding: 0.2rem 0.5rem; border-radius: 4px; 
                          background: {'rgba(0, 200, 83, 0.2)' if passed else 'rgba(255, 82, 82, 0.2)'}; 
                          color: {'#00c853' if passed else '#ff5252'};">
                        {status}
                    </span>
                </div>
            """,
            unsafe_allow_html=True,
        )

        if not passed:
            if weakness:
                st.markdown(
                    f"""
                    <div style="margin: 0.5rem 0; padding: 0.5rem; background: rgba(255, 255, 255, 0.05); border-radius: 4px;">
                        <p style="margin: 0; color: #ffab40;"><strong>💡 Weakness:</strong> {weakness}</p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            if question:
                st.markdown(
                    f"""
                    <div style="margin: 0.5rem 0; padding: 0.5rem; background: rgba(102, 126, 234, 0.1); border-radius: 4px;">
                        <p style="margin: 0; color: #82b1ff;"><strong>❓ Question:</strong> {question}</p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        st.markdown("</div>", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Revise screen
# ---------------------------------------------------------------------------


def render_revise() -> None:
    """Render the revision screen after a failed examination."""
    level = st.session_state["current_level"]
    domain = st.session_state["domain"]

    st.markdown(
        f"""
        <div style="text-align: center; padding: 1rem 0;">
            <h1 style="margin: 0; font-size: 2rem;">
                <span style="background: linear-gradient(135deg, #ff5252, #ff6e40); -webkit-background-clip: text; -webkit-text-fill-color: transparent;">
                    Level {level}: {get_level_name(level)} — Revision
                </span>
            </h1>
            <p style="color: #8888aa; margin: 0.5rem 0 0 0;">Your prompt didn't pass. Review the feedback and try again.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.divider()

    # Task reminder
    st.markdown(
        f"""
        <div style="background: rgba(102, 126, 234, 0.1); border-radius: 12px; padding: 1rem; border: 1px solid rgba(102, 126, 234, 0.2); margin: 1rem 0;">
            <h4 style="margin: 0 0 0.5rem 0;">📋 Task Reminder</h4>
            <p style="margin: 0; color: #c0c0e0;">{st.session_state['task']}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Previous output
    if st.session_state["run_output"] is not None:
        st.markdown(
            """
            <h3 style="margin: 1rem 0 0.5rem 0;">🤖 Your Prompt's Output</h3>
            """,
            unsafe_allow_html=True,
        )
        st.code(
            st.session_state["run_output"].get("output", ""),
            language="text",
        )

    # Feedback
    if st.session_state["examiner_feedback"] is not None:
        render_feedback(st.session_state["examiner_feedback"])

    st.divider()

    # Revise prompt
    st.markdown(
        """
        <div style="text-align: center; padding: 0.5rem 0;">
            <h2 style="margin: 0;">✍️ Revise Your Prompt</h2>
            <p style="color: #8888aa; margin: 0.5rem 0 0 0;">
                Use the feedback above to improve your prompt. 
                The examiner will never fix it for you — you must diagnose and fix the weaknesses yourself.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    revised_prompt = st.text_area(
        "Revised Prompt",
        value=st.session_state["user_prompt"],
        height=200,
        label_visibility="collapsed",
        key="revised_prompt_input",
    )
    st.session_state["user_prompt"] = revised_prompt

    col1, col2, col3 = st.columns([2, 1, 2])
    with col2:
        st.button(
            "🚀 Submit Revision",
            type="primary",
            on_click=_handle_submit,
            use_container_width=True,
        )


# ---------------------------------------------------------------------------
# Level passed screen
# ---------------------------------------------------------------------------


def render_passed() -> None:
    """Render the success screen after passing a level."""
    level = st.session_state["current_level"]
    domain = st.session_state["domain"]
    is_final = level >= 5

    st.balloons()

    # Show the modal
    render_pass_modal()

    # Main content
    st.markdown(
        f"""
        <div class="glow-card" style="text-align: center; margin: 2rem 0;">
            <div style="font-size: 4rem;">{"🏆" if is_final else "🎉"}</div>
            <h1 style="font-size: 2.5rem; background: linear-gradient(135deg, #667eea, #764ba2); -webkit-background-clip: text; -webkit-text-fill-color: transparent; margin: 0.5rem 0;">
                {"All Levels Complete!" if is_final else f"Level {level} Passed!"}
            </h1>
            <p style="color: #8888aa; font-size: 1.1rem;">
                {"You've conquered all five levels of Prompt Doctor. You are a true prompt engineering master!" 
                 if is_final else 
                 f"Congratulations! You've mastered <strong>{get_level_name(level)}</strong> in the <strong>{domain}</strong> domain."}
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Output
    if st.session_state["run_output"] is not None:
        st.markdown(
            """
            <h3 style="margin: 1rem 0 0.5rem 0;">🤖 Your Prompt's Output</h3>
            """,
            unsafe_allow_html=True,
        )
        st.code(
            st.session_state["run_output"].get("output", ""),
            language="text",
        )

    # Feedback summary
    if st.session_state["examiner_feedback"] is not None:
        st.markdown(
            """
            <h3 style="margin: 1rem 0 0.5rem 0;">📝 Examiner Summary</h3>
            """,
            unsafe_allow_html=True,
        )
        principles = st.session_state["examiner_feedback"].get("principles", [])
        for p in principles:
            name = p.get("name", "Unknown").replace("_", " ").title()
            st.markdown(
                f"""
                <div style="background: rgba(0, 200, 83, 0.1); border-radius: 8px; padding: 0.5rem 1rem; margin: 0.3rem 0; border-left: 3px solid #00c853;">
                    ✅ <strong>{name}</strong>: Passed
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.divider()

    # Next steps
    if not is_final:
        next_level = level + 1
        st.markdown(
            f"""
            <div style="text-align: center; padding: 1rem;">
                <h3>Ready for Level {next_level}: {get_level_name(next_level)}?</h3>
                <p style="color: #8888aa;">{get_level_description(next_level)}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        col1, col2, col3 = st.columns([1, 1, 1])
        with col2:
            if st.button(
                f"▶ Start Level {next_level}",
                type="primary",
                use_container_width=True,
            ):
                _handle_next_level()
                st.rerun()
    else:
        st.markdown(
            """
            <div style="text-align: center; padding: 2rem;">
                <h3>🏆 You Are a Prompt Engineering Master!</h3>
                <p style="color: #8888aa;">You've completed all five levels. Start a new domain or begin again.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        col1, col2, col3 = st.columns([1, 1, 1])
        with col2:
            if st.button("🔄 Start Over", use_container_width=True):
                for key in list(_DEFAULT_STATE.keys()):
                    st.session_state[key] = _DEFAULT_STATE[key]
                st.rerun()

    col1, col2, col3 = st.columns([1, 1, 1])
    with col2:
        if st.button("← Back to Domains", use_container_width=True):
            st.session_state["show_pass_modal"] = False
            st.session_state["stage"] = "domain_select"
            st.rerun()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> None:
    """Main application entry point."""
    # Inject custom CSS
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

    # Check API key on startup
    if not st.session_state["api_key_configured"]:
        check_api_key()

    # Render sidebar
    render_sidebar()

    # Route to the correct screen
    stage = st.session_state["stage"]

    if stage == "domain_select":
        render_domain_selection()
    elif stage == "challenge":
        render_challenge()
    elif stage == "revise":
        render_revise()
    elif stage == "passed":
        render_passed()


if __name__ == "__main__":
    main()