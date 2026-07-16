# Contributing

Repo Reentry should remain agent-neutral, evidence-backed, safe by default, and easy to install.

## Good contributions

- support for another agent instruction entrypoint
- stronger secret or portability checks with low false-positive rates
- cross-platform fixes
- reproducible handoff fixtures
- clearer state verification
- documentation improvements backed by a real use case

## Development

Run:

```bash
python -m unittest discover -s tests -v
python -m py_compile repo-reentry/scripts/repo_reentry.py
```

Keep the Skill body concise. Put detailed contracts in `references/` and deterministic behavior in `scripts/`.

## Pull requests

Include:

- the user problem
- the before/after behavior
- tests covering the change
- any new files written into target repositories
- security and compatibility implications

Do not add automatic commit, push, deployment, release, messaging, or credential access.
