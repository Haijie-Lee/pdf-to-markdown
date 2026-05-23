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
