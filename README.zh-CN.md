<p align="center">
  <img src="assets/repo-reentry-cover.svg" alt="Repo Reentry" width="100%" />
</p>

<p align="center">
  <strong>自由切换 AI 编程 Agent，不丢项目记忆。</strong>
</p>

<p align="center">
  <a href="https://github.com/zheyuanhu2-sketch/repo-reentry/actions/workflows/ci.yml"><img src="https://github.com/zheyuanhu2-sketch/repo-reentry/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="https://github.com/zheyuanhu2-sketch/repo-reentry/releases"><img src="https://img.shields.io/github/v/release/zheyuanhu2-sketch/repo-reentry" alt="Release" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/zheyuanhu2-sketch/repo-reentry" alt="MIT License" /></a>
</p>

<p align="center">
  <a href="README.md">English</a> ·
  <a href="#安装">安装</a> ·
  <a href="#项目记忆层">项目记忆层</a> ·
  <a href="#安全边界">安全边界</a> ·
  <a href="https://github.com/zheyuanhu2-sketch/repo-reentry/releases/download/v0.2.0/repo-reentry-v0.2.0-zh-douyin.mp4">观看 30 秒中文竖屏介绍视频</a>
</p>

# Repo Reentry

Repo Reentry 是一个与具体产品无关的通用 Skill。它把项目上下文从某个模型的聊天窗口中移出来，写入经过验证的仓库文件。这样任务可以在 Claude Code、Codex、Hermes Agent、Cursor、Copilot、Windsurf、Cline、OpenCode、其他 Agent 或新会话之间切换，不需要用户重新讲一遍项目。

v0.2 新增了真正的项目记忆层和原子切换流程：

- `PROJECT_MEMORY.md` 保存跨任务仍然有效的架构、规范、长期决策和用户约束。
- 带日期的 handoff 保存当前目标、准确停止点、验证证据、失败和下一步。
- `STATE.json` 用 Git 状态和文件摘要绑定最新交接与长期记忆。
- `switch` 在当前 Agent 离开前原子化生成 checkpoint。
- `resume` 在新 Agent 修改代码前给出 `READY`、`STALE` 或 `INVALID`。
- `doctor` 检查稳定指针、摘要、适配器、占位符和疑似秘密。

## 为什么需要它

以前：

```text
Agent A 知道项目 -> 会话结束 -> Agent B 猜测 -> 用户重新解释
```

现在：

```text
Agent A -> 长期项目记忆 + 当前任务交接 + 可验证 checkpoint
Agent B -> resume -> 核对过期事实 -> 继续工作
```

用户只需要说：

```text
继续这个仓库。先读 AGENTS.md，然后运行 Repo Reentry resume。
```

## 项目记忆层

Repo Reentry 有意把长期知识和当前任务状态分开：

| 文件 | 作用 | 什么时候更新 |
|---|---|---|
| `docs/ai-handoffs/PROJECT_MEMORY.md` | 产品定位、架构、不变量、工作规范、长期决策、用户偏好 | 一个事实应跨多个任务继续使用时 |
| `docs/ai-handoffs/YYYY-MM-DD-topic.md` | 当前目标、已完成/部分完成、验证、失败、约束、下一步 | 当前任务推进时 |
| `docs/ai-handoffs/LATEST.md` | 始终指向一个当前交接文档 | 目标或工作所有权变化时 |
| `docs/ai-handoffs/STATE.json` | Git 状态、文件摘要、来源/目标 Agent、适配器 | 发布一次切换 checkpoint 时 |

这能避免一种常见问题：把永久架构规则和临时任务笔记混在一起，最后两者都不再可信。

## 支持的 Agent

只要 Agent 能读取仓库文件，就能使用这套事实源。Repo Reentry 可以安全维护这些入口，同时保留文件中不属于它的原有内容：

