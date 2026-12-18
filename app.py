import os
import sqlite3

import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError
from ai import AIConnectionError
from backend import MAX_PLAYER_MESSAGE_LENGTH, chat
from db import create_session, initialize_database, list_sessions, load_messages

try:
    for setting_name in ("GROQ_API_KEY", "GROQ_MODEL"):
        if setting_name not in os.environ and setting_name in st.secrets:
            os.environ[setting_name] = st.secrets[setting_name]
except StreamlitSecretNotFoundError as error:
    if error.error_id != "no-secrets-found":
        raise

st.set_page_config(
    page_title="Project Game Master",
    page_icon="🎲",
    layout="wide",
)

st.html(
    """
    <style>
    :root {
        --game-cyan: #55e7ff;
        --game-purple: #9b7cff;
        --game-pink: #ff72c6;
        --game-panel: rgba(23, 30, 64, 0.96);
    }

    .stApp {
        background:
            radial-gradient(circle at 12% 8%, rgba(85, 231, 255, 0.22), transparent 24rem),
            radial-gradient(circle at 88% 16%, rgba(255, 114, 198, 0.20), transparent 28rem),
            radial-gradient(circle at 72% 82%, rgba(155, 124, 255, 0.20), transparent 30rem),
            linear-gradient(135deg, #050713 0%, #10153a 48%, #1a1238 100%);
        color: #f7f8ff;
    }

    [data-testid="stHeader"] {
        background: rgba(5, 7, 19, 0.72);
        border-bottom: 1px solid rgba(85, 231, 255, 0.12);
    }

    [data-testid="stToolbar"] {
        color: #ffffff;
    }

    .block-container {
        max-width: 1120px;
        padding-top: 2.25rem;
        padding-bottom: 3rem;
    }

    h1 {
        color: #ffffff;
        text-shadow:
            0 0 18px rgba(85, 231, 255, 0.45),
            0 0 36px rgba(155, 124, 255, 0.22);
        letter-spacing: 0.02em;
    }

    h2, h3 {
        color: #dffcff;
    }

    .stTabs [role="tablist"] {
        gap: 0.45rem;
        padding: 0.35rem;
        border: 1px solid rgba(85, 231, 255, 0.32);
        border-radius: 14px;
        background: rgba(18, 24, 55, 0.94);
    }

    .stTabs [role="tab"] {
        color: #edf1ff;
        border-radius: 10px;
        padding: 0.55rem 1rem;
    }

    .stTabs [aria-selected="true"] {
        color: #07101f;
        background: linear-gradient(135deg, var(--game-cyan), var(--game-purple));
        box-shadow: 0 0 18px rgba(85, 231, 255, 0.32);
    }

    [data-testid="stChatMessage"] {
        border: 1px solid rgba(85, 231, 255, 0.38);
        border-radius: 16px;
        background: var(--game-panel);
        box-shadow:
            0 12px 32px rgba(2, 4, 18, 0.32),
            inset 0 1px 0 rgba(255, 255, 255, 0.08);
    }

    [data-testid="stChatMessage"] p,
    [data-testid="stChatMessage"] li,
    [data-testid="stChatMessage"] span {
        color: #ffffff;
        font-size: 1.02rem;
        line-height: 1.55;
    }

    [data-testid="stChatInput"] {
        border-radius: 14px;
        background: rgba(28, 36, 78, 0.98);
        border: 1px solid rgba(85, 231, 255, 0.48);
        box-shadow: 0 10px 28px rgba(85, 231, 255, 0.12);
    }

    [data-testid="stTextInput"] input {
        color: #ffffff;
        background: rgba(28, 36, 78, 0.98);
        border: 1px solid rgba(85, 231, 255, 0.48);
        caret-color: #55e7ff;
    }

    [data-testid="stForm"] {
        padding: 1rem;
        border: 1px solid rgba(85, 231, 255, 0.32);
        border-radius: 16px;
        background: rgba(18, 24, 55, 0.94);
    }

    .stButton button,
    .stFormSubmitButton button {
        border: 1px solid rgba(85, 231, 255, 0.38);
        border-radius: 10px;
        color: #08101f;
        background: linear-gradient(135deg, var(--game-cyan), #7fa5ff);
        box-shadow: 0 8px 22px rgba(85, 231, 255, 0.16);
        font-weight: 700;
    }

    .stButton button:hover,
    .stFormSubmitButton button:hover {
        border-color: #ffffff;
        background: linear-gradient(135deg, #72edff, var(--game-pink));
        box-shadow: 0 10px 26px rgba(255, 114, 198, 0.22);
    }

    [data-testid="stSelectbox"] > div,
    [data-testid="stTextInput"] > div {
        border-radius: 10px;
    }

    [data-testid="stAlert"] {
        border-radius: 12px;
        background: rgba(10, 14, 35, 0.88);
    }
    </style>
    """
)

st.title("Project Game Master")
st.write(
    "A friendly host for fictional tabletop adventures. Take an action, "
    "ask about the sample documents, or request a mission."
)

if "chat_error" not in st.session_state:
    st.session_state.chat_error = None

try:
    initialize_database()
    sessions = list_sessions()
    if not sessions:
        st.session_state.current_session_id = create_session()
        sessions = list_sessions()
    elif "current_session_id" not in st.session_state:
        st.session_state.current_session_id = sessions[0]["id"]
