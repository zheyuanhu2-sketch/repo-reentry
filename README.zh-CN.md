<p align="center">
  <img src="assets/repo-reentry-cover.svg" alt="Repo Reentry" width="100%" />
</p>

<p align="center">
  <strong>不用再向每一个 AI 编程 Agent 重新解释整个项目。</strong>
</p>

<p align="center">
  <a href="https://github.com/zheyuanhu2-sketch/repo-reentry/actions/workflows/ci.yml"><img src="https://github.com/zheyuanhu2-sketch/repo-reentry/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="https://github.com/zheyuanhu2-sketch/repo-reentry/releases"><img src="https://img.shields.io/github/v/release/zheyuanhu2-sketch/repo-reentry" alt="Release" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/zheyuanhu2-sketch/repo-reentry" alt="MIT License" /></a>
</p>

<p align="center">
  <a href="README.md">English</a> ·
  <a href="#安装">安装</a> ·
  <a href="#工作方式">工作方式</a> ·
  <a href="#安全边界">安全边界</a>
</p>

# Repo Reentry

Repo Reentry 是一个与具体产品无关的通用 Skill。它把当前工作的真实状态写进项目文件，让任务可以从 Claude Code 无缝交给 Codex，也可以交给 Cursor、Copilot、Windsurf、Cline、OpenCode 或任何能读取仓库文件的 Agent。

它会记录：

- 当前目标和准确停止点
- 已验证完成、部分完成和未开始的工作
- 重要决策及原因
- 修改或调查过的文件
- 实际运行过的测试命令和结果
- 已知错误、警告和临时方案
- 用户约束和禁止修改区域
- 仍需决定的问题
- 接下来 3-7 个具体步骤
- 可以直接复制给下一个 Agent 的恢复提示词

唯一稳定入口是：

```text
docs/ai-handoffs/LATEST.md
```

各种 Agent 的配置文件只是入口适配器，不是事实来源。

## 使用效果

以前：

```text
用户重新解释整个项目 -> 新 Agent 猜哪些信息已经过期
```

现在：

```text
Agent A -> 把经过验证的状态写进仓库
        -> 更新 LATEST.md 和已检测到的 Agent 入口
Agent B -> 读取仓库、核对 Git 状态、继续工作
```

用户只需要说：

```text
继续这个仓库，先读 AGENTS.md 和 docs/ai-handoffs/LATEST.md。
```

### 实际保存的内容

```markdown
## Current objective
完成 OAuth 回调加固，但不改变 connector 抽象。

## Completed
- 已验证 `app/api/auth/callback/route.ts` 中的 PKCE 和 signed-state 检查。
- 已在 `tests/oauth-callback.test.ts` 增加回归测试。

## Verification evidence
- 通过：`pnpm lint`
- 通过：`pnpm test -- oauth-callback`
- 未运行：生产部署 smoke test

## Next steps
1. 运行生产构建。
2. 在 staging origin 验证回调。
3. 两项检查都通过后再提交。
```

下一个 Agent 得到的是事实、证据和边界，而不是一句模糊的“继续做认证”。

## 支持的 Agent

交接合同适用于任何能读取项目文件的 Agent。

Repo Reentry 可自动适配：

| Agent 生态 | 入口文件 |
|---|---|
| 通用 Agent / Codex 兼容 | `AGENTS.md` |
| Claude Code | `CLAUDE.md` |
| GitHub Copilot | `.github/copilot-instructions.md` |
| Cursor | `.cursor/rules/repo-reentry.mdc` |
| Windsurf | `.windsurf/rules/repo-reentry.md` |
| Cline | `.clinerules` |
| OpenCode | `.opencode/AGENTS.md` |
| 通用规则目录 | `.agents/rules/repo-reentry.md` |

默认 `auto` 模式始终维护 `AGENTS.md`，并只更新仓库中已经存在的工具入口，避免无意义地制造配置文件。需要时可用 `all` 模式创建全部适配器。

