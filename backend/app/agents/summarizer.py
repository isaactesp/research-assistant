"""Writes the first answer from the retrieved chunks."""
from app.agents.context import GROUNDING_RULES, format_chunks
from app.agents.state import AgentState
from app.services.llm import LLM

SYSTEM_PROMPT = f"""You answer questions about documents using the excerpts you are given.
{GROUNDING_RULES}
- Use the conversation only to understand what the question refers to."""


class Summarizer:
    def __init__(self, llm: LLM):
        self.llm = llm

    def __call__(self, state: AgentState) -> AgentState:
        parts = [f"Excerpts:\n{format_chunks(state['chunks'])}"]
        if state.get("history"):
            parts.append(f"Conversation:\n{state['history']}")
        parts.append(f"Question: {state['question']}")
        return {
            "answer": self.llm.complete(SYSTEM_PROMPT, "\n\n".join(parts)),
            "edited": False,
            "log": ["Summarizer: wrote a first answer"],
        }
