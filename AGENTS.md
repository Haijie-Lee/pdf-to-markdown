# Agent Guide: PDF-to-Markdown CLI

> This file helps other AI agents quickly understand and operate this project.
>
> **Claude Skill**: 项目还包含一个 Claude Skill（`.claude/skills/pdf2md.md`），定义了完整的操作指南和故障排查。在 Claude Code 中输入 `/pdf2md-cli` 即可加载。

## What This Project Does

A Python CLI tool that converts PDF files to Markdown using [marker-pdf](https://github.com/datalab-to/marker). Supports:
- Single file conversion
- Batch conversion of entire directories
- Optional LLM enhancement (MiniMax API) for better table/formula recognition
- CPU or CUDA processing

## Critical: How to Run Commands

**Never** assume `pdf2md` or `marker_single` is in the system PATH. **Always** use the wrapper scripts:

| Platform | Command Prefix |
|----------|---------------|
| Windows (CMD/Git Bash) | `pdf2md.bat <subcommand> ...` |
| Windows PowerShell | `.\pdf2md.ps1 <subcommand> ...` |
| Linux/macOS/WSL | `./pdf2md.sh <subcommand> ...` |

These scripts auto-discover the project venv and ensure `marker_single` is findable.

**Bad**: `pdf2md convert input.pdf`  
**Good**: `pdf2md.bat convert input.pdf` (or `.\\pdf2md.ps1`, `./pdf2md.sh`)

## One-Line Setup

If the venv is missing or broken:

```bash
python -m venv venv
venv\\Scripts\\pip install -e .     # Windows
# venv/bin/pip install -e .            # Linux/Mac
```

## Common Tasks

### Convert a PDF

```bash
# 基础转换（CPU，无LLM）
pdf2md.bat convert "path/to/file.pdf"

# 指定输出文件
pdf2md.bat convert "path/to/file.pdf" -o "path/to/output.md"

# 指定输出目录（自动创建 stem/stem.md）
pdf2md.bat convert "path/to/file.pdf" -o "path/to/output-dir/"

# 启用 LLM 增强
pdf2md.bat convert "path/to/file.pdf" --use-llm

# 强制 OCR（扫描件推荐）
pdf2md.bat convert "path/to/file.pdf" --force-ocr

# 重新检测行内数学公式
pdf2md.bat convert "path/to/file.pdf" --redo-inline-math

# GPU 加速
pdf2md.bat convert "path/to/file.pdf" --device cuda

# 组合选项
pdf2md.bat convert "path/to/file.pdf" --use-llm --force-ocr --device cuda

# 详细日志
pdf2md.bat -v convert "path/to/file.pdf"
```

### Batch Convert

```bash
pdf2md.bat batch "path/to/pdfs/"
pdf2md.bat batch "path/to/pdfs/" -o "path/to/output-dir/"
pdf2md.bat batch "path/to/pdfs/" --use-llm --force-ocr
```

### View Config

```bash
pdf2md.bat config
```

### Run Tests

```bash
# Windows (no activation needed)
venv\\Scripts\\python -m pytest tests/ -v

# Linux/Mac (venv activated)
pytest tests/ -v
```

### Lint

```bash
ruff check pdf2md/ tests/
```

## Architecture at a Glance

| File | Responsibility |
|------|---------------|
| `pdf2md/cli.py` | Typer app: `convert`, `batch`, `config` commands + argument validation |
| `pdf2md/config.py` | `Settings(BaseModel)` with `from_sources()` for layered config |
| `pdf2md/converter.py` | `convert_pdf()` — spawns `marker_single` in temp dir, moves outputs, rewrites image paths |
| `pdf2md/utils.py` | `get_output_path()`, `get_assets_dir()`, `ensure_dir()` |

## Key Behaviors to Know

1. **Output layout**: Default is `{stem}/{stem}.md` with an `assets/` sibling directory. `get_output_path()` handles this.
2. **Temp dir isolation**: `converter.py` runs marker in a `tempfile.TemporaryDirectory()`, then moves results. This is necessary because marker 1.10+ outputs to a `{stem}/` subdirectory.
3. **Image path rewriting**: After moving images to `assets/`, `_rewrite_image_paths()` updates the markdown to use `assets/xxx.jpeg` refs.
4. **Env isolation**: `_prepare_env()` only passes `PATH`, `TORCH_DEVICE`, and platform home/temp vars. It intentionally excludes parent secrets.
5. **LLM via CLI args**: marker does NOT read env vars for LLM config. `build_llm_args()` constructs `--llm_service`, `--openai_api_key`, etc.
6. **Security**: Path traversal (`..`) is rejected. API keys in error messages are masked. Config display auto-masks secrets.

## Adding a New CLI Option

1. Add field to `Settings` in `pdf2md/config.py`
2. Add `typer.Option()` to `convert()` and/or `batch()` in `pdf2md/cli.py`
3. Pass through to `convert_pdf()` or use in `build_llm_args()`
4. Add tests in `tests/test_cli.py` and/or `tests/test_converter.py`

## Troubleshooting

| Symptom | Likely Cause | Fix |
|---------|-------------|-----|
| `marker_single not found` | PATH issue / venv not set up | Use wrapper script; run `pip install -e .` |
| `UnicodeEncodeError` from Rich | Windows console encoding | Harmless to conversion; use `-v` flag |
| `CUDA out of memory` | GPU VRAM full | Use `--device cpu` |
| `ModuleNotFoundError: pwd` | Windows missing `USERNAME` | Fixed in `_prepare_env` — ensure it's included |
| LLM not enhancing output | marker ignores env vars | Verify `build_llm_args()` passes CLI flags |

## Testing Notes

- Use `tmp_path` fixture for real files; avoid global `patch.object(Path, ...)` mocks
- `test_converter.py` side effects must create marker output in a `{stem}/` subdir of the temp dir
- Mock `load_dotenv` in `test_config.py` to prevent `.env` file interference
