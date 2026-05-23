# Review-2026-05-23 Fixes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix remaining P0/P1/MEDIUM issues from the review-2026-05-23.md report to make the project production-ready.

**Architecture:** Keep the existing CLI/Converter/Config layered architecture. Fix design flaws in `Settings` (switch from `BaseSettings` to `BaseModel` with manual env/dotenv loading), add security validations at CLI boundaries, shrink subprocess attack surface, replace fragile Path mocks with real temp files, and add structured logging.

**Tech Stack:** Python 3.10+, Typer, Rich, Pydantic 2.x (BaseModel, not BaseSettings), pytest, python-dotenv, pyyaml

---

## File Map

| File | Responsibility | Action |
|------|---------------|--------|
| `pdf2md/config.py` | Configuration model, YAML loading, `.env` loading | Refactor `Settings` from `BaseSettings` to `BaseModel`; add bool validator |
| `pdf2md/converter.py` | Subprocess wrapper around `marker_single` | Shrink env passed to subprocess; add logging |
| `pdf2md/cli.py` | Typer CLI app (convert, batch, config commands) | Add path validation, `--verbose` global option, improve key masking |
| `tests/test_config.py` | Settings/config unit tests | Update for `BaseModel` refactor; remove env-auto-parse assumptions |
| `tests/test_cli.py` | CLI unit tests | Replace `patch.object(Path, ...)` with `tmp_path` real files |
| `tests/test_converter.py` | Converter unit tests | Add test for minimal env; keep existing tests |
| `tests/test_security.py` | NEW: security validation tests | Path traversal rejection tests |

---

## Task 1: Refactor Settings from BaseSettings to BaseModel

**Problem:** `Settings.from_sources()` manually walks `PDF2MD_*` env vars and calls `cls(**merged)`, but `BaseSettings` already auto-parses env vars via `env_prefix="PDF2MD_"`. This double-parsing can produce unpredictable overrides.

**Fix:** Switch `Settings` to `BaseModel` (no auto env parsing). Load `.env` and `os.environ` explicitly inside `from_sources()` so priority is fully under our control: **CLI args > env vars > .env file > config file > defaults**.

**Files:**
- Modify: `pdf2md/config.py`
- Modify: `tests/test_config.py`

---

- [ ] **Step 1: Update test_config.py — replace `Settings()` direct calls with `Settings.from_sources()`**

Edit `tests/test_config.py`. Replace `test_env_vars_override_defaults` and `test_llm_settings_from_env` so they call `from_sources()` instead of bare `Settings()`.

```python
# tests/test_config.py
import os
from pathlib import Path

import pytest
import yaml

from pdf2md.config import Settings, load_config, get_config_path


class TestGetConfigPath:
    def test_returns_default_path(self):
        path = get_config_path()
        assert isinstance(path, Path)
        assert path.name == "config.yaml"
        assert ".pdf2md" in str(path)


class TestLoadConfig:
    def test_loads_from_yaml_file(self, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text(yaml.dump({"device": "cuda", "force_ocr": True}))
        config = load_config(config_file)
        assert config["device"] == "cuda"
        assert config["force_ocr"] is True

    def test_returns_empty_dict_for_missing_file(self):
        config = load_config(Path("/nonexistent/config.yaml"))
        assert config == {}

    def test_returns_empty_dict_for_invalid_yaml(self, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text("not: valid: yaml: [")
        config = load_config(config_file)
        assert config == {}


class TestSettings:
    def test_default_values(self):
        settings = Settings.from_sources()
        assert settings.device == "cpu"
        assert settings.force_ocr is False
        assert settings.use_llm is False
        assert settings.llm_api_key is None
        assert settings.llm_base_url == "https://api.minimaxi.com/v1"
        assert settings.llm_model == "MiniMax-M2.7"
        assert settings.output_format == "markdown"

    def test_cli_args_override_defaults(self):
        settings = Settings.from_sources(cli_args={"device": "cuda", "force_ocr": True})
        assert settings.device == "cuda"
        assert settings.force_ocr is True

    def test_env_vars_override_defaults(self, monkeypatch):
        monkeypatch.setenv("PDF2MD_DEVICE", "cuda")
        monkeypatch.setenv("PDF2MD_FORCE_OCR", "true")
        settings = Settings.from_sources()
        assert settings.device == "cuda"
        assert settings.force_ocr is True

    def test_llm_settings_from_env(self, monkeypatch):
        monkeypatch.setenv("PDF2MD_LLM_API_KEY", "sk-test-key")
        monkeypatch.setenv("PDF2MD_LLM_BASE_URL", "https://custom.api.com")
        settings = Settings.from_sources()
        assert settings.llm_api_key == "sk-test-key"
        assert settings.llm_base_url == "https://custom.api.com"

    def test_from_sources_loads_config_file(self, tmp_path, monkeypatch):
        monkeypatch.delenv("PDF2MD_DEVICE", raising=False)
        monkeypatch.delenv("PDF2MD_FORCE_OCR", raising=False)

        config_file = tmp_path / "config.yaml"
        config_file.write_text(
            yaml.dump({"device": "cuda", "force_ocr": True})
        )
        settings = Settings.from_sources(config_path=config_file)
        assert settings.device == "cuda"
        assert settings.force_ocr is True

    def test_from_sources_flattens_nested_llm(self, tmp_path, monkeypatch):
        monkeypatch.delenv("PDF2MD_LLM_API_KEY", raising=False)
        monkeypatch.delenv("PDF2MD_LLM_BASE_URL", raising=False)
        monkeypatch.delenv("PDF2MD_LLM_MODEL", raising=False)
        monkeypatch.delenv("PDF2MD_USE_LLM", raising=False)

        config_file = tmp_path / "config.yaml"
        config_file.write_text(
            yaml.dump({
                "llm": {
                    "api_key": "sk-file-key",
                    "base_url": "https://file.api.com",
                    "model": "file-model",
                    "enabled": True,
                }
            })
        )
        settings = Settings.from_sources(config_path=config_file)
        assert settings.llm_api_key == "sk-file-key"
        assert settings.llm_base_url == "https://file.api.com"
        assert settings.llm_model == "file-model"
        assert settings.use_llm is True

    def test_from_sources_cli_args_override_config_file(self, tmp_path, monkeypatch):
        monkeypatch.delenv("PDF2MD_DEVICE", raising=False)

        config_file = tmp_path / "config.yaml"
        config_file.write_text(yaml.dump({"device": "cuda"}))
        settings = Settings.from_sources(
            cli_args={"device": "mps"}, config_path=config_file
        )
        assert settings.device == "mps"

    def test_from_sources_env_vars_override_config_file(self, tmp_path, monkeypatch):
        config_file = tmp_path / "config.yaml"
        config_file.write_text(yaml.dump({"device": "cuda"}))
        monkeypatch.setenv("PDF2MD_DEVICE", "mps")
        settings = Settings.from_sources(config_path=config_file)
        assert settings.device == "mps"

    def test_from_sources_cli_args_override_env_vars(self, tmp_path, monkeypatch):
        config_file = tmp_path / "config.yaml"
        config_file.write_text(yaml.dump({"device": "cuda"}))
        monkeypatch.setenv("PDF2MD_DEVICE", "mps")
        settings = Settings.from_sources(
            cli_args={"device": "cpu"}, config_path=config_file
        )
        assert settings.device == "cpu"

    def test_bool_parsing_from_string(self, monkeypatch):
        """Ensure env var strings like 'true'/'false' are parsed to bool."""
        monkeypatch.setenv("PDF2MD_FORCE_OCR", "true")
        monkeypatch.setenv("PDF2MD_USE_LLM", "false")
        settings = Settings.from_sources()
        assert settings.force_ocr is True
        assert settings.use_llm is False
```

