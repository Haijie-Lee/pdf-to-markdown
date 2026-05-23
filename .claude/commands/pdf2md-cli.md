---
name: pdf2md-cli
description: PDF-to-Markdown CLI quick reference and operations guide
---

# PDF-to-Markdown CLI

## Quick Operations (Use Wrapper Scripts)

Always use wrapper scripts — they auto-discover the project venv:

| Platform | Command |
|----------|---------|
| Windows CMD/Git Bash | `pdf2md.bat convert input.pdf` |
| Windows PowerShell | `.\pdf2md.ps1 convert input.pdf` |
| Linux/macOS/WSL | `./pdf2md.sh convert input.pdf` |

## Commands

**Single file conversion:**
```bash
pdf2md.bat convert paper.pdf
pdf2md.bat convert paper.pdf -o ./output/paper.md    # specify output file
pdf2md.bat convert paper.pdf -o ./output/             # specify output dir (creates stem/stem.md)
```

**Options:**
```bash
pdf2md.bat convert paper.pdf --use-llm          # LLM enhancement
pdf2md.bat convert paper.pdf --force-ocr        # force OCR (scanned docs)
pdf2md.bat convert paper.pdf --redo-inline-math # redetect inline math
pdf2md.bat convert paper.pdf --device cuda      # GPU acceleration
pdf2md.bat -v convert paper.pdf                 # verbose logging
```

**Batch conversion:**
```bash
pdf2md.bat batch ./papers/
pdf2md.bat batch ./papers/ -o ./papers-md/
pdf2md.bat batch ./papers/ --use-llm --force-ocr
```

**View config:**
```bash
pdf2md.bat config
```

## Output Structure

```
paper/
├── paper.md
└── assets/
    ├── _page_0_Picture_1.jpeg
    └── ...
```

## Key Source Files

| File | Purpose |
|------|---------|
| `pdf2md/cli.py` | Typer app (convert, batch, config) |
| `pdf2md/converter.py` | marker_single subprocess wrapper |
| `pdf2md/config.py` | Settings with layered config |
| `pdf2md/utils.py` | Path helpers |

## Run Tests

```bash
venv\Scripts\python -m pytest tests/ -v   # Windows
pytest tests/ -v                           # Linux/Mac (venv activated)
```

## Troubleshooting

| Issue | Fix |
|-------|-----|
| `marker_single not found` | Run `pip install -e .` or use wrapper scripts |
| `CUDA out of memory` | Use `--device cpu` |
| Chinese text garbled | Add `--force-ocr` |
| `UnicodeEncodeError` from Rich | Harmless; use `-v` for text logs |
