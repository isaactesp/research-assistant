"""HTTP api."""
from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from openai import OpenAIError

from app.agents.workflow import build_workflow
from app.config import Settings, load_settings
from app.db.conversations import ConversationStore, SessionNotFound
from app.db.documents import DocumentNotFound, DocumentStore, IncompatibleIndex
from app.logging_setup import get_logger, setup_logging
from app.schemas import (
    AskRequest, AskResponse, DocumentInfo, Session, SessionHistory,
)
from app.services.llm import LLM, LLMError
from app.services.parser import ParseError, chunk_text, extract_text

logger = get_logger("api")

HISTORY_MESSAGES = 10

ERROR_STATUS = {
    ParseError: 400,
    DocumentNotFound: 404,
    SessionNotFound: 404,
    IncompatibleIndex: 409,
    LLMError: 503,
}


def create_app(settings: Settings, llm: LLM | None = None) -> FastAPI:
    setup_logging(settings.logs_dir)
    llm = llm or LLM(settings)
    documents = DocumentStore(settings.documents_dir)
    conversations = ConversationStore(settings.conversations_db)
    agents_workflow = build_workflow(llm, documents)
    simple_workflow = build_workflow(llm, documents, use_review=False)

    app = FastAPI(title="Research Assistant")
    app.add_middleware(
        CORSMiddleware, allow_origins=settings.cors_origins,
        allow_methods=["*"], allow_headers=["*"],
    )

    def handle_known_error(request: Request, error: Exception) -> JSONResponse:
        logger.warning("%s %s: %s", request.method, request.url.path, error)
        return JSONResponse({"detail": str(error)}, ERROR_STATUS[type(error)])

    for error_type in ERROR_STATUS:
        app.add_exception_handler(error_type, handle_known_error)

    @app.exception_handler(OpenAIError)
    def handle_model_error(request: Request, error: OpenAIError) -> JSONResponse:
        # both providers use the openai client, so the host tells which one failed
        failed = getattr(error, "request", None)
        host = failed.url.host if failed else "the model provider"
        logger.error("request to %s failed: %s", host, error)
        return JSONResponse(
            {"detail": f"The request to {host} failed ({type(error).__name__}). See the api log."},
            502,
        )

    # the endpoints are plain functions, so fastapi runs their blocking work in threads

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/documents")
    def list_documents() -> list[DocumentInfo]:
        return documents.list_documents()

    @app.post("/documents", status_code=201)
    def upload_document(file: UploadFile) -> DocumentInfo:
        filename = file.filename or "document"
        limit = settings.max_upload_mb * 1024 * 1024
        data = file.file.read(limit + 1)
        if len(data) > limit:
            raise HTTPException(413, f"The file is larger than {settings.max_upload_mb} MB.")
        text, file_type = extract_text(filename, data)
        chunks = chunk_text(text)
        info = documents.save(
            filename, file_type, len(text), chunks, llm.embed(chunks, "passage"),
            settings.embedding_model,
        )
        logger.info("uploaded %s: %d chunks", filename, len(chunks))
        return info

    @app.delete("/documents/{doc_id}", status_code=204)
    def delete_document(doc_id: str) -> None:
        documents.delete(doc_id)

    @app.post("/ask")
    def ask(request: AskRequest) -> AskResponse:
        question = request.question.strip()
        if not question:
            raise HTTPException(422, "The question is empty.")
        history = ""
        if request.session_id:
            messages = conversations.get_messages(request.session_id, limit=HISTORY_MESSAGES)
            history = "\n".join(f"{m['role']}: {m['content']}" for m in messages)

        workflow = agents_workflow if request.use_agents else simple_workflow
        result = workflow.invoke(
            {
                "question": question, "history": history,
                "doc_ids": request.doc_ids, "top_k": request.top_k,
            }
        )

        # saved only once there is an answer, so failures leave no half exchanges
        session_id = request.session_id or conversations.create_session()["session_id"]
        details = {
            "sources": result["chunks"], "workflow_log": result["log"], "edited": result["edited"],
        }
        conversations.add_exchange(session_id, question, result["answer"], details)
        logger.info("answered in session %s: %s", session_id, " | ".join(result["log"]))
        return AskResponse(answer=result["answer"], session_id=session_id, **details)

    @app.get("/sessions")
    def list_sessions() -> list[Session]:
        return conversations.list_sessions()

    @app.post("/sessions", status_code=201)
    def create_session() -> Session:
        return conversations.create_session()

    @app.get("/sessions/{session_id}")
    def get_session(session_id: str) -> SessionHistory:
        return {
            **conversations.get_session(session_id),
            "messages": conversations.get_messages(session_id),
        }

    @app.delete("/sessions/{session_id}", status_code=204)
    def delete_session(session_id: str) -> None:
        conversations.delete_session(session_id)

    @app.get("/workflow/diagram")
    def workflow_diagram() -> dict:
        return {"format": "mermaid", "diagram": agents_workflow.get_graph().draw_mermaid()}

    @app.get("/stats")
    def stats() -> dict:
        return {"documents": documents.stats(), "conversations": conversations.stats()}

    return app


app = create_app(load_settings())
