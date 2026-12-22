import pytest

from app.db.conversations import ConversationStore, SessionNotFound


@pytest.fixture
def store(tmp_path):
    return ConversationStore(tmp_path / "conversations.db")


def test_messages_persist_in_order(store):
    session_id = store.create_session()["session_id"]
    store.add_exchange(session_id, "q1", "a1", {"sources": ["x"]})
    store.add_exchange(session_id, "q2", "a2", {})
    reopened = ConversationStore(store.db_path)
    messages = reopened.get_messages(session_id)
    assert [m["content"] for m in messages] == ["q1", "a1", "q2", "a2"]
    assert messages[1]["metadata"] == {"sources": ["x"]}
    assert [m["content"] for m in reopened.get_messages(session_id, limit=2)] == ["q2", "a2"]
    assert reopened.get_session(session_id)["message_count"] == 4


def test_delete_removes_messages(store):
    session_id = store.create_session()["session_id"]
    store.add_exchange(session_id, "q", "a", {})
    store.delete_session(session_id)
    assert store.stats() == {"total_sessions": 0, "total_messages": 0}
    assert store.list_sessions() == []


def test_unknown_session(store):
    for call in (store.get_session, store.get_messages, store.delete_session):
        with pytest.raises(SessionNotFound):
            call("nope")
    with pytest.raises(SessionNotFound):
        store.add_exchange("nope", "q", "a", {})
