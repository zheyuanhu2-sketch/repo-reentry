---
name: repo-reentry
description: Create, verify, and publish durable, agent-neutral repository handoffs so work can continue across any AI coding agent or fresh session without the user repeating context. Use when the user wants to hand off a coding project, switch between Claude Code, Codex, Cursor, Copilot, Windsurf, Cline, OpenCode, or another agent, save progress into project files, resume after context loss, create an AI handoff or reactivation prompt, record completed work and test evidence, or connect agent instruction files to the latest continuation state.
---

# Repo Reentry

Save the state that exists in conversation into durable, repo-local files, then verify it against the repository. The next agent should be able to continue by reading the project instead of asking the user to retell the story. Keep the continuity contract agent-neutral; product-specific files are adapters, not the source of truth.

## Default Contract

- Write handoffs under `docs/ai-handoffs/`.
- Keep `docs/ai-handoffs/LATEST.md` as the stable entry point.
- Add or update a small managed continuity block in the universal `AGENTS.md`.
- Auto-update only the tool-specific entrypoints already used by the repository.
- Preserve existing instructions outside the managed block.
- Use repository-relative paths in handoffs.
- Record evidence, uncertainty, failures, and user constraints; never invent completion.
- Never include secret values, credentials, private keys, `.env` contents, or copied chat transcripts.

Read `references/handoff-contract.md` before composing or updating a handoff. Read `references/redaction-policy.md` when the repository contains credentials, customer data, private infrastructure, or other sensitive material.

## Workflow

### 1. Inspect repository facts

Run the bundled inspector from the repository root:

```bash
python <skill-root>/scripts/repo_reentry.py inspect --root .
```

If `python` is unavailable on Windows, use the actual installed Python executable. The inspector is read-only. It gathers Git state, recent commits, changed paths, stack signals, project instructions, likely verification commands, and environment-variable names from example env files only.

Also read the relevant project instructions and current work:

- `AGENTS.md`, `CLAUDE.md`, and equivalent repo rules
- existing `docs/ai-handoffs/LATEST.md`
- task/spec/roadmap files relevant to the active work
- changed files and test output from the current session

Treat the inspector as factual evidence, not a substitute for the conversation context available to the current agent.

### 2. Scaffold the handoff

Choose a short topic slug, then run:

```bash
python <skill-root>/scripts/repo_reentry.py scaffold \
  --root . \
  --topic <topic-slug> \
  --source-agent "<current agent>" \
  --target-agent "<next agent>"
```

This creates `docs/ai-handoffs/YYYY-MM-DD-<topic-slug>.md` without publishing it as latest.

If a current handoff already covers the same objective, update that file instead of creating competing handoffs. Do not overwrite a handoff unless it is clearly the same continuity thread.

### 3. Replace every placeholder with evidence

Complete all required sections:

- current objective and concrete stopping point
- completed work, separated from partial work
- decisions and their reasons
- files changed or investigated
- commands/tests run with exact outcomes
- known failures, warnings, and stale assumptions
- constraints, user preferences, and do-not-touch areas
- open decisions that require judgment
- next 3-7 concrete steps
- a copy-paste reactivation prompt

Use `git diff --stat`, `git status --short`, relevant diffs, test logs, and task artifacts to verify claims. If a fact comes only from conversation, label it `Conversation context`. If a fact is inferred, label it `Inference`.

Do not paste large diffs or full logs. Summarize them and name the command or file that proves the claim.

### 4. Verify the handoff

Refresh the evidence metadata after completing the handoff body:

```bash
python <skill-root>/scripts/repo_reentry.py refresh \
  --root . \
  --handoff docs/ai-handoffs/YYYY-MM-DD-<topic-slug>.md
```

Then run:

```bash
python <skill-root>/scripts/repo_reentry.py verify \
  --root . \
  --handoff docs/ai-handoffs/YYYY-MM-DD-<topic-slug>.md
```

Fix every error. Review warnings about stale Git state, absolute local paths, missing evidence, or possible secrets. Use `--strict` before publishing a public repository or when the handoff is part of a release process.

### 5. Publish the stable entry points

After verification succeeds:

```bash
python <skill-root>/scripts/repo_reentry.py link \
  --root . \
  --handoff docs/ai-handoffs/YYYY-MM-DD-<topic-slug>.md
```

This:

- writes `docs/ai-handoffs/LATEST.md`
- adds or updates a bounded Repo Reentry block in `AGENTS.md`
- auto-detects and updates existing Claude Code, Copilot, Cursor, Windsurf, Cline, OpenCode, and generic agent-rule entrypoints
- leaves all unrelated project instructions intact

Use `--entrypoints all` only when the user wants every supported adapter scaffolded. Use an explicit comma-separated list such as `agents,cursor,claude` when the repository has a defined agent set.

Run `git diff --check` and inspect the final diff. Do not commit or push unless the user asked for that.

### 6. Hand off to the next agent

The user should only need a short instruction such as:

```text
Continue this repository. Read AGENTS.md and docs/ai-handoffs/LATEST.md first.
```

The receiving agent must verify that the handoff still matches the current branch, HEAD, working tree, and project instructions before changing files.

## Receiving a Handoff

When starting work from Repo Reentry:

1. Read the repository's agent instructions, starting with `AGENTS.md`.
2. Read `docs/ai-handoffs/LATEST.md` and the linked handoff.
3. Run the inspector again.
4. Compare branch, HEAD, dirty paths, and verification commands with the handoff.
5. Mark stale statements explicitly.
6. Continue from the listed next steps only after confirming they still apply.

Never assume a handoff is current merely because it is named `LATEST.md`.

## Update Rules

- Update the same handoff while the objective remains the same.
- Create a new dated handoff when the objective, branch, release, or ownership changes materially.
- Preserve prior dated handoffs as history.
- Keep `LATEST.md` small; it should point to one dated handoff, not duplicate the full document.
- If both Claude Code and Codex are working concurrently, record branch/worktree ownership and do not claim uncommitted changes made by another agent.

## Quality Bar

A handoff is ready only when:

- another agent can identify the exact current objective
- completed, partial, and unstarted work are distinguishable
- important files and commands are named
- tests have exact pass/fail outcomes
- known failures and open decisions are visible
- the next steps are executable
- user constraints and protected areas are preserved
- the document contains no placeholders or secret values
- the Git metadata is recent enough to trust, or staleness is clearly disclosed

## Anti-Patterns

Avoid:

- generic summaries such as "continue implementation"
- claiming tests passed without the command and result
- copying the entire chat into the repository
- recording secret values because they appeared in terminal output
- replacing existing agent instruction files
- silently changing architecture or scope during handoff
- listing dozens of speculative next steps
- treating uncommitted work as durable without naming its dirty files
- publishing `LATEST.md` before verification succeeds
