---
name: pdf2md-cli
description: PDF-to-Markdown CLI tool based on marker-pdf. High-precision PDF conversion with optional LLM enhancement (MiniMax API). Python 3.10+ project with Typer CLI, Rich UI, and Pydantic settings.
version: 1.0.0
source: project
---

# PDF-to-Markdown CLI Skill

## Overview

This skill teaches Claude how to operate the **pdf2md** project — a Python CLI tool that converts PDF files to Markdown using [marker-pdf](https://github.com/datalab-to/marker) with optional LLM enhancement.

## When to Use This Skill

Activate this skill when:
- Converting PDF files to Markdown
- Operating the pdf2md CLI (convert, batch, config commands)
- Modifying or extending the pdf2md codebase
- Debugging conversion failures
- Running tests or linting

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Language | Python 3.10+ |
| CLI Framework | Typer 0.12+ |
| UI | Rich 13.0+ |
| Config | Pydantic 2.0+ / pydantic-settings 2.0+ |
| PDF Engine | marker-pdf (external `marker_single` CLI subprocess) |
| Testing | pytest 8.0+ |
| Linting | ruff 0.4+ |

## Quick Start (No Manual Venv Activation)

The project provides **cross-platform wrapper scripts** that auto-discover the local venv:

| Platform | Script | Example |
|----------|--------|---------|
| Windows CMD/Git Bash | `pdf2md.bat` | `pdf2md.bat convert input.pdf` |
| Windows PowerShell | `pdf2md.ps1` | `.\pdf2md.ps1 convert input.pdf` |
| Linux/macOS/WSL | `pdf2md.sh` | `./pdf2md.sh convert input.pdf` |

These scripts automatically:
1. Find `venv` / `.venv` / `env` in the project directory
2. Prepend the venv `Scripts/bin` directory to `PATH`
3. Run `python -m pdf2md.cli` with forwarded arguments

**Always prefer wrapper scripts** over manual `source venv/bin/activate`.

## Common Operations

### Single File Conversion

```bash
# Basic conversion (CPU, no LLM)
.\pdf2md.bat convert paper.pdf

# Specify output file
.\pdf2md.bat convert paper.pdf -o ./output/paper.md

# Specify output directory (creates stem/stem.md)
.\pdf2md.bat convert paper.pdf -o ./output/

# Enable LLM enhancement
.\pdf2md.bat convert paper.pdf --use-llm

# Force OCR (recommended for scanned documents)
.\pdf2md.bat convert paper.pdf --force-ocr

# Redetect inline math formulas
.\pdf2md.bat convert paper.pdf --redo-inline-math

# GPU acceleration
.\pdf2md.bat convert paper.pdf --device cuda

# Verbose logging
.\pdf2md.bat -v convert paper.pdf
```

### Batch Conversion

```bash
.\pdf2md.bat batch ./papers/
.\pdf2md.bat batch ./papers/ -o ./papers-md/
.\pdf2md.bat batch ./papers/ --use-llm --force-ocr
```

### View Configuration

```bash
.\pdf2md.bat config
```

## Output Structure

```
paper.pdf              # original file
paper/                 # output folder (named after input stem)
├── paper.md           # Markdown file
└── assets/            # extracted images
    ├── _page_0_Picture_1.jpeg
    └── ...
```

- Image references inside `.md` are automatically rewritten to `assets/xxx.jpeg`
- If `-o` points to a directory: creates `{stem}/{stem}.md`
- If `-o` points to a `.md` file: uses that exact path, `assets/` is sibling

## Project Structure

```
pdf2md/
  __init__.py       # version
  __main__.py       # python -m pdf2md entry point
  cli.py            # Typer app (convert, batch, config commands)
  config.py         # Settings with layered priority
  converter.py      # marker_single subprocess wrapper
  utils.py          # Path helpers (get_output_path, get_assets_dir, ensure_dir)
tests/
  test_cli.py
  test_config.py
  test_converter.py
  test_integration.py
  test_security.py
  test_utils.py
pdf2md.bat          # Windows wrapper
pdf2md.ps1          # PowerShell wrapper
pdf2md.sh           # Linux/macOS wrapper
pyproject.toml      # modern Python packaging
```

## Configuration Priority

1. CLI arguments (highest)
2. Environment variables (`PDF2MD_*` prefix)
3. `.env` file
4. Config file (`~/.pdf2md/config.yaml`)
5. Built-in defaults (lowest)

### Config File Example (`~/.pdf2md/config.yaml`)

```yaml
device: cpu
force_ocr: false
redo_inline_math: false
use_llm: false

llm:
  enabled: true
  api_key: "sk-your-key"
  base_url: "https://api.minimaxi.com/v1"
  model: "MiniMax-M2.7"
```

### Environment Variables

```bash
PDF2MD_DEVICE=cuda
PDF2MD_USE_LLM=true
PDF2MD_LLM_API_KEY=sk-your-key
PDF2MD_LLM_BASE_URL=https://api.minimaxi.com/v1
PDF2MD_LLM_MODEL=MiniMax-M2.7
```

## Security Considerations

- **Minimal subprocess env**: `converter.py` only passes `PATH`, `TORCH_DEVICE`, and platform-specific home/temp vars. Secrets like `GITHUB_TOKEN` are never leaked to `marker_single`.
- **Path traversal protection**: CLI rejects paths containing `..`.
- **Key masking**: `pdf2md config` auto-masks API keys.
- **Error sanitization**: `marker_single` stderr is scanned for API keys before display.

## Development

### Running Tests

```bash
# Windows (no venv activation needed)
venv\Scripts\python -m pytest tests/ -v

# Linux/Mac (venv activated)
pytest tests/ -v
```

### Linting

```bash
ruff check pdf2md/ tests/
```

### Key Files to Modify

| Task | Files |
|------|-------|
| Add CLI option | `pdf2md/cli.py`, `pdf2md/config.py` |
| Change conversion logic | `pdf2md/converter.py` |
| Change output path logic | `pdf2md/utils.py` |
| Add tests | `tests/test_*.py` |

## Troubleshooting

| Symptom | Cause | Fix |
|---------|-------|-----|
| `marker_single not found` | venv not set up or PATH missing | Use wrapper scripts; ensure `pip install -e .` was run |
| `UnicodeEncodeError` from Rich | Windows console encoding issue | Does not affect actual conversion; use `-v` for text-only logs |
| `CUDA out of memory` | GPU VRAM exhausted | Use `--device cpu` |
| `ModuleNotFoundError: pwd` | Missing `USERNAME` env var on Windows | Fixed in `converter.py` `_prepare_env` — ensure `USERNAME` is passed |
| LLM not working | marker 1.10+ requires CLI args, not env vars | Ensure `build_llm_args()` passes `--llm_service`, `--openai_api_key`, etc. |

## Important Implementation Notes

- `marker_single` **does not read `OPENAI_API_KEY` from env**. LLM config must be passed as CLI arguments (`--llm_service`, `--openai_api_key`, `--openai_base_url`, `--openai_model`).
- `marker_single` 1.10+ outputs to a `{stem}/` subdirectory inside `--output_dir`, not flat.
- The `convert_pdf()` function uses `tempfile.TemporaryDirectory()` to isolate marker output, then explicitly moves `.md` and images to the target location.
- `_rewrite_image_paths()` updates markdown image refs to point to the relocated `assets/` directory.

## Related Commands

- `/review-pr` — run code review after modifications
- `/test` — run pytest suite
