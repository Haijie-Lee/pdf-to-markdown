# 项目级 Claude Code Customization 系统指南

## 架构概览

Claude Code 支持三级 customization：

```
用户级 (User)     ~/.claude/          个人偏好，全局生效
项目级 (Project)  <repo>/.claude/     团队共享，提交到 git
本地级 (Local)    <repo>/.claude/settings.local.json  个人覆盖，gitignore
```

加载优先级：Local > Project > User

## 目录结构

```
.claude/
├── settings.json              # 项目级配置（必须，否则 watcher 不扫描子目录）
├── settings.local.json        # 个人本地覆盖（应加入 .gitignore）
├── skills/
│   └── your-skill.md          # Skill 定义（参考文档，需手动 /name 加载）
├── commands/
│   └── your-command.md        # Command 定义（快捷指令，/name 直接触发）
└── agents/                    # 自定义 agent 定义（高级）
```

## Skill vs Command 的区别

| 维度 | Skill | Command |
|------|-------|---------|
| **触发方式** | `/skill-name` 加载到上下文 | `/command-name` 作为 prompt 执行 |
| **作用时长** | 持久，后续对话一直可用 | 一次性，执行即完成 |
| **内容性质** | 技术参考、架构指南、操作手册 | 快捷操作、模板化任务 |
| **典型用途** | 项目技术栈说明、故障排查指南 | "运行测试"、"生成报告"、"查看日志" |

## Skill 文件格式

```markdown
---
name: skill-name                # 调用时的名称（如 /skill-name）
description: One-line desc     # 列表中显示的描述
version: 1.0.0                 # 版本号（可选但推荐）
source: project                # 来源标记（可选）
---

# Skill 标题

## 何时使用

明确列出触发条件，帮助 Claude 判断是否加载此 skill。

## 核心内容

- 技术栈说明
- 关键文件路径
- 常用命令
- 故障排查
- 架构决策

## 注意事项

- 使用具体路径，不要假设 Claude 知道项目结构
- 包含完整的命令示例（带参数）
- 记录已知的坑和 workaround
```

## Command 文件格式

```markdown
---
name: command-name
description: What this command does
---

# 这里是发送给 Claude 的完整 prompt

请执行以下操作：
1. 检查 xxx
2. 运行 yyy
3. 报告结果
```

Command 本质是一个**预设的 prompt 模板**。当用户输入 `/command-name` 时，文件内容（去掉 frontmatter）会作为用户消息发送给 Claude。

## 创建步骤

### Step 1: 创建目录结构

```bash
mkdir -p .claude/{skills,commands}
touch .claude/settings.json
```

### Step 2: 编写 settings.json

```json
{
  "$schema": "https://json.schemastore.org/claude-code-settings.json"
}
```

> ⚠️ **关键**：没有 settings.json，watcher 不会扫描 skills/ 和 commands/ 目录。

### Step 3: 创建 Skill

```bash
cat > .claude/skills/my-project.md << 'EOF'
---
name: my-project
description: Guide for operating the MyProject codebase
version: 1.0.0
source: project
---

# MyProject Skill

## Tech Stack

- Language: Python 3.11
- Framework: FastAPI
- Database: PostgreSQL

## Quick Commands

```bash
# Run tests
pytest tests/ -v

# Start dev server
uvicorn main:app --reload
```

## Key Files

| File | Purpose |
|------|---------|
| `main.py` | FastAPI app entry |
| `models.py` | SQLAlchemy models |
| `crud.py` | Database operations |

## Troubleshooting

| Error | Solution |
|-------|----------|
| `ModuleNotFoundError` | Run `pip install -e .` |
EOF
```

### Step 4: 创建 Command

```bash
cat > .claude/commands/run-tests.md << 'EOF'
---
name: run-tests
description: Run the full test suite and report results
---

Please run the project's test suite:

1. First check what test framework is configured (pytest, jest, etc.)
2. Run the full test suite
3. Report: total tests, passed, failed, coverage (if available)
4. If any tests fail, summarize the failures and suggest fixes
EOF
```

### Step 5: 提交到 Git

```bash
git add .claude/
git commit -m "chore: add Claude Code customization (skills + commands)"
```

> 不要提交 `settings.local.json`，应加入 `.gitignore`。

## 验证是否生效

1. 输入 `/skills` 打开 skill/command 面板
2. 查找你的 skill/command 名称
3. 输入 `/skill-name` 或 `/command-name` 测试

## 已知问题和 Workaround

### 问题 1: 项目级 Skill 不识别

**现象**：`~/.claude/skills/` 下的 skill 可以识别，但 `.claude/skills/` 下的不行。

**可能原因**：
- 项目路径包含空格或特殊字符
- Claude Code 版本不支持项目级 skills
- `.claude/settings.json` 缺失

**解决方案**：

| 方案 | 操作 |
|------|------|
| A. 用户级 Skill | `cp .claude/skills/*.md ~/.claude/skills/` |
| B. 合并到 CLAUDE.md | 把 skill 内容写入项目根目录 `CLAUDE.md`（自动加载） |
| C. 修复路径 | 避免在项目路径中使用空格 |

### 问题 2: Skill 加载后没有生效

**检查清单**：
- [ ] Frontmatter 格式正确（`---` 包裹）
- [ ] `name` 字段存在且唯一
- [ ] 文件扩展名是 `.md`
- [ ] 文件位于 `skills/` 或 `commands/` 目录下
- [ ] `settings.json` 存在且 JSON 格式正确

### 问题 3: Command 执行不符合预期

**原因**：Command 文件的内容（去掉 frontmatter）会原样发送给 Claude 作为用户输入。

**解决**：确保 prompt 清晰、具体、可执行。使用编号列表、代码块等格式化。

## 最佳实践

1. **一个 Skill 一个主题**：不要把整个项目文档塞进一个 skill，按功能拆分
2. **Command 要具体**：避免模糊的 "do something"，给出明确的操作步骤
3. **版本化 Skill**：使用 `version` 字段，方便迭代
4. **定期更新**：项目演进时同步更新 skill/command 内容
5. **与 CLAUDE.md 配合**：
   - `CLAUDE.md`：自动加载的项目级上下文（必须简短）
   - `skills/`：按需加载的详细参考
   - `commands/`：快捷操作指令

## 完整示例

参见本目录下的实际文件：
- `settings.json` — 基础配置
- `skills/pdf2md.md` — 项目操作 skill
- `commands/pdf2md-cli.md` — 快捷操作 command
