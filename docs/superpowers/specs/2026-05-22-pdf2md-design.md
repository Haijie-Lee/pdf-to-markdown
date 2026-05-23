# PDF-to-Markdown CLI 设计文档

> 日期：2026-05-22
> 方案：B（模块化 CLI 方案）

---

## 1. 项目目标

基于 `marker-pdf` 构建一个 Python CLI 工具，将 PDF 高精度转换为 Markdown，支持 LLM 增强（通过 MiniMax API），默认 CPU 运行，保留 GPU 选项。

---

## 2. CLI 命令结构

```bash
# 单文件转换
pdf2md convert input.pdf -o output.md --use-llm

# 批量转换
pdf2md batch ./papers/ -o ./papers-md/ --workers 2

# 查看当前配置
pdf2md config

# 设置配置（自动保存到配置文件）
pdf2md config --set api_key="sk-xxx" --set device="cuda"

# 帮助信息
pdf2md --help
pdf2md convert --help
```

### 全局选项

| 选项 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `--config` | path | `~/.pdf2md/config.yaml` | 配置文件路径 |
| `--verbose/-v` | flag | false | 详细输出 |

### `convert` 选项

| 选项 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `input` | required | — | 输入 PDF 路径 |
| `--output/-o` | path | `{input}.md` | 输出 Markdown 路径 |
| `--use-llm` | flag | false | 启用 LLM 增强 |
| `--force-ocr` | flag | false | 强制 OCR |
| `--device` | enum | `cpu` | `cpu` / `cuda` |

### `batch` 选项

| 选项 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `input_dir` | required | — | 输入目录 |
| `--output/-o` | path | `{input_dir}` | 输出目录 |
| `--workers` | int | 1 | 并发数 |
| `--use-llm` | flag | false | 启用 LLM 增强 |
| `--force-ocr` | flag | false | 强制 OCR |
| `--device` | enum | `cpu` | `cpu` / `cuda` |

---

## 3. 配置管理

### 优先级（高 → 低）

1. 命令行参数
2. 环境变量
3. 配置文件（`~/.pdf2md/config.yaml`）
4. 默认值

### 配置文件格式

```yaml
# ~/.pdf2md/config.yaml
llm:
  enabled: true
  api_key: "sk-xxx"
  base_url: "https://api.minimaxi.com/v1"
  model: "MiniMax-M2.7"

device: "cpu"
force_ocr: false
output_format: "markdown"
```

### .env 兼容

项目目录下的 `.env` 文件自动加载，与配置文件共存。`.env` 中定义的变量优先级高于配置文件。

### 无交互式引导

不实现 `pdf2md config --init` 交互式设置。用户通过手动编辑 `config.yaml` 或 `.env` 进行配置，README 中提供各参数的详细说明。

---

## 4. 工程结构

```
pdf2md/                          # 工程根目录
├── pdf2md/                      # Python 包
│   ├── __init__.py
│   ├── cli.py                   # Typer CLI 入口
│   ├── config.py                # 配置管理（pydantic-settings）
│   ├── converter.py             # 核心转换逻辑（调用 marker）
│   └── utils.py                 # 工具函数
├── config.yaml                  # 示例配置文件
├── requirements.txt             # 依赖
├── README.md                    # 参数说明 + 使用指南
└── .gitignore
```

### 模块职责

| 模块 | 职责 |
|------|------|
| `cli.py` | 命令解析、参数传递、错误展示、进度条 |
| `config.py` | 配置加载（优先级管理、YAML 读写、`.env` 集成） |
| `converter.py` | 调用 `marker_single` / `marker` 进行转换，处理 LLM 选项 |
| `utils.py` | 路径处理、文件名生成、日志工具 |

### 技术栈

| 依赖 | 用途 |
|------|------|
| `typer` | CLI 框架 |
| `rich` | 进度条 + 彩色输出 |
| `pydantic-settings` | 配置验证与加载 |
| `marker-pdf` | PDF 解析核心 |
| `python-dotenv` | `.env` 文件加载 |
| `pyyaml` | YAML 配置文件读写 |

---

## 5. 数据流

```
用户输入 → cli.py 解析参数
               ↓
       config.py 加载配置（多级合并）
               ↓
       converter.py 调用 marker
               ↓
       [可选] LLM 增强（MiniMax API）
               ↓
       output.md + {filename}_assets/
```

---

## 6. 错误处理策略

| 错误类型 | 处理方式 |
|----------|----------|
| Marker 内部错误（内存不足、CUDA 错误） | 捕获异常 → 用户友好提示（如"内存不足，尝试减少 workers 或改用 CPU 模式"） |
| LLM API 错误（超时、余额不足、鉴权失败） | 降级为纯 Marker 解析（无 LLM），打印警告，不中断流程 |
| 文件不存在/路径错误 | CLI 层面提前校验，给出明确的文件路径错误信息 |
| 配置文件格式错误 | pydantic 验证失败时打印具体字段和期望类型 |

---

## 7. 输出规范

- **主文件**：`.md` 格式
- **表格**：优先 Markdown 表格，复杂表格保留 HTML
- **公式**：LaTeX 格式（行内 `$...$`，块级 `$$...$$`）
- **图片**：提取到 `{filename}_assets/` 子目录，Markdown 中使用相对路径引用

---

## 8. 降级策略

当 LLM 增强失败时：
1. 打印警告：`[WARN] LLM enhancement failed, falling back to pure marker parsing`
2. 自动重试一次（网络波动）
3. 仍然失败则完全降级，输出纯 Marker 解析结果

---

## 9. 安全考虑

- API key 仅存储在配置文件或 `.env` 中，**绝不硬编码**在源代码
- `.gitignore` 排除 `config.yaml`（若放在项目目录）和 `.env`
- 敏感信息在日志中脱敏（打印 `sk-***` 而非完整 key）

---

## 10. 扩展预留

- `device` 字段支持 `cpu` / `cuda` / `mps`（未来 Mac 支持）
- 配置文件结构预留 `llm.service` 字段，未来支持 Gemini / OpenAI / Ollama
- 批量转换的 `--workers` 为后续多进程扩展预留接口
