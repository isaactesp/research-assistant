from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    doc_ids: list[str] | None = Field(None, description="Documents to search. Null means all.")
    session_id: str | None = Field(None, description="Null starts a new conversation.")
    top_k: int = Field(5, ge=1, le=20)
    use_agents: bool = Field(True, description="False skips the critic and the editor.")


class Source(BaseModel):
    doc_id: str
    filename: str
    text: str
    score: float


class AskResponse(BaseModel):
    answer: str
    session_id: str
    sources: list[Source]
    workflow_log: list[str]
    edited: bool


class DocumentInfo(BaseModel):
    doc_id: str
    filename: str
    file_type: str
    uploaded_at: str
    characters: int
    chunks: int


class Session(BaseModel):
    session_id: str
    created_at: str
    updated_at: str
    message_count: int


class Message(BaseModel):
    role: str
    content: str
    created_at: str
    metadata: dict


class SessionHistory(Session):
    messages: list[Message]
