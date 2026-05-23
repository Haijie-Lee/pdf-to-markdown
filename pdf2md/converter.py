"""PDF to Markdown conversion using marker."""

import logging
import os
import re
import shutil
import subprocess
from pathlib import Path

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


def _prepare_env(settings: Settings) -> dict[str, str]:
    """Prepare a minimal environment for the marker subprocess.

    Only includes variables required for marker to function (PATH,
    TORCH_DEVICE) plus platform-specific home/temp directories.
    All other parent-process env vars (including secrets) are excluded
    to prevent accidental leakage.
    """
    env: dict[str, str] = {
        "PATH": os.environ.get("PATH", ""),
        "TORCH_DEVICE": settings.device,
    }

    # Unix
    if "HOME" in os.environ:
        env["HOME"] = os.environ["HOME"]

    # Windows
    for key in ("USERPROFILE", "SystemRoot", "TMP", "TEMP"):
        if key in os.environ:
            env[key] = os.environ[key]

    return env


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

    # Verify marker_single is available
    marker_path = shutil.which("marker_single")
    if marker_path is None:
        raise RuntimeError(
            "marker_single not found in PATH. "
            "Please ensure marker-pdf is installed: pip install marker-pdf"
        )

    logger.debug("Found marker_single at %s", marker_path)

    # Prepare environment variables (isolated copy)
    env = _prepare_env(settings)

    logger.debug(
        "Settings: device=%s, use_llm=%s, force_ocr=%s, redo_inline_math=%s",
        settings.device,
        settings.use_llm,
        settings.force_ocr,
        settings.redo_inline_math,
    )

    # Build marker command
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

    # Run marker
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

    # marker_single outputs to {output_dir}/{input_stem}.md and {input_stem}_assets/
    # Move/rename if a specific output path was requested
    generated = output_path.parent / f"{input_path.stem}.md"
    if generated.exists() and generated != output_path:
        logger.debug("Renaming generated file: %s -> %s", generated, output_path)
        shutil.move(str(generated), str(output_path))

    # Also move assets directory if it was generated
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
