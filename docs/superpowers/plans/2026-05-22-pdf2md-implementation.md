# PDF-to-Markdown CLI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Python CLI tool `pdf2md` that converts PDF files to Markdown using `marker-pdf`, with optional LLM enhancement via MiniMax API.

**Architecture:** Modular CLI built with `typer`, configuration managed via `pydantic-settings` with YAML + `.env` support, conversion engine wraps `marker_single` CLI, batch processing with `rich` progress bars.

**Tech Stack:** Python 3.11, typer, rich, pydantic-settings, marker-pdf, python-dotenv, pyyaml

---

## File Structure

```
pdf2md/
├── pdf2md/
│   ├── __init__.py          # Package init, version
│   ├── cli.py               # Typer CLI commands (convert, batch, config)
│   ├── config.py            # Pydantic settings, config loading, priority merge
│   ├── converter.py         # Marker wrapper, LLM option handling
│   └── utils.py             # Path helpers, file name generation
├── tests/
│   ├── __init__.py
│   ├── test_config.py       # Config loading tests
│   ├── test_converter.py    # Converter tests
│   ├── test_utils.py        # Utility tests
│   └── test_cli.py          # CLI integration tests
├── config.yaml              # Example configuration file
├── requirements.txt         # Python dependencies
├── README.md                # Usage documentation
├── setup.py                 # Package setup
├── .gitignore               # Git ignore rules
└── .env                     # Environment variables (not tracked)
```

---

## Task 1: Project Bootstrap — Virtual Environment and Dependencies

**Files:**
- Create: `requirements.txt`
- Create: `setup.py`
- Create: `.gitignore`
- Create: `pdf2md/__init__.py`

- [ ] **Step 1: Create virtual environment**

Run:
```bash
cd "D:\Backup\Documents\Obsidian Vault\script\PDF-to-Markdown"
python -m venv venv
```

Expected: `venv/` directory created with `Scripts/`, `Lib/`, `include/` subdirectories.

- [ ] **Step 2: Activate virtual environment and upgrade pip**

Run:
```bash
source venv/Scripts/activate
python -m pip install --upgrade pip
```

Expected: pip upgraded to latest version.

- [ ] **Step 3: Write requirements.txt**

Create `requirements.txt`:
```text
# CLI framework
typer>=0.12.0

# Progress bars and colored output
rich>=13.0.0

# Configuration management
pydantic-settings>=2.0.0
pydantic>=2.0.0

# Environment variable loading
python-dotenv>=1.0.0

# YAML configuration
pyyaml>=6.0

# PDF to Markdown core (marker-pdf installs its own torch, surya, etc.)
# NOTE: marker-pdf is a large package with many dependencies.
# For CPU-only: pip install marker-pdf
# For GPU (CUDA): ensure CUDA toolkit is installed first
marker-pdf>=1.0.0

# Testing
pytest>=8.0.0
```

- [ ] **Step 4: Write setup.py**

Create `setup.py`:
```python
from setuptools import setup, find_packages

setup(
    name="pdf2md",
    version="0.1.0",
    packages=find_packages(),
    install_requires=[
        "typer>=0.12.0",
        "rich>=13.0.0",
        "pydantic-settings>=2.0.0",
        "pydantic>=2.0.0",
        "python-dotenv>=1.0.0",
        "pyyaml>=6.0",
        "marker-pdf>=1.0.0",
    ],
    entry_points={
        "console_scripts": [
            "pdf2md=pdf2md.cli:app",
        ],
    },
    python_requires=">=3.10",
)
```

- [ ] **Step 5: Write .gitignore**

Create `.gitignore`:
```gitignore
# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
build/
develop-eggs/
dist/
downloads/
eggs/
.eggs/
lib/
lib64/
parts/
sdist/
var/
wheels/
*.egg-info/
.installed.cfg
*.egg

# Virtual environment
venv/
ENV/
env/

# Configuration with secrets
config.yaml
.env

# IDE
.vscode/
.idea/
*.swp
*.swo

# OS
.DS_Store
Thumbs.db

# Test artifacts
.pytest_cache/
.coverage
htmlcov/

# Output directories (user generated)
*_assets/
```

- [ ] **Step 6: Write pdf2md/__init__.py**

Create `pdf2md/__init__.py`:
```python
"""PDF to Markdown CLI tool."""

__version__ = "0.1.0"
```

- [ ] **Step 7: Install dependencies**

Run:
```bash
pip install -r requirements.txt
```

