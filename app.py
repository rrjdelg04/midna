import html

import streamlit as st

from ev_bridge import build_midna_ev_prompt
from llm import ask_stream, ask_with_tools, available_models, strip_thinking
from mailbox_io import CONTEXT_FILE, HANDOFF_FILE, init_mailbox, post_update, read_context
from lists_bridge import LISTS_FILE, init_lists
from memory_db import (
    add_message,
    create_thread,
    delete_thread,
    get_messages,
    init_db,
    list_threads,
)

init_mailbox()
init_db()
init_lists()

st.set_page_config(page_title="Midna", page_icon="🌙", layout="wide")

# Claude-inspired Twilight Realm styling (midnight slate + moonlit teal & twilight violet)
st.markdown(
    """
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Cinzel:wght@600;700&display=swap');

        .stApp {
            background:
                radial-gradient(circle at 85% 8%, rgba(94, 234, 212, 0.06), transparent 40%),
                radial-gradient(circle at 12% 90%, rgba(167, 139, 250, 0.07), transparent 45%),
                #0B0E14;
            background-attachment: fixed;
            color: #E2E8F0;
        }

        header[data-testid="stHeader"],
        div[data-testid="stBottom"],
        div[data-testid="stBottom"] > div {
            background: transparent !important;
        }

        .block-container {
            padding-top: 1.75rem;
            padding-bottom: 3rem;
            max-width: 780px;
        }

        div[data-testid="stToolbarActions"],
        .stDeployButton,
        #MainMenu,
        footer {
            visibility: hidden;
        }

        /* Sidebar */
        section[data-testid="stSidebar"] {
            background-color: #0E121B;
            border-right: 1px solid rgba(148, 163, 184, 0.12);
        }

        .sidebar-brand {
            display: flex;
            align-items: center;
            gap: 0.55rem;
            margin-bottom: 0.75rem;
        }

        .sidebar-brand-title {
            font-family: 'Cinzel', serif;
            font-size: 1.35rem;
            font-weight: 700;
            letter-spacing: 0.1em;
            background: linear-gradient(135deg, #E2E8F0 0%, #5EEAD4 55%, #A78BFA 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }

        .section-label {
            font-size: 0.72rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: #64748B;
            margin: 0.85rem 0 0.4rem 0;
        }

        /* Make primary button text dark on teal fill for crisp contrast */
        button[kind="primary"] {
            color: #0B0E14 !important;
            font-weight: 600 !important;
        }

        /* Top bar */
        .top-bar {
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding-bottom: 0.85rem;
            margin-bottom: 1.25rem;
            border-bottom: 1px solid rgba(148, 163, 184, 0.1);
        }

        .thread-heading {
            font-size: 0.95rem;
            font-weight: 500;
            color: #CBD5E1;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
            max-width: 65%;
        }

        .status-pill {
            display: inline-flex;
            align-items: center;
            gap: 0.45rem;
            padding: 0.22rem 0.7rem;
            border-radius: 999px;
            font-size: 0.75rem;
            font-weight: 500;
            background: rgba(15, 23, 42, 0.85);
            color: #5EEAD4;
            border: 1px solid rgba(94, 234, 212, 0.25);
        }

        .status-dot {
            width: 7px;
            height: 7px;
            border-radius: 50%;
            background-color: #2DD4BF;
        }

        /* Empty state greeting */
        .hero-wrap {
            text-align: center;
            padding: 4.5rem 0 2rem 0;
        }

        .hero-moon {
            font-size: 2.4rem;
            margin-bottom: 0.35rem;
        }

        .hero-title {
            font-family: 'Cinzel', serif;
            font-size: 1.9rem;
            font-weight: 600;
            color: #F1F5F9;
            margin: 0;
        }

        .hero-sub {
            font-size: 0.9rem;
            color: #94A3B8;
            margin-top: 0.35rem;
        }

        /* Claude-style clean message layout */
        div[data-testid="stChatMessage"] {
            background: transparent;
            border: none;
            padding: 0.85rem 0.95rem;
            border-radius: 14px;
            margin-bottom: 0.4rem;
        }

        div[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) {
            background: rgba(30, 41, 59, 0.48);
            border: 1px solid rgba(148, 163, 184, 0.12);
        }

        /* Chat input */
        div[data-testid="stChatInput"] > div {
            background: rgba(17, 22, 34, 0.92);
            border: 1px solid rgba(148, 163, 184, 0.2);
            border-radius: 16px;
        }

        div[data-testid="stChatInput"] > div:focus-within {
            border-color: rgba(94, 234, 212, 0.55);
            box-shadow: 0 0 0 1px rgba(94, 234, 212, 0.2);
        }

        div[data-testid="stChatInput"] textarea:focus {
            box-shadow: none;
            outline: none;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

MODES = {
    "General": {
        "prompt": "You are Midna, a concise, helpful local-first AI assistant.",
        "actions": [
            ("Summarize context", "Summarize my current setup and goals from my context file in 3 bullets."),
            ("Review last handoff", "What was the most recent note in my handoff log?"),
            ("Next build step", "Suggest one practical next step I should add to Midna."),
        ],
    },
    "Finance": {
        "prompt": "You are Midna in Finance mode. Focus on accounting, financial analysis, Excel/SQL workflows, and clear, auditable numbers.",
        "actions": [
            ("Audit a formula", "Help me sanity-check an Excel or SQL financial calculation."),
            ("Draft QoE summary", "Draft a concise Quality of Earnings bullet summary."),
            ("Tax / VITA prep", "Quiz me with a quick practice question for IRS VITA Basic."),
        ],
    },
    "Creative": {
        "prompt": "You are Midna in Creative mode. Help brainstorm dark history / archival documentary topics, tight scripts, visual prompts, and YouTube titles.",
        "actions": [
            ("Pitch 3 topics", "Pitch 3 dark history topics with strong archival angles."),
            ("Draft opening hook", "Write a gripping 20-second opening hook for my next dark history script."),
            ("Title ideas", "Suggest 5 clickable, non-clickbait YouTube titles for a dark history video."),
        ],
    },
    "Alerts": {
        "prompt": "You are Midna in Alerts mode. Keep updates short, scannable, and organized as bulleted digests.",
        "actions": [
            ("Summarize notes", "Turn these rough notes into a clean digest."),
            ("Compare options", "Compare two options in a quick side-by-side table."),
            ("Track checklist", "Build a short checklist for what I need to monitor."),
        ],
    },
}

# Load or initialize active SQLite thread
threads = list_threads(limit=30)
if "thread_id" not in st.session_state or not any(
    t["id"] == st.session_state.thread_id for t in threads
):
    if threads:
        st.session_state.thread_id = threads[0]["id"]
    else:
        st.session_state.thread_id = create_thread()
        threads = list_threads(limit=30)

active_thread = next(
    (t for t in threads if t["id"] == st.session_state.thread_id),
    {"id": st.session_state.thread_id, "title": "New Chat", "mode": "General"},
)
st.session_state.messages = get_messages(st.session_state.thread_id)

# Sidebar
with st.sidebar:
    st.markdown(
        """
        <div class='sidebar-brand'>
            <span style='font-size: 1.4rem;'>🌙</span>
            <span class='sidebar-brand-title'>MIDNA</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if st.button("New chat", icon=":material/add:", width="stretch", type="primary"):
        st.session_state.thread_id = create_thread()
        st.session_state.messages = []
        st.rerun()

    st.markdown("<div class='section-label'>Recent</div>", unsafe_allow_html=True)
    for t in threads[:12]:
        is_active = t["id"] == st.session_state.thread_id
        label = f"▸ {t['title']}" if is_active else t["title"]
        if st.button(
            label,
            key=f"thread_{t['id']}",
            width="stretch",
            type="secondary",
        ):
            if not is_active:
                st.session_state.thread_id = t["id"]
                st.session_state.messages = get_messages(t["id"])
                st.rerun()

    st.divider()

    with st.expander("Controls", expanded=True):
        active_mode = (
            st.segmented_control(
                "Mode",
                options=list(MODES.keys()),
                default="General",
                width="stretch",
            )
            or "General"
        )
        mode_cfg = MODES[active_mode]

        model_options = available_models()
        default_index = model_options.index("smart") if "smart" in model_options else 0
        model_choice = (
            st.selectbox("Model", model_options, index=default_index) or "smart"
        )

        use_tools = st.toggle("Enable tools (EV + Web)", value=True)
        save_to_handoff = st.toggle("Auto-log to handoff.md", value=True)

        c_ev, c_del = st.columns(2)
        with c_ev:
            if st.button("EV Picks", icon=":material/query_stats:", width="stretch"):
                st.session_state["queued_prompt"] = build_midna_ev_prompt(
                    max_picks=5, use_tavily=True
                )
                st.rerun()
        with c_del:
            if st.button("Delete chat", icon=":material/delete:", width="stretch"):
                delete_thread(st.session_state.thread_id)
                remaining = list_threads(limit=30)
                st.session_state.thread_id = (
                    remaining[0]["id"] if remaining else create_thread(mode=active_mode)
                )
                st.rerun()

    with st.expander("Workspace", expanded=False):
        tab_ctx, tab_lists, tab_log = st.tabs(["Context", "Lists", "Handoff"])
        with tab_ctx:
            current_context = CONTEXT_FILE.read_text(encoding="utf-8")
            updated_context = st.text_area(
                "Master context (context.md)",
                current_context,
                height=260,
                label_visibility="collapsed",
            )
            if st.button("Save context", icon=":material/save:", width="stretch"):
                CONTEXT_FILE.write_text(updated_context, encoding="utf-8")
                st.toast("context.md saved!", icon="✅")
        with tab_lists:
            current_lists = LISTS_FILE.read_text(encoding="utf-8")
            updated_lists = st.text_area(
                "Personal lists (lists.md)",
                current_lists,
                height=260,
                label_visibility="collapsed",
            )
            if st.button("Save lists", icon=":material/save:", width="stretch"):
                LISTS_FILE.write_text(updated_lists, encoding="utf-8")
                st.toast("lists.md saved!", icon="✅")
        with tab_log:
            handoff_text = HANDOFF_FILE.read_text(encoding="utf-8")
            st.text_area(
                "Handoff log (handoff.md)",
                handoff_text,
                height=280,
                disabled=True,
                label_visibility="collapsed",
            )

# Top bar
safe_title = html.escape(active_thread["title"])
st.markdown(
    f"""
    <div class='top-bar'>
        <div class='thread-heading'>{safe_title}</div>
        <div class='status-pill'>
            <span class='status-dot'></span>
            {active_mode} · {model_choice}
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)


def run_prompt(prompt_text: str):
    add_message(st.session_state.thread_id, "user", prompt_text, model_choice)
    st.session_state.messages.append({"role": "user", "content": prompt_text})

    with st.chat_message("user", avatar="👤"):
        st.markdown(prompt_text)

    system_prompt = (
        f"{mode_cfg['prompt']}\n"
        "You have access to tools (get_ev_picks, web_search, get_lists, add_list_item, remove_list_item). "
        "Use them when the user asks for EV picks, live web info, or to view/update their lists.\n\n"
        f"#Context#\n{read_context()}"
    )
    rolling_history = st.session_state.messages[:-1][-20:]

    with st.chat_message("assistant", avatar="🌙"):
        try:
            with st.spinner(f"Midna is thinking ({model_choice})..."):
                if use_tools:
                    reply = ask_with_tools(
                        prompt_text,
                        model=model_choice,
                        system_prompt=system_prompt,
                        history=rolling_history,
                    )
                    if reply:
                        st.markdown(reply)
                else:
                    raw_reply = st.write_stream(
                        ask_stream(
                            prompt_text,
                            model=model_choice,
                            system_prompt=system_prompt,
                            history=rolling_history,
                        )
                    )
                    reply = strip_thinking(raw_reply) if isinstance(raw_reply, str) else ""
        except Exception as exc:
            error_message = f"Unable to get a response from {model_choice}: {exc}"
            add_message(st.session_state.thread_id, "assistant", error_message, model_choice)
            st.error(error_message)
            return

        if not reply:
            error_message = "The model returned an empty response."
            add_message(st.session_state.thread_id, "assistant", error_message, model_choice)
            st.error(error_message)
            return

    add_message(st.session_state.thread_id, "assistant", reply, model_choice)
    if save_to_handoff:
        post_update(model_choice, f"Q: {prompt_text}\nA: {reply}")
    st.rerun()


# Check for queued prompt (from quick chips or EV button) or new chat input
queued_prompt = st.session_state.pop("queued_prompt", None)
chat_prompt = st.chat_input("Message Midna...")
prompt = queued_prompt or chat_prompt

# Empty state
if not st.session_state.messages and not prompt:
    st.markdown(
        f"""
        <div class='hero-wrap'>
            <div class='hero-moon'>🌙</div>
            <h1 class='hero-title'>What are we working on?</h1>
            <div class='hero-sub'>{active_mode} mode · Local-first memory active</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    cols = st.columns(len(mode_cfg["actions"]))
    for col, (label, action_prompt) in zip(cols, mode_cfg["actions"]):
        with col:
            if st.button(label, width="stretch"):
                st.session_state["queued_prompt"] = action_prompt
                st.rerun()

# Render existing thread messages
for msg in st.session_state.messages:
    avatar = "🌙" if msg["role"] == "assistant" else "👤"
    with st.chat_message(msg["role"], avatar=avatar):
        st.markdown(msg["content"])

if prompt:
    run_prompt(prompt)