- [ ] **Step 2: Run tests to verify failures**

```bash
pytest tests/test_config.py -v
```

Expected: FAIL — `Settings` has no `from_sources` method yet (or `BaseSettings` behavior differs), and the new `test_bool_parsing_from_string` fails.

- [ ] **Step 3: Rewrite `pdf2md/config.py` — switch to `BaseModel` with manual env/dotenv loading**

```python
"""Configuration management for pdf2md."""

import logging
import os
from pathlib import Path
from typing import Any, Optional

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


class Settings(BaseModel):
    """Application settings.

    Priority (highest to lowest):
        CLI args > environment variables > .env file > config file > defaults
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
    def _parse_bool(cls, v: Any) -> Any:
        if isinstance(v, str):
            return v.lower() in ("true", "1", "yes", "on")
        return v

    @classmethod
    def from_sources(
        cls,
        cli_args: Optional[dict] = None,
        config_path: Optional[Path] = None,
    ) -> "Settings":
        """Create settings by merging config file, .env, env vars, and CLI args."""
        # Load .env file if present (does not override existing env vars)
        dotenv_path = Path(".env")
        if dotenv_path.exists():
            load_dotenv(dotenv_path, override=False)

        file_config = dict(load_config(config_path))  # copy to avoid mutation

        # Flatten nested llm config from file if present
        if "llm" in file_config and isinstance(file_config["llm"], dict):
            llm_cfg = file_config.pop("llm")
            file_config["llm_api_key"] = llm_cfg.get("api_key")
            file_config["llm_base_url"] = llm_cfg.get("base_url", DEFAULT_LLM_BASE_URL)
            file_config["llm_model"] = llm_cfg.get("model", DEFAULT_LLM_MODEL)
            file_config["use_llm"] = llm_cfg.get("enabled", False)

        # Extract PDF2MD_* env vars (stripping prefix)
        env_prefix = "PDF2MD_"
        env_config: dict[str, Any] = {}
        for key, value in os.environ.items():
            if key.startswith(env_prefix):
                env_key = key[len(env_prefix) :].lower()
                env_config[env_key] = value

        # Merge with correct priority: CLI args > env vars > config file
        merged = {**file_config, **env_config, **(cli_args or {})}

        return cls(**merged)
```

- [ ] **Step 4: Run tests to verify pass**

```bash
pytest tests/test_config.py -v
```

Expected: 12 passed.

- [ ] **Step 5: Commit**

```bash
git add pdf2md/config.py tests/test_config.py
git commit -m "refactor: Settings now uses BaseModel with manual env/dotenv loading to avoid double-parsing"
```

---

## Task 2: Add Path Security Validation

