"""Corrects the answer following the critic's feedback."""
from openai import OpenAIError

from app.agents.context import GROUNDING_RULES, format_chunks
from app.agents.state import AgentState
from app.logging_setup import get_logger
from app.services.llm import LLM, LLMError

logger = get_logger("agents")

SYSTEM_PROMPT = f"""You correct answers about documents following a reviewer's feedback.
Remove what the excerpts do not support and add what is missing, if the excerpts contain it.
{GROUNDING_RULES}
Reply with the corrected answer only. Do not mention the review."""


class Editor:
    def __init__(self, llm: LLM):
        self.llm = llm

    def __call__(self, state: AgentState) -> AgentState:
        prompt = (
            f"Excerpts:\n{format_chunks(state['chunks'])}\n\n"
            f"Question: {state['search_query']}\n\nAnswer:\n{state['answer']}\n\n"
            f"Feedback:\n{state['feedback']}"
        )
        try:
            answer = self.llm.complete(SYSTEM_PROMPT, prompt)
        except (OpenAIError, LLMError) as error:
            logger.warning("editor failed: %s", error)
            return {"log": ["Editor: failed, keeping the first answer"]}
        return {"answer": answer, "edited": True, "log": ["Editor: corrected the answer"]}
