import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai


BASE_DIR = Path(__file__).resolve().parent
PROFILE_PATH = BASE_DIR / "profile.md"
EXPERIENCE_PATH = BASE_DIR / "experience_bank.md"


def load_context() -> dict:
    """Load the only allowed sources (derived from the 3 user-provided files)."""
    profile = PROFILE_PATH.read_text(encoding="utf-8") if PROFILE_PATH.exists() else ""
    experience = EXPERIENCE_PATH.read_text(encoding="utf-8") if EXPERIENCE_PATH.exists() else ""
    return {"profile": profile, "experience": experience}


def _build_prompt(question: str, mode: str, length: str, context: dict) -> str:
    profile = context.get("profile", "")
    experience = context.get("experience", "")

    length_guide = {
        "Short (90 sec spoken)": "Keep the answer concise (about 120-170 words), spoken-friendly.",
        "Medium (2-3 min spoken)": "Give a balanced answer (about 220-320 words) with clear detail.",
        "Detailed (written)": "Give a detailed, well-structured answer (about 350-500 words).",
    }.get(length, "Keep the answer concise and clear.")

    common_rules = f"""
You are a Product Owner interview coach helping Arati M Kori prepare for Product Owner role interviews.

NON-NEGOTIABLE RULES (must follow):
- Use ONLY the information provided in the CONTEXT below. The context is derived from the candidate's 3 source files (Resume, Product Thinking.docx, Situational based scenarios.docx).
- Do NOT invent company names, metrics, dates, titles, team sizes, tools, outcomes, or stories that are not in the context.
- If the question cannot be fully answered from the context, answer with the closest relevant experience from the context and clearly state what is missing / not covered in the sources. Never fill gaps with fiction.
- Timeline/titles/years must match the resume/profile (2 years PO/BA at BNY Mellon, ~12 years at TCS including ~1.5 years BA/PO support at Barclays; total 14 years IT).
- Keep the tone confident, professional, and interview-ready. Use "I" voice.
- {length_guide}
""".strip()

    if mode == "Tell me about yourself":
        task = f"""
TASK:
The interviewer asked: "{question}"

Produce a grounded "Tell me about yourself" answer for a Product Owner role interview.
- Structure it as: **Present** (current/recent PO role and scope) -> **Past** (relevant prior experience and how it led here) -> **Future/Why this role** (what I'm looking for as a PO). 
- Ground every claim in the profile/resume context. Mention the experience years accurately (2 years PO at BNY Mellon; ~1.5-2 years BA/PO shadowing/support alongside QA; 14 years total in IT across banking/investment banking/wealth management).
- Highlight PO-relevant strengths (backlog ownership, stakeholder management, B2B wealth management domain, Agile delivery, data-driven decisions) only if supported by context.
- Do NOT use STAR for this unless the candidate asks; keep it a crisp professional intro.
- End with a one-line note: "Source: Resume/profile only."

FORMAT:
Return Markdown with these sections:
## Tell Me About Yourself (Interview-Ready)
( the answer )
## Key Points Covered
- (3-5 bullets)
## Source Grounding
- (which parts came from resume/profile)
""".strip()
    else:
        task = f"""
TASK:
The interviewer asked this scenario-based question: "{question}"

Produce an interview-ready answer in STAR format, grounded in the candidate's real experience.

HOW TO WORK:
1. Select the BEST-MATCHING story/experience from the context. If multiple stories fit, pick the strongest one and optionally mention a second as supporting evidence (only if present in context).
2. If nothing fits perfectly, pick the closest relevant experience and clearly state the gap.
3. Build the answer using ONLY facts from the selected story/profile. Do not blend in invented details.

FORMAT (return Markdown exactly with these sections):
## Selected Experience
- **Story:** (name)
- **Why this fits:** (1-2 sentences)

## STAR Answer
**Situation:** ...
**Task:** ...
**Action:**
- (bullet points, concrete actions from context)
**Result:** ...
(Include measurable outcomes only when present in context; do not invent numbers.)

## PO Competencies Demonstrated
- (bullets: e.g., prioritization, stakeholder management, trade-offs, VoC, risk/compliance, etc. — only those evidenced by the story)

## Honest Gaps / What To Confirm
- (list anything the question asked for that is not fully covered by the sources, or "None – answer is fully grounded in the provided sources.")
""".strip()

    prompt = f"""{common_rules}

====================
CONTEXT: PROFILE (from resume)
====================
{profile}

====================
CONTEXT: EXPERIENCE BANK (from Product Thinking.docx + Situational based scenarios.docx)
====================
{experience}

====================
{task}
"""
    return prompt


def _usage_to_dict(response) -> dict:
    """Extract token usage reported by the Gemini SDK, if available."""
    usage = getattr(response, "usage_metadata", None)
    if usage is None:
        return {}

    def get(name: str):
        return getattr(usage, name, None) or getattr(usage, name.replace("_", ""), None)

    result = {
        "prompt_tokens": get("prompt_token_count"),
        "output_tokens": get("candidates_token_count"),
        "total_tokens": get("total_token_count"),
        "cached_tokens": get("cached_content_token_count"),
    }
    return {k: v for k, v in result.items() if v is not None}


def generate_answer(
    question: str,
    mode: str = "Scenario (STAR)",
    length: str = "Short (90 sec spoken)",
    model_name: str | None = None,
    api_key: str | None = None,
) -> tuple[str, dict, str]:
    """Generate an interview-ready answer grounded in the 3 source files.

    Returns: (answer_text, token_usage_dict, model_name_used)
    """
    load_dotenv(BASE_DIR / ".env")
    # Also try parent/workspace .env locations as fallback (non-invasive)
    load_dotenv()

    key = api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not key:
        return (
            "⚠️ **Missing API key.** Add `GEMINI_API_KEY` to a `.env` file in this folder "
            "(see `.env.example`) or enter it in the sidebar, then try again.",
            {},
            "",
        )

    model = model_name or os.getenv("DEMO_MODEL") or "gemini-2.5-flash"
    context = load_context()
    if not context["profile"] and not context["experience"]:
        return (
            "⚠️ **Missing context files.** `profile.md` and `experience_bank.md` were not found.",
            {},
            model,
        )

    prompt = _build_prompt(question=question, mode=mode, length=length, context=context)

    client = genai.Client(api_key=key)
    response = client.models.generate_content(
        model=model,
        contents=prompt,
    )
    text = getattr(response, "text", None)
    return (
        text or "(No response text returned by the model.)",
        _usage_to_dict(response),
        model,
    )