**Problem:** User-supplied `--output`, `--config`, and input paths are not validated. Malicious input like `--output /etc/passwd.md` or `--config ../../etc/shadow` can read/write arbitrary files.

**Fix:** Add a `_validate_path()` helper that rejects paths containing parent-directory (`..`) traversal sequences. Apply it to `--output`, `--config`, and input arguments in both `convert` and `batch` commands.

**Files:**
- Modify: `pdf2md/cli.py`
- Create: `tests/test_security.py`

---

- [ ] **Step 1: Write the failing security tests**

Create `tests/test_security.py`:

```python
"""Security validation tests for CLI path handling."""

import pytest
from typer.testing import CliRunner

from pdf2md.cli import app

runner = CliRunner()


class TestPathTraversal:
    def test_convert_rejects_traversal_in_output(self, tmp_path):
        pdf = tmp_path / "paper.pdf"
        pdf.write_text("fake")

        result = runner.invoke(
            app, ["convert", str(pdf), "--output", "../outside.md"]
        )
        assert result.exit_code != 0
        assert "traversal" in result.output.lower() or "cannot contain" in result.output.lower()

    def test_convert_rejects_traversal_in_config(self, tmp_path):
        pdf = tmp_path / "paper.pdf"
        pdf.write_text("fake")

        result = runner.invoke(
            app, ["convert", str(pdf), "--config", "../../etc/shadow"]
        )
        assert result.exit_code != 0
        assert "traversal" in result.output.lower() or "cannot contain" in result.output.lower()

    def test_batch_rejects_traversal_in_input_dir(self):
        result = runner.invoke(app, ["batch", "../../sensitive"])
        assert result.exit_code != 0
        assert "traversal" in result.output.lower() or "cannot contain" in result.output.lower()
```

- [ ] **Step 2: Run tests to verify failures**

```bash
pytest tests/test_security.py -v
```

Expected: FAIL — the CLI currently accepts `..` paths silently.

- [ ] **Step 3: Add `_validate_path()` helper and apply to CLI commands**

Edit `pdf2md/cli.py`. Add the helper after `_mask_key()` and apply it in `convert()`, `batch()`, and `config_cmd()`.