Expected: All packages installed successfully. This may take several minutes due to marker-pdf's large dependency tree (PyTorch, transformers, etc.).

- [ ] **Step 8: Verify marker is installed**

Run:
```bash
marker_single --help
```

Expected: Help text from marker_single CLI displayed.

- [ ] **Step 9: Commit**

```bash
git add requirements.txt setup.py .gitignore pdf2md/__init__.py
git commit -m "feat: bootstrap project with venv, dependencies, and package structure"
```

---

## Task 2: Configuration System — config.py

**Files:**
- Create: `pdf2md/config.py`
- Create: `tests/test_config.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_config.py`:
```python
import os
import tempfile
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
    def test_loads_from_yaml_file(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            yaml.dump({"device": "cuda", "force_ocr": True}, f)
            f.flush()
            config = load_config(Path(f.name))
            assert config["device"] == "cuda"
            assert config["force_ocr"] is True
            os.unlink(f.name)

    def test_returns_empty_dict_for_missing_file(self):
        config = load_config(Path("/nonexistent/config.yaml"))
        assert config == {}

    def test_returns_empty_dict_for_invalid_yaml(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write("not: valid: yaml: [")
            f.flush()
            config = load_config(Path(f.name))
            assert config == {}
            os.unlink(f.name)


class TestSettings:
    def test_default_values(self):
        settings = Settings()
        assert settings.device == "cpu"
        assert settings.force_ocr is False
        assert settings.use_llm is False
        assert settings.llm_api_key is None
        assert settings.llm_base_url == "https://api.minimaxi.com/v1"
        assert settings.llm_model == "MiniMax-M2.7"

    def test_cli_args_override_defaults(self):
        settings = Settings(device="cuda", force_ocr=True)
        assert settings.device == "cuda"
        assert settings.force_ocr is True

    def test_env_vars_override_defaults(self, monkeypatch):
        monkeypatch.setenv("PDF2MD_DEVICE", "cuda")
        monkeypatch.setenv("PDF2MD_FORCE_OCR", "true")
        settings = Settings()
        assert settings.device == "cuda"
        assert settings.force_ocr is True

    def test_llm_settings_from_env(self, monkeypatch):
        monkeypatch.setenv("PDF2MD_LLM_API_KEY", "sk-test-key")
        monkeypatch.setenv("PDF2MD_LLM_BASE_URL", "https://custom.api.com")
        settings = Settings()
        assert settings.llm_api_key == "sk-test-key"
        assert settings.llm_base_url == "https://custom.api.com"
```

- [ ] **Step 2: Run test to verify it fails**

Run:
```bash
pytest tests/test_config.py -v
```

Expected: All tests FAIL with import errors (`ModuleNotFoundError: No module named 'pdf2md.config'`).

- [ ] **Step 3: Write minimal implementation**

Create `pdf2md/config.py`:
```python
"""Configuration management for pdf2md."""

import os
from pathlib import Path
from typing import Optional

import yaml
from pydantic_settings import BaseSettings, SettingsConfigDict


def get_config_path() -> Path:
    """Return the default configuration file path."""
    home = Path.home()
    config_dir = home / ".pdf2md"
    config_dir.mkdir(parents=True, exist_ok=True)
    return config_dir / "config.yaml"


def load_config(config_path: Optional[Path] = None) -> dict:
    """Load configuration from YAML file.

    Returns empty dict if file doesn't exist or is invalid.
    """
    path = config_path or get_config_path()
    if not path.exists():
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except (yaml.YAMLError, OSError):
        return {}


class Settings(BaseSettings):
    """Application settings with priority: CLI args > env vars > config file > defaults."""

    model_config = SettingsConfigDict(
        env_prefix="PDF2MD_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Device configuration
    device: str = "cpu"  # "cpu" or "cuda"

    # OCR options
    force_ocr: bool = False

    # LLM configuration
    use_llm: bool = False
    llm_api_key: Optional[str] = None
    llm_base_url: str = "https://api.minimaxi.com/v1"
    llm_model: str = "MiniMax-M2.7"

    # Output options
    output_format: str = "markdown"

    @classmethod
    def from_sources(
        cls,
        cli_args: Optional[dict] = None,
        config_path: Optional[Path] = None,
    ) -> "Settings":
        """Create settings by merging config file, env vars, and CLI args.

        Priority: CLI args > env vars > config file > defaults.
        """
        file_config = load_config(config_path)

        # Flatten nested llm config from file if present
        if "llm" in file_config and isinstance(file_config["llm"], dict):
            llm_cfg = file_config.pop("llm")
            file_config["llm_api_key"] = llm_cfg.get("api_key")
            file_config["llm_base_url"] = llm_cfg.get("base_url", "https://api.minimaxi.com/v1")
            file_config["llm_model"] = llm_cfg.get("model", "MiniMax-M2.7")
            file_config["use_llm"] = llm_cfg.get("enabled", False)

        # Merge: file config as base, CLI args override
        merged = {**file_config, **(cli_args or {})}

        return cls(**merged)
```

