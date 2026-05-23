from pydantic import BaseModel


class ChatRequest(BaseModel):
    message: str


class Source(BaseModel):
    chunk_id: str
    doc_name: str
    text: str
    score: float


class ChatResponse(BaseModel):
    response: str
    sources: list[Source]


class HealthResponse(BaseModel):
    status: str
    device: str
    issues: list[str]