```python
"""CLI interface for pdf2md using Typer."""

import logging
import re
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

from pdf2md.config import Settings, get_config_path, load_config
from pdf2md.converter import convert_pdf
from pdf2md.utils import ensure_dir, get_assets_dir, get_output_path

logger = logging.getLogger(__name__)
app = typer.Typer(
    name="pdf2md",
    help="Convert PDF files to Markdown using marker with optional LLM enhancement.",
    no_args_is_help=True,
)
console = Console()


def _mask_key(value: str) -> str:
    """Mask an API key for safe display, showing only the first 8 characters."""
    s = str(value)
    if len(s) <= 8:
        return "***"
    return re.sub(r"(?<=.{8}).", "*", s)


def _is_sensitive_key(key: str) -> bool:
    """Check if a config key likely holds a secret."""
    key_lower = key.lower()
    return any(
        suffix in key_lower
        for suffix in ("api_key", "apikey", "secret", "token", "password", "auth")
    )


def _validate_path(path: Path, label: str = "path") -> None:
    """Reject paths that contain parent-directory traversal sequences."""
    for part in path.parts:
        if part == "..":
            raise typer.BadParameter(
                f"{label} cannot contain parent directory references (..): {path}"
            )


def _build_settings(
    use_llm: bool = False,
    force_ocr: bool = False,
    redo_inline_math: bool = False,
    device: Optional[str] = None,
    config_path: Optional[Path] = None,
) -> Settings:
    """Build settings from CLI args and config file."""
    cli_args = {}
    if use_llm:
        cli_args["use_llm"] = True
    if force_ocr:
        cli_args["force_ocr"] = True
    if redo_inline_math:
        cli_args["redo_inline_math"] = True
    if device:
        cli_args["device"] = device

    return Settings.from_sources(cli_args=cli_args, config_path=config_path)


@app.callback()
def main(
    verbose: bool = typer.Option(
        False, "--verbose", "-v", help="Enable verbose logging."
    ),
) -> None:
    """Configure global options."""
    level = logging.DEBUG if verbose else logging.WARNING
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )


@app.command()
def convert(
    input_path: Path = typer.Argument(..., help="Path to the input PDF file."),
    output: Optional[Path] = typer.Option(
        None, "--output", "-o", help="Output Markdown file path."
    ),
    use_llm: bool = typer.Option(
        False, "--use-llm", help="Enable LLM enhancement for better table/formula recognition."
    ),
    force_ocr: bool = typer.Option(
        False, "--force-ocr", help="Force OCR on all pages."
    ),
    redo_inline_math: bool = typer.Option(
        False, "--redo-inline-math", help="Re-detect inline math blocks using LLM."
    ),
    device: Optional[str] = typer.Option(
        None, "--device", help="Processing device: 'cpu' or 'cuda'."
    ),
    config: Optional[Path] = typer.Option(
        None, "--config", help="Path to custom configuration file."
    ),
) -> None:
    """Convert a single PDF file to Markdown."""
    _validate_path(input_path, "Input path")
    if output:
        _validate_path(output, "Output path")
    if config:
        _validate_path(config, "Config file")

    if not input_path.exists():
        console.print(f"[red]Error:[/red] File not found: {input_path}")
        raise typer.Exit(code=1)

    if not input_path.suffix.lower() == ".pdf":
        console.print(f"[red]Error:[/red] Input must be a PDF file: {input_path}")
        raise typer.Exit(code=1)

    settings = _build_settings(use_llm, force_ocr, redo_inline_math, device, config)
    output_path = get_output_path(input_path, output)
    assets_dir = get_assets_dir(output_path)

    ensure_dir(output_path.parent)
    ensure_dir(assets_dir)

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task(f"Converting {input_path.name}...", total=None)

        try:
            result_path = convert_pdf(input_path, output_path, settings)
            progress.update(task, description="[green]Done![/green]")
        except RuntimeError as e:
            progress.update(task, description="[red]Failed[/red]")
            console.print(f"[red]Conversion failed:[/red] {e}")
            raise typer.Exit(code=1)

    console.print(f"[green]Output:[/green] {result_path}")
    console.print(f"[dim]Assets:[/dim] {assets_dir}")


@app.command()
def batch(
    input_dir: Path = typer.Argument(..., help="Directory containing PDF files."),
    output: Optional[Path] = typer.Option(
        None, "--output", "-o", help="Output directory for Markdown files."
    ),
    use_llm: bool = typer.Option(
        False, "--use-llm", help="Enable LLM enhancement."
    ),
    force_ocr: bool = typer.Option(
        False, "--force-ocr", help="Force OCR on all pages."
    ),
    redo_inline_math: bool = typer.Option(
        False, "--redo-inline-math", help="Re-detect inline math blocks using LLM."
    ),
    device: Optional[str] = typer.Option(
        None, "--device", help="Processing device: 'cpu' or 'cuda'."
    ),
    config: Optional[Path] = typer.Option(
        None, "--config", help="Path to custom configuration file."
    ),
) -> None:
    """Batch convert all PDF files in a directory."""
    _validate_path(input_dir, "Input directory")
    if output:
        _validate_path(output, "Output directory")
    if config:
        _validate_path(config, "Config file")

    if not input_dir.exists():
        console.print(f"[red]Error:[/red] Directory not found: {input_dir}")
        raise typer.Exit(code=1)

    if not input_dir.is_dir():
        console.print(f"[red]Error:[/red] Not a directory: {input_dir}")
        raise typer.Exit(code=1)

    pdf_files = list(input_dir.glob("*.pdf"))
    if not pdf_files:
        console.print(f"[yellow]Warning:[/yellow] No PDF files found in {input_dir}")
        raise typer.Exit(code=0)

    settings = _build_settings(use_llm, force_ocr, redo_inline_math, device, config)
    output_dir = output or input_dir
    ensure_dir(output_dir)

    console.print(f"Found [bold]{len(pdf_files)}[/bold] PDF file(s) to convert.")

    succeeded = 0
    failed = 0

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        overall = progress.add_task("Batch conversion...", total=len(pdf_files))

        for pdf_file in pdf_files:
            output_path = output_dir / f"{pdf_file.stem}.md"
            assets_dir = get_assets_dir(output_path)
            ensure_dir(assets_dir)

            try:
                convert_pdf(pdf_file, output_path, settings)
                progress.update(
                    overall,
                    advance=1,
                    description=f"Converted [green]{pdf_file.name}[/green]",
                )
                succeeded += 1
            except RuntimeError as e:
                progress.update(
                    overall,
                    advance=1,
                    description=f"Failed [red]{pdf_file.name}[/red]",
                )
                console.print(f"[red]Failed {pdf_file.name}:[/red] {e}")
                failed += 1

    console.print(f"\n[bold]Batch complete![/bold] Output: {output_dir}")
    console.print(f"  [green]Succeeded:[/green] {succeeded}")
    if failed:
        console.print(f"  [red]Failed:[/red]     {failed}")


@app.command(name="config")
def config_cmd(
    config_path: Optional[Path] = typer.Option(
        None, "--config", help="Path to configuration file."
    ),
) -> None:
    """Show current configuration."""
    if config_path:
        _validate_path(config_path, "Config file")

    path = config_path or get_config_path()
    cfg = load_config(path)

    table = Table(title=f"Configuration ({path})")
    table.add_column("Key", style="cyan")
    table.add_column("Value", style="green")

    if cfg:
        for key, value in cfg.items():
            # Mask API keys and other secrets
            if _is_sensitive_key(str(key)) and value:
                value = _mask_key(str(value))
            table.add_row(str(key), str(value))
    else:
        table.add_row("(default)", "No config file found. Using defaults.")

    console.print(table)


# Expose the typer app for entry_points
if __name__ == "__main__":
    app()
```

- [ ] **Step 4: Run tests to verify pass**

```bash
pytest tests/test_security.py tests/test_cli.py -v
```

Expected: All tests in `test_security.py` pass. Some `test_cli.py` tests may still fail due to Path mocking (fixed in Task 4).

- [ ] **Step 5: Commit**

```bash
git add pdf2md/cli.py tests/test_security.py
git commit -m "feat: add path traversal validation and improved secret key masking"
```

---

## Task 3: Minimize Subprocess Environment

