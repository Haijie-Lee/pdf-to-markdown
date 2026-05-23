# Marker + LLM 本地部署 × Obsidian 集成实施指南

> **目标**：在本地/内网部署 Marker 高精度 PDF 解析服务（含 LLM 增强），通过 Obsidian 插件实现一键 PDF→Markdown 转换，公式、表格、图片全保留。

---

## 一、方案架构

```
┌─────────────┐     HTTP POST     ┌─────────────────────────────┐
│  Obsidian   │ ────────────────→ │  Marker Local API Server    │
│  (Plugin)   │  PDF + params     │  - Layout Detection (Surya) │
│             │ ←──────────────── │  - OCR (Surya)              │
│             │   Markdown + JSON │  - LLM Correction (--use_llm)│
└─────────────┘                   │  - Table/Formula extraction │
                                  └─────────────────────────────┘
                                           │
                                           ▼
                                  ┌─────────────────────────────┐
                                  │  LLM Provider (可选)         │
                                  │  Gemini / OpenAI / Ollama  │
                                  └─────────────────────────────┘
```

**Obsidian 端**：`Marker PDF to MD` 插件（作者 L3N0X）  
**解析端**：`marker` Python 库 + `marker_server` FastAPI 服务  
**增强端**：Gemini-2.0-Flash（默认）或任意 OpenAI 兼容端点

---

## 二、前置要求

| 组件 | 最低要求 | 推荐配置 |
|------|---------|---------|
| **Python** | 3.10+ | 3.11 |
| **PyTorch** | CPU 版可运行 | CUDA 12.x + cuDNN |
| **VRAM** | 4GB（单 worker） | 8GB+（多 worker） |
| **RAM** | 16GB | 32GB |
| **磁盘** | 20GB SSD | 50GB+ SSD |
| **Obsidian** | 桌面端 v1.5+ | 最新版 |

**操作系统**：Windows 11 / Windows 10 (WSL2) / Linux / macOS  
**注意**：Marker 在 Windows 原生 PowerShell 下可运行，但 GPU 加速建议用 WSL2 Ubuntu。

---

## 三、步骤一：部署 Marker 本地 API

### 方式 A：Python 原生部署（轻量，推荐用于快速验证）

#### 3.1.1 创建隔离环境

```powershell
# Windows PowerShell 7
conda create -n marker python=3.11 -y
conda activate marker
```

#### 3.1.2 安装 Marker 及 API 依赖

```powershell
pip install marker-pdf[full]
pip install uvicorn fastapi python-multipart
```

> `marker-pdf[full]` 包含所有格式支持（PPTX/DOCX/XLSX）。若仅处理 PDF，可装 `marker-pdf`。

#### 3.1.3 验证安装

```powershell
marker_single --help
```

#### 3.1.4 启动 API Server

```powershell
# 默认端口 8001
$env:TORCH_DEVICE = "cuda"   # 或 "cpu" / "mps" (Mac)
marker_server --port 8001
```

服务启动后，访问 `http://localhost:8001/docs` 可查看 Swagger 文档。

---

### 方式 B：Docker 部署（推荐用于生产/团队协作）

#### 3.2.1 编写 Dockerfile

```dockerfile
# marker-api/Dockerfile
FROM nvidia/cuda:12.2.0-runtime-ubuntu22.04

ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y     python3.11 python3-pip git wget     && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# 安装 marker 及 API 依赖
RUN pip3 install --no-cache-dir marker-pdf[full] uvicorn fastapi python-multipart

# 暴露端口
EXPOSE 8001

# 启动服务
CMD ["marker_server", "--port", "8001", "--host", "0.0.0.0"]
```

#### 3.2.2 构建并运行

