import os
import tempfile
import time
import streamlit as st
from google import genai

st.set_page_config(page_title="Annual Report Red-Flag Extractor", layout="wide")
st.title("Annual Report & Earnings Red-Flag Extractor")
st.caption("Upload an Annual Report or Quarterly Earnings PDF to generate a 1-page forensic brief with citations.")

uploaded_file = st.file_uploader("Upload Annual Report or Earnings PDF (max 50 MB)", type=["pdf"])

prompt = """
You are a senior equity research analyst performing a forensic first-pass review
of the attached Annual Report / Earnings PDF.

Produce a clean, structured 1-page brief in Markdown with these 4 sections:

### 1. Executive Financial Snapshot
A compact Markdown table showing: Revenue, Operating Profit/EBITDA, Operating Margin %,
Net Profit, Operating Cash Flow, and YoY % changes (mark "Not stated" if missing).

### 2. Top 3–5 Red Flags & Watch-Items
Search the Auditor's Report, Contingent Liabilities, Related-Party Transactions,
Accounting Policy changes, and Management Discussion & Analysis.
Present a Markdown table with columns:
| Red Flag / Issue | Severity (High / Medium / Low) | Evidence (Exact Quote, Figure, or Note/Page #) |

### 3. Earnings Quality Check
In 2–3 bullets, compare Net Profit vs. Operating Cash Flow, debt/interest coverage shifts,
or working capital spikes (receivables/inventory).

### 4. 3-Line Analyst Verdict
One line for the bull case, one line for the biggest risk, and one specific question
an analyst should ask management next.

RULES:
- Cite exact figures, note numbers, or page numbers from the PDF for every red flag.
- If a section does not appear in the uploaded document, state that plainly—never invent numbers.
"""

if uploaded_file and st.button("Analyze Report", type="primary"):
    api_key = st.secrets.get("GEMINI_API_KEY") or os.getenv("GEMINI_API_KEY")
    if not api_key:
        st.error("Missing GEMINI_API_KEY. Add it in Streamlit Cloud Settings > Secrets.")
        st.stop()

    with st.spinner("Uploading PDF to Gemini and scanning footnotes..."):
        client = genai.Client(api_key=api_key)
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            tmp.write(uploaded_file.read())
            tmp_path = tmp.name

        try:
            doc = client.files.upload(file=tmp_path)
            while doc.state.name == "PROCESSING":
                time.sleep(2)
                doc = client.files.get(name=doc.name)

            if doc.state.name == "FAILED":
                st.error("PDF processing failed. Try a smaller or non-password-protected PDF.")
                st.stop()

            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=[doc, prompt],
            )
            st.session_state["brief"] = response.text
            st.session_state["filename"] = uploaded_file.name.replace(".pdf", "_brief.md")
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

if "brief" in st.session_state:
    st.divider()
    st.markdown(st.session_state["brief"])
    st.download_button(
        label="Download Brief (.md)",
        data=st.session_state["brief"],
        file_name=st.session_state["filename"],
        mime="text/markdown",
    )