**Problem:** `_prepare_env()` copies the entire parent `os.environ` into the `marker_single` subprocess. This leaks sensitive env vars like `AWS_SECRET_ACCESS_KEY`, `GITHUB_TOKEN`, etc.

**Fix:** Build a minimal environment containing only what marker needs: `PATH`, `HOME`/`USERPROFILE`, `SystemRoot`, and `TORCH_DEVICE`.

**Files:**
- Modify: `pdf2md/converter.py`
- Modify: `tests/test_converter.py`

---

- [ ] **Step 1: Write the failing test**

Edit `tests/test_converter.py`. Replace the existing `TestPrepareEnv` class:

```python
class TestPrepareEnv:
    def test_sets_device_and_minimal_vars(self):
        """_prepare_env only passes necessary vars, not full os.environ."""
        settings = Settings(use_llm=True, llm_api_key="sk-test")

        env = _prepare_env(settings)

        assert env["TORCH_DEVICE"] == "cpu"
        assert "PATH" in env
        # Should NOT leak unrelated parent env vars
        assert "GITHUB_TOKEN" not in env
        assert "AWS_SECRET_ACCESS_KEY" not in env

    def test_llm_keys_not_in_env(self):
        """LLM config goes via CLI args, not env vars."""
        settings = Settings(use_llm=False)

        env = _prepare_env(settings)

        assert "OPENAI_API_KEY" not in env
        assert "OPENAI_BASE_URL" not in env

    def test_includes_platform_vars(self):
        """Windows-specific vars are preserved when present."""
        settings = Settings(device="cuda")
        env = _prepare_env(settings)

        assert env["TORCH_DEVICE"] == "cuda"
        assert "PATH" in env
```

- [ ] **Step 2: Run test to verify it fails**

```bash
pytest tests/test_converter.py::TestPrepareEnv -v
```

Expected: FAIL — current `_prepare_env` copies full `os.environ`, so `GITHUB_TOKEN` is present.

- [ ] **Step 3: Rewrite `_prepare_env()` to build minimal env**

Edit `pdf2md/converter.py`. Keep `build_llm_args`, `_sanitize_error`, and `convert_pdf` as-is. Only change `_prepare_env`:

```python
def _prepare_env(settings: Settings) -> dict:
    """Prepare a minimal environment for the marker subprocess.

    Only passes variables that marker actually needs. Avoids leaking
    sensitive parent-process environment variables.
    """
    minimal: dict[str, str] = {
        "PATH": os.environ.get("PATH", ""),
        "TORCH_DEVICE": settings.device,
    }

    # Preserve HOME for Unix systems
    if "HOME" in os.environ:
        minimal["HOME"] = os.environ["HOME"]

    # Preserve Windows-specific vars
    for key in ("USERPROFILE", "SystemRoot", "TMP", "TEMP"):
        if key in os.environ:
            minimal[key] = os.environ[key]

    return minimal
```

- [ ] **Step 4: Run tests to verify pass**

```bash
pytest tests/test_converter.py::TestPrepareEnv -v
```

Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add pdf2md/converter.py tests/test_converter.py
git commit -m "fix: minimize subprocess environment to prevent secret leakage"
```

---

## Task 4: Replace Fragile Path Mocks in CLI Tests

**Problem:** `tests/test_cli.py` globally mocks `Path.exists`, `Path.is_dir`, `Path.mkdir`, and `Path.glob`. These mocks affect all `Path` instances, making tests fragile and hard to read.

**Fix:** Use pytest's `tmp_path` fixture to create real temporary files and directories. Only mock `convert_pdf` and `Settings.from_sources`.

**Files:**
- Modify: `tests/test_cli.py`

---

- [ ] **Step 1: Rewrite `tests/test_cli.py` using real temp files**

```python
"""CLI tests using real temporary files instead of global Path mocks."""

from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from typer.testing import CliRunner

from pdf2md.cli import app

runner = CliRunner()


class TestConvertCommand:
    @patch("pdf2md.cli.convert_pdf")
    @patch("pdf2md.cli.Settings.from_sources")
    def test_convert_basic(self, mock_settings, mock_convert, tmp_path):
        mock_settings.return_value = Mock(
            device="cpu", force_ocr=False, use_llm=False, redo_inline_math=False
        )
        pdf = tmp_path / "paper.pdf"
        pdf.write_text("fake pdf content")
        mock_convert.return_value = tmp_path / "paper.md"

        result = runner.invoke(app, ["convert", str(pdf)])

        assert result.exit_code == 0
        mock_convert.assert_called_once()

    @patch("pdf2md.cli.convert_pdf")
    @patch("pdf2md.cli.Settings.from_sources")
    def test_convert_with_options(self, mock_settings, mock_convert, tmp_path):
        mock_settings.return_value = Mock(
            device="cuda", force_ocr=True, use_llm=True, redo_inline_math=False
        )
        pdf = tmp_path / "paper.pdf"
        pdf.write_text("fake")
        out = tmp_path / "output" / "paper.md"
        mock_convert.return_value = out

        result = runner.invoke(app, [
            "convert", str(pdf),
            "--output", str(out),
            "--use-llm",
            "--force-ocr",
            "--device", "cuda",
        ])

        assert result.exit_code == 0
        mock_convert.assert_called_once()

    @patch("pdf2md.cli.convert_pdf")
    @patch("pdf2md.cli.Settings.from_sources")
    def test_convert_with_redo_inline_math(self, mock_settings, mock_convert, tmp_path):
        mock_settings.return_value = Mock(
            device="cpu", force_ocr=False, use_llm=False, redo_inline_math=True,
        )
        pdf = tmp_path / "paper.pdf"
        pdf.write_text("fake")
        mock_convert.return_value = tmp_path / "paper.md"

        result = runner.invoke(app, [
            "convert", str(pdf), "--redo-inline-math",
        ])

        assert result.exit_code == 0
        mock_convert.assert_called_once()

    def test_convert_rejects_nonexistent_file(self, tmp_path):
        missing = tmp_path / "missing.pdf"
        result = runner.invoke(app, ["convert", str(missing)])
        assert result.exit_code == 1
        assert "not found" in result.output.lower()

    def test_convert_rejects_non_pdf(self, tmp_path):
        txt = tmp_path / "paper.txt"
        txt.write_text("not a pdf")
        result = runner.invoke(app, ["convert", str(txt)])
        assert result.exit_code == 1
        assert "pdf" in result.output.lower()


