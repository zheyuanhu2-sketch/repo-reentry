# Project Memory Contract

Use this contract when creating or updating `docs/ai-handoffs/PROJECT_MEMORY.md`.

## Durable versus active state

Write a fact to project memory only when a different agent is likely to need it across multiple tasks. Put the current objective, progress, failures, dirty files, and next actions in the dated handoff.

Examples of durable memory:

- product purpose and user-visible promise
- architecture boundaries and protected interfaces
- repository-specific commands and contribution conventions
- explicit long-lived user preferences and non-goals
- settled decisions with reasons
- safe environment setup and variable names
- project-specific vocabulary

Examples of active state:

- “finish the OAuth callback today”
- a failing test from the current branch
- uncommitted files
- the next three implementation steps
- a temporary workaround

## Evidence and maintenance

- Prefer repository evidence over conversation recollection.
- Label user-provided facts as `Conversation context` until encoded elsewhere.
- Date decisions when later reversal or migration is plausible.
- Remove or amend invalidated facts instead of accumulating contradictions.
- Keep repository-relative paths and command names.
- Write `None known` when a required section has no established facts.

## Safety boundary

Never store secret values, private keys, access tokens, customer data, copied chat transcripts, or credentialed URLs. Record environment-variable names and secret-provider locations only. Avoid personal absolute paths; describe portable setup instead.

## Switch integrity

The `switch` command records SHA-256 digests for project memory and the active handoff in `STATE.json`. A receiving agent must run `resume` before editing:

- `READY` means saved files and repository evidence match the checkpoint.
- `STALE` means the saved files are internally valid but repository state has moved.
- `INVALID` means a stable pointer, digest, adapter, required section, or safety check failed.

Never treat `READY` as proof that external systems, deployments, or unrecorded facts are current.

For continuity across machines or fresh clones, commit the generated memory, handoff, state, and managed entrypoint changes after `switch`. Repo Reentry treats a descendant Git commit as the same checkpoint only when every changed path is a known continuity path. Any business-code change still produces `STALE` until a new checkpoint is published.
