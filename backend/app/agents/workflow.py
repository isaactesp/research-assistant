"""LangGraph workflow: research -> summarize -> critique -> edit (only if needed)."""
from langgraph.graph import END, START, StateGraph

from app.agents.critic import Critic
from app.agents.editor import Editor
from app.agents.researcher import Researcher
from app.agents.state import AgentState
from app.agents.summarizer import Summarizer
from app.db.documents import DocumentStore
from app.services.llm import LLM


def _after_research(state: AgentState) -> str:
    return "found" if state["chunks"] else "nothing found"


def _after_critique(state: AgentState) -> str:
    return "gaps" if state["has_gaps"] else "no gaps"


def build_workflow(llm: LLM, documents: DocumentStore, use_review: bool = True):
    """Compile the graph. Without review it is plain RAG: research -> summarize."""
    graph = StateGraph(AgentState)
    graph.add_node("research", Researcher(llm, documents))
    graph.add_node("summarize", Summarizer(llm))
    graph.add_edge(START, "research")
    graph.add_conditional_edges(
        "research", _after_research, {"found": "summarize", "nothing found": END}
    )
    if use_review:
        graph.add_node("critique", Critic(llm))
        graph.add_node("edit", Editor(llm))
        graph.add_edge("summarize", "critique")
        graph.add_conditional_edges("critique", _after_critique, {"gaps": "edit", "no gaps": END})
        graph.add_edge("edit", END)
    else:
        graph.add_edge("summarize", END)
    return graph.compile()