```powershell
# 构建
cd marker-api
docker build -t marker-api:latest .

# 运行（GPU 模式）
docker run -d   --name marker-api   --gpus all   -p 8001:8001   -e TORCH_DEVICE=cuda   -v D:/WorkSpaces/marker-output:/app/output   marker-api:latest

# 运行（CPU 模式）
docker run -d   --name marker-api   -p 8001:8001   -e TORCH_DEVICE=cpu   -v D:/WorkSpaces/marker-output:/app/output   marker-api:latest
```

#### 3.2.3 验证容器

```powershell
curl http://localhost:8001/health   # 若存在健康检查端点
curl -X POST http://localhost:8001/marker `
  -H "Content-Type: application/json" `
  -d '{"filepath": "/app/test.pdf", "use_llm": true}'
```

---

## 四、步骤二：配置 LLM 增强

Marker 的 `--use_llm` 模式可大幅提升表格、跨页合并、公式、表单的识别精度。默认使用 **Gemini-2.0-Flash**，但支持多种后端。

### 4.1 Gemini 配置（默认，免费额度充足）

```powershell
# 设置环境变量
$env:GOOGLE_API_KEY = "your-gemini-api-key"

# 启动时自动启用 LLM
marker_server --port 8001 --use_llm
```

### 4.2 OpenAI 兼容端点配置（DeepSeek / Moonshot / 自定义）

```powershell
# 启动参数方式
marker_server `
  --port 8001 `
  --use_llm `
  --llm_service marker.services.openai.OpenAIService `
  --openai_api_key "sk-your-key" `
  --openai_model "deepseek-chat" `
  --openai_base_url "https://api.deepseek.com/v1"
```

### 4.3 Ollama 本地模型配置（完全离线）

```powershell
# 前提：Ollama 已安装并拉取模型
# ollama pull qwen2.5:14b

marker_server `
  --port 8001 `
  --use_llm `
  --llm_service marker.services.ollama.OllamaService `
  --ollama_base_url "http://localhost:11434" `
  --ollama_model "qwen2.5:14b"
```

### 4.4 Claude 配置

```powershell
marker_server `
  --port 8001 `
  --use_llm `
  --llm_service marker.services.claude.ClaudeService `
  --claude_api_key "sk-ant-your-key" `
  --claude_model_name "claude-3-5-sonnet-20241022"
```

---

## 五、步骤三：Obsidian 插件配置

### 5.1 安装插件

1. Obsidian → 设置 → 第三方插件 → 关闭安全模式
2. 浏览社区插件 → 搜索 `Marker PDF to MD`
3. 安装并启用

### 5.2 连接自托管端点

进入插件设置：

| 配置项 | 值 |
|--------|-----|
| **API Provider** | `Self-hosted Marker` |
| **API URL** | `http://localhost:8001` |
| **API Key** | 留空（本地服务通常无需认证） |

### 5.3 输出格式调优

| 配置项 | 推荐设置 | 说明 |
|--------|---------|------|
| **Output Format** | `Markdown` | 或 JSON / HTML |
| **Extract Images** | ✅ 开启 | 自动创建资产子文件夹 |
| **Paginate Output** | 按需 | 长文档建议开启，插入分页符 |
| **Force OCR** | 扫描件开启 | 强制 OCR 处理所有页面 |
| **Strip Existing OCR** | 谨慎开启 | 清除 PDF 中已有 OCR 层再重新识别 |
| **Use LLM** | ✅ 开启 | 核心精度提升开关 |

### 5.4 资产整理策略

插件会自动在 Vault 中创建与 PDF 同名的 `_assets` 子文件夹存放图片。建议配合 Obsidian 的 **Custom Attachment Location** 插件统一规范附件路径。

---

## 六、步骤四：高级工作流

### 6.1 批量转换脚本（脱离 Obsidian 独立运行）

若需一次性处理整文件夹 PDF，直接用 Marker CLI：

```powershell
# PowerShell 批量脚本
$inputDir = "D:/WorkSpaces/papers"
$outputDir = "D:/WorkSpaces/papers-md"

marker $inputDir `
  --output_dir $outputDir `
  --use_llm `
  --force_ocr `
  --workers 2 `
  --output_format markdown
