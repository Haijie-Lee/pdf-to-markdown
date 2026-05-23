"""PDF to Markdown conversion using marker."""

import logging
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from pdf2md.config import Settings
from pdf2md.utils import ensure_dir, get_assets_dir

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
    for key in ("USERPROFILE", "SystemRoot", "TMP", "TEMP", "USERNAME"):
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

    # Run marker in a temp directory, then explicitly move outputs to target.
    with tempfile.TemporaryDirectory() as tmpdir:
        cmd = [
            marker_path,
            str(input_path),
            "--output_dir", tmpdir,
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

        tmp_path = Path(tmpdir)
        # marker creates {stem}/ subdirectory
        marker_dir = tmp_path / input_path.stem

        # Find the generated markdown
        generated_md = marker_dir / f"{input_path.stem}.md"
        if not generated_md.exists():
            # Fallback: some marker versions put it directly in tmpdir
            generated_md = tmp_path / f"{input_path.stem}.md"
            if generated_md.exists():
                marker_dir = tmp_path

        if not generated_md.exists():
            raise RuntimeError(
                f"Expected output file not found after conversion: {output_path}"
            )

        # Check if marker produced any images before moving files
        has_images = bool(
            list(marker_dir.glob("*.jpeg"))
            or list(marker_dir.glob("*.jpg"))
            or list(marker_dir.glob("*.png"))
            or list(marker_dir.glob("*.gif"))
            or list(marker_dir.glob("*.webp"))
            or (marker_dir / f"{input_path.stem}_assets").exists()
        )

        # Determine target markdown path: flatten if no images
        if has_images:
            target_md_path = output_path
        else:
            # No images - place markdown directly at {output_dir}/{stem}.md
            target_md_path = output_path.parent.parent / f"{input_path.stem}.md"

        # Ensure target directories exist
        ensure_dir(target_md_path.parent)

        # Move markdown to target
        if generated_md != target_md_path:
            logger.debug("Moving markdown: %s -> %s", generated_md, target_md_path)
            shutil.move(str(generated_md), str(target_md_path))

        # Handle assets / images only if present
        if has_images:
            target_assets = get_assets_dir(target_md_path)
            ensure_dir(target_assets)

            # Move images from marker output directory
            for pattern in ("*.jpeg", "*.jpg", "*.png", "*.gif", "*.webp"):
                for img in marker_dir.glob(pattern):
                    asset_target = target_assets / img.name
                    if not asset_target.exists():
                        logger.debug("Moving image: %s -> %s", img, asset_target)
                        shutil.move(str(img), str(asset_target))

            # Also handle marker's _assets subdirectory if it has content
            marker_assets = marker_dir / f"{input_path.stem}_assets"
            if marker_assets.exists():
                for item in marker_assets.iterdir():
                    asset_target = target_assets / item.name
                    if not asset_target.exists():
                        if item.is_file():
                            shutil.move(str(item), str(asset_target))
                        elif item.is_dir():
                            shutil.copytree(str(item), str(asset_target), dirs_exist_ok=True)

            # Rewrite image references in the Markdown to point to the
            # relocated ``assets/`` directory.
            _rewrite_image_paths(target_md_path)

        logger.info("Conversion complete: %s", target_md_path)
        return target_md_path


def _rewrite_image_paths(md_path: Path) -> None:
    """Rewrite Markdown image paths so they point to ``assets/``.

    marker writes references like ``![](_page_0.jpeg)`` or
    ``![](stem_assets/_page_0.jpeg)``.  After we relocate images into
    ``assets/`` this helper updates the Markdown accordingly.
    """
    if not md_path.exists():
        return

    content = md_path.read_text(encoding="utf-8")

    def replacer(match: re.Match[str]) -> str:
        alt = match.group(1)
        raw_path = match.group(2)
        # Extract just the file name (marker may prefix a directory)
        filename = Path(raw_path).name
        # Only rewrite references that look like image files
        if any(filename.lower().endswith(ext) for ext in (
            ".jpeg", ".jpg", ".png", ".gif", ".webp"
        )):
            return f"![{alt}](assets/{filename})"
        return match.group(0)

    new_content = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", replacer, content)

    if new_content != content:
        md_path.write_text(new_content, encoding="utf-8")
        logger.debug("Rewrote image paths in %s", md_path)
