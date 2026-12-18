import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from agent import EXPERIENCE_PATH, PROFILE_PATH, generate_answer, load_context

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

st.set_page_config(page_title="PO Interview Coach", page_icon="🎯", layout="wide")

SAMPLE_SCENARIO_QUESTIONS = [
    "Tell me about a time you handled a critical issue from a top client.",
    "How do you identify the most valuable problems to solve for customers?",
    "Tell me about a time you translated customer insights into a feature that had real business impact.",
    "How do you work with Engineering to evaluate technical tradeoffs during discovery or execution?",
    "Walk me through how you take a product from concept to launch. How do you keep stakeholders aligned?",
    "Give an example of how you managed competing priorities and delivered on time without compromising quality.",
    "What product metrics do you typically track post-launch, and how do you use them to guide iteration?",
    "Tell me about a time a product didn't meet adoption goals and what you did about it.",
    "What's your role in enabling Sales and Customer Success during a feature launch?",
    "Tell me about a time you proactively improved a process or workflow across teams.",
    "How do you decide when a problem should be fixed as a support workaround versus a product change?",
    "Tell me about a time you had to resolve conflict between support (urgent customer issues) and engineering (long-term roadmap work).",
    "When a customer runs into a severe issue in production, what role should a PM play alongside support and engineering?",
    "How would you ensure support experience scales as the product evolves?",
    "Can you explain a complex technical issue you worked on and how you translated it for non-technical stakeholders?",
]

ABOUT_YOU_QUESTIONS = [
    "Tell me about yourself.",
    "Walk me through your resume.",
    "Why are you a good fit for a Product Owner role?",
]


def _init_state():
    if "history" not in st.session_state:
        st.session_state.history = []
    if "last_answer" not in st.session_state:
        st.session_state.last_answer = ""
    if "question_text" not in st.session_state:
        st.session_state.question_text = ""
    if "usage" not in st.session_state:
        st.session_state.usage = {}
    if "model_used" not in st.session_state:
        st.session_state.model_used = ""
    if "session_tokens_used" not in st.session_state:
        st.session_state.session_tokens_used = 0


def _source_status() -> str:
    ctx = load_context()
    parts = []
    parts.append("✅ profile.md" if ctx["profile"] else "❌ profile.md missing")
    parts.append("✅ experience_bank.md" if ctx["experience"] else "❌ experience_bank.md missing")
    originals = []
    for name in [
        "Arati_Kori_Resume.docx",
        "Product Thinking.docx",
        "Situational based scenarios.docx",
    ]:
        originals.append("✅" if (BASE_DIR / name).exists() else "❌")
    parts.append(
        "Originals: "
        + ", ".join(
            f"{m} {n}"
            for m, n in zip(
                originals,
                ["Resume.docx", "Product Thinking.docx", "Situational scenarios.docx"],
            )
        )
    )
    return " | ".join(parts)


_init_state()

st.title("🎯 PO Interview Coach (STAR Answers)")
st.caption(
    "Grounded only in your 3 source files: resume + Product Thinking.docx + Situational based scenarios.docx. "
    "No invented details."
)

with st.sidebar:
    st.header("Settings")
    mode = st.radio(
        "Answer mode",
        ["Scenario (STAR)", "Tell me about yourself"],
        help="Scenario questions produce STAR answers. 'Tell me about yourself' produces a grounded PO intro from your resume.",
    )
    length = st.selectbox(
        "Answer length",
        ["Short (90 sec spoken)", "Medium (2-3 min spoken)", "Detailed (written)"],
        index=0,
    )
    default_model = os.getenv("DEMO_MODEL", "gemini-2.5-flash")
    model_name = st.text_input("Model", value=default_model, help="Gemini model name (from your .env or override here).")

    # Session token budget (left panel, below the model)
    session_budget = st.number_input(
        "Session token budget",
        min_value=1000,
        max_value=10_000_000,
        value=100_000,
        step=10_000,
        help="Total token budget for this browser session. Used to show remaining tokens in the left panel.",
    )

    api_key_input = st.text_input(
        "GEMINI_API_KEY (optional override)",
        type="password",
        help="Leave blank to use GEMINI_API_KEY from .env.",
    )

    st.divider()
    st.subheader("Session token usage")
    # Use the max of stored total and sum of history to avoid stale sidebar values.
    history_total = sum(
        int((item.get("usage", {}) or {}).get("total_tokens", 0) or 0)
        for item in st.session_state.get("history", [])
    )
    tokens_used = max(int(st.session_state.get("session_tokens_used", 0)), history_total)
    st.session_state.session_tokens_used = tokens_used
    tokens_left = max(0, int(session_budget) - tokens_used)
    t1, t2 = st.columns(2)
    t1.metric("Total consumed", f"{tokens_used:,}")
    t2.metric("Total left", f"{tokens_left:,}")
    if session_budget > 0:
        st.progress(min(tokens_used / session_budget, 1.0))
    st.caption("Cumulative for all generated answers in this app session (not just the last answer).")

    st.divider()
    st.subheader("Source status")
    st.write(_source_status())
    st.caption("The agent uses only profile.md + experience_bank.md (derived from your 3 files).")

    if st.button("Clear history / reset token usage"):
        st.session_state.history = []
        st.session_state.last_answer = ""
        st.session_state.usage = {}
        st.session_state.model_used = ""
        st.session_state.session_tokens_used = 0
        st.rerun()

