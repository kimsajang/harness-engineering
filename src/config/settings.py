from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings

from src.types.models import LayerName

load_dotenv()

LAYER_PATHS: dict[LayerName, str] = {
    LayerName.TYPES: "src/types",
    LayerName.CONFIG: "src/config",
    LayerName.REPO: "src/repo",
    LayerName.SERVICE: "src/service",
    LayerName.RUNTIME: "src/runtime",
    LayerName.UI: "src/ui",
}

ALLOWED_IMPORTS: dict[LayerName, list[LayerName]] = {
    LayerName.TYPES: [],
    LayerName.CONFIG: [LayerName.TYPES],
    LayerName.REPO: [LayerName.TYPES, LayerName.CONFIG],
    LayerName.SERVICE: [LayerName.TYPES, LayerName.CONFIG, LayerName.REPO],
    LayerName.RUNTIME: [LayerName.TYPES, LayerName.CONFIG, LayerName.REPO, LayerName.SERVICE],
    LayerName.UI: [LayerName.TYPES, LayerName.CONFIG, LayerName.REPO, LayerName.SERVICE, LayerName.RUNTIME],
}


class HarnessSettings(BaseSettings):
    anthropic_api_key: str = Field(default="", alias="ANTHROPIC_API_KEY")
    model: str = Field(default="claude-sonnet-4-6", alias="HARNESS_MODEL")
    max_tokens: int = Field(default=8192, alias="HARNESS_MAX_TOKENS")
    log_level: str = Field(default="INFO", alias="HARNESS_LOG_LEVEL")
    session_dir: Path = Field(default=Path("sessions"), alias="HARNESS_SESSION_DIR")
    entropy_report_dir: Path = Field(default=Path("entropy_reports"), alias="HARNESS_ENTROPY_REPORT_DIR")
    token_budget: int = Field(default=100_000, alias="HARNESS_TOKEN_BUDGET")
    max_retries: int = Field(default=3, alias="HARNESS_MAX_RETRIES")
    loop_detect_threshold: int = Field(default=3, alias="HARNESS_LOOP_DETECT_THRESHOLD")
    human_review_timeout_sec: int = Field(default=300)
    human_review_poll_interval_sec: int = Field(default=3)
    project_root: Path = Field(default_factory=lambda: Path(os.getcwd()))

    model_config = {"populate_by_name": True, "extra": "ignore"}


@lru_cache(maxsize=1)
def get_settings() -> HarnessSettings:
    return HarnessSettings()
