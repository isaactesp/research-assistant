"""State shared by the agents while a question is being answered."""
import operator
from typing import Annotated, TypedDict


class AgentState(TypedDict, total=False):
    # input
    question: str
    history: str
    doc_ids: list[str] | None
    top_k: int

    # filled in by the agents
    search_query: str
    chunks: list[dict]
    answer: str  # draft from the summarizer, replaced by the editor when it runs
    has_gaps: bool
    feedback: str
    edited: bool
    log: Annotated[list[str], operator.add]  # each agent appends its own lines
