import json

import structlog
from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.config import get_settings
from app.schemas.chat import ChatRequest
from app.services.graph_app1 import agent_graph

logger = structlog.get_logger(__name__)
settings = get_settings()

router = APIRouter()


@router.get("/health", summary="Health check")
async def health() -> dict:
    return {"status": "ok", "environment": settings.environment}


@router.post(
    "/chat/stream",
    summary="Stream an agent response via Server-Sent Events",
    response_description="text/event-stream of JSON payloads",
    responses={
        200: {
            "description": "SSE stream. Each `data:` line is a JSON object with a `type` field: "
                           "`progress` | `token` | `error` | `done`."
        }
    },
)
async def stream_chat(request: ChatRequest) -> StreamingResponse:
    """
    Runs the LangGraph agent and streams intermediate progress and LLM tokens
    back to the caller as Server-Sent Events.

    Event shapes
    ------------
    - ``{"type": "progress", "node": "<name>", "message": "..."}``
    - ``{"type": "token",    "content": "<text>"}``
    - ``{"type": "error",    "message": "..."}``
    - ``{"type": "done"}``
    """
    log = logger.bind(query=request.query[:80])
    log.info("chat_stream_start")

    async def event_generator():
        input_state = {
            "user_input": request.query,
            "context": "",
            "final_answer": "",
        }

        try:
            async for event in agent_graph.astream_events(input_state, version="v2"):
                event_type = event["event"]
                node_name = event.get("name", "")

                if event_type == "on_chain_start" and node_name:
                    yield _sse({"type": "progress", "node": node_name, "message": f"Started {node_name}"})

                elif event_type == "on_chain_end" and node_name:
                    yield _sse({"type": "progress", "node": node_name, "message": f"Finished {node_name}"})

                elif event_type == "on_chat_model_stream":
                    token: str = event["data"]["chunk"].content
                    if token:
                        yield _sse({"type": "token", "content": token})

        except Exception:
            log.exception("chat_stream_error")
            yield _sse({"type": "error", "message": "An error occurred while processing your request."})

        finally:
            log.info("chat_stream_done")
            yield _sse({"type": "done"})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            # Prevent proxy/CDN buffering — critical for low-latency SSE
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


def _sse(payload: dict) -> str:
    """Formats a dict as an SSE data line."""
    return f"data: {json.dumps(payload)}\n\n"
