# PDF-to-Markdown CLI

> **Claude Skill**: 本项目包含一个 Claude Skill（`.claude/skills/pdf2md.md`），定义了项目的技术栈、操作方法和故障排查。在 Claude Code 中输入 `/pdf2md-cli` 即可加载。

## Tech Stack

- **Language**: Python 3.10+
- **CLI**: Typer 0.12+
- **UI**: Rich 13.0+
- **Config**: Pydantic 2.0+ / pydantic-settings 2.0+
- **PDF**: marker-pdf (calls external `marker_single` CLI)
- **Testing**: pytest 8.0+
- **Linting**: ruff 0.4+

## Quick Start (No Manual Venv Activation)

Always use the cross-platform wrapper scripts — they auto-discover the project venv:

| Platform | Script | Example |
|----------|--------|---------|
| Windows CMD/Git Bash | `pdf2md.bat` | `pdf2md.bat convert input.pdf` |
| Windows PowerShell | `pdf2md.ps1` | `.\pdf2md.ps1 convert input.pdf` |
| Linux/macOS/WSL | `pdf2md.sh` | `./pdf2md.sh convert input.pdf` |

These scripts automatically prepend the venv `Scripts/bin` directory to `PATH` so that `marker_single` is discoverable by `shutil.which()`.

## Code Style

- **Naming**: `snake_case` for files/functions, `PascalCase` for classes
- **Type annotations**: All function signatures
- **Immutability**: Use dataclasses with `frozen=True` where appropriate
- **Error handling**: Raise explicit exceptions (`RuntimeError`, `FileNotFoundError`); no silent swallowing

## Testing

- Run tests: `pytest tests/ -v`
- Test pattern: `tests/test_*.py` (one file per module)
- Mock `subprocess.run` and `shutil.which` for converter tests
- Coverage: not yet configured

## Build & Run

### 安装（首次）

```bash
python -m venv venv
venv\Scripts\pip install -e .     # Windows
# venv/bin/pip install -e .        # Linux/Mac
```

### 快速操作（使用 Wrapper 脚本）

**单文件转换**

```bash
pdf2md.bat convert paper.pdf
pdf2md.bat convert paper.pdf -o ./output/paper.md      # 指定输出文件
pdf2md.bat convert paper.pdf -o ./output/               # 指定输出目录（创建 stem/stem.md）
```

**启用 LLM / GPU / OCR**

```bash
pdf2md.bat convert paper.pdf --use-llm                  # LLM 增强
pdf2md.bat convert paper.pdf --force-ocr                # 强制 OCR（扫描件）
pdf2md.bat convert paper.pdf --redo-inline-math         # 重新检测行内公式
pdf2md.bat convert paper.pdf --device cuda              # GPU 加速
pdf2md.bat convert paper.pdf --use-llm --force-ocr --device cuda
```

**批量转换**

```bash
pdf2md.bat batch ./papers/
pdf2md.bat batch ./papers/ -o ./papers-md/
```

**查看配置**

```bash
pdf2md.bat config
pdf2md.bat -v convert paper.pdf                         # 详细日志
```

### 跨平台脚本

| 平台 | 脚本 | 使用方式 |
|------|------|---------|
| Windows CMD/Git Bash | `pdf2md.bat` | `pdf2md.bat convert input.pdf` |
| Windows PowerShell | `pdf2md.ps1` | `.\pdf2md.ps1 convert input.pdf` |
| Linux/macOS/WSL | `pdf2md.sh` | `./pdf2md.sh convert input.pdf` |

**Windows 编码问题**：Windows 控制台默认使用 GBK 编码，与 Rich 库的 UTF-8 输出冲突。运行前需设置环境变量：

```bash
set PYTHONIOENCODING=utf-8
pdf2md.bat convert input.pdf
```

或者通过 PowerShell：

```powershell
$env:PYTHONIOENCODING="utf-8"; .\pdf2md.ps1 convert input.pdf
```

 Wrapper 脚本已内置此设置。

## Project Structure

```
pdf2md/
  __init__.py      __version__ = "0.1.0"
  __main__.py      Entry point for `python -m pdf2md`
  cli.py           Typer app (convert, batch, config commands)
  config.py        Settings with layered priority (CLI > env > .env > config > defaults)
  converter.py     Wrapper around marker_single subprocess with temp dir isolation
  utils.py         Path helpers (get_output_path, get_assets_dir, ensure_dir)
tests/
  test_cli.py
  test_config.py
  test_converter.py
  test_integration.py
  test_security.py
  test_utils.py
```

## Output Structure

```
paper.pdf              # original file
paper/                 # output folder (named after input stem)
├── paper.md           # Markdown file with rewritten image refs
└── assets/            # extracted images
    ├── _page_0_Picture_1.jpeg
    └── ...
```

- `get_output_path()` default: `{stem}/{stem}.md`
- `get_assets_dir()` returns `{parent}/assets` (no stem prefix)
- `_rewrite_image_paths()` in `converter.py` updates markdown refs to `assets/xxx.jpeg`

## Config Priority

1. CLI arguments (highest)
2. Environment variables (`PDF2MD_*` prefix)
3. `.env` file
4. Config file (`~/.pdf2md/config.yaml` or `--config` path)
5. Built-in defaults (lowest)

## Key Implementation Notes

- `converter.py` uses `shutil.which("marker_single")` to locate the external tool
- **Subprocess env isolation**: `_prepare_env()` builds a minimal env (PATH, TORCH_DEVICE, HOME/USERPROFILE/TMP/TEMP/USERNAME only). Parent secrets (GITHUB_TOKEN, AWS_SECRET_ACCESS_KEY) are **never** passed to marker.
- **LLM args as CLI flags**: marker 1.10+ does NOT read `OPENAI_API_KEY` from env. LLM config must be passed as CLI args (`--llm_service`, `--openai_api_key`, `--openai_base_url`, `--openai_model`) via `build_llm_args()`.
- **Temp dir isolation**: `convert_pdf()` runs marker in `tempfile.TemporaryDirectory()`, then explicitly moves `.md` and images to the target location. This handles marker 1.10+ outputting to `{stem}/` subdirectories.
- **Path traversal protection**: CLI `_validate_path()` rejects paths containing `..`.
- **Error sanitization**: `_sanitize_error()` masks API keys in marker stderr before display.

## Conventions

- **Commit style**: `feat:`, `fix:`, `docs:`, `test:`, `refactor:` — lowercase subject
- **GitHub workflow**: PRs with review before merge
- **Error messages**: User-friendly in CLI, detailed in exceptions
