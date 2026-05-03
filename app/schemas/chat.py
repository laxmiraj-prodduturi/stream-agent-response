from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    query: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="The user's question to the agent.",
        examples=["Explain FastAPI Server-Sent Events streaming"],
    )


class StreamEvent(BaseModel):
    """Describes the shape of every SSE payload this API emits."""

    type: str = Field(..., description="One of: progress | token | error | done")
    node: str | None = Field(None, description="Graph node name (progress events only)")
    message: str | None = Field(None, description="Human-readable status (progress/error events)")
    content: str | None = Field(None, description="Token text (token events only)")
