import asyncio
from typing import TypedDict

import structlog
from langchain_openai import ChatOpenAI
from langgraph.graph import END, StateGraph
from openai import APITimeoutError, RateLimitError
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.config import get_settings

logger = structlog.get_logger(__name__)
settings = get_settings()

llm = ChatOpenAI(
    model=settings.model_name,
    temperature=settings.model_temperature,
    streaming=True,
    api_key=settings.openai_api_key,
)


class AgentState(TypedDict):
    user_input: str
    context: str
    final_answer: str


async def planner_node(state: AgentState) -> dict:
    log = logger.bind(node="planner", query=state["user_input"][:80])
    log.info("node_start")
    await asyncio.sleep(0.5)  # Simulates a planning step (e.g. query decomposition)
    plan = "Plan: retrieve relevant context, then synthesize a final answer."
    log.info("node_done", plan=plan)
    return {"context": plan}


async def retriever_node(state: AgentState) -> dict:
    log = logger.bind(node="retriever", query=state["user_input"][:80])
    log.info("node_start")
    await asyncio.sleep(1.0)  # Simulates a vector-store / database lookup
    retrieved = (
        "FastAPI supports Server-Sent Events (SSE) via StreamingResponse "
        "with media_type='text/event-stream'. LangGraph's astream_events() "
        "emits on_chat_model_stream events for each token the LLM produces."
    )
    log.info("node_done", retrieved_chars=len(retrieved))
    return {"context": state["context"] + f"\nRetrieved: {retrieved}"}


@retry(
    retry=retry_if_exception_type((RateLimitError, APITimeoutError)),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    reraise=True,
)
async def _call_llm(prompt: str) -> str:
    # astream_events on the parent graph intercepts this call and emits
    # on_chat_model_stream events for each token — no extra wiring needed.
    response = await llm.ainvoke(prompt)
    return response.content


async def final_node(state: AgentState) -> dict:
    log = logger.bind(node="final", query=state["user_input"][:80])
    log.info("node_start")

    prompt = (
        "You are a helpful assistant. Use the context below to answer the user's question.\n\n"
        f"Context:\n{state['context']}\n\n"
        f"Question: {state['user_input']}\n\n"
        "Answer:"
    )

    answer = await _call_llm(prompt)
    log.info("node_done", answer_chars=len(answer))
    return {"final_answer": answer}


def _build_graph() -> StateGraph:
    graph = StateGraph(AgentState)
    graph.add_node("planner", planner_node)
    graph.add_node("retriever", retriever_node)
    graph.add_node("final", final_node)
    graph.set_entry_point("planner")
    graph.add_edge("planner", "retriever")
    graph.add_edge("retriever", "final")
    graph.add_edge("final", END)
    return graph.compile()


agent_graph = _build_graph()