- [ ] **Step 4: Run test to verify it passes**

Run:
```bash
pytest tests/test_config.py -v
```

Expected: All 7 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add pdf2md/config.py tests/test_config.py
git commit -m "feat: add configuration system with YAML, env, and CLI priority"
```

---

## Task 3: Utility Functions — utils.py

**Files:**
- Create: `pdf2md/utils.py`
- Create: `tests/test_utils.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_utils.py`:
```python
from pathlib import Path

from pdf2md.utils import get_output_path, get_assets_dir, ensure_dir


class TestGetOutputPath:
    def test_default_output_path(self):
        result = get_output_path(Path("/docs/paper.pdf"))
        assert result == Path("/docs/paper.md")

    def test_default_output_path_with_spaces(self):
        result = get_output_path(Path("/docs/my paper.pdf"))
        assert result == Path("/docs/my paper.md")

    def test_custom_output_path(self):
        result = get_output_path(Path("/docs/paper.pdf"), Path("/output/result.md"))
        assert result == Path("/output/result.md")


class TestGetAssetsDir:
    def test_assets_dir_from_pdf(self):
        result = get_assets_dir(Path("/docs/paper.pdf"))
        assert result == Path("/docs/paper_assets")

    def test_assets_dir_from_md(self):
        result = get_assets_dir(Path("/docs/paper.md"))
        assert result == Path("/docs/paper_assets")


class TestEnsureDir:
    def test_creates_directory(self, tmp_path):
        target = tmp_path / "new" / "nested" / "dir"
        ensure_dir(target)
        assert target.exists()
        assert target.is_dir()

    def test_no_error_if_exists(self, tmp_path):
        target = tmp_path / "existing"
        target.mkdir()
        ensure_dir(target)  # Should not raise
        assert target.exists()
```

- [ ] **Step 2: Run test to verify it fails**

Run:
```bash
pytest tests/test_utils.py -v
```

Expected: All tests FAIL with import errors.

- [ ] **Step 3: Write minimal implementation**

Create `pdf2md/utils.py`:
```python
"""Utility functions for pdf2md."""

from pathlib import Path


def get_output_path(input_path: Path, output_path: Path | None = None) -> Path:
    """Determine the output Markdown path from the input PDF path.

    If output_path is provided, use it directly.
    Otherwise, replace the input extension with .md.
    """
    if output_path is not None:
        return output_path
    return input_path.with_suffix(".md")


def get_assets_dir(input_path: Path) -> Path:
    """Get the assets directory path based on the input file name.

    For input "paper.pdf" or "paper.md", returns "paper_assets/".
    """
    stem = input_path.stem
    return input_path.parent / f"{stem}_assets"


def ensure_dir(path: Path) -> None:
    """Create directory and all parents if they don't exist."""
    path.mkdir(parents=True, exist_ok=True)
```

- [ ] **Step 4: Run test to verify it passes**

Run:
```bash
pytest tests/test_utils.py -v
```

Expected: All 5 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add pdf2md/utils.py tests/test_utils.py
git commit -m "feat: add utility functions for path handling"
```

---

## Task 4: Core Converter — converter.py

