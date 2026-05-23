"""Configuration management for pdf2md."""

import logging
import os
from pathlib import Path
from typing import Optional

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, field_validator

logger = logging.getLogger(__name__)

DEFAULT_LLM_BASE_URL = "https://api.minimaxi.com/v1"
DEFAULT_LLM_MODEL = "MiniMax-M2.7"


def get_config_path() -> Path:
    """Return the default configuration file path."""
    return Path.home() / ".pdf2md" / "config.yaml"


def ensure_config_path() -> Path:
    """Ensure the config directory exists and return the config file path."""
    config_path = get_config_path()
    config_path.parent.mkdir(parents=True, exist_ok=True)
    return config_path


def load_config(config_path: Optional[Path] = None) -> dict:
    """Load configuration from YAML file.

    Returns empty dict if file doesn't exist.
    Logs a warning if the file exists but cannot be parsed.
    """
    path = config_path or get_config_path()
    if not path.exists():
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except (yaml.YAMLError, OSError) as exc:
        logger.warning("Failed to load config from %s: %s", path, exc)
        return {}


def _parse_bool(value: object) -> bool:
    """Parse a string or bool value to a boolean."""
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in ("true", "1", "yes", "on")
    return bool(value)


class Settings(BaseModel):
    """Application settings.

    Priority: CLI args > env vars > .env file > config file > defaults.
    """

    model_config = ConfigDict(extra="ignore")

    # Device configuration
    device: str = "cpu"  # "cpu" or "cuda"

    # OCR options
    force_ocr: bool = False
    redo_inline_math: bool = False

    # LLM configuration
    use_llm: bool = False
    llm_api_key: Optional[str] = None
    llm_base_url: str = DEFAULT_LLM_BASE_URL
    llm_model: str = DEFAULT_LLM_MODEL

    # Output options
    output_format: str = "markdown"

    @field_validator("force_ocr", "use_llm", "redo_inline_math", mode="before")
    @classmethod
    def _bool_validator(cls, value: object) -> bool:
        """Coerce string representations to bool before Pydantic validates."""
        return _parse_bool(value)

    @classmethod
    def from_sources(
        cls,
        cli_args: Optional[dict] = None,
        config_path: Optional[Path] = None,
    ) -> "Settings":
        """Create settings by merging config file, .env file, env vars, and CLI args.

        Priority: CLI args > env vars > .env file > config file > defaults.
        """
        file_config = dict(load_config(config_path))  # copy to avoid mutation

        # Flatten nested llm config from file if present
        if "llm" in file_config and isinstance(file_config["llm"], dict):
            llm_cfg = file_config.pop("llm")
            file_config["llm_api_key"] = llm_cfg.get("api_key")
            file_config["llm_base_url"] = llm_cfg.get("base_url", DEFAULT_LLM_BASE_URL)
            file_config["llm_model"] = llm_cfg.get("model", DEFAULT_LLM_MODEL)
            file_config["use_llm"] = llm_cfg.get("enabled", False)

        # Load .env file first so real env vars can override it
        dotenv_path = Path(".env")
        if dotenv_path.exists():
            load_dotenv(dotenv_path=dotenv_path, override=False)

        # Extract PDF2MD_* env vars (stripping prefix)
        env_prefix = "PDF2MD_"
        env_config: dict[str, object] = {}
        for key, value in os.environ.items():
            if key.startswith(env_prefix):
                env_key = key[len(env_prefix) :].lower()
                env_config[env_key] = value

        # Merge with correct priority: CLI args > env vars > config file
        merged = {**file_config, **env_config, **(cli_args or {})}

        safe_merged = {
            k: v for k, v in merged.items()
            if "key" not in k.lower() and "secret" not in k.lower()
        }
        logger.debug("Merged settings (safe): %s", safe_merged)

        return cls(**merged)
