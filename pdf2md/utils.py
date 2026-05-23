"""Utility functions for pdf2md."""

from pathlib import Path


def get_output_path(input_path: Path, output_path: Path | None = None) -> Path:
    """Determine the output Markdown path from the input PDF path.

    Default layout: ``{stem}/{stem}.md`` (uses input stem as folder name).
    If *output_path* is a file path (``.md`` suffix), use it directly.
    If *output_path* is a directory, place ``{stem}/{stem}.md`` under it.
    """
    if output_path is not None:
        if output_path.suffix.lower() == ".md":
            return output_path
        # output_path is a directory
        return output_path / input_path.stem / f"{input_path.stem}.md"
    return input_path.parent / input_path.stem / f"{input_path.stem}.md"


def get_assets_dir(output_path: Path) -> Path:
    """Get the assets directory path for the given output Markdown path.

    Returns ``assets/`` as a sibling of the Markdown file (e.g.
    ``paper/assets/`` when *output_path* is ``paper/paper.md``).
    """
    return output_path.parent / "assets"


def ensure_dir(path: Path) -> None:
    """Create directory and all parents if they don't exist."""
    path.mkdir(parents=True, exist_ok=True)
