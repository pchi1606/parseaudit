"""Demo page for parseaudit. It runs the local package only.

Streamlit itself may collect usage telemetry under its own
settings, which this package does not control.
"""
import json
import streamlit as st
from parseaudit import audit

st.title("parseaudit")
st.write("Rescore saved generations under stated extraction rules. "
         "Mention is not answer. No model calls are made. "
         "Streamlit itself may collect usage telemetry under its "
         "own settings, which this package does not control.")
sample = [
    {"id": "q1", "model": "m1", "generation": "The answer is B",
     "gold": "No", "choices": ["Yes", "No"]},
    {"id": "q1", "model": "m2", "generation": "Yes",
     "gold": "No", "choices": ["Yes", "No"]},
]
text = st.text_area("Records as JSON list", json.dumps(sample, indent=1), height=220)
if st.button("Audit"):
    try:
        report = audit(json.loads(text))
        st.markdown(report.to_markdown())
        st.json(report.to_dict())
    except Exception as exc:
        st.error(str(exc))
