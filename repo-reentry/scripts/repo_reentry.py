#!/usr/bin/env python3
"""Create and verify durable, secret-safe AI repository handoffs."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Iterable


VERSION = 2
SUPPORTED_HANDOFF_VERSIONS = {1, 2}
MARKER_START = "<!-- repo-reentry:start -->"
MARKER_END = "<!-- repo-reentry:end -->"
FILL_MARKER = "REPO_REENTRY_FILL"
MEMORY_FILL_MARKER = "REPO_REENTRY_MEMORY_FILL"
HANDOFF_DIR = Path("docs") / "ai-handoffs"
LATEST_RELATIVE = HANDOFF_DIR / "LATEST.md"
MEMORY_RELATIVE = HANDOFF_DIR / "PROJECT_MEMORY.md"
STATE_RELATIVE = HANDOFF_DIR / "STATE.json"
REQUIRED_HEADINGS = [
    "## Start here",
    "## Current objective",
    "## Completed",
    "## Partial or uncommitted work",
    "## Decisions and reasons",
    "## Files changed or investigated",
    "## Verification evidence",
    "## Known failures and warnings",
    "## Constraints and do-not-touch areas",
    "## Open decisions",
    "## Next steps",
    "## Reactivation prompt",
]
MEMORY_HEADINGS = [
    "## Project identity",
    "## Architecture and invariants",
    "## Working conventions",
    "## User intent and preferences",
    "## Durable decisions",
    "## Environment and setup",
    "## Vocabulary",
]

SKIP_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".next",
    ".nuxt",
    ".turbo",
    ".venv",
    "venv",
    "node_modules",
    "dist",
    "build",
    "coverage",
    "target",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
}

INSTRUCTION_NAMES = {
    "AGENTS.md",
    "CLAUDE.md",
    "CONTRIBUTING.md",
    "CODE_OF_CONDUCT.md",
    "SECURITY.md",
}

DOC_PATTERNS = (
    "README",
    "ARCHITECTURE",
    "DESIGN",
    "SPEC",
    "ROADMAP",
    "TODO",
    "WORKLOG",
    "HANDOFF",
)

EXAMPLE_ENV_NAMES = {
    ".env.example",
    ".env.sample",
    ".env.template",
    "env.example",
    "env.sample",
    "env.template",
    "example.env",
}

LANGUAGE_BY_EXTENSION = {
    ".py": "Python",
    ".pyi": "Python",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".go": "Go",
    ".rs": "Rust",
    ".java": "Java",
    ".kt": "Kotlin",
    ".kts": "Kotlin",
    ".cs": "C#",
    ".cpp": "C++",
    ".cc": "C++",
    ".cxx": "C++",
    ".c": "C",
    ".h": "C/C++ Header",
    ".hpp": "C/C++ Header",
    ".rb": "Ruby",
    ".php": "PHP",
    ".swift": "Swift",
    ".scala": "Scala",
    ".sh": "Shell",
    ".ps1": "PowerShell",
    ".sql": "SQL",
    ".vue": "Vue",
    ".svelte": "Svelte",
    ".dart": "Dart",
    ".lua": "Lua",
}

SECRET_PATTERNS = {
    "private key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b"),
    "OpenAI-style key": re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    "AWS access key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "Slack token": re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    "Stripe live key": re.compile(r"\b(?:sk|rk)_live_[A-Za-z0-9]{16,}\b"),
    "Bearer token": re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/-]{20,}={0,2}\b"),
    "credentialed connection URL": re.compile(
        r"(?i)\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|rediss|amqp|amqps)"
        r"://[^/\s:@]+:[^@\s/]+@"
    ),
    "secret assignment": re.compile(
        r"""(?ix)
        \b(api[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret|
        password|passwd|secret|token)\b
        \s*[:=]\s*
        ["']?[A-Za-z0-9+/_=-]{16,}
        """
    ),
}

CONTINUITY_EXACT_PATHS = {
    "AGENTS.md",
    "CLAUDE.md",
    ".clinerules",
    ".github/copilot-instructions.md",
    ".cursor/rules/repo-reentry.mdc",
    ".windsurf/rules/repo-reentry.md",
    ".opencode/AGENTS.md",
    ".agents/rules/repo-reentry.md",
    LATEST_RELATIVE.as_posix(),
    MEMORY_RELATIVE.as_posix(),
    STATE_RELATIVE.as_posix(),
}


def eprint(message: str) -> None:
    print(message, file=sys.stderr)


def run_command(args: list[str], cwd: Path) -> tuple[int, str, str]:
    try:
        result = subprocess.run(
            args,
            cwd=str(cwd),
            text=True,
            encoding="utf-8",
            errors="replace",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        return (
            result.returncode,
            result.stdout.rstrip("\r\n"),
            result.stderr.rstrip("\r\n"),
        )
    except FileNotFoundError as exc:
        return 127, "", str(exc)


def ensure_within(root: Path, candidate: Path) -> Path:
    root_resolved = root.resolve()
    candidate_resolved = candidate.resolve()
    try:
        candidate_resolved.relative_to(root_resolved)
    except ValueError as exc:
        raise ValueError(f"Path escapes repository root: {candidate}") from exc
    return candidate_resolved


def normalize_root(raw_root: str) -> Path:
    root = Path(raw_root).expanduser().resolve()
    if not root.exists() or not root.is_dir():
        raise ValueError(f"Repository root does not exist: {root}")
    return root


def repo_relative(root: Path, path: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.repo-reentry.tmp")
    temporary.write_text(content, encoding="utf-8", newline="\n")
    os.replace(temporary, path)


def atomic_write_bytes(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.repo-reentry.tmp")
    temporary.write_bytes(content)
    os.replace(temporary, path)


def git_output(root: Path, *args: str) -> str:
    code, stdout, _ = run_command(["git", *args], root)
    return stdout if code == 0 else ""


def sanitize_remote_url(value: str) -> str:
    return re.sub(r"(?i)(https?://)[^/@\s]+@", r"\1", value)


def is_git_repo(root: Path) -> bool:
    code, stdout, _ = run_command(["git", "rev-parse", "--is-inside-work-tree"], root)
    return code == 0 and stdout.lower() == "true"


def list_repo_files(root: Path, git_repo: bool, max_files: int = 20000) -> list[str]:
    if git_repo:
        output = git_output(root, "ls-files", "-co", "--exclude-standard")
        if output:
            return sorted({line.replace("\\", "/") for line in output.splitlines() if line})[
                :max_files
            ]

    files: list[str] = []
    for current_root, dirnames, filenames in os.walk(root):
        dirnames[:] = [name for name in dirnames if name not in SKIP_DIRS]
        base = Path(current_root)
        for name in filenames:
            path = base / name
            try:
                relative = path.relative_to(root).as_posix()
            except ValueError:
                continue
            files.append(relative)
            if len(files) >= max_files:
                return sorted(files)
    return sorted(files)


def parse_git_status(root: Path) -> list[dict[str, str]]:
    output = git_output(root, "status", "--short", "--untracked-files=all")
    changes: list[dict[str, str]] = []
    for line in output.splitlines():
        if len(line) < 4:
            continue
        status = line[:2]
        path = line[3:].strip()
        if " -> " in path:
            path = path.split(" -> ", 1)[1].strip()
        changes.append({"status": status, "path": path.replace("\\", "/")})
    return changes


def is_continuity_path(relative: str) -> bool:
    normalized = relative.replace("\\", "/")
    return normalized.startswith("docs/ai-handoffs/") or normalized in CONTINUITY_EXACT_PATHS


def continuity_only_git_delta(root: Path, old_head: str, new_head: str) -> bool:
    if not old_head or old_head.startswith("(") or not new_head or new_head.startswith("("):
        return False
    ancestor_code, _, _ = run_command(
        ["git", "merge-base", "--is-ancestor", old_head, new_head], root
    )
    if ancestor_code != 0:
        return False
    code, output, _ = run_command(
        ["git", "diff", "--name-only", f"{old_head}..{new_head}"], root
    )
    if code != 0:
        return False
    paths = [line.strip().replace("\\", "/") for line in output.splitlines() if line.strip()]
    return bool(paths) and all(is_continuity_path(path) for path in paths)


def is_sensitive_content_path(relative: str) -> bool:
    path = Path(relative)
    lower_name = path.name.lower()
    if lower_name == ".env":
        return True
    if lower_name.startswith(".env.") and not is_example_env_name(lower_name):
        return True
    return path.suffix.lower() in {".key", ".pem", ".p12", ".pfx", ".jks", ".keystore"}


def hash_dirty_path(root: Path, change: dict[str, str]) -> dict[str, Any]:
    relative = change["path"]
    path = root / relative
    evidence: dict[str, Any] = {
        "status": change["status"],
        "path": relative,
    }
    if not path.exists():
        evidence["kind"] = "missing"
        evidence["sha256"] = hashlib.sha256(b"<missing>").hexdigest()
        return evidence
    if path.is_symlink():
        target = os.readlink(path)
        evidence["kind"] = "symlink"
        evidence["sha256"] = hashlib.sha256(target.encode("utf-8", errors="replace")).hexdigest()
        return evidence
    if not path.is_file():
        evidence["kind"] = "non-file"
        evidence["sha256"] = hashlib.sha256(str(path.stat().st_mtime_ns).encode()).hexdigest()
        return evidence

    stat = path.stat()
    evidence["kind"] = "file"
    evidence["size"] = stat.st_size
    if is_sensitive_content_path(relative):
        metadata = f"sensitive:{stat.st_size}:{stat.st_mtime_ns}".encode()
        evidence["content"] = "excluded-sensitive"
        evidence["sha256"] = hashlib.sha256(metadata).hexdigest()
        return evidence

    digest = hashlib.sha256()
    max_full_hash = 5 * 1024 * 1024
    with path.open("rb") as stream:
        if stat.st_size <= max_full_hash:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
            evidence["content"] = "full"
        else:
            first = stream.read(64 * 1024)
            stream.seek(max(0, stat.st_size - 64 * 1024))
            last = stream.read(64 * 1024)
            digest.update(str(stat.st_size).encode())
            digest.update(first)
            digest.update(last)
            evidence["content"] = "sampled"
    evidence["sha256"] = digest.hexdigest()
    return evidence


def recent_commits(root: Path, limit: int) -> list[dict[str, str]]:
    output = git_output(
        root,
        "log",
        f"-n{limit}",
        "--date=iso-strict",
        "--pretty=format:%h%x09%ad%x09%s",
    )
    commits: list[dict[str, str]] = []
    for line in output.splitlines():
        parts = line.split("\t", 2)
        if len(parts) == 3:
            commits.append({"sha": parts[0], "date": parts[1], "subject": parts[2]})
    return commits


def read_json_file(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {}


def is_example_env_name(name: str) -> bool:
    lower = name.lower()
    if lower in EXAMPLE_ENV_NAMES:
        return True
    suffixes = (".example", ".sample", ".template")
    return (lower.startswith(".env.") or lower.startswith("env.")) and lower.endswith(
        suffixes
    )


def extract_env_names(root: Path, files: Iterable[str]) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    for relative in files:
        path = root / relative
        if not is_example_env_name(path.name):
            continue
        names: set[str] = set()
        try:
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                match = re.match(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=", line)
                if match:
                    names.add(match.group(1))
        except OSError:
            continue
        result[relative] = sorted(names)
    return result


def detect_commands(root: Path, files: set[str]) -> list[str]:
    commands: list[str] = []

    if "package.json" in files:
        package = read_json_file(root / "package.json")
        scripts = package.get("scripts")
        if isinstance(scripts, dict):
            if "pnpm-lock.yaml" in files:
                runner = "pnpm"
            elif "yarn.lock" in files:
                runner = "yarn"
            elif "bun.lockb" in files or "bun.lock" in files:
                runner = "bun"
            else:
                runner = "npm run"
            preferred = ["lint", "typecheck", "test", "test:unit", "test:e2e", "build"]
            for name in preferred:
                if name in scripts:
                    command = f"{runner} {name}" if runner != "npm run" else f"npm run {name}"
                    commands.append(command)

    if "pyproject.toml" in files or "pytest.ini" in files or "setup.cfg" in files:
        commands.append("python -m pytest")
    if "ruff.toml" in files or ".ruff.toml" in files:
        commands.append("python -m ruff check .")
    if "mypy.ini" in files:
        commands.append("python -m mypy .")
    if "Cargo.toml" in files:
        commands.extend(["cargo test", "cargo clippy --all-targets --all-features"])
    if "go.mod" in files:
        commands.append("go test ./...")
    if any(path.endswith((".sln", ".csproj")) for path in files):
        commands.append("dotnet test")
    if "pom.xml" in files:
        commands.append("mvn test")
    if "gradlew" in files or "gradlew.bat" in files:
        commands.append("./gradlew test")
    if "Makefile" in files:
        commands.append("make test")

    seen: set[str] = set()
    return [item for item in commands if not (item in seen or seen.add(item))]


def detect_instructions(files: Iterable[str]) -> list[str]:
    result: list[str] = []
    for relative in files:
        path = Path(relative)
        name = path.name
        lower = relative.lower()
        if name in INSTRUCTION_NAMES:
            result.append(relative)
        elif lower == ".github/copilot-instructions.md":
            result.append(relative)
        elif lower.startswith(".cursor/rules/") and lower.endswith((".md", ".mdc")):
            result.append(relative)
        elif lower.startswith(".agents/rules/") and lower.endswith(".md"):
            result.append(relative)
    return sorted(result)


def detect_docs(files: Iterable[str], limit: int = 40) -> list[str]:
    docs: list[str] = []
    for relative in files:
        name_upper = Path(relative).name.upper()
        if any(name_upper.startswith(pattern) for pattern in DOC_PATTERNS):
            docs.append(relative)
        elif relative.lower().startswith("docs/") and relative.lower().endswith(
            (".md", ".mdx", ".txt")
        ):
            docs.append(relative)
    return sorted(docs)[:limit]


def detect_languages(files: Iterable[str]) -> list[dict[str, Any]]:
    counts: Counter[str] = Counter()
    for relative in files:
        language = LANGUAGE_BY_EXTENSION.get(Path(relative).suffix.lower())
        if language:
            counts[language] += 1
    return [
        {"language": language, "files": count}
        for language, count in counts.most_common(12)
    ]


def snapshot(root: Path, recent_limit: int = 8) -> dict[str, Any]:
    git_repo = is_git_repo(root)
    files = list_repo_files(root, git_repo)
    file_set = set(files)
    all_changes = parse_git_status(root) if git_repo else []
    changes = [item for item in all_changes if not is_continuity_path(item["path"])]
    continuity_changes = [item for item in all_changes if is_continuity_path(item["path"])]
    branch = git_output(root, "branch", "--show-current") if git_repo else ""
    head = git_output(root, "rev-parse", "--short=12", "HEAD") if git_repo else ""
    remote = git_output(root, "remote", "get-url", "origin") if git_repo else ""
    remote = sanitize_remote_url(remote)
    now = dt.datetime.now().astimezone().isoformat(timespec="seconds")

    data: dict[str, Any] = {
        "repo_reentry_version": VERSION,
        "captured_at": now,
        "repo_name": root.name,
        "repo_root": ".",
        "git": {
            "is_repo": git_repo,
            "branch": branch or "(detached or unavailable)",
            "head": head or "(unavailable)",
            "working_tree": "dirty" if changes else "clean",
            "changes": changes,
            "continuity_working_tree": "dirty" if continuity_changes else "clean",
            "continuity_changes": continuity_changes,
            "origin": remote or "(none or unavailable)",
            "recent_commits": recent_commits(root, recent_limit) if git_repo else [],
        },
        "files": {
            "count": len(files),
            "languages": detect_languages(files),
            "instructions": detect_instructions(files),
            "docs": detect_docs(files),
            "example_env_variables": extract_env_names(root, files),
        },
        "verification_commands": detect_commands(root, file_set),
    }
    state = {
        "working_tree": data["git"]["working_tree"],
        "changes": data["git"]["changes"],
        "dirty_content": [hash_dirty_path(root, item) for item in data["git"]["changes"]],
        "verification_commands": data["verification_commands"],
    }
    normalized = json.dumps(state, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    data["snapshot_sha256"] = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    return data


def markdown_snapshot(data: dict[str, Any]) -> str:
    git = data["git"]
    files = data["files"]
    lines = [
        f"# Repo Reentry inspection: {data['repo_name']}",
        "",
        f"- Captured: `{data['captured_at']}`",
        f"- Branch: `{git['branch']}`",
        f"- HEAD: `{git['head']}`",
        f"- Working tree: `{git['working_tree']}`",
        f"- Snapshot: `{data['snapshot_sha256']}`",
        "",
        "## Changed paths",
        "",
    ]
    if git["changes"]:
        lines.extend(f"- `{item['status']}` `{item['path']}`" for item in git["changes"])
    else:
        lines.append("- None detected.")

    lines.extend(["", "## Project instructions", ""])
    instructions = files["instructions"]
    lines.extend(f"- `{item}`" for item in instructions) if instructions else lines.append(
        "- None detected."
    )

    lines.extend(["", "## Language signals", ""])
    languages = files["languages"]
    lines.extend(
        f"- {item['language']}: {item['files']} files" for item in languages
    ) if languages else lines.append("- None detected.")

    lines.extend(["", "## Suggested verification commands", ""])
    commands = data["verification_commands"]
    lines.extend(f"- `{item}`" for item in commands) if commands else lines.append(
        "- No conventional command detected; inspect project docs."
    )

    lines.extend(["", "## Recent commits", ""])
    commits = git["recent_commits"]
    lines.extend(
        f"- `{item['sha']}` {item['date']} — {item['subject']}" for item in commits
    ) if commits else lines.append("- None available.")

    return "\n".join(lines).rstrip() + "\n"


def load_template() -> str:
    template_path = Path(__file__).resolve().parent.parent / "assets" / "handoff-template.md"
    return template_path.read_text(encoding="utf-8")


def load_memory_template() -> str:
    template_path = Path(__file__).resolve().parent.parent / "assets" / "project-memory-template.md"
    return template_path.read_text(encoding="utf-8")


def ensure_project_memory(root: Path) -> tuple[Path, bool]:
    memory = root / MEMORY_RELATIVE
    if memory.exists():
        if not memory.is_file():
            raise ValueError(f"Project memory is not a file: {MEMORY_RELATIVE.as_posix()}")
        return memory, False
    atomic_write_text(memory, load_memory_template())
    return memory, True


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def slugify(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "-", value)
    value = re.sub(r"-{2,}", "-", value).strip("-")
    return value or "handoff"


def title_from_slug(slug: str) -> str:
    return slug.replace("-", " ").strip().title()


def format_dirty_files(changes: list[dict[str, str]]) -> str:
    if not changes:
        return "- Working tree was clean at scaffold time."
    return "\n".join(f"- `{item['status']}` `{item['path']}`" for item in changes)


def format_commands(commands: list[str]) -> str:
    if not commands:
        return "- No conventional command detected; inspect project documentation."
    return "\n".join(f"- [ ] `{command}` - not run" for command in commands)


def format_instruction_files(files: list[str]) -> str:
    if not files:
        return "- None detected; inspect repository documentation manually."
    return "\n".join(f"- `{path}`" for path in files)


def render_handoff(
    template: str,
    data: dict[str, Any],
    topic: str,
    source_agent: str,
    target_agent: str,
) -> str:
    git = data["git"]
    values = {
        "created_at": data["captured_at"],
        "updated_at": data["captured_at"],
        "source_agent": source_agent,
        "target_agent": target_agent,
        "git_branch": git["branch"],
        "git_head": git["head"],
        "working_tree": git["working_tree"],
        "snapshot_sha256": data["snapshot_sha256"],
        "project_memory": MEMORY_RELATIVE.as_posix(),
        "topic_title": title_from_slug(topic),
        "dirty_files": format_dirty_files(git["changes"]),
        "verification_commands": format_commands(data["verification_commands"]),
        "instruction_files": format_instruction_files(data["files"]["instructions"]),
    }
    rendered = template
    for key, value in values.items():
        rendered = rendered.replace("{{" + key + "}}", str(value))
    return rendered


def parse_frontmatter(text: str) -> dict[str, str]:
    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---\n", 4)
    if end == -1:
        return {}
    data: dict[str, str] = {}
    for line in text[4:end].splitlines():
        if ":" not in line:
            continue
        key, raw_value = line.split(":", 1)
        value = raw_value.strip().strip('"').strip("'")
        data[key.strip()] = value
    return data


def upsert_frontmatter(text: str, replacements: dict[str, str]) -> str:
    if not text.startswith("---\n"):
        raise ValueError("Handoff is missing YAML frontmatter.")
    end = text.find("\n---\n", 4)
    if end == -1:
        raise ValueError("Handoff frontmatter is not terminated.")
    frontmatter = text[4:end]
    for key, value in replacements.items():
        escaped = str(value).replace('"', '\\"')
        pattern = rf"(?m)^{re.escape(key)}:\s*.*$"
        line = f'{key}: "{escaped}"'
        if re.search(pattern, frontmatter):
            frontmatter = re.sub(pattern, line, frontmatter, count=1)
        else:
            frontmatter = frontmatter.rstrip() + "\n" + line
    return "---\n" + frontmatter + text[end:]


def secret_findings(text: str) -> list[str]:
    findings: list[str] = []
    for label, pattern in SECRET_PATTERNS.items():
        if pattern.search(text):
            findings.append(label)
    return findings


def absolute_path_findings(text: str) -> list[str]:
    findings: list[str] = []
    windows = sorted(set(re.findall(r"(?<![A-Za-z])(?:[A-Za-z]:\\)[^`\r\n]+", text)))
    unix = sorted(set(re.findall(r"(?<![A-Za-z0-9_])/(?:Users|home)/[^`\s]+", text)))
    findings.extend(windows[:5])
    findings.extend(unix[:5])
    return findings


def verify_project_memory(root: Path, memory: Path, strict: bool = False) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    memory = ensure_within(root, memory)
    if not memory.exists():
        return {
            "ok": False,
            "errors": [f"Project memory does not exist: {repo_relative(root, memory)}"],
            "warnings": [],
        }
    if not memory.is_file():
        return {
            "ok": False,
            "errors": [f"Project memory is not a file: {repo_relative(root, memory)}"],
            "warnings": [],
        }

    text = memory.read_text(encoding="utf-8", errors="replace")
    for heading in MEMORY_HEADINGS:
        if heading not in text:
            errors.append(f"Missing project-memory heading: {heading}")
    if MEMORY_FILL_MARKER in text:
        errors.append("Unresolved REPO_REENTRY_MEMORY_FILL placeholders remain.")
    for label in secret_findings(text):
        errors.append(f"Possible secret detected in project memory: {label}.")
    absolute_paths = absolute_path_findings(text)
    if absolute_paths:
        warnings.append(
            "Absolute user paths reduce project-memory portability: "
            + ", ".join(absolute_paths)
        )
    if len(text.splitlines()) < 24:
        warnings.append("Project memory is unusually short; confirm durable context is covered.")
    if strict and warnings:
        errors.extend(f"Strict mode: {warning}" for warning in warnings)
    return {
        "ok": not errors,
        "memory": repo_relative(root, memory),
        "sha256": sha256_file(memory),
        "errors": errors,
        "warnings": warnings,
    }


def verify_handoff(root: Path, handoff: Path, strict: bool) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    handoff = ensure_within(root, handoff)
    if not handoff.exists():
        return {"ok": False, "errors": [f"Handoff does not exist: {handoff}"], "warnings": []}

    text = handoff.read_text(encoding="utf-8", errors="replace")
    frontmatter = parse_frontmatter(text)
    required_keys = {
        "repo_reentry_version",
        "created_at",
        "updated_at",
        "source_agent",
        "target_agent",
        "repo_root",
        "git_branch",
        "git_head",
        "working_tree",
        "snapshot_sha256",
    }
    missing_keys = sorted(required_keys - set(frontmatter))
    if missing_keys:
        errors.append("Missing frontmatter keys: " + ", ".join(missing_keys))
    raw_version = frontmatter.get("repo_reentry_version", "")
    try:
        handoff_version = int(raw_version)
    except ValueError:
        handoff_version = 0
    if handoff_version not in SUPPORTED_HANDOFF_VERSIONS:
        errors.append(
            "repo_reentry_version must be one of: "
            + ", ".join(str(item) for item in sorted(SUPPORTED_HANDOFF_VERSIONS))
            + "."
        )
    elif handoff_version < VERSION:
        warnings.append(
            f"Legacy handoff v{handoff_version}; run refresh to migrate it to v{VERSION}."
        )
    if frontmatter.get("repo_root") not in {".", "./"}:
        warnings.append("repo_root should normally be repository-relative: '.'.")

    memory_result: dict[str, Any] | None = None
    memory_relative = frontmatter.get("project_memory", "")
    if handoff_version >= 2:
        if not memory_relative:
            errors.append("Missing frontmatter key: project_memory")
        else:
            memory_path = ensure_within(root, root / memory_relative)
            memory_result = verify_project_memory(root, memory_path, strict=False)
            errors.extend(memory_result["errors"])
            warnings.extend(memory_result["warnings"])

    for heading in REQUIRED_HEADINGS:
        if heading not in text:
            errors.append(f"Missing required heading: {heading}")
    if FILL_MARKER in text:
        errors.append("Unresolved REPO_REENTRY_FILL placeholders remain.")

    for label in secret_findings(text):
        errors.append(f"Possible secret detected: {label}.")

    absolute_paths = absolute_path_findings(text)
    if absolute_paths:
        warnings.append(
            "Absolute user paths reduce portability: " + ", ".join(absolute_paths)
        )

    current = snapshot(root, recent_limit=3)
    current_git = current["git"]
    recorded_head = frontmatter.get("git_head", "")
    recorded_branch = frontmatter.get("git_branch", "")
    if recorded_head and recorded_head not in {"(unavailable)", current_git["head"]}:
        if not continuity_only_git_delta(root, recorded_head, current_git["head"]):
            warnings.append(
                f"Recorded HEAD {recorded_head} differs from current HEAD {current_git['head']}."
            )
    if recorded_branch and recorded_branch != current_git["branch"]:
        warnings.append(
            f"Recorded branch {recorded_branch} differs from current branch {current_git['branch']}."
        )
    if frontmatter.get("working_tree") != current_git["working_tree"]:
        warnings.append(
            "Recorded working-tree state differs from the current working-tree state."
        )
    recorded_snapshot = frontmatter.get("snapshot_sha256", "")
    if not re.fullmatch(r"[0-9a-fA-F]{64}", recorded_snapshot):
        errors.append("snapshot_sha256 must be a 64-character SHA-256 value.")
    elif recorded_snapshot.lower() != current["snapshot_sha256"].lower():
        warnings.append(
            "Recorded snapshot differs from current non-continuity working-tree evidence."
        )

    if len(text.splitlines()) < 45:
        warnings.append("Handoff is unusually short; confirm it contains enough continuation detail.")
    if "not run" in text.lower():
        warnings.append("The handoff still contains verification entries marked 'not run'.")
    if "None known" not in text and "## Open decisions" in text:
        warnings.append("Confirm the Open decisions section is explicit, even when empty.")

    if strict and warnings:
        errors.extend(f"Strict mode: {warning}" for warning in warnings)

    return {
        "ok": not errors,
        "handoff": repo_relative(root, handoff),
        "errors": errors,
        "warnings": warnings,
        "current_snapshot_sha256": current["snapshot_sha256"],
        "project_memory": memory_result,
    }


def continuity_block() -> str:
    return "\n".join(
        [
            MARKER_START,
            "## AI continuity",
            "",
            "Before continuing prior work, read `docs/ai-handoffs/PROJECT_MEMORY.md`, then `docs/ai-handoffs/LATEST.md` and its linked handoff.",
            "Run Repo Reentry `resume` to compare the saved checkpoint with the current branch, Git HEAD, working tree, and memory digests before editing.",
            "Before switching agents or ending substantial work, update durable memory and the active handoff, then run Repo Reentry `switch`.",
            MARKER_END,
        ]
    )


def update_entrypoint(path: Path, title: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    block = continuity_block()
    if path.exists():
        text = path.read_text(encoding="utf-8", errors="replace")
        start = text.find(MARKER_START)
        end = text.find(MARKER_END)
        if start != -1 and end != -1 and end >= start:
            end += len(MARKER_END)
            updated = text[:start].rstrip() + "\n\n" + block + text[end:]
        elif start != -1 or end != -1:
            raise ValueError(f"Unbalanced Repo Reentry markers in {path}")
        else:
            updated = text.rstrip() + "\n\n" + block + "\n"
    else:
        updated = f"# {title}\n\n{block}\n"
    atomic_write_text(path, updated)


def write_standalone_rule(path: Path, frontmatter: str = "") -> None:
    block = continuity_block()
    if path.exists():
        text = path.read_text(encoding="utf-8", errors="replace")
        start = text.find(MARKER_START)
        end = text.find(MARKER_END)
        if start != -1 and end != -1 and end >= start:
            end += len(MARKER_END)
            updated = text[:start].rstrip() + "\n\n" + block + text[end:]
        elif start != -1 or end != -1:
            raise ValueError(f"Unbalanced Repo Reentry markers in {path}")
        else:
            updated = text.rstrip() + "\n\n" + block + "\n"
    else:
        prefix = frontmatter.rstrip() + "\n\n" if frontmatter else ""
        updated = prefix + block + "\n"
    atomic_write_text(path, updated)


def detected_entrypoints(root: Path) -> list[str]:
    selected = ["agents"]
    detections = [
        ("claude", root / "CLAUDE.md"),
        ("copilot", root / ".github" / "copilot-instructions.md"),
        ("cursor", root / ".cursor"),
        ("windsurf", root / ".windsurf"),
        ("cline", root / ".clinerules"),
        ("opencode", root / ".opencode"),
        ("generic", root / ".agents"),
    ]
    selected.extend(name for name, path in detections if path.exists())
    return selected


def resolve_entrypoints(root: Path, raw: str) -> list[str]:
    requested = [item.strip().lower() for item in raw.split(",") if item.strip()]
    supported = {
        "auto",
        "all",
        "none",
        "agents",
        "claude",
        "copilot",
        "cursor",
        "windsurf",
        "cline",
        "opencode",
        "generic",
    }
    invalid = sorted(set(requested) - supported)
    if invalid:
        raise ValueError("Unknown entrypoints: " + ", ".join(invalid))
    selectors = {"auto", "all", "none"} & set(requested)
    if selectors and len(requested) > 1:
        raise ValueError(
            "auto, all, and none are exclusive entrypoint selectors and cannot be combined."
        )
    if not requested or "auto" in requested:
        return detected_entrypoints(root)
    if "none" in requested:
        return []
    if "all" in requested:
        return [
            "agents",
            "claude",
            "copilot",
            "cursor",
            "windsurf",
            "cline",
            "opencode",
            "generic",
        ]
    seen: set[str] = set()
    return [item for item in requested if not (item in seen or seen.add(item))]


def update_selected_entrypoints(root: Path, selected: list[str]) -> None:
    for name in selected:
        if name == "agents":
            update_entrypoint(root / "AGENTS.md", "AGENTS.md")
        elif name == "claude":
            update_entrypoint(root / "CLAUDE.md", "CLAUDE.md")
        elif name == "copilot":
            update_entrypoint(
                root / ".github" / "copilot-instructions.md",
                "GitHub Copilot instructions",
            )
        elif name == "cursor":
            write_standalone_rule(
                root / ".cursor" / "rules" / "repo-reentry.mdc",
                "---\ndescription: Continue from the latest repository handoff\nalwaysApply: true\n---",
            )
        elif name == "windsurf":
            write_standalone_rule(root / ".windsurf" / "rules" / "repo-reentry.md")
        elif name == "cline":
            update_entrypoint(root / ".clinerules", "Cline rules")
        elif name == "opencode":
            update_entrypoint(root / ".opencode" / "AGENTS.md", "OpenCode agent instructions")
        elif name == "generic":
            write_standalone_rule(root / ".agents" / "rules" / "repo-reentry.md")


def preflight_selected_entrypoints(root: Path, selected: list[str]) -> None:
    paths = {
        "agents": root / "AGENTS.md",
        "claude": root / "CLAUDE.md",
        "copilot": root / ".github" / "copilot-instructions.md",
        "cursor": root / ".cursor" / "rules" / "repo-reentry.mdc",
        "windsurf": root / ".windsurf" / "rules" / "repo-reentry.md",
        "cline": root / ".clinerules",
        "opencode": root / ".opencode" / "AGENTS.md",
        "generic": root / ".agents" / "rules" / "repo-reentry.md",
    }
    for name in selected:
        path = paths.get(name)
        if path is None or not path.exists():
            continue
        if path.is_dir():
            raise ValueError(f"Agent entrypoint is a directory, expected a file: {path}")
        text = path.read_text(encoding="utf-8", errors="replace")
        starts = text.count(MARKER_START)
        ends = text.count(MARKER_END)
        if starts != ends or starts > 1:
            raise ValueError(f"Unbalanced or duplicate Repo Reentry markers in {path}")


def selected_entrypoint_paths(root: Path, selected: list[str]) -> list[Path]:
    mapping = {
        "agents": root / "AGENTS.md",
        "claude": root / "CLAUDE.md",
        "copilot": root / ".github" / "copilot-instructions.md",
        "cursor": root / ".cursor" / "rules" / "repo-reentry.mdc",
        "windsurf": root / ".windsurf" / "rules" / "repo-reentry.md",
        "cline": root / ".clinerules",
        "opencode": root / ".opencode" / "AGENTS.md",
        "generic": root / ".agents" / "rules" / "repo-reentry.md",
    }
    return [mapping[name] for name in selected]


def preflight_target_paths(paths: list[Path]) -> None:
    for path in paths:
        if path.exists() and path.is_dir():
            raise ValueError(f"Target is a directory, expected a file: {path}")
        ancestor = path.parent
        while not ancestor.exists() and ancestor != ancestor.parent:
            ancestor = ancestor.parent
        if ancestor.exists() and not ancestor.is_dir():
            raise ValueError(f"Target parent path is not a directory: {ancestor}")


def capture_file_backups(paths: list[Path]) -> dict[Path, bytes | None]:
    return {path: path.read_bytes() if path.exists() else None for path in paths}


def restore_file_backups(backups: dict[Path, bytes | None]) -> None:
    for path, content in backups.items():
        if content is None:
            if path.exists() and path.is_file():
                path.unlink()
        else:
            atomic_write_bytes(path, content)


def write_latest(root: Path, handoff: Path) -> Path:
    handoff_dir = root / HANDOFF_DIR
    handoff_dir.mkdir(parents=True, exist_ok=True)
    latest = handoff_dir / "LATEST.md"
    relative_target = handoff.relative_to(handoff_dir).as_posix()
    content = "\n".join(
        [
            "# Latest AI handoff",
            "",
            f"Continue from [{handoff.name}]({relative_target}).",
            "",
            "Read `PROJECT_MEMORY.md` first, then run Repo Reentry `resume` to verify saved state before editing.",
            "",
        ]
    )
    atomic_write_text(latest, content)
    return latest


def write_state(
    root: Path,
    handoff: Path,
    selected: list[str],
    current: dict[str, Any],
) -> Path:
    text = handoff.read_text(encoding="utf-8", errors="replace")
    frontmatter = parse_frontmatter(text)
    memory_relative = frontmatter.get("project_memory", MEMORY_RELATIVE.as_posix())
    memory = ensure_within(root, root / memory_relative)
    state = {
        "repo_reentry_version": VERSION,
        "captured_at": current["captured_at"],
        "latest_handoff": repo_relative(root, handoff),
        "project_memory": repo_relative(root, memory) if memory.exists() else memory_relative,
        "source_agent": frontmatter.get("source_agent", ""),
        "target_agent": frontmatter.get("target_agent", ""),
        "git": {
            "branch": current["git"]["branch"],
            "head": current["git"]["head"],
            "working_tree": current["git"]["working_tree"],
            "snapshot_sha256": current["snapshot_sha256"],
        },
        "digests": {
            "handoff_sha256": sha256_text(text),
            "project_memory_sha256": sha256_file(memory) if memory.exists() else None,
        },
        "entrypoints": selected,
    }
    state_path = root / STATE_RELATIVE
    atomic_write_text(state_path, json.dumps(state, ensure_ascii=False, indent=2) + "\n")
    return state_path


def latest_handoff_path(root: Path) -> Path:
    latest = root / LATEST_RELATIVE
    if not latest.exists():
        raise ValueError(f"Missing stable handoff pointer: {LATEST_RELATIVE.as_posix()}")
    text = latest.read_text(encoding="utf-8", errors="replace")
    match = re.search(r"\[[^\]]+\]\(([^)]+)\)", text)
    if not match:
        raise ValueError("LATEST.md does not contain a dated handoff link.")
    target = ensure_within(root, latest.parent / match.group(1))
    if target.name.upper() == "LATEST.MD":
        raise ValueError("LATEST.md must point to a dated handoff, not itself.")
    return target


def continuity_health(root: Path, strict: bool = False) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    latest_relative = ""
    memory_relative = MEMORY_RELATIVE.as_posix()
    state: dict[str, Any] = {}
    handoff_result: dict[str, Any] | None = None
    current = snapshot(root, recent_limit=3)

    try:
        handoff = latest_handoff_path(root)
        latest_relative = repo_relative(root, handoff)
        handoff_result = verify_handoff(root, handoff, strict=False)
        errors.extend(handoff_result["errors"])
        warnings.extend(handoff_result["warnings"])
    except ValueError as exc:
        handoff = None
        errors.append(str(exc))

    state_path = root / STATE_RELATIVE
    if not state_path.exists():
        errors.append(f"Missing machine-readable checkpoint: {STATE_RELATIVE.as_posix()}")
    else:
        state = read_json_file(state_path)
        if not state:
            errors.append("STATE.json is not a valid JSON object.")

    if state:
        state_handoff = str(state.get("latest_handoff", ""))
        if latest_relative and state_handoff != latest_relative:
            errors.append("STATE.json latest_handoff does not match LATEST.md.")
        memory_relative = str(state.get("project_memory") or memory_relative)
        memory = ensure_within(root, root / memory_relative)
        memory_result = verify_project_memory(root, memory, strict=False)
        errors.extend(memory_result["errors"])
        warnings.extend(memory_result["warnings"])

        digests = state.get("digests") if isinstance(state.get("digests"), dict) else {}
        if handoff is not None and handoff.exists():
            expected = str(digests.get("handoff_sha256") or "")
            if expected != sha256_file(handoff):
                errors.append("The linked handoff changed after the saved checkpoint.")
        if memory.exists():
            expected = str(digests.get("project_memory_sha256") or "")
            if expected != sha256_file(memory):
                errors.append("PROJECT_MEMORY.md changed after the saved checkpoint.")

        saved_git = state.get("git") if isinstance(state.get("git"), dict) else {}
        if saved_git.get("branch") != current["git"]["branch"]:
            warnings.append("Current branch differs from the saved checkpoint.")
        saved_head = str(saved_git.get("head") or "")
        current_head = current["git"]["head"]
        if saved_head != current_head and not continuity_only_git_delta(
            root, saved_head, current_head
        ):
            warnings.append("Current Git HEAD differs from the saved checkpoint.")
        if saved_git.get("snapshot_sha256") != current["snapshot_sha256"]:
            warnings.append("Current working-tree evidence differs from the saved checkpoint.")

        entrypoints = state.get("entrypoints")
        if not isinstance(entrypoints, list):
            errors.append("STATE.json entrypoints must be a list.")
        else:
            valid_entrypoints = [item for item in entrypoints if isinstance(item, str)]
            try:
                paths = selected_entrypoint_paths(root, valid_entrypoints)
            except KeyError as exc:
                errors.append(f"STATE.json contains an unknown entrypoint: {exc.args[0]}")
            else:
                for path in paths:
                    if not path.exists():
                        errors.append(
                            f"Saved agent entrypoint is missing: {repo_relative(root, path)}"
                        )
                        continue
                    text = path.read_text(encoding="utf-8", errors="replace")
                    if text.count(MARKER_START) != 1 or text.count(MARKER_END) != 1:
                        errors.append(
                            f"Saved agent entrypoint has invalid continuity markers: {repo_relative(root, path)}"
                        )

    if strict and warnings:
        errors.extend(f"Strict mode: {warning}" for warning in warnings)
    status = "INVALID" if errors else ("STALE" if warnings else "READY")
    continuity_changes = current["git"].get("continuity_changes", [])
    if not continuity_changes:
        continuity_guidance = "No uncommitted Repo Reentry continuity artifacts detected."
    elif status == "READY":
        continuity_guidance = (
            "Only known Repo Reentry continuity paths are uncommitted. Their current checkpoint "
            "content passed validation and they do not make the project snapshot stale. Do not "
            "rerun switch or link merely to clean git status. Commit them only when the user "
            "authorizes a durable checkpoint."
        )
    elif status == "STALE":
        continuity_guidance = (
            "Known continuity paths are also uncommitted, but they are not the cause of STALE. "
            "Reconcile the project-state warnings above before continuing."
        )
    else:
        continuity_guidance = (
            "Known continuity paths are uncommitted and continuity validation failed. Resolve the "
            "reported errors; do not assume the files are safe merely because they are continuity paths."
        )
    return {
        "ok": not errors,
        "status": status,
        "latest_handoff": latest_relative or None,
        "project_memory": memory_relative,
        "source_agent": state.get("source_agent") if state else None,
        "target_agent": state.get("target_agent") if state else None,
        "saved_at": state.get("captured_at") if state else None,
        "current": {
            "branch": current["git"]["branch"],
            "head": current["git"]["head"],
            "working_tree": current["git"]["working_tree"],
            "snapshot_sha256": current["snapshot_sha256"],
        },
        "continuity": {
            "working_tree": current["git"].get("continuity_working_tree", "clean"),
            "changes": continuity_changes,
            "affects_project_snapshot": False,
            "guidance": continuity_guidance,
        },
        "errors": list(dict.fromkeys(errors)),
        "warnings": list(dict.fromkeys(warnings)),
        "handoff_verification": handoff_result,
    }


def cmd_inspect(args: argparse.Namespace) -> int:
    root = normalize_root(args.root)
    data = snapshot(root, args.recent_commits)
    output = json.dumps(data, ensure_ascii=False, indent=2) if args.json else markdown_snapshot(data)
    if args.out:
        out = ensure_within(root, root / args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(out, output)
        print(repo_relative(root, out))
    else:
        print(output, end="" if output.endswith("\n") else "\n")
    return 0


def cmd_scaffold(args: argparse.Namespace) -> int:
    root = normalize_root(args.root)
    data = snapshot(root, args.recent_commits)
    topic = slugify(args.topic)
    date = dt.datetime.now().astimezone().date().isoformat()
    default_relative = Path("docs") / "ai-handoffs" / f"{date}-{topic}.md"
    out = ensure_within(root, root / (args.out or default_relative))
    if out.exists() and not args.force:
        eprint(f"Refusing to overwrite existing handoff: {repo_relative(root, out)}")
        return 2
    ensure_project_memory(root)
    out.parent.mkdir(parents=True, exist_ok=True)
    content = render_handoff(
        load_template(),
        data,
        topic=topic,
        source_agent=args.source_agent,
        target_agent=args.target_agent,
    )
    atomic_write_text(out, content)
    print(repo_relative(root, out))
    return 0


def cmd_refresh(args: argparse.Namespace) -> int:
    root = normalize_root(args.root)
    handoff = ensure_within(root, root / args.handoff)
    if not handoff.exists():
        eprint(f"Handoff does not exist: {repo_relative(root, handoff)}")
        return 2
    text = handoff.read_text(encoding="utf-8", errors="replace")
    frontmatter = parse_frontmatter(text)
    required = {
        "updated_at",
        "git_branch",
        "git_head",
        "working_tree",
        "snapshot_sha256",
    }
    missing = sorted(required - set(frontmatter))
    if missing:
        eprint("Cannot refresh missing frontmatter keys: " + ", ".join(missing))
        return 2
    ensure_project_memory(root)
    data = snapshot(root, args.recent_commits)
    replacements = {
        "repo_reentry_version": str(VERSION),
        "updated_at": data["captured_at"],
        "project_memory": MEMORY_RELATIVE.as_posix(),
        "git_branch": data["git"]["branch"],
        "git_head": data["git"]["head"],
        "working_tree": data["git"]["working_tree"],
        "snapshot_sha256": data["snapshot_sha256"],
    }
    updated = upsert_frontmatter(text, replacements)
    atomic_write_text(handoff, updated)
    print(
        json.dumps(
            {"handoff": repo_relative(root, handoff), **replacements},
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    root = normalize_root(args.root)
    handoff = ensure_within(root, root / args.handoff)
    result = verify_handoff(root, handoff, args.strict)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


def publish_handoff(
    root: Path,
    handoff: Path,
    raw_entrypoints: str,
    strict: bool,
) -> tuple[int, dict[str, Any]]:
    handoff_dir = (root / "docs" / "ai-handoffs").resolve()
    try:
        handoff.relative_to(handoff_dir)
    except ValueError:
        return 2, {"ok": False, "errors": ["Handoff must be inside docs/ai-handoffs before linking."]}
    if handoff.name.upper() == "LATEST.MD":
        return 2, {"ok": False, "errors": ["Link a dated handoff, not LATEST.md."]}

    result = verify_handoff(root, handoff, strict)
    if not result["ok"]:
        return 1, result

    selected = resolve_entrypoints(root, raw_entrypoints)
    preflight_selected_entrypoints(root, selected)
    latest_path = root / LATEST_RELATIVE
    state_path = root / STATE_RELATIVE
    target_paths = [latest_path, state_path, *selected_entrypoint_paths(root, selected)]
    preflight_target_paths(target_paths)
    backups = capture_file_backups(target_paths)
    try:
        latest = write_latest(root, handoff)
        update_selected_entrypoints(root, selected)
        current = snapshot(root, recent_limit=3)
        state = write_state(root, handoff, selected, current)
    except Exception:
        restore_file_backups(backups)
        raise

    result["latest"] = repo_relative(root, latest)
    result["state"] = repo_relative(root, state)
    result["entrypoints"] = selected
    return 0, result


def cmd_link(args: argparse.Namespace) -> int:
    root = normalize_root(args.root)
    handoff = ensure_within(root, root / args.handoff)
    code, result = publish_handoff(root, handoff, args.entrypoints, args.strict)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return code


def cmd_switch(args: argparse.Namespace) -> int:
    root = normalize_root(args.root)
    handoff = ensure_within(root, root / args.handoff)
    if not handoff.exists():
        eprint(f"Handoff does not exist: {repo_relative(root, handoff)}")
        return 2
    original = handoff.read_bytes()
    memory, memory_created = ensure_project_memory(root)
    data = snapshot(root, args.recent_commits)
    text = handoff.read_text(encoding="utf-8", errors="replace")
    replacements = {
        "repo_reentry_version": str(VERSION),
        "updated_at": data["captured_at"],
        "source_agent": args.source_agent,
        "target_agent": args.target_agent,
        "project_memory": repo_relative(root, memory),
        "git_branch": data["git"]["branch"],
        "git_head": data["git"]["head"],
        "working_tree": data["git"]["working_tree"],
        "snapshot_sha256": data["snapshot_sha256"],
    }
    try:
        atomic_write_text(handoff, upsert_frontmatter(text, replacements))
        code, result = publish_handoff(root, handoff, args.entrypoints, args.strict)
        if code != 0:
            atomic_write_bytes(handoff, original)
            if memory_created and memory.exists():
                memory.unlink()
    except Exception:
        atomic_write_bytes(handoff, original)
        if memory_created and memory.exists():
            memory.unlink()
        raise
    result["switch"] = {
        "from": args.source_agent,
        "to": args.target_agent,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return code


def cmd_resume(args: argparse.Namespace) -> int:
    root = normalize_root(args.root)
    result = continuity_health(root, args.strict)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        lines = [
            f"# Repo Reentry resume: {result['status']}",
            "",
            f"- Project memory: `{result['project_memory']}`",
            f"- Active handoff: `{result['latest_handoff'] or '(missing)'}`",
            f"- Saved switch: `{result['source_agent'] or '(unknown)'}` -> `{result['target_agent'] or '(any agent)'}`",
            f"- Current branch: `{result['current']['branch']}`",
            f"- Current HEAD: `{result['current']['head']}`",
            f"- Project working tree: `{result['current']['working_tree']}`",
            f"- Continuity artifacts: `{result['continuity']['working_tree']}`",
        ]
        if result["continuity"]["changes"]:
            lines.extend(["", "## Continuity-only Git changes", ""])
            lines.extend(
                f"- `{item['status']}` `{item['path']}`"
                for item in result["continuity"]["changes"]
            )
            lines.extend(["", result["continuity"]["guidance"]])
        if result["errors"]:
            lines.extend(["", "## Errors", ""])
            lines.extend(f"- {item}" for item in result["errors"])
        if result["warnings"]:
            lines.extend(["", "## Stale or review-needed facts", ""])
            lines.extend(f"- {item}" for item in result["warnings"])
        if result["status"] != "INVALID":
            lines.extend(
                [
                    "",
                    "## Continue",
                    "",
                    "Read the project memory and active handoff in that order. When status is READY, do not scan the whole repository: open only the files named by the handoff and the next task. Reconcile stale warnings with targeted repository checks, preserve documented constraints, then continue from the handoff's ordered next steps.",
                ]
            )
        print("\n".join(lines).rstrip() + "\n")
    return 0 if result["ok"] else 1


def cmd_doctor(args: argparse.Namespace) -> int:
    root = normalize_root(args.root)
    result = continuity_health(root, args.strict)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Create, verify, switch, and resume durable AI repository memory."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    inspect_parser = subparsers.add_parser("inspect", help="Inspect repository facts.")
    inspect_parser.add_argument("--root", default=".", help="Repository root.")
    inspect_parser.add_argument("--json", action="store_true", help="Emit JSON.")
    inspect_parser.add_argument("--out", help="Write output inside the repository.")
    inspect_parser.add_argument("--recent-commits", type=int, default=8)
    inspect_parser.set_defaults(func=cmd_inspect)

    scaffold_parser = subparsers.add_parser("scaffold", help="Create a handoff scaffold.")
    scaffold_parser.add_argument("--root", default=".", help="Repository root.")
    scaffold_parser.add_argument("--topic", required=True, help="Short handoff topic.")
    scaffold_parser.add_argument("--source-agent", default="Current AI agent")
    scaffold_parser.add_argument("--target-agent", default="Next AI agent")
    scaffold_parser.add_argument("--out", help="Custom path inside the repository.")
    scaffold_parser.add_argument("--force", action="store_true")
    scaffold_parser.add_argument("--recent-commits", type=int, default=8)
    scaffold_parser.set_defaults(func=cmd_scaffold)

    refresh_parser = subparsers.add_parser(
        "refresh", help="Refresh handoff Git and snapshot metadata."
    )
    refresh_parser.add_argument("--root", default=".", help="Repository root.")
    refresh_parser.add_argument("--handoff", required=True, help="Handoff path inside root.")
    refresh_parser.add_argument("--recent-commits", type=int, default=8)
    refresh_parser.set_defaults(func=cmd_refresh)

    verify_parser = subparsers.add_parser("verify", help="Verify a completed handoff.")
    verify_parser.add_argument("--root", default=".", help="Repository root.")
    verify_parser.add_argument("--handoff", required=True, help="Handoff path inside root.")
    verify_parser.add_argument("--strict", action="store_true")
    verify_parser.set_defaults(func=cmd_verify)

    link_parser = subparsers.add_parser(
        "link", help="Publish LATEST.md and managed agent entrypoints."
    )
    link_parser.add_argument("--root", default=".", help="Repository root.")
    link_parser.add_argument("--handoff", required=True, help="Dated handoff path.")
    link_parser.add_argument(
        "--entrypoints",
        default="auto",
        help=(
            "Comma-separated adapters: auto,all,none,agents,claude,copilot,"
            "cursor,windsurf,cline,opencode,generic."
        ),
    )
    link_parser.add_argument("--strict", action="store_true")
    link_parser.set_defaults(func=cmd_link)

    switch_parser = subparsers.add_parser(
        "switch", help="Atomically checkpoint a completed handoff for another agent."
    )
    switch_parser.add_argument("--root", default=".", help="Repository root.")
    switch_parser.add_argument("--handoff", required=True, help="Dated handoff path.")
    switch_parser.add_argument("--source-agent", required=True, help="Agent handing off.")
    switch_parser.add_argument("--target-agent", default="Any next agent")
    switch_parser.add_argument(
        "--entrypoints",
        default="auto",
        help=(
            "Comma-separated adapters: auto,all,none,agents,claude,copilot,"
            "cursor,windsurf,cline,opencode,generic."
        ),
    )
    switch_parser.add_argument("--strict", action="store_true")
    switch_parser.add_argument("--recent-commits", type=int, default=8)
    switch_parser.set_defaults(func=cmd_switch)

    resume_parser = subparsers.add_parser(
        "resume", help="Validate and summarize the latest saved agent checkpoint."
    )
    resume_parser.add_argument("--root", default=".", help="Repository root.")
    resume_parser.add_argument("--json", action="store_true", help="Emit JSON.")
    resume_parser.add_argument("--strict", action="store_true")
    resume_parser.set_defaults(func=cmd_resume)

    doctor_parser = subparsers.add_parser(
        "doctor", help="Audit memory, handoff, state, and agent entrypoints."
    )
    doctor_parser.add_argument("--root", default=".", help="Repository root.")
    doctor_parser.add_argument("--strict", action="store_true")
    doctor_parser.set_defaults(func=cmd_doctor)
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        return int(args.func(args))
    except (OSError, UnicodeError, ValueError) as exc:
        eprint(f"repo-reentry: {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