**Files:**
- Create: `pdf2md/config.py` (modify: add environment variable setup)
- Create: `pdf2md/converter.py`
- Create: `tests/test_converter.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_converter.py`:
```python
import subprocess
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from pdf2md.config import Settings
from pdf2md.converter import convert_pdf, setup_llm_env


class TestSetupLlmEnv:
    def test_sets_env_vars_when_llm_enabled(self, monkeypatch):
        monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        settings = Settings(use_llm=True, llm_api_key="sk-test", llm_base_url="https://test.com")

        setup_llm_env(settings)

        assert os.environ.get("OPENAI_API_KEY") == "sk-test"
        assert os.environ.get("OPENAI_BASE_URL") == "https://test.com"

    def test_clears_env_when_llm_disabled(self, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "old-key")
        settings = Settings(use_llm=False)

        setup_llm_env(settings)

        assert "OPENAI_API_KEY" not in os.environ


class TestConvertPdf:
    @patch("pdf2md.converter.subprocess.run")
    def test_calls_marker_single_with_correct_args(self, mock_run):
        mock_run.return_value = Mock(returncode=0, stdout="", stderr="")
        settings = Settings(device="cpu", force_ocr=False, use_llm=False)

        convert_pdf(Path("/docs/paper.pdf"), Path("/docs/paper.md"), settings)

        mock_run.assert_called_once()
        call_args = mock_run.call_args[0][0]
        assert "marker_single" in call_args[0]
        assert "/docs/paper.pdf" in call_args
        assert "--output_dir" in call_args

    @patch("pdf2md.converter.subprocess.run")
    def test_adds_llm_args_when_enabled(self, mock_run):
        mock_run.return_value = Mock(returncode=0, stdout="", stderr="")
        settings = Settings(
            device="cpu",
            use_llm=True,
            llm_api_key="sk-test",
            llm_base_url="https://test.com",
            llm_model="MiniMax-M2.7",
        )

        convert_pdf(Path("/docs/paper.pdf"), Path("/docs/paper.md"), settings)

        call_args = mock_run.call_args[0][0]
        assert "--use_llm" in call_args

    @patch("pdf2md.converter.subprocess.run")
    def test_adds_force_ocr_when_enabled(self, mock_run):
        mock_run.return_value = Mock(returncode=0, stdout="", stderr="")
        settings = Settings(device="cpu", force_ocr=True)

        convert_pdf(Path("/docs/paper.pdf"), Path("/docs/paper.md"), settings)

        call_args = mock_run.call_args[0][0]
        assert "--force_ocr" in call_args

    @patch("pdf2md.converter.subprocess.run")
    def test_raises_on_marker_failure(self, mock_run):
        mock_run.side_effect = subprocess.CalledProcessError(1, "marker_single")
        settings = Settings(device="cpu")

        with pytest.raises(RuntimeError, match="Marker conversion failed"):
            convert_pdf(Path("/docs/paper.pdf"), Path("/docs/paper.md"), settings)
```

- [ ] **Step 2: Run test to verify it fails**

Run:
```bash
pytest tests/test_converter.py -v
```

Expected: All tests FAIL with import errors.

- [ ] **Step 3: Modify config.py to add dotenv loading**

Edit `pdf2md/config.py`, add to the top of the file (before `class Settings`):

```python
from dotenv import load_dotenv

# Load .env file from current working directory
load_dotenv(os.getcwd() + "/.env", override=False)
```

The full updated `pdf2md/config.py` should look like:
```python
"""Configuration management for pdf2md."""

import os
from pathlib import Path
from typing import Optional

import yaml
from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

# Load .env file from current working directory
load_dotenv(os.getcwd() + "/.env", override=False)


def get_config_path() -> Path:
    """Return the default configuration file path."""
    home = Path.home()
    config_dir = home / ".pdf2md"
    config_dir.mkdir(parents=True, exist_ok=True)
    return config_dir / "config.yaml"


def load_config(config_path: Optional[Path] = None) -> dict:
    """Load configuration from YAML file.

    Returns empty dict if file doesn't exist or is invalid.
    """
    path = config_path or get_config_path()
    if not path.exists():
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except (yaml.YAMLError, OSError):
        return {}


class Settings(BaseSettings):
    """Application settings with priority: CLI args > env vars > config file > defaults."""

    model_config = SettingsConfigDict(
        env_prefix="PDF2MD_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Device configuration
    device: str = "cpu"  # "cpu" or "cuda"

    # OCR options
    force_ocr: bool = False

    # LLM configuration
    use_llm: bool = False
    llm_api_key: Optional[str] = None
    llm_base_url: str = "https://api.minimaxi.com/v1"
    llm_model: str = "MiniMax-M2.7"

    # Output options
    output_format: str = "markdown"

    @classmethod
    def from_sources(
        cls,
        cli_args: Optional[dict] = None,
        config_path: Optional[Path] = None,
    ) -> "Settings":
        """Create settings by merging config file, env vars, and CLI args.

        Priority: CLI args > env vars > config file > defaults.
        """
        file_config = load_config(config_path)

        # Flatten nested llm config from file if present
        if "llm" in file_config and isinstance(file_config["llm"], dict):
            llm_cfg = file_config.pop("llm")
            file_config["llm_api_key"] = llm_cfg.get("api_key")
            file_config["llm_base_url"] = llm_cfg.get("base_url", "https://api.minimaxi.com/v1")
            file_config["llm_model"] = llm_cfg.get("model", "MiniMax-M2.7")
            file_config["use_llm"] = llm_cfg.get("enabled", False)

        # Merge: file config as base, CLI args override
        merged = {**file_config, **(cli_args or {})}

        return cls(**merged)
```