## 安装

### 使用 Skills 安装器

```bash
npx skills add zheyuanhu2-sketch/repo-reentry --skill repo-reentry -g
```

一次安装到所有受支持的 Agent：

```bash
npx skills add zheyuanhu2-sketch/repo-reentry --skill repo-reentry --agent '*' -g -y
```

### 手动安装

把 `repo-reentry/` 文件夹复制到 Agent 使用的 Skills 目录，例如：

```text
~/.codex/skills/repo-reentry
```

Skill 使用通用 `SKILL.md` 结构，脚本只依赖 Python 3.10+ 标准库。如果 Windows 的 `python` 命令是 Microsoft Store 占位符，请使用实际 Python 路径或 `py -3`。

## 快速使用

在一个重要工作阶段结束时说：

```text
使用 $repo-reentry 把当前项目状态写进仓库，让任何其他 Agent 都能继续，不需要我重新解释。
```

Skill 会：

1. 检查仓库和 Git 事实
2. 创建带日期的交接文档
3. 结合当前对话和仓库证据填写内容
4. 拒绝未完成占位符和疑似秘密信息
5. 验证 Git 元数据和必需章节
6. 发布 `LATEST.md`
7. 更新通用入口和已检测到的工具适配器

在另一个 Agent 中继续时说：

```text
继续这个仓库。先读项目的 Agent 指令和 docs/ai-handoffs/LATEST.md，核对可能过期的信息，然后从下一步继续。
```

## 工作方式

```mermaid
flowchart LR
    A["当前 Agent<br/>拥有对话上下文"] --> B["检查仓库<br/>Git、文件、命令"]
    B --> C["日期交接文档<br/>docs/ai-handoffs/YYYY-MM-DD-topic.md"]
    C --> D["验证<br/>证据、占位符、秘密、时效"]
    D --> E["LATEST.md<br/>稳定事实入口"]
    E --> F["AGENTS.md + 已检测适配器"]
    F --> G["任意下一个 Agent<br/>核对后继续"]
```

脚本提供五个命令：

```bash
python repo-reentry/scripts/repo_reentry.py inspect --root .
python repo-reentry/scripts/repo_reentry.py scaffold --root . --topic auth-refactor
python repo-reentry/scripts/repo_reentry.py refresh --root . --handoff docs/ai-handoffs/2026-07-16-auth-refactor.md
python repo-reentry/scripts/repo_reentry.py verify --root . --handoff docs/ai-handoffs/2026-07-16-auth-refactor.md
python repo-reentry/scripts/repo_reentry.py link --root . --handoff docs/ai-handoffs/2026-07-16-auth-refactor.md
```

公开仓库、受监管项目、安全项目或发布流程建议使用 `--strict`。

## 安全边界

- 检查阶段只读
- 交接文档默认使用仓库相对路径
- 拒绝常见 Token、密码和私钥格式
- 有未填写占位符时验证失败
- 只修改 Agent 指令文件中的受控标记块
- 验证通过前不会发布 `LATEST.md`
- 不会自动提交、推送、部署或发送外部消息
- 只从 `.env.example` 等示例文件提取变量名，不读取 `.env` 值

正则检查只能作为安全网。提交前仍应人工检查最终 Git diff。

## 开发与验证

```bash
python -m unittest discover -s tests -v
```

## 设计原则

- Agent 中立，而不是绑定某个产品
- 证据优先，而不是凭对话记忆总结
- 项目文件优先，而不是依赖旧聊天
- 区分 implemented、verified、committed、pushed、deployed、released
- 对现有 Agent 指令做安全、有限、可重复的修改
- 恢复提示词要短，持久交接内容要完整

## 许可证

MIT

欢迎贡献。请阅读 [CONTRIBUTING.md](CONTRIBUTING.md) 和 [SECURITY.md](SECURITY.md)。
