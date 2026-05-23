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


def _validate_path(path: Path, label: str = "path") -> None:
    """Reject paths containing parent directory references."""
    for part in path.parts:
        if part == "..":
            raise typer.BadParameter(
                f"{label} cannot contain parent directory references (..): {path}"
            )


def _is_sensitive_key(key: str) -> bool:
    """Check if a key name indicates a secret value."""
    key_lower = key.lower()
    return any(
        suffix in key_lower
        for suffix in ("api_key", "apikey", "secret", "token", "password", "auth")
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
    _validate_path(input_path, label="Input path")
    if output:
        _validate_path(output, label="Output path")
    if config:
        _validate_path(config, label="Config file")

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
    _validate_path(input_dir, label="Input directory")
    if output:
        _validate_path(output, label="Output directory")
    if config:
        _validate_path(config, label="Config file")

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
        _validate_path(config_path, label="Config file")
    path = config_path or get_config_path()
    cfg = load_config(path)

    table = Table(title=f"Configuration ({path})")
    table.add_column("Key", style="cyan")
    table.add_column("Value", style="green")

    if cfg:
        for key, value in cfg.items():
            # Mask API keys
            if _is_sensitive_key(key) and value:
                value = _mask_key(str(value))
            table.add_row(str(key), str(value))
    else:
        table.add_row("(default)", "No config file found. Using defaults.")

    console.print(table)


# Expose the typer app for entry_points
if __name__ == "__main__":
    app()
