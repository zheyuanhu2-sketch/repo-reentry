<p align="center">
  <img src="assets/repo-reentry-cover.svg" alt="Repo Reentry" width="100%" />
</p>

<p align="center">
  <strong>Switch AI coding agents without losing the project's memory.</strong>
</p>

<p align="center">
  <a href="https://github.com/zheyuanhu2-sketch/repo-reentry/actions/workflows/ci.yml"><img src="https://github.com/zheyuanhu2-sketch/repo-reentry/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="https://github.com/zheyuanhu2-sketch/repo-reentry/releases"><img src="https://img.shields.io/github/v/release/zheyuanhu2-sketch/repo-reentry" alt="Release" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/zheyuanhu2-sketch/repo-reentry" alt="MIT License" /></a>
</p>

<p align="center">
  <a href="README.zh-CN.md">中文</a> ·
  <a href="#install">Install</a> ·
  <a href="#the-memory-layer">Memory layer</a> ·
  <a href="#safety">Safety</a> ·
  <a href="https://github.com/zheyuanhu2-sketch/repo-reentry/releases/download/v0.2.0/repo-reentry-v0.2.0-zh-douyin.mp4">Watch the 30-second Chinese vertical demo</a>
</p>

# Repo Reentry

Repo Reentry is an agent-neutral Skill that moves project context out of one model's chat window and into verified repository files. Work can move between Claude Code, Codex, Hermes Agent, Cursor, Copilot, Windsurf, Cline, OpenCode, another agent, or a fresh session without making the user narrate the project again.

Version 0.2 adds a durable project-memory layer and atomic agent switching:

- `PROJECT_MEMORY.md` preserves architecture, conventions, durable decisions, and user constraints across tasks.
- dated handoffs preserve the active objective, exact stopping point, evidence, failures, and next steps.
- `STATE.json` binds the latest handoff and project memory to Git state and file digests.
- `switch` checkpoints the current agent atomically.
- `resume` reports `READY`, `STALE`, or `INVALID` before the next agent edits.
- `doctor` audits pointers, digests, adapters, placeholders, and likely secrets.

## Why this exists

Without Repo Reentry:

```text
Agent A knows the project -> chat ends -> Agent B guesses -> user explains it again
```

With Repo Reentry:

```text
Agent A -> durable project memory + active handoff + verified checkpoint
Agent B -> resume -> reconcile stale facts -> continue
```

The user only needs to say:

```text
Continue this repository. Read AGENTS.md, then run Repo Reentry resume.
```

## The memory layer

Repo Reentry deliberately separates long-lived knowledge from active task state:

| File | Purpose | Changes when |
|---|---|---|
| `docs/ai-handoffs/PROJECT_MEMORY.md` | Product identity, architecture, invariants, conventions, durable decisions, user preferences | A fact should survive multiple tasks |
| `docs/ai-handoffs/YYYY-MM-DD-topic.md` | Current objective, completed/partial work, evidence, failures, constraints, next steps | The active task moves |
| `docs/ai-handoffs/LATEST.md` | Stable pointer to one active handoff | Ownership or active objective changes |
| `docs/ai-handoffs/STATE.json` | Machine-readable Git state, file digests, source/target agent, adapters | A switch checkpoint is published |

This prevents a common failure mode: mixing permanent architecture rules with temporary task notes until neither can be trusted.

## Supported agents

The source of truth works with any agent that can read repository files. Repo Reentry can maintain these entrypoints without replacing unrelated instructions:

| Agent ecosystem | Entrypoint |
|---|---|
| Agent-neutral / Codex-compatible | `AGENTS.md` |
| Hermes Agent | `AGENTS.md` |
| Claude Code | `CLAUDE.md` |
| GitHub Copilot | `.github/copilot-instructions.md` |
| Cursor | `.cursor/rules/repo-reentry.mdc` |
| Windsurf | `.windsurf/rules/repo-reentry.md` |
| Cline | `.clinerules` |
| OpenCode | `.opencode/AGENTS.md` |
| Generic agent rules | `.agents/rules/repo-reentry.md` |

Default `auto` mode always maintains `AGENTS.md` and updates only already-detected ecosystems. `all` can scaffold every supported adapter.

## Install

Install globally with the Skills installer:

```bash
npx skills add zheyuanhu2-sketch/repo-reentry --skill repo-reentry -g
```

Install it for every supported agent:

```bash
npx skills add zheyuanhu2-sketch/repo-reentry --skill repo-reentry --agent '*' -g -y
```

Manual installation also works: copy `repo-reentry/` into the Skills directory used by the agent. The Skill follows the portable `SKILL.md` convention and uses only the Python 3.10+ standard library.

Agents should use the bundled launchers instead of guessing a Python path:

```powershell
# Windows: finds a real Python 3.10+ and rejects the Store placeholder
powershell -NoProfile -ExecutionPolicy Bypass -File repo-reentry/scripts/repo-reentry.ps1 inspect --root .
```

```bash
# macOS / Linux
sh repo-reentry/scripts/repo-reentry inspect --root .
```

## Quick start

### 1. Ask the current agent to prepare the handoff

```text
Use repo-reentry to prepare this project for handoff. Update PROJECT_MEMORY.md and the active handoff, switch from the current agent to Claude Code, then run resume and doctor. Stop changing product code when the checkpoint is ready.
```

Replace `Claude Code` with the actual receiving agent.

### 2. Open the same project directory in the receiving agent

Run these commands in **PowerShell**, not inside an AI chat box:

```powershell
Set-Location -LiteralPath "D:\path\to\your-project"
claude
```

