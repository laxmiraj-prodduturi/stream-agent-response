"""
Set required env vars before any app module is imported by the test session.
This must run before `from main import app` in any test file.
"""
import os

# Provide a dummy key so Settings validation passes without a real .env file.
# Tests that exercise LLM paths must mock agent_graph.astream_events.
os.environ.setdefault("OPENAI_API_KEY", "test-key-not-real")
