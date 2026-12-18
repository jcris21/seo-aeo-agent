"""Tests must never reach a real LLM or leak the user's .env: force the offline mock provider.

`load_dotenv` does not override variables that already exist, so setting these first wins
over whatever the developer put in .env (e.g. LLM_PROVIDER=gemini).
"""
import os

os.environ["LLM_PROVIDER"] = "mock"
os.environ.pop("LLM_MODEL", None)
os.environ.pop("LLM_BASE_URL", None)
