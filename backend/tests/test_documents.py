import numpy as np
import pytest

from app.db.documents import DocumentNotFound, DocumentStore, IncompatibleIndex, make_doc_id

MODEL = "test-model"


@pytest.fixture
def store(tmp_path):
    return DocumentStore(tmp_path / "documents")


def add(store, filename, chunks, vectors, model=MODEL):
    return store.save(filename, "TXT", 10, chunks, np.array(vectors, dtype="float32"), model)


def test_search_ranks_across_documents(store):
    add(store, "a.txt", ["far", "exact"], [[0, 1], [5, 0]])
    add(store, "b.txt", ["close"], [[1, 0.2]])
    results = store.search(np.array([1, 0]), 2, MODEL)
    assert [r["text"] for r in results] == ["exact", "close"]
    assert results[0]["score"] == 1.0


def test_search_only_selected_documents(store):
    add(store, "a.txt", ["a"], [[1, 0]])
    b = add(store, "b.txt", ["b"], [[0, 1]])
    assert [r["text"] for r in store.search(np.array([1, 0]), 5, MODEL, [b["doc_id"]])] == ["b"]
    assert store.search(np.array([1, 0]), 5, MODEL, []) == []


def test_survives_restart_and_replaces_same_filename(store):
    add(store, "a.txt", ["old", "old2"], [[1, 0], [1, 0]])
    add(store, "a.txt", ["new"], [[1, 0]])
    reopened = DocumentStore(store.base_dir)
    assert [r["text"] for r in reopened.search(np.array([1, 0]), 5, MODEL)] == ["new"]
    assert reopened.stats()["total_chunks"] == 1


def test_similar_names_do_not_collide():
    assert make_doc_id("a b.txt") != make_doc_id("a_b.txt")


def test_delete_and_unknown_ids(store):
    info = add(store, "a.txt", ["a"], [[1, 0]])
    for bad in ("nope", "..", "../..", ""):
        with pytest.raises(DocumentNotFound):
            store.delete(bad)
    store.delete(info["doc_id"])
    assert store.list_documents() == []


def test_rejects_other_embedding_model(store):
    add(store, "a.txt", ["a"], [[1, 0]], model="old-model")
    with pytest.raises(IncompatibleIndex):
        store.search(np.array([1, 0]), 5, MODEL)
