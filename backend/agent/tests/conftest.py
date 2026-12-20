from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ["AGENT_STORE_PATH"] = ""
os.environ["AGENT_COGNITO_REQUIRED"] = "false"
os.environ["AGENT_LOCAL_DEMO"] = "true"
os.environ["AGENT_PROVIDER"] = "heuristic"
os.environ.pop("AGENT_OPENAI_API_KEY", None)
os.environ.pop("AGENT_BEDROCK_ENABLED", None)


@pytest.fixture()
def agent():
    from festi_agent import FestiAgent
    from festi_agent.config import Settings

    settings = Settings(
        provider="heuristic",
        store_path="",
        openai_api_key=None,
        bedrock_enabled=False,
    )
    return FestiAgent(settings)
