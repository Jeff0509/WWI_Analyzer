"""Local Streamlit UI for WideWorldImporters analytics."""

import pandas as pd
import pyodbc
import streamlit as st

from wwi_analyzer.analytics import METRICS, compile_query, execute
from wwi_analyzer.questions import EXAMPLES, interpret

st.set_page_config(page_title="WideWorldImporters Analytics", layout="wide")
st.title("WideWorldImporters Analytics")
st.write("Ask about billed sales, customer orders, or current inventory.")

with st.sidebar:
    st.subheader("Try a question")
    example = None
    for sample in EXAMPLES:
        if st.button(sample):
            example = sample

question = st.chat_input("Ask a question about your data", max_chars=2000) or example
if question:
    st.session_state["question"] = question
    st.session_state.pop("answer", None)
    with st.spinner("Analyzing your question…"):
        try:
            request = interpret(question)
            if isinstance(request, dict) and "clarification" in request and len(request) == 1:
                st.session_state["answer"] = ("message", str(request["clarification"]))
            else:
                query = compile_query(request)
                rows, truncated = execute(query)
                st.session_state["answer"] = ("results", (query, rows, truncated))
        except ValueError as exc:
            st.session_state["answer"] = ("message", str(exc))
        except (pyodbc.Error, OSError, RuntimeError):
            st.session_state["answer"] = ("error", "Could not complete the query. Check the database connection or retry.")

if "answer" in st.session_state:
    with st.chat_message("user"):
        st.text(st.session_state["question"])
    with st.chat_message("assistant"):
        kind, answer = st.session_state["answer"]
        if kind == "message":
            st.text(answer)
        elif kind == "error":
            st.error(answer)
        else:
            query, rows, truncated = answer
            metric = METRICS[query.metric]
            st.caption(query.period)
            if not rows:
                st.info("No records matched this question.")
            elif query.group == "total":
                value = rows[0]["Value"]
                st.metric(metric, f"{value:,.2f}" if query.metric == "sales" else f"{value:,}")
            else:
                st.subheader(metric)
                frame = pd.DataFrame(rows).drop(columns="Records")
                if truncated:
                    st.warning(f"Showing the first {query.limit} results.")
                chart = frame.assign(Value=pd.to_numeric(frame["Value"]).astype(float))
                if query.group == "month":
                    chart["Group"] = pd.to_datetime(chart["Group"], errors="coerce")
                peak = frame.loc[chart["Value"].idxmax()]
                label = peak["Group"].strftime("%B %Y") if query.group == "month" else peak["Group"]
                value = f"{peak['Value']:,.2f}" if query.metric == "sales" else f"{peak['Value']:,}"
                st.text(f"Highest shown: {label} ({value}).")
                if query.group == "month" and len(frame) > 1:
                    st.line_chart(chart, x="Group", y="Value", x_label="Month", y_label=metric)
                elif query.group in ("customer", "product") and 2 <= len(frame) <= 20:
                    if chart["Group"].duplicated().any():
                        chart["Group"] += " (#" + chart["ID"].astype(str) + ")"
                    st.bar_chart(chart, x="Group", y="Value", x_label=query.group.title(), y_label=metric)
                group_label = {"customer": "Customer Name", "product": "Product", "month": "Month"}[query.group]
                value_label = {"orders": "Orders", "sales": "Net Billed Sales", "inventory": "Units on Hand"}[query.metric]
                st.dataframe(
                    frame[["Group", "Value"]].rename(columns={"Group": group_label, "Value": value_label}),
                    hide_index=True,
                )
                if query.group == "customer" and frame["Group"].eq("Customer #" + frame["ID"].astype(str)).any():
                    st.caption("Customer IDs appear where names are unavailable to the app’s database login.")
            with st.expander("How this was calculated"):
                st.write(metric)
                st.code(query.sql, language="sql")
                if query.parameters:
                    st.text("Parameters: " + ", ".join(map(str, query.parameters)))
