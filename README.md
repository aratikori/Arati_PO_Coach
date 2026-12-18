# PO Interview Coach (Streamlit)

A small Streamlit app that turns your real experience into **interview-ready, STAR-format answers** for Product Owner scenario questions.

## What it uses (only these sources)
- `Arati_Kori_Resume.docx` (original)
- `Product Thinking.docx` (original)
- `Situational based scenarios.docx` (original)

The app answers using:
- `profile.md` (curated from the resume)
- `experience_bank.md` (curated/deduped from the 2 scenario docs)

**No invention rule:** the agent is instructed to use only these sources and to call out gaps instead of guessing.

## Setup (Windows / PowerShell)

```powershell
cd E:\VS_Code_Ai_Projects\PO_Coach

# Create a venv (optional but recommended)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt

# Configure key
copy .env.example .env
# then edit .env and set GEMINI_API_KEY
```

> If you prefer `uv` (like the ADK tutorial): `uv venv --python 3.12` then `uv pip install -r requirements.txt`.

## Run

```powershell
streamlit run app.py
```

Then open the local URL shown in the terminal (usually http://localhost:8501).

## How to use
1. Pick **Scenario (STAR)** mode for scenario-based questions.
2. Pick **Tell me about yourself** mode for the intro question (grounded in resume).
3. Select a sample question or type your own.
4. Click **Generate answer**.

## Notes
- Default model is `gemini-2.5-flash` (override via `.env` `DEMO_MODEL` or the sidebar).
- Your API key is read from `.env` (`GEMINI_API_KEY`) or can be pasted in the sidebar (not saved).
- To update your experience, edit `profile.md` or `experience_bank.md` (keep facts accurate).
