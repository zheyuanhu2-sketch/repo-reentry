from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "repo-reentry" / "scripts" / "repo_reentry.py"


class RepoReentryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp.name)
        self.write("README.md", "# Fixture\n")
        self.write(
            "package.json",
            json.dumps(
                {
                    "name": "fixture",
                    "private": True,
                    "scripts": {
                        "lint": "node -e \"console.log('ok')\"",
                        "test": "node -e \"console.log('ok')\"",
                        "build": "node -e \"console.log('ok')\"",
                    },
                },
                indent=2,
            )
            + "\n",
        )
        self.write(".env.example", "DATABASE_URL=\nPUBLIC_ORIGIN=\n")
        self.write(".env.production.example", "DEPLOYMENT_TOKEN_NAME=\n")
        self.write("CLAUDE.md", "# Existing Claude rules\n\nPreserve this text.\n")
        self.write(
            ".cursor/rules/project.mdc",
            "---\ndescription: Existing rule\nalwaysApply: true\n---\n\nKeep this rule.\n",
        )
        self.git("init")
        self.git("config", "user.name", "Repo Reentry Test")
        self.git("config", "user.email", "test@example.invalid")
        self.git("add", ".")
        self.git("commit", "-m", "Initial fixture")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def write(self, relative: str, content: str) -> Path:
        path = self.repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
        return path

    def git(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["git", *args],
            cwd=self.repo,
            text=True,
            encoding="utf-8",
            errors="replace",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )

    def cli(self, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            cwd=self.repo,
            text=True,
            encoding="utf-8",
            errors="replace",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=check,
        )

    def scaffold(self, topic: str = "test-handoff") -> Path:
        result = self.cli(
            "scaffold",
            "--root",
            ".",
            "--topic",
            topic,
            "--source-agent",
            "Agent A",
            "--target-agent",
            "Any next agent",
        )
        return self.repo / result.stdout.strip()

    def complete_handoff(self, path: Path) -> None:
        text = path.read_text(encoding="utf-8")
        text = re.sub(
            r"<!-- REPO_REENTRY_FILL:[\s\S]*?-->",
            "Repository evidence: completed for the test. None known.",
            text,
        )
        text = text.replace(" - not run", " - passed")
        path.write_text(text, encoding="utf-8", newline="\n")
        memory = self.repo / "docs/ai-handoffs/PROJECT_MEMORY.md"
        memory_text = memory.read_text(encoding="utf-8")
        memory_text = re.sub(
            r"<!-- REPO_REENTRY_MEMORY_FILL:[\s\S]*?-->",
            "Repository evidence: durable fixture context. None known.",
            memory_text,
        )
        memory.write_text(memory_text, encoding="utf-8", newline="\n")
        self.cli(
            "refresh",
            "--root",
            ".",
            "--handoff",
            path.relative_to(self.repo).as_posix(),
        )

    def test_inspect_detects_commands_and_env_names(self) -> None:
        result = self.cli("inspect", "--root", ".", "--json")
        data = json.loads(result.stdout)
        self.assertTrue(data["git"]["is_repo"])
        self.assertEqual(data["git"]["working_tree"], "clean")
        self.assertIn("npm run lint", data["verification_commands"])
        self.assertEqual(
            data["files"]["example_env_variables"][".env.example"],
            ["DATABASE_URL", "PUBLIC_ORIGIN"],
        )
        self.assertEqual(
            data["files"]["example_env_variables"][".env.production.example"],
            ["DEPLOYMENT_TOKEN_NAME"],
        )

    def test_scaffold_requires_completed_placeholders(self) -> None:
        handoff = self.scaffold()
        result = self.cli(
            "verify",
            "--root",
            ".",
            "--handoff",
            handoff.relative_to(self.repo).as_posix(),
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        payload = json.loads(result.stdout)
        self.assertIn(
            "Unresolved REPO_REENTRY_FILL placeholders remain.",
            payload["errors"],
        )

    def test_scaffold_creates_v2_project_memory(self) -> None:
        handoff = self.scaffold("project-memory")
        text = handoff.read_text(encoding="utf-8")
        self.assertIn("repo_reentry_version: 2", text)
        self.assertIn(
            'project_memory: "docs/ai-handoffs/PROJECT_MEMORY.md"',
            text,
        )
        memory = self.repo / "docs/ai-handoffs/PROJECT_MEMORY.md"
        self.assertTrue(memory.exists())
        self.assertIn("## Architecture and invariants", memory.read_text(encoding="utf-8"))

    def test_handoff_only_artifacts_do_not_make_project_state_dirty(self) -> None:
        self.scaffold("continuity-only")
        result = self.cli("inspect", "--root", ".", "--json")
        payload = json.loads(result.stdout)
        self.assertEqual(payload["git"]["working_tree"], "clean")
        self.assertEqual(payload["git"]["changes"], [])
        self.assertEqual(payload["git"]["continuity_working_tree"], "dirty")
        self.assertTrue(payload["git"]["continuity_changes"])

    def test_link_preserves_existing_rules_and_detects_adapters(self) -> None:
        handoff = self.scaffold("universal-handoff")
        self.complete_handoff(handoff)
        relative = handoff.relative_to(self.repo).as_posix()

        verified = self.cli("verify", "--root", ".", "--handoff", relative)
        self.assertTrue(json.loads(verified.stdout)["ok"])

        linked = self.cli("link", "--root", ".", "--handoff", relative)
        payload = json.loads(linked.stdout)
        self.assertEqual(payload["entrypoints"], ["agents", "claude", "cursor"])
        self.cli("link", "--root", ".", "--handoff", relative)

        self.assertTrue((self.repo / "AGENTS.md").exists())
        self.assertTrue((self.repo / "docs/ai-handoffs/LATEST.md").exists())
        self.assertTrue((self.repo / "docs/ai-handoffs/STATE.json").exists())
        self.assertTrue((self.repo / ".cursor/rules/repo-reentry.mdc").exists())
        claude_text = (self.repo / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertIn(
            "Preserve this text.",
            claude_text,
        )
        self.assertEqual(claude_text.count("<!-- repo-reentry:start -->"), 1)
        self.assertIn(
            "Keep this rule.",
            (self.repo / ".cursor/rules/project.mdc").read_text(encoding="utf-8"),
        )

    def test_resume_is_ready_then_detects_stale_work(self) -> None:
        handoff = self.scaffold("resume-ready")
        self.complete_handoff(handoff)
        relative = handoff.relative_to(self.repo).as_posix()
        self.cli("link", "--root", ".", "--handoff", relative)

        ready = self.cli("resume", "--root", ".", "--json")
        ready_payload = json.loads(ready.stdout)
        self.assertEqual(ready_payload["status"], "READY")
        self.assertEqual(ready_payload["latest_handoff"], relative)

        self.write("new-work.py", "print('new')\n")
        stale = self.cli("resume", "--root", ".", "--json")
        stale_payload = json.loads(stale.stdout)
        self.assertEqual(stale_payload["status"], "STALE")
        self.assertTrue(
            any("working-tree evidence differs" in item for item in stale_payload["warnings"])
        )

    def test_switch_updates_agents_and_machine_checkpoint(self) -> None:
        handoff = self.scaffold("agent-switch")
        self.complete_handoff(handoff)
        relative = handoff.relative_to(self.repo).as_posix()
        switched = self.cli(
            "switch",
            "--root",
            ".",
            "--handoff",
            relative,
            "--source-agent",
            "Claude Code",
            "--target-agent",
            "Codex",
        )
        payload = json.loads(switched.stdout)
        self.assertEqual(payload["switch"], {"from": "Claude Code", "to": "Codex"})
        state = json.loads(
            (self.repo / "docs/ai-handoffs/STATE.json").read_text(encoding="utf-8")
        )
        self.assertEqual(state["source_agent"], "Claude Code")
        self.assertEqual(state["target_agent"], "Codex")
        resumed = json.loads(self.cli("resume", "--root", ".", "--json").stdout)
        self.assertEqual(resumed["status"], "READY")
        self.assertEqual(resumed["continuity"]["working_tree"], "dirty")
        self.assertFalse(resumed["continuity"]["affects_project_snapshot"])
        self.assertIn("Do not rerun switch or link", resumed["continuity"]["guidance"])

        readable = self.cli("resume", "--root", ".").stdout
        self.assertIn("Project working tree: `clean`", readable)
        self.assertIn("Continuity artifacts: `dirty`", readable)
        self.assertIn("## Continuity-only Git changes", readable)
        self.assertIn("Do not rerun switch or link", readable)
        self.assertIn("do not scan the whole repository", readable)

    def test_resume_accepts_continuity_only_commit_after_checkpoint(self) -> None:
        handoff = self.scaffold("portable-checkpoint")
        self.complete_handoff(handoff)
        relative = handoff.relative_to(self.repo).as_posix()
        self.cli(
            "switch",
            "--root",
            ".",
            "--handoff",
            relative,
            "--source-agent",
            "Agent A",
            "--target-agent",
            "Agent B",
        )
        self.git("add", "AGENTS.md", "CLAUDE.md", ".cursor", "docs/ai-handoffs")
        self.git("commit", "-m", "chore: save agent checkpoint")

        resumed = json.loads(self.cli("resume", "--root", ".", "--json").stdout)
        self.assertEqual(resumed["status"], "READY")
        self.assertEqual(resumed["warnings"], [])

    def test_doctor_detects_memory_changed_after_checkpoint(self) -> None:
        handoff = self.scaffold("memory-digest")
        self.complete_handoff(handoff)
        relative = handoff.relative_to(self.repo).as_posix()
        self.cli("link", "--root", ".", "--handoff", relative)
        memory = self.repo / "docs/ai-handoffs/PROJECT_MEMORY.md"
        with memory.open("a", encoding="utf-8", newline="\n") as stream:
            stream.write("\nDurable decision added without checkpoint.\n")
        doctor = self.cli("doctor", "--root", ".", check=False)
        payload = json.loads(doctor.stdout)
        self.assertEqual(doctor.returncode, 1)
        self.assertEqual(payload["status"], "INVALID")
        self.assertIn(
            "PROJECT_MEMORY.md changed after the saved checkpoint.",
            payload["errors"],
        )

    def test_standalone_adapter_preserves_existing_content(self) -> None:
        existing = self.repo / ".cursor/rules/repo-reentry.mdc"
        existing.write_text(
            "---\ndescription: Custom\nalwaysApply: true\n---\n\nCUSTOM USER RULE\n",
            encoding="utf-8",
            newline="\n",
        )
        handoff = self.scaffold("preserve-standalone")
        self.complete_handoff(handoff)
        self.cli(
            "link",
            "--root",
            ".",
            "--handoff",
            handoff.relative_to(self.repo).as_posix(),
        )
        text = existing.read_text(encoding="utf-8")
        self.assertIn("CUSTOM USER RULE", text)
        self.assertEqual(text.count("<!-- repo-reentry:start -->"), 1)

    def test_secret_pattern_fails_verification(self) -> None:
        handoff = self.scaffold("secret-check")
        self.complete_handoff(handoff)
        with handoff.open("a", encoding="utf-8", newline="\n") as stream:
            stream.write("\nAccidental token: ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ123456\n")
        result = self.cli(
            "verify",
            "--root",
            ".",
            "--handoff",
            handoff.relative_to(self.repo).as_posix(),
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        payload = json.loads(result.stdout)
        self.assertTrue(any("GitHub token" in item for item in payload["errors"]))

    def test_credentialed_database_url_fails_verification(self) -> None:
        handoff = self.scaffold("database-secret")
        self.complete_handoff(handoff)
        with handoff.open("a", encoding="utf-8", newline="\n") as stream:
            stream.write(
                "\nDATABASE_URL=postgres://app_user:supersecret@db.example.com/app\n"
            )
        result = self.cli(
            "verify",
            "--root",
            ".",
            "--handoff",
            handoff.relative_to(self.repo).as_posix(),
            check=False,
        )
        payload = json.loads(result.stdout)
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(
            any("credentialed connection URL" in item for item in payload["errors"])
        )

    def test_dirty_state_change_produces_snapshot_warning(self) -> None:
        self.write("work-in-progress.py", "print('first')\n")
        handoff = self.scaffold("dirty-state")
        self.complete_handoff(handoff)
        self.write("another-change.py", "print('later')\n")
        result = self.cli(
            "verify",
            "--root",
            ".",
            "--handoff",
            handoff.relative_to(self.repo).as_posix(),
        )
        payload = json.loads(result.stdout)
        self.assertTrue(
            any("Recorded snapshot differs" in item for item in payload["warnings"])
        )
        strict = self.cli(
            "verify",
            "--root",
            ".",
            "--handoff",
            handoff.relative_to(self.repo).as_posix(),
            "--strict",
            check=False,
        )
        self.assertEqual(strict.returncode, 1)

    def test_same_dirty_path_content_change_produces_snapshot_warning(self) -> None:
        dirty = self.write("same-path.py", "print('one')\n")
        handoff = self.scaffold("same-dirty-path")
        self.complete_handoff(handoff)
        dirty.write_text("print('two')\n", encoding="utf-8", newline="\n")
        result = self.cli(
            "verify",
            "--root",
            ".",
            "--handoff",
            handoff.relative_to(self.repo).as_posix(),
        )
        payload = json.loads(result.stdout)
        self.assertTrue(
            any("Recorded snapshot differs" in item for item in payload["warnings"])
        )

    def test_backticked_windows_absolute_path_warns(self) -> None:
        handoff = self.scaffold("absolute-path")
        self.complete_handoff(handoff)
        with handoff.open("a", encoding="utf-8", newline="\n") as stream:
            stream.write("\nLocal file: `C:\\Users\\Example\\secret-project\\file.txt`\n")
        result = self.cli(
            "verify",
            "--root",
            ".",
            "--handoff",
            handoff.relative_to(self.repo).as_posix(),
        )
        payload = json.loads(result.stdout)
        self.assertTrue(any("Absolute user paths" in item for item in payload["warnings"]))

    def test_all_mode_creates_supported_adapters(self) -> None:
        handoff = self.scaffold("all-adapters")
        self.complete_handoff(handoff)
        relative = handoff.relative_to(self.repo).as_posix()
        linked = self.cli(
            "link",
            "--root",
            ".",
            "--handoff",
            relative,
            "--entrypoints",
            "all",
        )
        payload = json.loads(linked.stdout)
        self.assertIn("copilot", payload["entrypoints"])
        self.assertTrue((self.repo / ".github/copilot-instructions.md").exists())
        self.assertTrue((self.repo / ".windsurf/rules/repo-reentry.md").exists())
        self.assertTrue((self.repo / ".clinerules").exists())
        self.assertTrue((self.repo / ".opencode/AGENTS.md").exists())
        self.assertTrue((self.repo / ".agents/rules/repo-reentry.md").exists())

    def test_paths_cannot_escape_repository_root(self) -> None:
        result = self.cli(
            "verify",
            "--root",
            ".",
            "--handoff",
            "../outside.md",
            check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("escapes repository root", result.stderr)

    def test_remote_url_userinfo_is_redacted(self) -> None:
        self.git(
            "remote",
            "add",
            "origin",
            "https://user:supersecret@example.com/owner/repo.git",
        )
        result = self.cli("inspect", "--root", ".", "--json")
        payload = json.loads(result.stdout)
        self.assertEqual(
            payload["git"]["origin"],
            "https://example.com/owner/repo.git",
        )

    def test_conflicting_entrypoint_selectors_are_rejected(self) -> None:
        handoff = self.scaffold("selector-conflict")
        self.complete_handoff(handoff)
        result = self.cli(
            "link",
            "--root",
            ".",
            "--handoff",
            handoff.relative_to(self.repo).as_posix(),
            "--entrypoints",
            "auto,none",
            check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("exclusive entrypoint selectors", result.stderr)

    def test_link_preflights_unbalanced_existing_markers(self) -> None:
        handoff = self.scaffold("marker-preflight")
        self.complete_handoff(handoff)
        self.write(
            "CLAUDE.md",
            "# Existing Claude rules\n\n<!-- repo-reentry:start -->\nBroken block.\n",
        )
        result = self.cli(
            "link",
            "--root",
            ".",
            "--handoff",
            handoff.relative_to(self.repo).as_posix(),
            check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("Unbalanced or duplicate", result.stderr)
        self.assertFalse((self.repo / "docs/ai-handoffs/LATEST.md").exists())

    def test_link_path_failure_leaves_no_partial_writes(self) -> None:
        handoff = self.scaffold("transaction-preflight")
        self.complete_handoff(handoff)
        shutil.rmtree(self.repo / ".cursor/rules")
        self.write(".cursor/rules", "not a directory\n")
        result = self.cli(
            "link",
            "--root",
            ".",
            "--handoff",
            handoff.relative_to(self.repo).as_posix(),
            check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("Target parent path is not a directory", result.stderr)
        self.assertFalse((self.repo / "docs/ai-handoffs/LATEST.md").exists())
        self.assertNotIn(
            "<!-- repo-reentry:start -->",
            (self.repo / "CLAUDE.md").read_text(encoding="utf-8"),
        )

    def test_skill_layout_and_readmes_are_publish_ready(self) -> None:
        skill = (ROOT / "repo-reentry/SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(skill.startswith("---\nname: repo-reentry\n"))
        self.assertIn("\ndescription:", skill.split("---", 2)[1])
        for readme in ("README.md", "README.zh-CN.md"):
            text = (ROOT / readme).read_text(encoding="utf-8")
            self.assertNotIn("<your-github-user>", text)
            self.assertIn("zheyuanhu2-sketch/repo-reentry", text)
        self.assertTrue((ROOT / "repo-reentry/scripts/repo-reentry.ps1").exists())
        self.assertTrue((ROOT / "repo-reentry/scripts/repo-reentry").exists())
        self.assertTrue((ROOT / "repo-reentry/assets/project-memory-template.md").exists())
        self.assertTrue((ROOT / "repo-reentry/references/memory-contract.md").exists())


if __name__ == "__main__":
    unittest.main()