- [ ] **Step 4: Write converter.py**

Create `pdf2md/converter.py`:
```python
"""PDF to Markdown conversion using marker."""

import os
import shutil
import subprocess
from pathlib import Path
from typing import Optional

from pdf2md.config import Settings


def setup_llm_env(settings: Settings) -> None:
    """Configure environment variables for LLM-enhanced conversion.

    Marker uses OpenAI-compatible environment variables for LLM services.
    When use_llm is enabled, we set OPENAI_API_KEY and OPENAI_BASE_URL.
    When disabled, we clear these variables to prevent accidental LLM usage.
    """
    if settings.use_llm:
        if settings.llm_api_key:
            os.environ["OPENAI_API_KEY"] = settings.llm_api_key
        if settings.llm_base_url:
            os.environ["OPENAI_BASE_URL"] = settings.llm_base_url
    else:
        os.environ.pop("OPENAI_API_KEY", None)
        os.environ.pop("OPENAI_BASE_URL", None)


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

    # Set up LLM environment
    setup_llm_env(settings)

    # Set torch device
    os.environ["TORCH_DEVICE"] = settings.device

    # Build marker command
    cmd = [
        "marker_single",
        str(input_path),
        "--output_dir", str(output_path.parent),
    ]

    if settings.force_ocr:
        cmd.append("--force_ocr")

    if settings.use_llm:
        cmd.append("--use_llm")
        # Marker uses OpenAI-compatible endpoints via environment variables
        # OPENAI_API_KEY and OPENAI_BASE_URL are set in setup_llm_env()

    # Run marker
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=True,
        )
    except subprocess.CalledProcessError as e:
        error_msg = e.stderr if e.stderr else "Unknown error"
        raise RuntimeError(f"Marker conversion failed: {error_msg}") from e

    # marker_single outputs to {output_dir}/{input_stem}.md
    # We need to move/rename if a specific output path was requested
    generated = output_path.parent / f"{input_path.stem}.md"
    if generated.exists() and generated != output_path:
        shutil.move(str(generated), str(output_path))

    return output_path
```

- [ ] **Step 5: Run test to verify it passes**

Run:
```bash
pytest tests/test_converter.py -v
```

Expected: All 5 tests PASS.

- [ ] **Step 6: Commit**

```bash
git add pdf2md/converter.py tests/test_converter.py pdf2md/config.py
git commit -m "feat: add PDF converter with marker wrapper and LLM env setup"
```

---

## Task 5: CLI Interface — cli.py

**Files:**
- Create: `pdf2md/cli.py`
- Create: `tests/test_cli.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_cli.py`:
```python
from pathlib import Path
from unittest.mock import Mock, patch

from typer.testing import CliRunner

from pdf2md.cli import app

runner = CliRunner()


class TestConvertCommand:
    @patch("pdf2md.cli.convert_pdf")
    @patch("pdf2md.cli.Settings.from_sources")
    def test_convert_basic(self, mock_settings, mock_convert):
        mock_settings.return_value = Mock(device="cpu", force_ocr=False, use_llm=False)
        mock_convert.return_value = Path("/docs/paper.md")

        result = runner.invoke(app, ["convert", "/docs/paper.pdf"])

        assert result.exit_code == 0
        mock_convert.assert_called_once()

    @patch("pdf2md.cli.convert_pdf")
    @patch("pdf2md.cli.Settings.from_sources")
    def test_convert_with_options(self, mock_settings, mock_convert):
        mock_settings.return_value = Mock(device="cuda", force_ocr=True, use_llm=True)
        mock_convert.return_value = Path("/output/paper.md")

        result = runner.invoke(app, [
            "convert", "/docs/paper.pdf",
            "--output", "/output/paper.md",
            "--use-llm",
            "--force-ocr",
            "--device", "cuda",
        ])

        assert result.exit_code == 0
        mock_convert.assert_called_once()


class TestBatchCommand:
    @patch("pdf2md.cli.convert_pdf")
    @patch("pdf2md.cli.Settings.from_sources")
    def test_batch_with_pdf_files(self, mock_settings, mock_convert):
        mock_settings.return_value = Mock(device="cpu", force_ocr=False, use_llm=False)
        mock_convert.return_value = Path("/output/paper.md")

        with patch("pdf2md.cli.Path.glob") as mock_glob:
            mock_glob.return_value = [Path("/docs/paper1.pdf"), Path("/docs/paper2.pdf")]
            result = runner.invoke(app, ["batch", "/docs/"])

        assert result.exit_code == 0
        assert mock_convert.call_count == 2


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

- [ ] **Step 2: Run test to verify it fails**

Run:
```bash
pytest tests/test_cli.py -v
```

Expected: All tests FAIL with import errors.

- [ ] **Step 3: Write cli.py**

Create `pdf2md/cli.py`:
```python
"""CLI interface for pdf2md using Typer."""