If Claude already starts successfully from another directory, grant it access to the project from there:

```powershell
Set-Location $HOME
claude --add-dir "D:\path\to\your-project"
```

### 3. Tell the new agent to take over

```text
Use repo-reentry to take over this project. Read AGENTS.md, docs/ai-handoffs/PROJECT_MEMORY.md, and docs/ai-handoffs/LATEST.md, then run resume and doctor. When status is READY, report the project's purpose, completed work, stopping point, next step, and verification command before changing code. Do not scan the whole repository.
```

A successful receiving agent reports `READY` and reconstructs the project and task state without asking the user to explain them again.

### 4. Switch back later

```text
Update project memory and the active handoff, switch from Claude Code to Codex, verify the checkpoint, and stop changing code.
```

### Underlying commands

Agents normally run these commands themselves; users do not need to supply a handoff filename:

```bash
python repo-reentry/scripts/repo_reentry.py switch \
  --root . \
  --handoff docs/ai-handoffs/2026-07-18-auth-refactor.md \
  --source-agent "Claude Code" \
  --target-agent "Codex"
```

The receiving agent runs:

```bash
python repo-reentry/scripts/repo_reentry.py resume --root .
```

Status meanings:

- `READY`: handoff, memory, adapters, digests, and current repository evidence agree.
- `STALE`: saved continuity files are valid, but branch, HEAD, or working-tree evidence moved.
- `INVALID`: a pointer, digest, required section, adapter, or safety check failed.

`READY` is an internal consistency result, not proof that deployments or external systems are current.

`resume` and `doctor` report project changes separately from uncommitted Repo Reentry artifacts. A `READY` checkpoint may therefore coexist with a dirty raw `git status` when every changed path is a known continuity file. In that case, do not rerun `switch` or `link`; commit the continuity files only when a durable checkpoint has been authorized.

On `READY`, the receiving agent uses project memory and the active handoff as an index, then reads only files required by the next step. It should not rescan the entire repository unless recorded context is missing, stale, or contradictory.

To carry memory through a push or fresh clone, commit the generated continuity files after `switch`. Repo Reentry recognizes a descendant commit containing only known continuity paths as the same `READY` checkpoint; a commit that also changes product code correctly becomes `STALE`.

## Verified cross-agent test

Version 0.2 was exercised in a fresh Git repository through a real **Hermes Agent → Codex → Hermes Agent** handoff. Hermes implemented and committed the first feature with 37 passing tests; Codex resumed only from repository files, added a second feature, and left 44 passing tests. Hermes then resumed the Codex checkpoint, received `READY`, passed `doctor` with zero errors and warnings, and independently reran all 44 tests. A continuity-only checkpoint commit also remained `READY` as designed.

This proves the tested Hermes/Codex path and the repository protocol under that scenario. It is not a claim that every agent, model provider, or project shape has been tested.

## Command surface

```bash
# Read-only repository facts
python repo-reentry/scripts/repo_reentry.py inspect --root .

# Create active handoff and first project-memory scaffold
python repo-reentry/scripts/repo_reentry.py scaffold --root . --topic auth-refactor

# Refresh Git and snapshot metadata; migrates v1 handoffs to v2
python repo-reentry/scripts/repo_reentry.py refresh --root . --handoff <handoff>

# Validate content, staleness, paths, placeholders, and likely secrets
python repo-reentry/scripts/repo_reentry.py verify --root . --handoff <handoff>

# Atomically checkpoint an agent switch
python repo-reentry/scripts/repo_reentry.py switch --root . --handoff <handoff> \
  --source-agent "Agent A" --target-agent "Agent B"

# Validate and summarize the saved checkpoint
python repo-reentry/scripts/repo_reentry.py resume --root .

# Audit every continuity artifact
python repo-reentry/scripts/repo_reentry.py doctor --root .

# Low-level pointer republish when metadata is already current
python repo-reentry/scripts/repo_reentry.py link --root . --handoff <handoff>
```

Use `--strict` for public, regulated, security-sensitive, or release handoffs.

## Safety

- inspection and resume are read-only
- common token, private-key, credential assignment, and credentialed URL patterns are rejected
- `.env` values and key files are not read
- dirty-file content hashing excludes sensitive paths
- unresolved handoff or memory placeholders fail verification
- paths must remain inside the repository
- existing agent instructions are preserved outside bounded marker blocks
- switch writes are preflighted, atomic, and rolled back on failure
- no commit, push, deployment, or external message happens automatically

Pattern checks are a safety net, not proof. Inspect the final Git diff before committing.

## Repository structure

```text
repo-reentry/
├── SKILL.md
├── agents/openai.yaml
├── assets/
│   ├── handoff-template.md
│   └── project-memory-template.md
├── references/
│   ├── handoff-contract.md
│   ├── memory-contract.md
│   └── redaction-policy.md
└── scripts/
    ├── repo_reentry.py
    ├── repo-reentry.ps1
    └── repo-reentry
```

## Development

```bash
python -m py_compile repo-reentry/scripts/repo_reentry.py
python -m unittest discover -s tests -v
python /path/to/skill-creator/scripts/quick_validate.py repo-reentry
```

CI runs on Windows and Linux across Python 3.10, 3.12, and 3.13.

## Design principles

- agent-neutral source of truth
- durable memory separate from active state
- evidence before narrative
- project files before chat memory
- precise status words instead of vague “done” claims
- bounded, reversible changes to agent entrypoints
- short reactivation instruction, rich repository context

## License

MIT. Contributions are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).