except sqlite3.Error:
    st.error("Unable to load saved chat history. Please try again.")
    st.stop()

if "resume_session_id" in st.session_state:
    resume_session_id = st.session_state.pop("resume_session_id")
    if any(session["id"] == resume_session_id for session in sessions):
        st.session_state.current_session_id = resume_session_id

play_tab, history_tab, about_tab = st.tabs(
    ["Play", "History", "About & Rules"]
)

with play_tab:
    st.subheader("Play")

    if st.button("Start a new session", key="new_session"):
        try:
            st.session_state.current_session_id = create_session()
            st.session_state.chat_error = None
        except sqlite3.Error:
            st.session_state.chat_error = (
                "Unable to create a new session. Please try again."
            )

    try:
        sessions = list_sessions()
    except sqlite3.Error:
        st.error("Unable to load saved chat history. Please try again.")
        st.stop()

    session_ids = [session["id"] for session in sessions]
    if st.session_state.current_session_id not in session_ids:
        st.session_state.current_session_id = session_ids[0]

    session_labels = {
        session["id"]: f'{session["title"]} ({session["updated_at"]})'
        for session in sessions
    }
    previous_session_id = st.session_state.current_session_id
    session_id = st.selectbox(
        "Current session",
        options=session_ids,
        format_func=lambda selected_id: session_labels[selected_id],
        key="current_session_id",
    )
    if session_id != previous_session_id:
        st.session_state.chat_error = None

    current_session = next(
        session for session in sessions if session["id"] == session_id
    )
    st.caption(
        f"Playing: {current_session['title']} · "
        f"Last active {current_session['updated_at']}"
    )

    try:
        messages = load_messages(session_id)
    except sqlite3.Error:
        st.error("Unable to load this session's messages. Please try again.")
        st.stop()

    st.subheader("Conversation")
    if messages:
        for message in messages:
            with st.chat_message(message["role"]):
                st.write(message["content"])
    else:
        st.caption("Your conversation will appear here after you send a message.")

    with st.form("player_message_form"):
        player_message = st.text_input(
            "Your message",
            placeholder="What would you like to do in the adventure?",
            max_chars=MAX_PLAYER_MESSAGE_LENGTH,
        )
        send_message = st.form_submit_button("Send")

    if send_message:
        if player_message.strip():
            st.session_state.chat_error = None
            try:
                with st.spinner("The Game Master is thinking..."):
                    chat(player_message, session_id)
            except AIConnectionError as error:
                st.session_state.chat_error = error.user_message
            except sqlite3.Error:
                st.session_state.chat_error = (
                    "Unable to save this conversation. Please try again."
                )
            else:
                st.session_state.chat_error = None

            st.rerun()
        else:
            st.warning("Enter a message before sending.")

    if st.session_state.chat_error:
        st.error(st.session_state.chat_error)

with history_tab:
    st.subheader("History")
    st.write("Select a saved session to review its conversation.")

    if sessions:
        history_session_id = st.selectbox(
            "Saved sessions",
            options=session_ids,
            format_func=lambda selected_id: session_labels[selected_id],
            key="history_session_id",
        )
        try:
            history_messages = load_messages(history_session_id)
        except sqlite3.Error:
            st.error("Unable to load saved chat history. Please try again.")
        else:
            if history_messages:
                for message in history_messages:
                    with st.chat_message(message["role"]):
                        st.write(message["content"])
            else:
                st.caption("This session has no messages yet.")

            if st.button("Resume this session", key="resume_session"):
                st.session_state.resume_session_id = history_session_id
                st.rerun()
    else:
        st.caption("No saved sessions yet. Start a session in Play.")

with about_tab:
    st.subheader("About this game")
    st.write(
        "Project Game Master hosts fictional, text-based tabletop adventures. "
        "AI narration is imaginative and is not authoritative real-world advice."
    )

    st.subheader("Choose an adventure")
    st.write(
        "Start a new session in Play, then send a message like "
        "\"Start The Clockwork Orchard\" to begin one of these original scenarios. "
        "You can also ask for a generated fantasy, mystery, or science-fiction mission."
    )
    st.markdown(
        "**Fantasy**\n"
        "- The Clockwork Orchard\n"
        "- The Moonbridge of Ash\n"
        "- The Glass Mountain Map\n"
        "- The Lanterns of Mossfen\n\n"
        "**Mystery**\n"
        "- The Dark at Greywake\n"
        "- The Unsent Festival Invitation\n"
        "- The Blue Door on Marlin Row\n"
        "- The Clockmaker's Missing Minute\n\n"
        "**Science fiction**\n"
        "- The Garden on Vesta\n"
        "- The Silent Deck\n"
        "- The Singing Signal"
    )

    st.subheader("About your saved data")
    st.info(
        "Your sessions, messages, and generated adventures are saved in a local "
        "SQLite database. Do not enter sensitive personal information. "
        "Deployed storage may be temporary."
    )

    st.subheader("Sample rules and scenario sources")
    st.write(
        "Rules answers may use these original sample documents. The Game Master "
        "should name the source document or section when using a passage."
    )
    st.markdown(
        "- `docs/game_rules.md`: Starting Supplies, Taking an Action, Working Together\n"
        "- `docs/sample_scenarios.md`: 11 original scenarios with premises, clues, and opening choices"
    )
