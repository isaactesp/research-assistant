"""One FAISS index per document, so any subset of them can be searched."""
import hashlib
import json
import re
import shutil
import threading
from datetime import datetime, timezone
from pathlib import Path

import faiss
import numpy as np

from app.logging_setup import get_logger

logger = get_logger("database")


class DocumentNotFound(LookupError):
    pass


class IncompatibleIndex(ValueError):
    """The document was indexed with a different embedding model."""


def make_doc_id(filename: str) -> str:
    """Readable and filesystem safe. The hash keeps 'a b.txt' and 'a_b.txt' apart."""
    slug = re.sub(r"[^a-z0-9]+", "-", filename.lower()).strip("-")[:50]
    return f"{slug or 'document'}-{hashlib.sha256(filename.encode()).hexdigest()[:8]}"


class DocumentStore:
    def __init__(self, base_dir: Path):
        self.base_dir = base_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()

    def save(
        self, filename: str, file_type: str, characters: int,
        chunks: list[str], vectors: np.ndarray, embedding_model: str,
    ) -> dict:
        """Index a document. Uploading the same filename again replaces it."""
        vectors = _normalized(vectors)
        index = faiss.IndexFlatIP(vectors.shape[1])  # cosine similarity on unit vectors
        index.add(vectors)
        info = {
            "doc_id": make_doc_id(filename),
            "filename": filename,
            "file_type": file_type,
            "uploaded_at": datetime.now(timezone.utc).isoformat(),
            "characters": characters,
            "chunks": len(chunks),
            "embedding_model": embedding_model,
        }
        with self._lock:
            path = self.base_dir / info["doc_id"]
            path.mkdir(exist_ok=True)
            # info.json marks the document as complete, so it goes last
            (path / "info.json").unlink(missing_ok=True)
            faiss.write_index(index, str(path / "index.faiss"))
            _write_json(path / "chunks.json", chunks)
            _write_json(path / "info.json", info)
        logger.info("saved %s with %d chunks", info["doc_id"], len(chunks))
        return info

    def list_documents(self) -> list[dict]:
        with self._lock:
            documents = [_read_json(path) for path in self.base_dir.glob("*/info.json")]
        return sorted(documents, key=lambda info: info["uploaded_at"])

    def delete(self, doc_id: str) -> None:
        with self._lock:
            self._get(doc_id)
            shutil.rmtree(self.base_dir / doc_id)
        logger.info("deleted %s", doc_id)

    def search(
        self, vector: np.ndarray, top_k: int, embedding_model: str,
        doc_ids: list[str] | None = None,
    ) -> list[dict]:
        """Best chunks across the given documents (all of them when None)."""
        query = _normalized(vector.reshape(1, -1))
        results = []
        with self._lock:
            if doc_ids is None:
                documents = self.list_documents()
            else:
                documents = [self._get(doc_id) for doc_id in dict.fromkeys(doc_ids)]
            for info in documents:
                if info["embedding_model"] != embedding_model:
                    raise IncompatibleIndex(
                        f"'{info['filename']}' was indexed with {info['embedding_model']}. "
                        f"Upload it again to use {embedding_model}."
                    )
                path = self.base_dir / info["doc_id"]
                index = faiss.read_index(str(path / "index.faiss"))
                chunks = _read_json(path / "chunks.json")
                scores, positions = index.search(query, min(top_k, index.ntotal))
                results += [
                    {
                        "doc_id": info["doc_id"],
                        "filename": info["filename"],
                        "text": chunks[position],
                        "score": round(float(score), 4),
                    }
                    for score, position in zip(scores[0], positions[0])
                ]
        results.sort(key=lambda result: result["score"], reverse=True)
        return results[:top_k]

    def stats(self) -> dict:
        documents = self.list_documents()
        return {
            "total_documents": len(documents),
            "total_chunks": sum(info["chunks"] for info in documents),
            "total_characters": sum(info["characters"] for info in documents),
        }

    def _get(self, doc_id: str) -> dict:
        # matching against known ids means a doc_id can never point outside base_dir
        for info in self.list_documents():
            if info["doc_id"] == doc_id:
                return info
        raise DocumentNotFound(f"Document not found: {doc_id}")


def _normalized(vectors: np.ndarray) -> np.ndarray:
    vectors = np.array(vectors, dtype="float32")  # copy, normalize_L2 works in place
    faiss.normalize_L2(vectors)
    return vectors


def _write_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))