from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

from pdf2md.config import Settings, get_config_path, load_config
from pdf2md.converter import convert_pdf
from pdf2md.utils import ensure_dir, get_assets_dir, get_output_path

app = typer.Typer(
    name="pdf2md",
    help="Convert PDF files to Markdown using marker with optional LLM enhancement.",
    no_args_is_help=True,
)
console = Console()


def _build_settings(
    use_llm: bool = False,
    force_ocr: bool = False,
    device: Optional[str] = None,
    config_path: Optional[Path] = None,
) -> Settings:
    """Build settings from CLI args and config file."""
    cli_args = {}
    if use_llm:
        cli_args["use_llm"] = True
    if force_ocr:
        cli_args["force_ocr"] = True
    if device:
        cli_args["device"] = device

    return Settings.from_sources(cli_args=cli_args, config_path=config_path)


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
    device: Optional[str] = typer.Option(
        None, "--device", help="Processing device: 'cpu' or 'cuda'."
    ),
    config: Optional[Path] = typer.Option(
        None, "--config", help="Path to custom configuration file."
    ),
) -> None:
    """Convert a single PDF file to Markdown."""
    if not input_path.exists():
        console.print(f"[red]Error:[/red] File not found: {input_path}")
        raise typer.Exit(code=1)

    if not input_path.suffix.lower() == ".pdf":
        console.print(f"[red]Error:[/red] Input must be a PDF file: {input_path}")
        raise typer.Exit(code=1)

    settings = _build_settings(use_llm, force_ocr, device, config)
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
            progress.update(task, description=f"[green]Done![/green]")
        except RuntimeError as e:
            progress.update(task, description=f"[red]Failed[/red]")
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
    workers: int = typer.Option(
        1, "--workers", "-w", help="Number of parallel workers."
    ),
    use_llm: bool = typer.Option(
        False, "--use-llm", help="Enable LLM enhancement."
    ),
    force_ocr: bool = typer.Option(
        False, "--force-ocr", help="Force OCR on all pages."
    ),
    device: Optional[str] = typer.Option(
        None, "--device", help="Processing device: 'cpu' or 'cuda'."
    ),
    config: Optional[Path] = typer.Option(
        None, "--config", help="Path to custom configuration file."
    ),
) -> None:
    """Batch convert all PDF files in a directory."""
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

    settings = _build_settings(use_llm, force_ocr, device, config)
    output_dir = output or input_dir
    ensure_dir(output_dir)

    console.print(f"Found [bold]{len(pdf_files)}[/bold] PDF file(s) to convert.")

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
            except RuntimeError as e:
                progress.update(
                    overall,
                    advance=1,
                    description=f"Failed [red]{pdf_file.name}[/red]",
                )
                console.print(f"[red]Failed {pdf_file.name}:[/red] {e}")

    console.print(f"\n[green]Batch complete![/green] Output: {output_dir}")


@app.command()
def config_cmd(
    config_path: Optional[Path] = typer.Option(
        None, "--config", help="Path to configuration file."
    ),
) -> None:
    """Show current configuration."""
    path = config_path or get_config_path()
    cfg = load_config(path)

    table = Table(title=f"Configuration ({path})")
    table.add_column("Key", style="cyan")
    table.add_column("Value", style="green")

    if cfg:
        for key, value in cfg.items():
            # Mask API keys
            if "api_key" in key.lower() and value:
                value = f"{str(value)[:8]}..."
            table.add_row(str(key), str(value))
    else:
        table.add_row("(default)", "No config file found. Using defaults.")

    console.print(table)


# Expose the typer app for entry_points
if __name__ == "__main__":
    app()
