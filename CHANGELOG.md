# Changelog

## v0.2.1 - 2026-07-19

- separate project working-tree evidence from uncommitted continuity artifacts in `inspect`, `resume`, and `doctor`
- explain that continuity-only dirty paths can coexist with `READY`
- tell receiving agents not to rerun `switch` or `link` merely to clean raw Git status

## v0.2.0 - 2026-07-18

- add durable `PROJECT_MEMORY.md` separate from active task handoffs
- add machine-readable `STATE.json` with Git, handoff, memory, and adapter digests
- add atomic `switch` command with preflight and rollback
- add read-only `resume` status: `READY`, `STALE`, or `INVALID`
- add `doctor` audit for stable pointers, digests, adapters, placeholders, and likely secrets
- migrate v1 handoffs to v2 during refresh while retaining legacy verification support
- fix porcelain Git status parsing for modified tracked files
- add Windows and POSIX launchers so agents do not have to discover Python paths
- repair Chinese README encoding and document the cross-agent memory model
- keep `READY` after a Git commit that contains only Repo Reentry continuity files
- verify a real Hermes Agent -> Codex -> Hermes Agent round trip with `READY`, a clean `doctor`, and 44 passing project tests

## v0.1.1 - 2026-07-16

- detect content changes within the same dirty or untracked path
- hash full dirty files up to 5 MB and sample larger files
- exclude sensitive env/key contents while retaining metadata-based staleness detection

## v0.1.0 - 2026-07-16

Initial public release.

- agent-neutral repository handoff contract
- Git, project-manifest, instruction, and verification-command inspection
- dated handoff scaffolding and metadata refresh
- placeholder, stale-state, secret, connection-string, and absolute-path checks
- stable `docs/ai-handoffs/LATEST.md` entrypoint
- automatic adapters for AGENTS.md, Claude Code, Copilot, Cursor, Windsurf, Cline, OpenCode, and generic agent rules
- marker-preserving, transactional adapter updates
- Windows and Linux CI across Python 3.10, 3.12, and 3.13