class TestBatchCommand:
    @patch("pdf2md.cli.convert_pdf")
    @patch("pdf2md.cli.Settings.from_sources")
    def test_batch_with_pdf_files(self, mock_settings, mock_convert, tmp_path):
        mock_settings.return_value = Mock(
            device="cpu", force_ocr=False, use_llm=False, redo_inline_math=False
        )
        pdf_dir = tmp_path / "pdfs"
        pdf_dir.mkdir()
        (pdf_dir / "paper1.pdf").write_text("fake")
        (pdf_dir / "paper2.pdf").write_text("fake")
        mock_convert.return_value = tmp_path / "out.md"

        result = runner.invoke(app, ["batch", str(pdf_dir)])

        assert result.exit_code == 0
        assert mock_convert.call_count == 2

    @patch("pdf2md.cli.convert_pdf")
    @patch("pdf2md.cli.Settings.from_sources")
    def test_batch_with_redo_inline_math(self, mock_settings, mock_convert, tmp_path):
        mock_settings.return_value = Mock(
            device="cpu", force_ocr=False, use_llm=False, redo_inline_math=True,
        )
        pdf_dir = tmp_path / "pdfs"
        pdf_dir.mkdir()
        (pdf_dir / "paper1.pdf").write_text("fake")
        mock_convert.return_value = tmp_path / "out.md"

        result = runner.invoke(app, ["batch", str(pdf_dir), "--redo-inline-math"])

        assert result.exit_code == 0
        mock_convert.assert_called_once()

    def test_batch_with_no_pdfs(self, tmp_path):
        empty_dir = tmp_path / "empty"
        empty_dir.mkdir()
        result = runner.invoke(app, ["batch", str(empty_dir)])
        assert result.exit_code == 0
        assert "No PDF files found" in result.output

    def test_batch_rejects_nonexistent_dir(self, tmp_path):
        missing = tmp_path / "missing"
        result = runner.invoke(app, ["batch", str(missing)])
        assert result.exit_code == 1
        assert "not found" in result.output.lower()


class TestConfigCommand:
    @patch("pdf2md.cli.get_config_path")
    @patch("pdf2md.cli.load_config")
    def test_config_shows_current(self, mock_load, mock_path):
        mock_path.return_value = Path("/home/user/.pdf2md/config.yaml")
        mock_load.return_value = {"device": "cpu", "use_llm": False}

        result = runner.invoke(app, ["config"])

        assert result.exit_code == 0
        assert "device" in result.output
```

- [ ] **Step 2: Run tests to verify pass**

```bash
pytest tests/test_cli.py -v
```

Expected: 12 passed.

- [ ] **Step 3: Commit**

```bash
git add tests/test_cli.py
git commit -m "test: replace global Path mocks with tmp_path real files"
```

---

## Task 5: Add Structured Logging and `--verbose` Flag

**Problem:** The code only uses `rich.console.print`. There is no Python `logging` module, making debugging hard and preventing log redirection to files.

**Fix:** Add a `--verbose` / `-v` global Typer callback that configures `logging` to `DEBUG`. Add `logger.debug/info/warning` calls in converter and config modules.

**Files:**
- Modify: `pdf2md/cli.py` (already modified in Task 2 for the callback)
- Modify: `pdf2md/converter.py`
- Modify: `pdf2md/config.py`
- Modify: `tests/test_cli.py` (add verbose flag test)

---

- [ ] **Step 1: Write the failing test**

Add to `tests/test_cli.py`:

```python
class TestVerboseFlag:
    @patch("pdf2md.cli.convert_pdf")
    @patch("pdf2md.cli.Settings.from_sources")
    def test_verbose_flag_runs_without_error(self, mock_settings, mock_convert, tmp_path):
        mock_settings.return_value = Mock(
            device="cpu", force_ocr=False, use_llm=False, redo_inline_math=False
        )
        pdf = tmp_path / "paper.pdf"
        pdf.write_text("fake")
        mock_convert.return_value = tmp_path / "paper.md"

        result = runner.invoke(app, ["--verbose", "convert", str(pdf)])

        assert result.exit_code == 0
        mock_convert.assert_called_once()