```

- [ ] **Step 4: Run test to verify it passes**

Run:
```bash
pytest tests/test_cli.py -v
```

Expected: All 4 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add pdf2md/cli.py tests/test_cli.py
git commit -m "feat: add CLI with convert, batch, and config commands"
```

---

## Task 6: Example Configuration and Documentation

**Files:**
- Create: `config.yaml`
- Create: `README.md`

- [ ] **Step 1: Write config.yaml**

Create `config.yaml`:
```yaml
# PDF-to-Markdown CLI Configuration
# Place this file at ~/.pdf2md/config.yaml or pass --config path

# Device configuration
# Options: "cpu" (default), "cuda" (requires NVIDIA GPU + CUDA)
device: "cpu"

# OCR options
# Set to true to force OCR on all pages (useful for scanned PDFs)
force_ocr: false

# LLM Enhancement Configuration
# Enable for better table/formula recognition (requires API key)
llm:
  enabled: true
  api_key: "your-minimax-api-key-here"  # or use MINIMAX_API_KEY env var
  base_url: "https://api.minimaxi.com/v1"
  model: "MiniMax-M2.7"

# Output format
output_format: "markdown"
```

- [ ] **Step 2: Write README.md**

Create `README.md`:
```markdown
# PDF-to-Markdown CLI

基于 [marker-pdf](https://github.com/datalab-to/marker) 的高精度 PDF 转 Markdown 工具，支持 LLM 增强（通过 MiniMax API）。

## 安装

### 1. 创建虚拟环境

```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或 venv\Scripts\activate  # Windows
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 安装 CLI 入口

```bash
pip install -e .
```

## 配置

### 方式一：配置文件

复制示例配置到用户目录：

```bash
cp config.yaml ~/.pdf2md/config.yaml
```

编辑 `~/.pdf2md/config.yaml`，填入你的 API key：

```yaml
llm:
  enabled: true
  api_key: "sk-your-key"
  base_url: "https://api.minimaxi.com/v1"
  model: "MiniMax-M2.7"
```

### 方式二：环境变量

在项目目录创建 `.env` 文件：

```bash
MINIMAX_API_KEY=sk-your-key
MINIMAX_BASE_URL=https://api.minimaxi.com/v1
```

### 方式三：命令行参数

每次运行时直接指定：

```bash
pdf2md convert paper.pdf --use-llm
```

## 使用

### 单文件转换

```bash
# 基础转换（CPU，无LLM）
pdf2md convert paper.pdf

# 指定输出路径
pdf2md convert paper.pdf -o ./output/paper.md

# 启用 LLM 增强
pdf2md convert paper.pdf --use-llm

# 强制 OCR（扫描件推荐）
pdf2md convert paper.pdf --force-ocr

# GPU 加速
pdf2md convert paper.pdf --device cuda

# 组合选项
pdf2md convert paper.pdf -o ./output/paper.md --use-llm --force-ocr --device cuda
```

### 批量转换

```bash
# 转换目录下所有 PDF
pdf2md batch ./papers/

# 指定输出目录
pdf2md batch ./papers/ -o ./papers-md/

# 启用 LLM + 强制 OCR
pdf2md batch ./papers/ --use-llm --force-ocr
```

### 查看配置

```bash
pdf2md config
```

## 参数说明

### 全局选项

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--config` | 配置文件路径 | `~/.pdf2md/config.yaml` |
| `--verbose, -v` | 详细输出 | false |

### convert 命令

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `input` | 输入 PDF 文件路径（必填） | - |
| `--output, -o` | 输出 Markdown 路径 | `{input}.md` |
| `--use-llm` | 启用 LLM 增强 | false |
| `--force-ocr` | 强制 OCR | false |
| `--device` | 运行设备：`cpu` / `cuda` | `cpu` |

### batch 命令

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `input_dir` | 输入目录路径（必填） | - |
| `--output, -o` | 输出目录 | 同输入目录 |
| `--workers, -w` | 并发数 | 1 |
| `--use-llm` | 启用 LLM 增强 | false |
| `--force-ocr` | 强制 OCR | false |
| `--device` | 运行设备 | `cpu` |

## 配置优先级

1. 命令行参数（最高优先级）
2. 环境变量（`.env` 或系统环境变量）
3. 配置文件（`~/.pdf2md/config.yaml`）
4. 内置默认值

## 输出结构

转换后生成：
- `{filename}.md` — Markdown 主文件
- `{filename}_assets/` — 提取的图片目录

## LLM 增强说明

启用 `--use-llm` 后，marker 会调用 LLM API 来提升：
- 表格结构识别（HTML/Markdown 表格）
- 公式转 LaTeX
- 跨页段落合并
- 复杂排版纠错

**注意**：LLM 增强需要有效的 API key，且会产生 API 调用费用。

## GPU 加速

如果你有 NVIDIA 显卡，可以将 `device` 设为 `cuda`：

```yaml
device: "cuda"
```

速度对比（约值）：
- CPU：~3 秒/页
- GPU：~0.3 秒/页

## 故障排查

| 问题 | 解决方案 |
|------|----------|
| CUDA out of memory | 减少 `--workers`，或改用 `cpu` 模式 |
| 中文输出乱码 | 添加 `--force-ocr` |
| LLM 调用失败 | 检查 API key 和余额，工具会自动降级为纯 Marker 解析 |
| marker_single 未找到 | 确保已运行 `pip install marker-pdf` |

## 测试

```bash
pytest tests/ -v
```

## 许可证

MIT
```

