import json
import os

import httpx
import streamlit as st

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")
STREAM_URL = f"{API_BASE_URL}/chat/stream"

st.set_page_config(page_title="LangGraph Streaming Demo", layout="centered")
st.title("LangGraph + FastAPI SSE + Streamlit")
st.caption("Ask a question — the agent streams progress and answer tokens in real time.")

query = st.text_input("Your question", "Explain FastAPI Server-Sent Events streaming")

if st.button("Run Agent", type="primary", disabled=not query.strip()):
    progress_placeholder = st.empty()
    answer_placeholder = st.empty()

    progress_lines: list[str] = []
    answer_tokens: list[str] = []

    try:
        with httpx.stream(
            "POST",
            STREAM_URL,
            json={"query": query},
            timeout=120,
        ) as response:
            response.raise_for_status()

            for line in response.iter_lines():
                if not line or not line.startswith("data: "):
                    continue

                raw = line[len("data: "):]

                try:
                    event = json.loads(raw)
                except json.JSONDecodeError:
                    continue

                event_type = event.get("type")

                if event_type == "progress":
                    progress_lines.append(event.get("message", ""))
                    progress_placeholder.info("\n\n".join(progress_lines))

                elif event_type == "token":
                    answer_tokens.append(event.get("content", ""))
                    answer_placeholder.markdown("".join(answer_tokens))

                elif event_type == "error":
                    st.error(event.get("message", "Unknown error from agent."))

                elif event_type == "done":
                    progress_lines.append("Done ✓")
                    progress_placeholder.info("\n\n".join(progress_lines))

    except httpx.ConnectError:
        st.error(f"Cannot reach the API at {API_BASE_URL}. Is the server running?")
    except httpx.HTTPStatusError as exc:
        st.error(f"API returned an error: {exc.response.status_code}")
    except Exception as exc:
        st.error(f"Unexpected error: {exc}")