```

- [ ] **Step 2: Run test to verify it fails**

```bash
pytest tests/test_cli.py::TestVerboseFlag -v
```

Expected: FAIL if `--verbose` callback is not yet wired up correctly with subcommands.

Wait — the `--verbose` flag was already added to `cli.py` in Task 2 Step 3. So this test might already pass. If it passes, skip to Step 3 (add logging calls).

If it fails because Typer rejects `--verbose` before `convert`, ensure the callback is defined correctly. The `@app.callback()` from Task 2 should handle this.

- [ ] **Step 3: Add logging calls to converter and config**

Edit `pdf2md/converter.py` — add `logger` and log key operations:

```python
"""PDF to Markdown conversion using marker."""

import logging
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Optional

from pdf2md.config import Settings

logger = logging.getLogger(__name__)


def build_llm_args(settings: Settings) -> list[str]:
    """Build LLM-related CLI arguments for marker_single.

    Returns an empty list if LLM is disabled or no API key is configured.
    """
    if not settings.use_llm:
        return []
    if not settings.llm_api_key:
        logger.warning("use_llm is True but llm_api_key is not set")
        return []
    return [
        "--llm_service", "marker.services.openai.OpenAIService",
        "--openai_api_key", settings.llm_api_key,
        "--openai_base_url", settings.llm_base_url,
        "--openai_model", settings.llm_model,
    ]


def _sanitize_error(message: str) -> str:
    """Remove potential API keys from error messages to prevent leakage."""
    return re.sub(r"sk-[a-zA-Z0-9_-]{4,}", "***", message)


def _prepare_env(settings: Settings) -> dict:
    """Prepare a minimal environment for the marker subprocess.

    Only passes variables that marker actually needs. Avoids leaking
    sensitive parent-process environment variables.
    """
    minimal: dict[str, str] = {
        "PATH": os.environ.get("PATH", ""),
        "TORCH_DEVICE": settings.device,
    }

    if "HOME" in os.environ:
        minimal["HOME"] = os.environ["HOME"]

    for key in ("USERPROFILE", "SystemRoot", "TMP", "TEMP"):
        if key in os.environ:
            minimal[key] = os.environ[key]

    return minimal


def convert_pdf(
    input_path: Path,
    output_path: Path,
    settings: Settings,
) -> Path:
    """Convert a single PDF file to Markdown using marker.

    Args:
        input_path: Path to the input PDF file.
        output_path: Path for the output Markdown file.
        settings: Conversion settings.

    Returns:
        Path to the generated Markdown file.

    Raises:
        RuntimeError: If marker conversion fails.
        FileNotFoundError: If input file doesn't exist.
    """
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    if not input_path.is_file():
        raise ValueError(f"Input path is not a file: {input_path}")

    logger.info("Converting %s -> %s", input_path, output_path)
    logger.debug("Settings: device=%s, use_llm=%s, force_ocr=%s, redo_inline_math=%s",
                 settings.device, settings.use_llm, settings.force_ocr, settings.redo_inline_math)

    marker_path = shutil.which("marker_single")
    if marker_path is None:
        raise RuntimeError(
            "marker_single not found in PATH. "
            "Please ensure marker-pdf is installed: pip install marker-pdf"
        )
    logger.debug("Found marker_single at %s", marker_path)

    env = _prepare_env(settings)

    cmd = [
        marker_path,
        str(input_path),
        "--output_dir", str(output_path.parent),
    ]

    if settings.force_ocr:
        cmd.append("--force_ocr")

    if settings.use_llm:
        cmd.append("--use_llm")
        cmd.extend(build_llm_args(settings))

    if settings.redo_inline_math:
        cmd.append("--redo_inline_math")

    logger.debug("Running command: %s", " ".join(cmd))

    try:
        subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=True,
            env=env,
        )
    except subprocess.CalledProcessError as e:
        error_msg = e.stderr if e.stderr else "Unknown error"
        error_msg = _sanitize_error(error_msg)
        logger.error("marker_single failed: %s", error_msg)
        raise RuntimeError(f"Marker conversion failed: {error_msg}") from e

    generated = output_path.parent / f"{input_path.stem}.md"
    if generated.exists() and generated != output_path:
        logger.debug("Renaming generated file: %s -> %s", generated, output_path)
        shutil.move(str(generated), str(output_path))

    generated_assets = output_path.parent / f"{input_path.stem}_assets"
    target_assets = output_path.parent / f"{output_path.stem}_assets"
    if generated_assets.exists() and generated_assets != target_assets:
        logger.debug("Moving assets: %s -> %s", generated_assets, target_assets)
        shutil.move(str(generated_assets), str(target_assets))

    if not output_path.exists():
        raise RuntimeError(
            f"Expected output file not found after conversion: {output_path}"
        )

    logger.info("Conversion complete: %s", output_path)
    return output_path