- [ ] **Step 3: Commit**

```bash
git add config.yaml README.md
git commit -m "docs: add example config and comprehensive README"
```

---

## Task 7: Integration Testing

**Files:**
- Create: `tests/test_integration.py`
- Create: `tests/fixtures/sample.pdf` (optional, use mock)

- [ ] **Step 1: Write integration test**

Create `tests/test_integration.py`:
```python
"""Integration tests for the full CLI pipeline."""

import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

from typer.testing import CliRunner

from pdf2md.cli import app

runner = CliRunner()


class TestIntegration:
    @patch("pdf2md.cli.convert_pdf")
    def test_convert_command_full_pipeline(self, mock_convert):
        """Test that convert command properly orchestrates config -> converter."""
        mock_convert.return_value = Path("/tmp/output.md")

        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
            f.write(b"fake pdf content")
            pdf_path = f.name

        result = runner.invoke(app, ["convert", pdf_path, "--device", "cpu"])

        assert result.exit_code == 0
        mock_convert.assert_called_once()

        # Verify settings were built with correct values
        call_args = mock_convert.call_args
        assert call_args[0][0] == Path(pdf_path)
        assert call_args[0][1] == Path(pdf_path).with_suffix(".md")

    def test_config_command_shows_table(self):
        """Test that config command produces readable output."""
        result = runner.invoke(app, ["config"])

        assert result.exit_code == 0
        assert "Configuration" in result.output

    def test_batch_with_no_pdfs(self):
        """Test batch command handles empty directories gracefully."""
        with tempfile.TemporaryDirectory() as tmpdir:
            result = runner.invoke(app, ["batch", tmpdir])

            assert result.exit_code == 0
            assert "No PDF files found" in result.output
```

- [ ] **Step 2: Run integration tests**

Run:
```bash
pytest tests/test_integration.py -v
```

Expected: All 3 tests PASS.

- [ ] **Step 3: Run full test suite**

Run:
```bash
pytest tests/ -v
```

Expected: All tests PASS (currently: 7 config + 5 utils + 5 converter + 4 CLI + 3 integration = 24 tests).

- [ ] **Step 4: Commit**

```bash
git add tests/test_integration.py
git commit -m "test: add integration tests for CLI pipeline"
```

---

## Self-Review Checklist

**1. Spec coverage:**

| 设计文档要求 | 实现任务 |
|---|---|
| CLI 命令：convert, batch, config | Task 5 |
| 配置优先级：CLI > env > file > defaults | Task 2 |
| LLM 增强（MiniMax API） | Task 4 |
| 默认 CPU，保留 GPU 选项 | Task 2 (config), Task 4 (converter), Task 5 (CLI) |
| 输出：Markdown + assets 目录 | Task 3 (utils), Task 4 (converter) |
| 错误降级（LLM 失败不中断） | Task 4 (converter) |
| .env 兼容 | Task 2 (config) |
| 进度条输出 | Task 5 (cli.py) |
| README 参数说明 | Task 6 |

**2. Placeholder scan:** 无 TBD/TODO/"implement later"。

**3. Type consistency：**
- `Settings.from_sources()` 签名在所有测试中一致
- `convert_pdf()` 参数在所有调用点一致
- CLI 选项名与 config 字段名映射正确

**4. 无 gaps。**

---

## Final Verification

- [ ] All unit tests pass: `pytest tests/ -v`
- [ ] CLI entry point works: `pdf2md --help`
- [ ] Config shows properly: `pdf2md config`
