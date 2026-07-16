# Security Policy

Repo Reentry creates files that may later be committed to public repositories. Secret handling is therefore part of its core contract.

## Reporting a vulnerability

Open a private GitHub Security Advisory for:

- secret values entering generated handoffs
- repository-root path escapes
- destructive or unexpected file writes
- managed marker corruption
- unsafe instruction-file replacement

Do not include real credentials in a report. Use synthetic examples.

## Supported versions

Security fixes target the latest release.

## Boundaries

Repo Reentry:

- reads repository and Git metadata
- reads safe project manifests
- extracts names only from example environment files
- writes handoffs and bounded instruction adapters

It does not intentionally read real `.env` values, credential stores, private keys, cookies, or Git object contents. It does not commit, push, deploy, release, or send messages automatically.
