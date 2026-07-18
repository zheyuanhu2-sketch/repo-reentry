---
repo_reentry_version: 2
created_at: "{{created_at}}"
updated_at: "{{updated_at}}"
source_agent: "{{source_agent}}"
target_agent: "{{target_agent}}"
repo_root: "."
git_branch: "{{git_branch}}"
git_head: "{{git_head}}"
working_tree: "{{working_tree}}"
snapshot_sha256: "{{snapshot_sha256}}"
project_memory: "{{project_memory}}"
---

# AI handoff: {{topic_title}}

## Start here

<!-- REPO_REENTRY_FILL: Name the instructions, spec, and setup the next agent must read or run. -->

## Current objective

<!-- REPO_REENTRY_FILL: State the user-visible goal, exact stopping point, and done criteria. -->

## Completed

<!-- REPO_REENTRY_FILL: List verified completed work only. -->

## Partial or uncommitted work

{{dirty_files}}

<!-- REPO_REENTRY_FILL: Explain unfinished, uncommitted, unpushed, undeployed, or unverified work. -->

## Decisions and reasons

<!-- REPO_REENTRY_FILL: Record durable choices, rejected alternatives, and explicit user decisions. -->

## Files changed or investigated

<!-- REPO_REENTRY_FILL: Use repository-relative paths and explain why each matters. -->

## Verification evidence

Suggested commands from repository signals:

{{verification_commands}}

<!-- REPO_REENTRY_FILL: Replace suggestions with exact commands and pass/fail/not-run outcomes. -->

## Known failures and warnings

<!-- REPO_REENTRY_FILL: Record reproducible errors, missing setup, stale assumptions, and workarounds. -->

## Constraints and do-not-touch areas

Detected project instruction files:

{{instruction_files}}

<!-- REPO_REENTRY_FILL: Capture architecture boundaries, user preferences, security rules, and non-goals. -->

## Open decisions

<!-- REPO_REENTRY_FILL: List decisions the next agent must not guess. Write "None known" if verified. -->

## Next steps

<!-- REPO_REENTRY_FILL: Give 3-7 ordered actions tied to files, commands, or observable results. -->

## Reactivation prompt

```text
Continue this repository from Repo Reentry. Read the repository's agent instructions, then docs/ai-handoffs/PROJECT_MEMORY.md, docs/ai-handoffs/LATEST.md, and the linked dated handoff. Run Repo Reentry resume, reconcile any stale state against the repository, preserve documented constraints, and continue from the ordered next steps without relying on the previous chat.
```
