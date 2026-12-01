"""
Simple Streamlit chat UI for the ReAct agent with human approval (react_hitl_agent.py).

Run:
    streamlit run react_hitl_ui.py
"""

import uuid

import streamlit as st
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.types import Command

from react_hitl_agent import graph  # the compiled LangGraph agent

st.set_page_config(page_title="ReAct Agent with Approval", page_icon="🤖")
st.title("ReAct Agent with Human Approval")

# Each browser session gets its own conversation thread.
if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())

config = {"configurable": {"thread_id": st.session_state.thread_id}}


def pending_tool_calls(snapshot):
    """Return the tool calls waiting for approval, or None if the agent is not paused."""
    if snapshot.next and snapshot.tasks and snapshot.tasks[0].interrupts:
        return snapshot.tasks[0].interrupts[0].value["tool_calls"]
    return None


def on_decision(decision):
    """Button callback: resume the paused graph with 'approve' or 'reject'."""
    graph.invoke(Command(resume=decision), config)


# ---------- Sidebar ----------
with st.sidebar:
    st.header("Tools")
    st.markdown("- `add(a, b)`: add two integers\n- `send_email(to, subject, body)`: demo only, nothing is sent")
    if st.button("New conversation"):
        st.session_state.thread_id = str(uuid.uuid4())
        st.rerun()

# ---------- Chat history ----------
snapshot = graph.get_state(config)
messages = snapshot.values.get("messages", [])

for msg in messages:
    if isinstance(msg, HumanMessage):
        with st.chat_message("user"):
            st.write(msg.content)
    elif isinstance(msg, AIMessage) and msg.content:
        with st.chat_message("assistant"):
            st.write(msg.content)
    elif isinstance(msg, ToolMessage):
        with st.chat_message("assistant"):
            st.caption(f"Tool result: {msg.content}")

# ---------- Approval step ----------
calls = pending_tool_calls(snapshot)
if calls:
    with st.container(border=True):
        st.warning("The agent wants to run the following tool(s). Do you approve?")
        for tc in calls:
            st.code(f"{tc['name']}({tc['args']})", language="python")
        col1, col2 = st.columns(2)
        col1.button("Approve", type="primary", on_click=on_decision, args=("approve",))
        col2.button("Reject", on_click=on_decision, args=("reject",))

# ---------- Input ----------
prompt = st.chat_input("Ask the agent something...", disabled=bool(calls))
if prompt:
    with st.spinner("Thinking..."):
        graph.invoke({"messages": [HumanMessage(content=prompt)]}, config)
    st.rerun()
