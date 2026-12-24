import json
from dataclasses import replace

import httpx
import pytest
from fastapi.testclient import TestClient

from app.agents.critic import Critique
from app.main import create_app
from app.services.llm import LLM, LLMError


@pytest.fixture
def client(settings, llm):
    return TestClient(create_app(settings, llm))


def upload(client, name="pets.txt", content=b"the cat sleeps"):
    return client.post("/documents", files={"file": (name, content)})


def test_upload_list_delete(client):
    created = upload(client)
    assert created.status_code == 201
    assert created.json()["chunks"] == 1
    assert client.get("/documents").json() == [created.json()]
    assert client.delete(f"/documents/{created.json()['doc_id']}").status_code == 204
    assert client.get("/documents").json() == []


def test_upload_errors(client):
    assert upload(client, "x.exe").status_code == 400
    assert upload(client, content=b" ").status_code == 400
    assert upload(client, content=b"a" * (1024 * 1024 + 1)).status_code == 413


def test_conversation(client, llm):
    upload(client)
    first = client.post("/ask", json={"question": "where is the cat?"}).json()
    assert first["answer"] == "draft"
    assert llm.embedded == ["passage", "query"]
    assert first["sources"][0]["filename"] == "pets.txt"
    second = client.post("/ask", json={"question": "why?", "session_id": first["session_id"]})
    assert second.json()["session_id"] == first["session_id"]
    assert "user: where is the cat?\nassistant: draft" in llm.prompts["rewrite"]
    history = client.get(f"/sessions/{first['session_id']}").json()
    assert [m["content"] for m in history["messages"]] == [
        "where is the cat?", "draft", "why?", "draft",
    ]
    assert client.get("/stats").json() == {
        "documents": {"total_documents": 1, "total_chunks": 1, "total_characters": 14},
        "conversations": {"total_sessions": 1, "total_messages": 4},
    }


def test_simple_mode_skips_review(client, llm):
    upload(client)
    client.post("/ask", json={"question": "cat?", "use_agents": False})
    assert "critique" not in llm.prompts


def test_ask_errors(client, llm):
    upload(client)
    assert client.post("/ask", json={"question": "  "}).status_code == 422
    assert client.post("/ask", json={"question": "x", "session_id": "nope"}).status_code == 404
    assert client.post("/ask", json={"question": "x", "doc_ids": ["nope"]}).status_code == 404
    llm.fail_on = {"summarize"}
    assert client.post("/ask", json={"question": "x"}).status_code == 503
    assert client.get("/sessions").json() == []


def test_missing_keys_are_explained(settings):
    response = upload(TestClient(create_app(settings)))
    assert response.status_code == 503
    assert "NVIDIA_API_KEY" in response.json()["detail"]
    with pytest.raises(LLMError, match="OPENAI_API_KEY"):
        LLM(settings).complete("s", "u")


def test_failed_request_names_the_provider(settings):
    llm = LLM(replace(settings, nvidia_api_key="wrong"))
    transport = httpx.MockTransport(lambda request: httpx.Response(401, json={}))
    llm.embedding_client = llm.embedding_client.with_options(
        http_client=httpx.Client(transport=transport)
    )
    response = upload(TestClient(create_app(settings, llm)))
    assert response.status_code == 502
    assert "integrate.api.nvidia.com" in response.json()["detail"]


def test_sessions_and_diagram(client):
    session_id = client.post("/sessions").json()["session_id"]
    assert client.delete(f"/sessions/{session_id}").status_code == 204
    assert client.get(f"/sessions/{session_id}").status_code == 404
    assert "critique" in client.get("/workflow/diagram").json()["diagram"]


def test_real_client_requests(settings):
    """Runs the real wrapper against a fake transport, to check what goes over the wire."""
    sent, hosts = [], []

    def respond(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        sent.append(body)
        hosts.append(request.url.host)
        if request.url.path.endswith("/embeddings"):
            data = [{"object": "embedding", "index": i, "embedding": [1.0, float(i)]}
                    for i in range(len(body["input"]))]
            usage = {"prompt_tokens": 1, "total_tokens": 1}
            return httpx.Response(200, json={
                "object": "list", "model": "m", "data": data, "usage": usage})
        content = '{"feedback": "", "has_gaps": false}' if "response_format" in body else " hi "
        return httpx.Response(200, json={
            "id": "1", "object": "chat.completion", "created": 1, "model": "m",
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": content}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}})

    llm = LLM(replace(settings, llm_temperature=0.2, openai_api_key="a", nvidia_api_key="b"))
    http_client = httpx.Client(transport=httpx.MockTransport(respond))
    llm.client = llm.client.with_options(http_client=http_client)
    llm.embedding_client = llm.embedding_client.with_options(http_client=http_client)
    assert llm.complete("s", "u") == "hi"
    assert llm.parse("s", "u", Critique).has_gaps is False
    assert llm.embed(["a"] * 100, "passage").shape == (100, 2)
    assert sent[0]["temperature"] == 0.2
    assert sent[1]["response_format"]["json_schema"]["strict"] is True
    assert [len(body["input"]) for body in sent[2:]] == [64, 36]
    assert sent[2]["input_type"] == "passage"
    assert sent[2]["encoding_format"] == "float"
    assert hosts == ["api.openai.com"] * 2 + ["integrate.api.nvidia.com"] * 2