| Agent 生态 | 入口文件 |
|---|---|
| 通用 Agent / Codex 兼容 | `AGENTS.md` |
| Hermes Agent | `AGENTS.md` |
| Claude Code | `CLAUDE.md` |
| GitHub Copilot | `.github/copilot-instructions.md` |
| Cursor | `.cursor/rules/repo-reentry.mdc` |
| Windsurf | `.windsurf/rules/repo-reentry.md` |
| Cline | `.clinerules` |
| OpenCode | `.opencode/AGENTS.md` |
| 通用规则目录 | `.agents/rules/repo-reentry.md` |

默认 `auto` 模式始终维护 `AGENTS.md`，并只更新仓库中已经存在的其他 Agent 生态。需要时可以用 `all` 生成全部适配器。

## 安装

使用 Skills 安装器全局安装：

```bash
npx skills add zheyuanhu2-sketch/repo-reentry --skill repo-reentry -g
```

一次安装到所有受支持的 Agent：

```bash
npx skills add zheyuanhu2-sketch/repo-reentry --skill repo-reentry --agent '*' -g -y
```

也可以手动把 `repo-reentry/` 复制到 Agent 使用的 Skills 目录。Skill 遵循通用 `SKILL.md` 结构，只依赖 Python 3.10+ 标准库。

建议 Agent 使用自带启动器，不再自行猜测 Python 路径：

```powershell
# Windows：自动寻找真实 Python 3.10+，并排除 Microsoft Store 占位符
powershell -NoProfile -ExecutionPolicy Bypass -File repo-reentry/scripts/repo-reentry.ps1 inspect --root .
```

```bash
# macOS / Linux
sh repo-reentry/scripts/repo-reentry inspect --root .
```

## 快速使用

### 1. 让当前 Agent 准备交接

把这句话发给正在工作的 Codex、Claude Code、Hermes 或其他 Agent：

```text
使用 repo-reentry 为当前项目准备交接。更新 PROJECT_MEMORY.md 和当前 handoff，执行从当前 Agent 到 Claude Code 的 switch，再运行 resume 和 doctor 验证。完成后停止修改业务代码。
```

把 `Claude Code` 换成实际接管者。Skill 会创建或更新长期项目记忆、当前任务 handoff 和机器 checkpoint。

### 2. 让接管 Agent 打开同一个项目目录

下面是 **PowerShell 命令**，应输入终端，不要输入 Claude/Codex 的聊天框：

```powershell
Set-Location -LiteralPath "D:\你的\项目路径"
claude
```

如果 Claude 已经能在另一个目录正常启动，可以从该目录授权目标项目：

```powershell
Set-Location $HOME
claude --add-dir "D:\你的\项目路径"
```

### 3. 告诉新 Agent 接管

把这句话发给新 Agent：

```text
使用 repo-reentry 接管当前项目。先读取 AGENTS.md、docs/ai-handoffs/PROJECT_MEMORY.md 和 docs/ai-handoffs/LATEST.md，然后运行 resume 和 doctor。状态为 READY 后，先告诉我项目用途、已完成工作、当前停止点、下一步和验证命令；暂时不要修改代码，也不要扫描整个仓库。
```

成功时，新 Agent 应在不需要用户重新解释项目的情况下报告 `READY`，并准确复述项目与任务状态。

### 4. 完成后切回原 Agent

```text
更新项目记忆和当前 handoff，执行从 Claude Code 到 Codex 的 switch，验证 checkpoint 后停止修改代码。
```

### 对应的底层命令

Agent 通常会自动运行这些命令，用户不需要手动填写 handoff 文件名：

```bash
python repo-reentry/scripts/repo_reentry.py switch \
  --root . \
  --handoff docs/ai-handoffs/2026-07-18-auth-refactor.md \
  --source-agent "Claude Code" \
  --target-agent "Codex"
```

接手的 Agent 会运行：

```bash
python repo-reentry/scripts/repo_reentry.py resume --root .
```

状态含义：

- `READY`：handoff、项目记忆、适配器、摘要和当前仓库证据一致。
- `STALE`：保存的连续性文件有效，但分支、HEAD 或工作区已经变化，需要核对。
- `INVALID`：稳定指针、摘要、必需章节、适配器或安全检查失败。

