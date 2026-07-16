# Redaction Policy

Repo Reentry documents are intended to live in project files and may later be committed. Treat them as potentially public unless the user states otherwise.

## Never include

- API keys, access tokens, passwords, cookies, session IDs, private keys, seed phrases, certificates, or connection strings
- `.env` contents or values copied from secret managers
- private customer data, personal data, proprietary datasets, or raw production records
- full terminal logs that may contain credentials or private paths
- copied chat transcripts

## Safe substitutions

- Record environment-variable names only: `DATABASE_URL`, not its value.
- Record secret locations generically: “configured in the deployment secret store.”
- Record account identifiers only when necessary and already public.
- Replace private absolute paths with repository-relative paths.
- Summarize private errors while keeping the non-sensitive error class and command.

## Inspector behavior

The bundled inspector may read:

- Git metadata
- tracked/untracked file names
- project manifests such as `package.json` and `pyproject.toml`
- instruction and documentation file names
- example environment files, but only to extract variable names

It must not read:

- `.env` or `.env.*` files other than explicit example/template variants
- key/certificate files
- credential stores
- `.git` object contents
- dependency caches, build outputs, or large generated artifacts

## Verification patterns

The verifier rejects common:

- GitHub, OpenAI, Slack, Stripe, AWS, and generic bearer-token formats
- private-key blocks
- assignments that resemble `password=...`, `secret: ...`, or `token=...`

Pattern checks are a safety net, not proof. Manually review handoffs before committing them.

## Sensitive repositories

For regulated, customer, production-infrastructure, security, or incident-response repositories:

1. Keep the handoff minimal.
2. Prefer references to approved internal documents instead of duplicating content.
3. Use role names instead of personal details when possible.
4. Run verification with `--strict`.
5. Review the Git diff before commit or push.
