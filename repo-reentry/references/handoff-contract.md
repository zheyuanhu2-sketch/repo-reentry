# Handoff Contract

Use this contract when composing or reviewing a Repo Reentry document.

## Required frontmatter

```yaml
---
repo_reentry_version: 2
created_at: 2026-07-16T21:00:00+08:00
updated_at: 2026-07-16T21:00:00+08:00
source_agent: Any AI coding agent
target_agent: Any next AI coding agent
repo_root: .
git_branch: main
git_head: 0123456789ab
working_tree: dirty
snapshot_sha256: <sha256>
project_memory: docs/ai-handoffs/PROJECT_MEMORY.md
---
```

Keep `repo_root` and `project_memory` repository-relative. Update `updated_at`, Git metadata, and the snapshot hash whenever the handoff is materially revised. Keep long-lived facts in project memory and active task state in this handoff.

## Required sections

### Start here

State what the next agent must read or run before editing. Name relevant project instruction files, the active spec, and any required environment setup.

### Current objective

Describe the user-visible goal and the exact stopping point. Include what “done” means if it is known.

### Completed

List only verified completed work. Separate code changes, documentation, configuration, migration, deployment, and release state when those are distinct.

### Partial or uncommitted work

Describe work that exists but is not finished, not committed, not pushed, not deployed, or not verified. Name dirty files.

### Decisions and reasons

Record durable choices, alternatives rejected, and why. Preserve explicit user decisions.

### Files changed or investigated

Use repository-relative paths. For each important path, say whether it was changed, created, deleted, or only inspected, plus why it matters.

### Verification evidence

Record exact commands and outcomes. Distinguish:

- passed
- failed
- not run
- blocked
- stale result that should be rerun

Never compress code push, deployment, package/release publishing, and runtime health into one “published” status.

### Known failures and warnings

Include reproducible errors, flaky behavior, environmental assumptions, missing credentials, and temporary workarounds. Keep exact short error text when it is useful.

### Constraints and do-not-touch areas

Capture architecture boundaries, protected files, user preferences, security rules, phase boundaries, and scope exclusions.

### Open decisions

List choices that the next agent must not guess. State the available evidence and who must decide.

### Next steps

Give 3-7 ordered, concrete actions. Each step should name a file, command, or observable result.

### Reactivation prompt

Provide a short prompt the user can paste into another agent. It must tell the agent to read repo instructions and the handoff, inspect current state, verify stale facts, and then continue.

## Evidence labels

Use these labels when provenance is not obvious:

- `Repository evidence` — derived from files, Git state, or command output.
- `Conversation context` — stated by the user or established in the current session but not yet encoded elsewhere.
- `Inference` — a reasoned conclusion that must be verified.

## State vocabulary

Prefer precise state words:

- implemented
- verified
- committed
- pushed
- deployed
- released
- partial
- blocked
- not started

Do not use “done” when only one of these states is true.