```

### 6.2 与 Templater 联动（自动 YAML Frontmatter）

在 Obsidian 中创建模板文件 `Templates/Paper.md`：

```markdown
---
source: {{tp.file.path}}
parsed_at: {{tp.date.now("YYYY-MM-DD HH:mm")}}
engine: marker+llm
pages: {{tp.file.content | split("
---
") | length}}
---

{{tp.file.content}}
```

配合 **Templater** 插件，转换后的 Markdown 自动注入元数据。

### 6.3 多 GPU 高并发部署

```powershell
# 4 张 GPU，每张 15 个 worker
$env:NUM_DEVICES = 4
$env:NUM_WORKERS = 15
marker_chunk_convert D:/input D:/output
```

---

## 七、性能基准与资源监控

| 场景 | 单页耗时 | VRAM/Worker | 吞吐量 |
|------|---------|-------------|--------|
| CPU 纯 OCR | ~3s | 0 GB | ~0.3 页/s |
| GPU 无 LLM | ~0.3s | 3.5 GB | ~3 页/s |
| GPU + LLM (Gemini) | ~1.5s | 3.5 GB | ~0.7 页/s |
| GPU + LLM (本地 Ollama) | ~5s | 3.5 GB + Ollama VRAM | ~0.2 页/s |
| H100 批量模式 | ~0.18s | 3.5 GB | **122 页/s** |

**内存监控命令**：
```powershell
# Windows
nvidia-smi -l 1
# Docker
docker stats marker-api
```

---

## 八、故障排查清单

| 症状 | 诊断 | 修复 |
|------|------|------|
| 启动报错 `CUDA out of memory` | Worker 数过多或 VRAM 不足 | 减少 `--workers`，或改用 `--batch_size 1` |
| 中文输出乱码 | PDF 内嵌字体缺失 | 加 `--force_ocr` 强制重新 OCR |
| 表格结构错乱 | 未启用 LLM 或 LLM 超时 | 确认 `--use_llm` 生效，检查 API key 余额 |
| 公式未转 LaTeX | 行内公式识别失败 | 加 `--force_ocr --redo_inline_math` |
| Obsidian 插件连接超时 | 防火墙/端口未开放 | 检查 `localhost:8001` 可达，`curl` 测试 |
| Docker 容器无法启动 | NVIDIA Container Toolkit 未装 | `apt-get install nvidia-container-toolkit` |
| 长文档（>1000页）内存暴涨 | 默认全量加载 | 升级到 Marker 最新版，已支持滑动窗口 |

---

## 九、安全与隐私建议

1. **API Key 管理**：切勿将 Gemini/Claude key 硬编码在脚本中，使用 `.env` 文件或系统环境变量
2. **本地优先**：敏感文档建议用 Ollama 本地模型 + CPU/GPU 本地推理，零数据外传
3. **网络隔离**：Docker 部署时限制容器网络，仅暴露 8001 端口
4. **日志清理**：Marker 的 `--debug` 模式会保存页面检测图片，定期清理输出目录

---

## 十、快速验证 Checklist

- [ ] `marker_single test.pdf` 本地 CLI 可正常输出 Markdown
- [ ] `marker_server --port 8001` 启动无报错
- [ ] `curl http://localhost:8001` 返回正常
- [ ] Obsidian 插件设置中 Self-hosted URL 指向正确
- [ ] 测试转换一个含表格+公式的 PDF，验证 LaTeX 和 HTML 表格完整性
- [ ] 批量转换 10 个文件，监控 VRAM 和耗时是否符合预期
- [ ] （可选）配置 Ollama 本地模型，验证完全离线可用

---

> **参考文档**
> - Marker GitHub: https://github.com/datalab-to/marker
> - Marker PDF to MD Plugin: https://github.com/L3N0X/Marker-PDF-to-MD
> - Obsidian 插件市场: 搜索 "Marker PDF to MD"