col_main, col_side = st.columns([2, 1], gap="large")

with col_main:
    st.subheader("Interview question")

    samples = ABOUT_YOU_QUESTIONS if mode == "Tell me about yourself" else SAMPLE_SCENARIO_QUESTIONS
    picked = st.selectbox("Pick a sample question (or type your own below)", ["(type my own)"] + samples)
    if picked != "(type my own)":
        st.session_state.question_text = picked

    question = st.text_area(
        "Your question",
        value=st.session_state.question_text,
        height=120,
        placeholder="e.g., Tell me about a time you had to manage conflicting stakeholder priorities...",
    )
    st.session_state.question_text = question

    generate = st.button("Generate answer", type="primary", use_container_width=True)

    # IMPORTANT: process the button BEFORE rendering the answer/usage sections so
    # the sidebar session metrics reflect the new usage in the same Streamlit run.
    if generate:
        if not question.strip():
            st.warning("Please enter a question.")
        else:
            with st.spinner("Selecting the best experience and drafting your answer..."):
                try:
                    answer, usage, model_used = generate_answer(
                        question=question.strip(),
                        mode=mode,
                        length=length,
                        model_name=model_name.strip() or None,
                        api_key=api_key_input.strip() or None,
                    )
                except Exception as e:
                    answer = f"⚠️ Error generating answer: {e}"
                    usage = {}
                    model_used = model_name.strip() or default_model

            st.session_state.last_answer = answer
            st.session_state.usage = usage
            st.session_state.model_used = model_used
            tokens_this_call = int(usage.get("total_tokens", 0) or 0)
            st.session_state.session_tokens_used = int(st.session_state.get("session_tokens_used", 0)) + tokens_this_call
            st.session_state.history.insert(
                0,
                {
                    "mode": mode,
                    "question": question.strip(),
                    "answer": answer,
                    "usage": usage,
                    "model_used": model_used,
                },
            )
            st.rerun()

    if st.session_state.last_answer:
        st.subheader("Answer")
        st.markdown(st.session_state.last_answer)

        usage = st.session_state.get("usage", {}) or {}
        model_used = st.session_state.get("model_used", "") or ""
        with st.container(border=True):
            st.markdown("**Token consumption (last answer)**")
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Model", model_used or "—")
            c2.metric("Input tokens", usage.get("prompt_tokens", "—"))
            c3.metric("Output tokens", usage.get("output_tokens", "—"))
            c4.metric("Total tokens", usage.get("total_tokens", "—"))
            if usage.get("cached_tokens") is not None:
                st.caption(f"Cached tokens: {usage.get('cached_tokens')}")

        st.download_button(
            "Download answer as .md",
            data=st.session_state.last_answer,
            file_name="po_interview_answer.md",
            mime="text/markdown",
        )

with col_side:
    st.subheader("How it works")
    st.markdown(
        """
1. **Loads your sources** (profile + experience bank derived from your 3 files).
2. **Picks the most relevant experience** for the question.
3. **Generates a STAR answer** grounded only in those sources.
4. **Flags gaps** instead of inventing details.

**Tip:** For best results, ask scenario-based questions (conflict, prioritization, failure, stakeholder, delivery, metrics).
"""
    )

    st.subheader("Grounding rules")
    st.markdown(
        """
- No invented metrics/dates/titles
- Timeline anchored to resume
- Honest gaps called out
"""
    )

if st.session_state.history:
    st.divider()
    st.subheader("Session history")
    for i, item in enumerate(st.session_state.history[:10], start=1):
        with st.expander(f"{i}. [{item['mode']}] {item['question'][:90]}{'...' if len(item['question']) > 90 else ''}"):
            st.markdown(item["answer"])
            u = item.get("usage", {}) or {}
            st.caption(
                f"Model: {item.get('model_used', '—') or '—'} | "
                f"Input: {u.get('prompt_tokens', '—')} | "
                f"Output: {u.get('output_tokens', '—')} | "
                f"Total: {u.get('total_tokens', '—')}"
            )
