# Changelog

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
