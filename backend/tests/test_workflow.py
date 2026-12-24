import pytest

from app.agents.critic import Critique
from app.agents.workflow import build_workflow
from app.db.documents import DocumentStore
from app.services.llm import LLMError


@pytest.fixture
def documents(settings, llm):
    store = DocumentStore(settings.documents_dir)
    for name, text in (("pets.txt", "the cat and the dog"), ("sky.txt", "the moon")):
        store.save(name, "TXT", len(text), [text], llm.embed([text], "passage"), "fake-embed")
    return store


def ask(llm, documents, question="where is the cat?", use_review=True, **extra):
    state = {"question": question, "history": "", "doc_ids": None, "top_k": 1, **extra}
    return build_workflow(llm, documents, use_review).invoke(state)


def test_good_answer_skips_the_editor(llm, documents):
    result = ask(llm, documents)
    assert result["answer"] == "draft"
    assert result["edited"] is False
    assert "edit" not in llm.prompts
    assert "the cat and the dog" in llm.prompts["summarize"]
    assert [line.split(":")[0] for line in result["log"]] == ["Researcher", "Summarizer", "Critic"]


def test_gaps_go_to_the_editor(llm, documents):
    llm.critique = Critique(has_gaps=True, feedback="mention the dog")
    result = ask(llm, documents)
    assert (result["answer"], result["edited"]) == ("edited", True)
    assert "mention the dog" in llm.prompts["edit"]


@pytest.mark.parametrize("agent", ["critique", "edit"])
def test_failed_review_keeps_the_draft(llm, documents, agent):
    llm.critique = Critique(has_gaps=True, feedback="x")
    llm.fail_on = {agent}
    result = ask(llm, documents)
    assert (result["answer"], result["edited"]) == ("draft", False)


def test_failed_summary_is_an_error(llm, documents):
    llm.fail_on = {"summarize"}
    with pytest.raises(LLMError):
        ask(llm, documents)


def test_follow_up_is_rewritten_before_searching(llm, documents):
    result = ask(llm, documents, question="and that one?", history="user: what is in the sky?")
    assert result["search_query"] == "tell me about the moon"
    assert result["chunks"][0]["filename"] == "sky.txt"


def test_nothing_to_search_stops_early(llm, documents):
    result = ask(llm, documents, doc_ids=[])
    assert "Upload or select" in result["answer"]
    assert llm.prompts == {}


def test_without_review(llm, documents):
    assert ask(llm, documents, use_review=False)["answer"] == "draft"
    assert set(llm.prompts) == {"summarize"}