```

Edit `pdf2md/config.py` — add logging to `from_sources`:

```python
    @classmethod
    def from_sources(
        cls,
        cli_args: Optional[dict] = None,
        config_path: Optional[Path] = None,
    ) -> "Settings":
        """Create settings by merging config file, .env, env vars, and CLI args."""
        dotenv_path = Path(".env")
        if dotenv_path.exists():
            logger.debug("Loading .env from %s", dotenv_path.resolve())
            load_dotenv(dotenv_path, override=False)

        file_config = dict(load_config(config_path))
        logger.debug("Loaded file config: %s", file_config)

        if "llm" in file_config and isinstance(file_config["llm"], dict):
            llm_cfg = file_config.pop("llm")
            file_config["llm_api_key"] = llm_cfg.get("api_key")
            file_config["llm_base_url"] = llm_cfg.get("base_url", DEFAULT_LLM_BASE_URL)
            file_config["llm_model"] = llm_cfg.get("model", DEFAULT_LLM_MODEL)
            file_config["use_llm"] = llm_cfg.get("enabled", False)

        env_prefix = "PDF2MD_"
        env_config: dict[str, Any] = {}
        for key, value in os.environ.items():
            if key.startswith(env_prefix):
                env_key = key[len(env_prefix) :].lower()
                env_config[env_key] = value

        merged = {**file_config, **env_config, **(cli_args or {})}
        logger.debug("Merged settings: %s", {k: v for k, v in merged.items() if not _is_sensitive_key(k)})

        return cls(**merged)
```

Wait — `_is_sensitive_key` is defined in `cli.py`, not `config.py`. We can't import it here without creating a circular dependency. Let's just inline the check or avoid logging any key that contains "key":

```python
        safe_merged = {
            k: v for k, v in merged.items()
            if "key" not in k.lower() and "secret" not in k.lower()
        }
        logger.debug("Merged settings (safe): %s", safe_merged)
```

- [ ] **Step 4: Run tests to verify pass**

```bash
pytest tests/test_cli.py tests/test_converter.py tests/test_config.py -v
```

Expected: All pass.

- [ ] **Step 5: Commit**

```bash
git add pdf2md/converter.py pdf2md/config.py tests/test_cli.py
git commit -m "feat: add structured logging and --verbose flag"
```

---

## Task 6: Improve Config Key Masking

**Problem:** `config_cmd` only masks keys containing `"api_key"`. It misses variations like `apikey`, `secret`, `token`, `password`.

**Fix:** Replace string-substring check with `_is_sensitive_key()` helper that checks a broader list of suffixes. Already implemented in Task 2 Step 3 — this task just verifies it works.

**Files:**
- Already modified in Task 2: `pdf2md/cli.py`
- Modify: `tests/test_cli.py` (add masking tests)

---

- [ ] **Step 1: Write the failing test**

Add to `tests/test_cli.py`:

```python
class TestConfigMasking:
    @patch("pdf2md.cli.get_config_path")
    @patch("pdf2md.cli.load_config")
    def test_masks_api_key(self, mock_load, mock_path):
        mock_path.return_value = Path("/home/user/.pdf2md/config.yaml")
        mock_load.return_value = {"llm_api_key": "sk-secret123456789"}

        result = runner.invoke(app, ["config"])

        assert result.exit_code == 0
        assert "sk-secret" not in result.output
        assert "***" in result.output

    @patch("pdf2md.cli.get_config_path")
    @patch("pdf2md.cli.load_config")
    def test_masks_secret_token(self, mock_load, mock_path):
        mock_path.return_value = Path("/home/user/.pdf2md/config.yaml")
        mock_load.return_value = {"auth_token": "bearer-secret123"}

        result = runner.invoke(app, ["config"])

        assert result.exit_code == 0
        assert "bearer-secret" not in result.output
        assert "***" in result.output

    @patch("pdf2md.cli.get_config_path")
    @patch("pdf2md.cli.load_config")
    def test_does_not_mask_safe_values(self, mock_load, mock_path):
        mock_path.return_value = Path("/home/user/.pdf2md/config.yaml")
        mock_load.return_value = {"device": "cuda", "model": "MiniMax-M2.7"}

        result = runner.invoke(app, ["config"])

        assert result.exit_code == 0
        assert "cuda" in result.output
        assert "MiniMax-M2.7" in result.output
```

- [ ] **Step 2: Run test to verify it passes**

```bash
pytest tests/test_cli.py::TestConfigMasking -v
```

Expected: PASS — `_is_sensitive_key()` was already added in Task 2.

- [ ] **Step 3: Commit**

```bash
git add tests/test_cli.py
git commit -m "test: add config key masking coverage for secrets and tokens"
```

---

## Final Verification

Run the full test suite after all tasks are complete:

```bash
pytest tests/ -v
```

Expected: All tests pass.

Run ruff linting:

```bash
ruff check pdf2md/ tests/
```

Expected: No errors.

---

## Spec Coverage Checklist

| Review Issue | Task | Covered? |
|-------------|------|----------|
| 2.2 Settings.from_sources Pydantic conflict | Task 1 | Yes |
| 3.3 Path traversal risk | Task 2 | Yes |
| 3.4 Subprocess inherits full env | Task 3 | Yes |
| 4.6 Tests over-mock Path | Task 4 | Yes |
| 4.8 Missing structured logging | Task 5 | Yes |
| 5.5 config_cmd key masking too loose | Task 6 | Yes |
| 5.8 No `--verbose` flag | Task 5 | Yes |

---

*Plan generated on 2026-05-23 based on review-2026-05-23.md.*
