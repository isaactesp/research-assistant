"""Finds the chunks that are relevant to the question."""
from app.agents.state import AgentState
from app.db.documents import DocumentStore
from app.services.llm import LLM

REWRITE_PROMPT = """You turn follow-up questions into standalone search queries.
Use the conversation only to resolve references such as "it", "that" or "the second one".
If the question already stands on its own, return it unchanged.
Keep the language of the question. Reply with the query and nothing else."""

NO_RESULTS = "I could not find any content to search. Upload or select a document first."


class Researcher:
    def __init__(self, llm: LLM, documents: DocumentStore):
        self.llm = llm
        self.documents = documents

    def __call__(self, state: AgentState) -> AgentState:
        query = state["question"]
        if state.get("history"):
            query = self.llm.complete(
                REWRITE_PROMPT, f"Conversation:\n{state['history']}\n\nQuestion: {query}"
            )
        chunks = self.documents.search(
            self.llm.embed([query], "query")[0],
            state["top_k"],
            self.llm.settings.embedding_model,
            state.get("doc_ids"),
        )
        if not chunks:
            return {
                "search_query": query, "chunks": [], "answer": NO_RESULTS, "edited": False,
                "log": ["Researcher: nothing to search"],
            }
        count = len({chunk["doc_id"] for chunk in chunks})
        return {
            "search_query": query,
            "chunks": chunks,
            "log": [f"Researcher: found {len(chunks)} chunks in {count} document(s)"],
        }