`READY` 只代表仓库内 checkpoint 一致，不代表部署或外部系统一定是最新状态。

`resume` 和 `doctor` 会把业务代码变化与未提交的 Repo Reentry 连续性文件分开报告。因此，当原始 `git status` 只包含已知交接文件时，checkpoint 仍然可以是 `READY`。此时不要为了“清理 Git 状态”而重新运行 `switch` 或 `link`；只有在用户授权保存持久 checkpoint 时才提交这些文件。

状态为 `READY` 时，接管 Agent 会把项目记忆和当前 handoff 当作上下文索引，只读取下一步需要的文件。除非记录缺失、过期或互相矛盾，否则不应重新扫描整个仓库。

如果记忆需要跟随 push 或 fresh clone，请在 `switch` 后提交生成的连续性文件。只包含 Repo Reentry 已知连续性路径的后续提交仍会保持同一个 `READY` checkpoint；如果该提交同时包含业务代码，则会正确变成 `STALE`。

## 已验证的跨 Agent 测试

v0.2 在一个全新 Git 仓库中完成了真实的 **Hermes Agent → Codex → Hermes Agent** 往返测试。Hermes 完成并提交第一阶段功能，37 项测试通过；Codex 只读取仓库文件恢复上下文，完成第二阶段功能，测试增加到 44 项；Hermes 再次接手 Codex 的 checkpoint，`resume` 返回 `READY`，`doctor` 为 0 error / 0 warning，并独立重跑 44 项测试全部通过。只包含连续性文件的 checkpoint 提交也按设计保持 `READY`。

这证明了上述场景中的 Hermes/Codex 路径和仓库协议，不代表所有 Agent、模型服务商与项目形态都已经完成测试。

## 核心命令

```bash
python repo-reentry/scripts/repo_reentry.py inspect --root .
python repo-reentry/scripts/repo_reentry.py scaffold --root . --topic auth-refactor
python repo-reentry/scripts/repo_reentry.py refresh --root . --handoff <handoff>
python repo-reentry/scripts/repo_reentry.py verify --root . --handoff <handoff>
python repo-reentry/scripts/repo_reentry.py switch --root . --handoff <handoff> \
  --source-agent "Agent A" --target-agent "Agent B"
python repo-reentry/scripts/repo_reentry.py resume --root .
python repo-reentry/scripts/repo_reentry.py doctor --root .
python repo-reentry/scripts/repo_reentry.py link --root . --handoff <handoff>
```

公开仓库、受监管项目、安全项目或发布流程建议使用 `--strict`。

## 安全边界

- `inspect` 和 `resume` 只读
- 拒绝常见 Token、私钥、秘密赋值和带凭证连接 URL
- 不读取 `.env` 值和密钥文件内容
- 脏文件内容摘要会排除敏感路径
- 未完成的 handoff 或 project memory 占位符会导致验证失败
- 所有输出路径必须位于仓库内
- 只修改 Agent 指令文件中的受控标记块
- `switch` 在写入前预检，失败时回滚
- 不会自动提交、推送、部署或发送外部消息

正则检查只是安全网，不是绝对证明。提交前仍应检查最终 Git diff。

## 开发与验证

```bash
python -m py_compile repo-reentry/scripts/repo_reentry.py
python -m unittest discover -s tests -v
python /path/to/skill-creator/scripts/quick_validate.py repo-reentry
```

CI 会在 Windows 与 Linux 的 Python 3.10、3.12、3.13 上运行。

## 设计原则

- 与 Agent 产品无关的事实源
- 长期记忆与当前状态分离
- 证据优先于叙述
- 项目文件优先于聊天记忆
- 用精确状态词代替模糊的“完成”
- 对 Agent 入口做有限、可逆的修改
- 给用户短提示，给仓库完整上下文

## 许可证

MIT。欢迎贡献，请阅读 [CONTRIBUTING.md](CONTRIBUTING.md) 和 [SECURITY.md](SECURITY.md)。
