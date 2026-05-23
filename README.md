# PDF-to-Markdown CLI

> **Claude Skill**: 本项目包含一个 Claude Skill 定义（`.claude/skills/pdf2md.md`），用于指导 Claude 快速理解和操作本项目。在 Claude Code 中输入 `/pdf2md-cli` 即可加载。

基于 [marker-pdf](https://github.com/datalab-to/marker) 的高精度 PDF 转 Markdown 工具，支持 LLM 增强（通过 MiniMax API）。

## 安装

### 1. 创建虚拟环境

```bash
python -m venv venv
```

### 2. 安装依赖

```bash
venv\Scripts\pip install -e .        # Windows
# 或 venv/bin/pip install -e .       # Linux/Mac
```

> 无需手动激活虚拟环境。项目提供了跨平台的 wrapper 脚本，会自动查找并使用项目目录下的 `venv`。

---

## 快速开始（推荐方式）

项目根目录提供了三个跨平台的 wrapper 脚本，**无需手动激活虚拟环境**：

| 平台 | 脚本 | 使用示例 |
|------|------|---------|
| Windows CMD / Git Bash | `pdf2md.bat` | `pdf2md.bat convert paper.pdf` |
| Windows PowerShell | `pdf2md.ps1` | `.\pdf2md.ps1 convert paper.pdf` |
| Linux / macOS / WSL | `pdf2md.sh` | `./pdf2md.sh convert paper.pdf` |

### 单文件转换

```bash
# 基础转换（CPU，无LLM）
.\pdf2md.bat convert paper.pdf

# 指定输出路径（文件）
.\pdf2md.bat convert paper.pdf -o ./output/paper.md

# 指定输出目录（会自动创建 paper/paper.md）
.\pdf2md.bat convert paper.pdf -o ./output/

# 启用 LLM 增强
.\pdf2md.bat convert paper.pdf --use-llm

# 强制 OCR（扫描件推荐）
.\pdf2md.bat convert paper.pdf --force-ocr

# 重新检测行内数学公式
.\pdf2md.bat convert paper.pdf --redo-inline-math

# GPU 加速
.\pdf2md.bat convert paper.pdf --device cuda

# 组合选项
.\pdf2md.bat convert paper.pdf --use-llm --force-ocr --device cuda
```

### 批量转换

```bash
# 转换目录下所有 PDF
.\pdf2md.bat batch ./papers/

# 指定输出目录
.\pdf2md.bat batch ./papers/ -o ./papers-md/

# 启用 LLM + 强制 OCR
.\pdf2md.bat batch ./papers/ --use-llm --force-ocr
```

### 查看配置

```bash
.\pdf2md.bat config
```

### 详细日志

```bash
.\pdf2md.bat -v convert paper.pdf
```

---

## 配置

配置优先级（从高到低）：

1. 命令行参数
2. 环境变量（`PDF2MD_*` 前缀）
3. `.env` 文件
4. 配置文件（`~/.pdf2md/config.yaml`）
5. 内置默认值

### 方式一：配置文件

复制示例配置到用户目录：

```bash
cp config.example.yaml ~/.pdf2md/config.yaml
```

编辑 `~/.pdf2md/config.yaml`：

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

### 方式二：环境变量 / `.env` 文件

在项目目录创建 `.env` 文件：

```bash
PDF2MD_DEVICE=cuda
PDF2MD_USE_LLM=true
PDF2MD_LLM_API_KEY=sk-your-key
PDF2MD_LLM_BASE_URL=https://api.minimaxi.com/v1
PDF2MD_LLM_MODEL=MiniMax-M2.7
```

### 方式三：命令行参数

每次运行时直接指定：

```bash
.\pdf2md.bat convert paper.pdf --use-llm --device cuda
```

---

## 输出结构

转换后生成以原文件名命名的文件夹，结构如下：

```
paper.pdf                    # 原文件
paper/                       # 输出文件夹
├── paper.md                 # Markdown 主文件
└── assets/                  # 提取的图片资源
    ├── _page_0_Picture_1.jpeg
    └── ...
```

- Markdown 中的图片引用已自动修正为 `assets/xxx.jpeg` 的相对路径
- 如果使用 `-o` 指定输出目录，则会在该目录下创建 `{stem}/{stem}.md`
- 如果使用 `-o` 指定具体 `.md` 文件路径，则直接输出到该路径，assets 与其同级

---

## 参数说明

### 全局选项

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--verbose, -v` | 启用详细日志输出（DEBUG 级别） | false |

### convert 命令

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `input` | 输入 PDF 文件路径（必填） | - |
| `--output, -o` | 输出路径（文件 `.md` 或目录） | `{stem}/{stem}.md` |
| `--use-llm` | 启用 LLM 增强 | false |
| `--force-ocr` | 强制 OCR | false |
| `--redo-inline-math` | 重新检测行内数学公式 | false |
| `--device` | 运行设备：`cpu` / `cuda` | `cpu` |
| `--config` | 自定义配置文件路径 | `~/.pdf2md/config.yaml` |

### batch 命令

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `input_dir` | 输入目录路径（必填） | - |
| `--output, -o` | 输出目录 | 同输入目录 |
| `--use-llm` | 启用 LLM 增强 | false |
| `--force-ocr` | 强制 OCR | false |
| `--redo-inline-math` | 重新检测行内数学公式 | false |
| `--device` | 运行设备 | `cpu` |
| `--config` | 自定义配置文件路径 | - |

---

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

---

## 安全设计

本项目在安全性方面做了以下处理：

- **环境变量隔离**：调用 `marker_single` 子进程时，只传递最小必要的环境变量（`PATH`、`TORCH_DEVICE`、`HOME` / `USERPROFILE` 等），不会泄露父进程中的 `GITHUB_TOKEN`、`AWS_SECRET_ACCESS_KEY` 等敏感信息
- **路径遍历防护**：CLI 会自动拒绝包含 `..` 的路径参数
- **密钥脱敏**：`pdf2md config` 命令会自动遮罩 API key 等敏感配置项
- **错误信息过滤**：marker 的 stderr 输出中若包含 API key，会自动替换为 `***`

---

## 故障排查

| 问题 | 解决方案 |
|------|----------|
| `marker_single not found` | 确保已运行 `pip install -e .`，或直接使用 wrapper 脚本 |
| CUDA out of memory | 改用 `cpu` 模式，或减小输入 PDF 页数 |
| 中文输出乱码 | 添加 `--force-ocr` |
| LLM 调用失败 | 检查 API key 和余额 |
| Rich 进度条报错（Windows） | 这是 PowerShell/Git Bash 的 Unicode 编码问题，不影响实际转换结果；可使用 `-v` 参数查看详细日志 |

---

## 开发

### 运行测试

```bash
# Windows（无需激活 venv）
venv\Scripts\python -m pytest tests/ -v

# Linux/Mac（venv 已激活）
pytest tests/ -v
```

### 代码检查

```bash
ruff check pdf2md/ tests/
```

---

## 许可证

MIT
