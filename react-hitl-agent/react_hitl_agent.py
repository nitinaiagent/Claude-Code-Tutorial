"""
A very simple ReAct agent with human-in-the-loop (HITL) approval, built with LangGraph.

Flow:
    agent  -> (model asked for tools?) -> review -> (human approves?) -> tools -> agent
                                                  -> (human rejects)  -> agent

- agent:  the LLM reasons and may request tool calls (the "Reason + Act" loop).
- review: the graph pauses with interrupt() and waits for a human to approve or reject.
- tools:  runs the approved tool calls and sends the results back to the LLM.

Run:
    python react_hitl_agent.py
Needs OPENAI_API_KEY in the environment or in a .env file.
"""

from typing import Annotated, TypedDict

from dotenv import load_dotenv
from langchain_core.messages import AnyMessage, HumanMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.types import Command, interrupt

load_dotenv()


# ---------- 1. Tools the agent can use ----------

@tool
def add(a: int, b: int) -> int:
    """Add two integers and return the sum."""
    return a + b


@tool
def send_email(to: str, subject: str, body: str) -> str:
    """Send an email. (Demo only: nothing is really sent.)"""
    return f"Email sent to {to} with subject '{subject}'."


TOOLS = [add, send_email]
TOOLS_BY_NAME = {t.name: t for t in TOOLS}

llm = ChatOpenAI(model="gpt-4o-mini").bind_tools(TOOLS)


# ---------- 2. Graph state ----------

class State(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]  # chat history
    approved: bool                                        # last human decision


# ---------- 3. Nodes ----------

def agent_node(state: State):
    """Reason: ask the LLM what to do next (answer, or call tools)."""
    response = llm.invoke(state["messages"])
    return {"messages": [response]}


def review_node(state: State):
    """Human-in-the-loop: pause and wait for a human decision on the tool calls."""
    tool_calls = state["messages"][-1].tool_calls

    # interrupt() stops the graph here. The value is shown to the human.
    # When the graph is resumed with Command(resume=...), that value is returned here.
    decision = interrupt({"tool_calls": tool_calls})

    if decision == "approve":
        return {"approved": True}

    # Rejected: answer every tool call with a message so the LLM knows it was refused.
    rejections = [
        ToolMessage(content="The human rejected this tool call.", tool_call_id=tc["id"])
        for tc in tool_calls
    ]
    return {"approved": False, "messages": rejections}


def tools_node(state: State):
    """Act: run the approved tool calls and return their results."""
    tool_calls = state["messages"][-1].tool_calls
    results = []
    for tc in tool_calls:
        output = TOOLS_BY_NAME[tc["name"]].invoke(tc["args"])
        results.append(ToolMessage(content=str(output), tool_call_id=tc["id"]))
    return {"messages": results}


# ---------- 4. Routing ----------

def route_after_agent(state: State):
    """If the LLM requested tools, go to human review. Otherwise the answer is final."""
    if state["messages"][-1].tool_calls:
        return "review"
    return END


def route_after_review(state: State):
    return "tools" if state["approved"] else "agent"


# ---------- 5. Build the graph ----------

builder = StateGraph(State)
builder.add_node("agent", agent_node)
builder.add_node("review", review_node)
builder.add_node("tools", tools_node)

builder.add_edge(START, "agent")
builder.add_conditional_edges("agent", route_after_agent, {"review": "review", END: END})
builder.add_conditional_edges("review", route_after_review, {"tools": "tools", "agent": "agent"})
builder.add_edge("tools", "agent")

# The checkpointer saves the paused state so the graph can be resumed later.
graph = builder.compile(checkpointer=MemorySaver())


# ---------- 6. Simple command-line chat with approvals ----------

def run_turn(user_text: str, config: dict):
    """Send one user message and handle any approval pauses until the agent finishes."""
    graph.invoke({"messages": [HumanMessage(content=user_text)]}, config)

    while True:
        snapshot = graph.get_state(config)
        if not snapshot.next:  # nothing left to run: the agent is done
            break

        # The graph is paused at review_node. Show the tool calls it wants to run.
        pending = snapshot.tasks[0].interrupts[0].value["tool_calls"]
        print("\nAgent wants to run:")
        for tc in pending:
            print(f"  - {tc['name']}({tc['args']})")

        answer = input("Approve? [y/n]: ").strip().lower()
        decision = "approve" if answer == "y" else "reject"
        graph.invoke(Command(resume=decision), config)

    final_message = graph.get_state(config).values["messages"][-1]
    print(f"\nAgent: {final_message.content}")


def main():
    config = {"configurable": {"thread_id": "demo-session"}}
    print("Simple ReAct agent with human approval. Type 'quit' to exit.")
    while True:
        user_text = input("\nYou: ").strip()
        if user_text.lower() in {"quit", "exit"}:
            break
        if user_text:
            run_turn(user_text, config)


if __name__ == "__main__":
    main()
