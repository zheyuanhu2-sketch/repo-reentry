<p align="center">
  <img src="assets/repo-reentry-cover.svg" alt="Repo Reentry" width="100%" />
</p>

<p align="center">
  <strong>Stop re-explaining your repository to every AI coding agent.</strong>
</p>

<p align="center">
  <a href="https://github.com/zheyuanhu2-sketch/repo-reentry/actions/workflows/ci.yml"><img src="https://github.com/zheyuanhu2-sketch/repo-reentry/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="https://github.com/zheyuanhu2-sketch/repo-reentry/releases"><img src="https://img.shields.io/github/v/release/zheyuanhu2-sketch/repo-reentry" alt="Release" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/zheyuanhu2-sketch/repo-reentry" alt="MIT License" /></a>
</p>

<p align="center">
  <a href="README.zh-CN.md">中文</a> ·
  <a href="#install">Install</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#safety">Safety</a>
</p>

# Repo Reentry

Repo Reentry is an agent-neutral Skill that writes the state of ongoing work into the repository itself. A task can move from Claude Code to Codex, Cursor, Copilot, Windsurf, Cline, OpenCode, or a fresh session without making the user repeat the context.

It records:

- the current objective and exact stopping point
- verified completed work versus partial work
- decisions and reasons
- changed or investigated files
- exact test commands and outcomes
- known failures and warnings
- user constraints and do-not-touch areas
- open decisions
- the next 3-7 concrete steps
- a copy-paste reactivation prompt

The stable source of truth is always:

```text
docs/ai-handoffs/LATEST.md
```

Tool-specific instruction files are small adapters, never the source of truth.

## Why this is useful

Without Repo Reentry:

```text
User -> explains the whole project again -> next agent guesses what is stale
```

With Repo Reentry:

```text
Agent A -> writes verified state into the repo
        -> updates LATEST.md and detected agent entrypoints
Agent B -> reads the repo, checks Git state, continues
```

The user only needs to say:

```text
Continue this repository. Read AGENTS.md and docs/ai-handoffs/LATEST.md first.
```

### What gets preserved

```markdown
## Current objective
Finish OAuth callback hardening without changing the connector abstraction.

## Completed
- Verified PKCE and signed-state checks in `app/api/auth/callback/route.ts`.
- Added regression coverage in `tests/oauth-callback.test.ts`.

## Verification evidence
- Passed: `pnpm lint`
- Passed: `pnpm test -- oauth-callback`
- Not run: production deployment smoke test

## Next steps
1. Run the production build.
2. Verify the callback against the staging origin.
3. Commit only after both checks pass.
```

The next agent receives facts, evidence, and limits instead of a vague "continue the auth work."

## Supported agents

The handoff contract works with any agent that can read project files.

Repo Reentry can automatically adapt existing entrypoints for:

| Agent ecosystem | Entrypoint |
|---|---|
| Agent-neutral / Codex-compatible | `AGENTS.md` |
| Claude Code | `CLAUDE.md` |
| GitHub Copilot | `.github/copilot-instructions.md` |
| Cursor | `.cursor/rules/repo-reentry.mdc` |
| Windsurf | `.windsurf/rules/repo-reentry.md` |
| Cline | `.clinerules` |
| OpenCode | `.opencode/AGENTS.md` |
| Generic agent rules | `.agents/rules/repo-reentry.md` |

Default `auto` mode always maintains `AGENTS.md` and only updates other adapters already detected in the repository. `all` mode can scaffold every supported adapter.

## Install

### With the Skills installer

```bash
npx skills add zheyuanhu2-sketch/repo-reentry --skill repo-reentry -g
```

Install it for every supported agent:

```bash
npx skills add zheyuanhu2-sketch/repo-reentry --skill repo-reentry --agent '*' -g -y
```

### Manual

Copy `repo-reentry/` into the Skills directory used by your agent:

```text
~/.codex/skills/repo-reentry
```

The folder follows the portable `SKILL.md` convention and uses only the Python 3.10+ standard library. On Windows systems where `python` is a Microsoft Store placeholder, invoke the actual installed Python executable or use `py -3`.

## Quick start

At the end of a substantial session:

```text
Use $repo-reentry to save the current project state so any other agent can continue without me repeating context.
```

The Skill will:

1. inspect repository and Git facts
2. scaffold a dated handoff
3. fill it from conversation plus repository evidence
4. reject placeholders and likely secrets
5. verify Git metadata and required sections
6. publish `LATEST.md`
7. update universal and detected agent entrypoints

To resume elsewhere:

```text
Continue this repository. Read the project agent instructions and docs/ai-handoffs/LATEST.md, verify stale facts, then continue from the next steps.
```

## How it works

```mermaid
flowchart LR
    A["Current agent<br/>conversation context"] --> B["Inspect repository<br/>Git, files, commands"]
    B --> C["Dated handoff<br/>docs/ai-handoffs/YYYY-MM-DD-topic.md"]
    C --> D["Verify<br/>evidence, placeholders, secrets, staleness"]
    D --> E["LATEST.md<br/>stable source of truth"]
    E --> F["AGENTS.md + detected adapters"]
    F --> G["Any next agent<br/>verify, then continue"]
```

The bundled CLI has five commands:

```bash
python repo-reentry/scripts/repo_reentry.py inspect --root .

python repo-reentry/scripts/repo_reentry.py scaffold \
  --root . \
  --topic auth-refactor \
  --source-agent "Claude Code" \
  --target-agent "Any next agent"

python repo-reentry/scripts/repo_reentry.py refresh \
  --root . \
  --handoff docs/ai-handoffs/2026-07-16-auth-refactor.md

python repo-reentry/scripts/repo_reentry.py verify \
  --root . \
  --handoff docs/ai-handoffs/2026-07-16-auth-refactor.md

python repo-reentry/scripts/repo_reentry.py link \
  --root . \
  --handoff docs/ai-handoffs/2026-07-16-auth-refactor.md
```

Use `--strict` for public, regulated, security-sensitive, or release handoffs.

## What the inspector reads

- Git metadata, changed paths, and recent commits
- tracked and untracked file names
- common project manifests
- project instruction and documentation file names
- environment-variable names from `.env.example`-style files

It does not read `.env` values, private keys, credential stores, dependency caches, or Git object contents.

## Safety

- inspection is read-only
- handoffs use repository-relative paths
- common token and private-key formats are rejected
- unresolved placeholders fail verification
- existing instruction files are preserved outside bounded marker blocks
- `LATEST.md` is not published until verification succeeds
- no commit, push, deployment, or external message is performed automatically

Pattern checks are a safety net, not proof. Always review the final Git diff before committing.

## Repository structure

```text
repo-reentry/
├── SKILL.md
├── agents/openai.yaml
├── assets/handoff-template.md
├── references/
│   ├── handoff-contract.md
│   └── redaction-policy.md
└── scripts/repo_reentry.py
```

## Development

Run the standard-library test suite:

```bash
python -m unittest discover -s tests -v
```

Validate the Skill metadata with the official Skill Creator validator:

```bash
python /path/to/skill-creator/scripts/quick_validate.py repo-reentry
```

## Design principles

- agent-neutral source of truth
- evidence before narrative
- project files before chat memory
- precise state words: implemented, verified, committed, pushed, deployed, released
- safe, bounded changes to agent instruction files
- short reactivation prompt, rich durable handoff

## License

MIT

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).
