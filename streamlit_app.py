"""Interactive front end for the deterministic grounding checker."""

from collections import Counter
from html import escape
from pathlib import Path

import streamlit as st

from grounded_or_not.claims import claims
from grounded_or_not.classifier import assess
from grounded_or_not.evidence import PolicyIndex

EXAMPLES = Path(__file__).resolve().parent / "examples"
CASES = {"Leave": "leave", "Expenses": "expenses", "Account access": "access"}
POLICY_LIMIT = 12000
ANSWER_LIMIT = 3000


def load_example():
    folder = EXAMPLES / CASES[st.session_state.example]
    try:
        policy, answer = [
            (folder / name).read_text(encoding="utf-8-sig")
            for name in ("policy.txt", "answer.txt")
        ]
    except OSError:
        st.session_state.example_error = True
        return
    st.session_state.update(policy=policy, answer=answer)


def check(policy, answer):
    for name, value, limit in [
        ("Reference policy", policy, POLICY_LIMIT),
        ("AI-generated answer", answer, ANSWER_LIMIT),
    ]:
        if not value.strip():
            raise ValueError(f"Enter text for {name.lower()}.")
        if len(value) > limit:
            raise ValueError(f"{name} must be at most {limit:,} characters.")

    statements = list(claims(answer))
    if not statements:
        raise ValueError("The answer contains no checkable statements.")
    if len(statements) > 30:
        raise ValueError("Check up to 30 claims at a time.")
    index = PolicyIndex(policy)
    if not index.entries:
        raise ValueError("The policy contains no factual statements to check against.")
    return [(claim, assess(claim, index.candidates(claim))) for claim in statements]


def main():
    st.set_page_config(page_title="Grounded or Not", layout="wide")
    st.title("Grounded or Not")
    st.write("Check each claim in an AI-generated answer against a reference policy.")
    st.caption("This deterministic checker matches English text patterns. It uses no LLM. "
               "Confidence labels describe rule outcomes and are not calibrated probabilities.")

    if "policy" not in st.session_state and "answer" not in st.session_state:
        st.session_state.example = "Leave"
        load_example()
        if "policy" in st.session_state:
            policy, answer = st.session_state.policy, st.session_state.answer
            st.session_state.completed = (policy, answer, check(policy, answer))

    picker, action = st.columns([2, 1], vertical_alignment="bottom")
    picker.selectbox("Example", CASES.keys(), key="example")
    action.button("Load example", on_click=load_example)
    if st.session_state.pop("example_error", False):
        st.error("The example could not be loaded. You can still enter text below.")

    with st.expander("Edit reference policy and answer", expanded="completed" not in st.session_state):
        left, right = st.columns(2)
    policy = left.text_area("Reference policy", key="policy", height=220, max_chars=POLICY_LIMIT)
    answer = right.text_area("AI-generated answer", key="answer", height=220, max_chars=ANSWER_LIMIT)
    if st.button("Check grounding", type="primary"):
        try:
            results = check(policy, answer)
        except ValueError as error:
            st.warning(str(error))
        except Exception:
            st.error("The checker could not process this input. Try a shorter passage.")
        else:
            st.session_state.completed = (policy, answer, results)
            st.session_state.pop("highlight", None)
            st.session_state.pop("verdict_filter", None)

    if "completed" not in st.session_state:
        return
    checked_policy, checked_answer, results = st.session_state.completed
    st.subheader("Claim results")
    if (policy, answer) != (checked_policy, checked_answer):
        st.warning("Inputs have changed. These results and citations are from the last check. "
                   "Select Check grounding to update them.")

    counts = Counter(result.verdict for _, result in results)
    selected = st.radio("Filter by verdict", ["All", *counts], horizontal=True,
                        format_func=lambda v: f"{v.title()} ({len(results) if v == 'All' else counts[v]})",
                        key="verdict_filter")
    for number, (claim, result) in enumerate(results, 1):
        if selected != "All" and selected != result.verdict:
            continue
        with st.container(border=True):
            st.markdown(f"**Claim {number} · {result.verdict}**")
            st.text(claim)
            st.caption(f"Confidence {result.confidence} · {result.reason}")
            st.text(result.explanation)
            for position, excerpt in enumerate(result.evidence):
                label = (f"Policy line {excerpt.start}" if excerpt.start == excerpt.end
                         else f"Policy lines {excerpt.start}–{excerpt.end}")
                key = f"citation_{number}_{position}"
                st.button(label, key=key, help="Highlight these lines in the checked policy",
                          on_click=st.session_state.update, args=({"highlight": key},))
                st.code(excerpt.text, language=None)
                if st.session_state.get("highlight") == key:
                    st.caption("Checked policy · highlighted citation")
                    rows = []
                    for line_no, line in enumerate(checked_policy.splitlines(), 1):
                        row = f"{line_no:>3}  {escape(line)}"
                        if excerpt.start <= line_no <= excerpt.end:
                            row = f"<mark>{row}</mark>"
                        rows.append(row)
                    st.html('<pre style="white-space:pre-wrap;overflow-wrap:anywhere">'
                            + "\n".join(rows) + "</pre>")
            if not result.evidence:
                st.caption("No matching evidence excerpt.")


if __name__ == "__main__":
    main()
