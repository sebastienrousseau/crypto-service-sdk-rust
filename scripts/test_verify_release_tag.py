#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Sebastien Rousseau
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Tests for scripts/verify-release-tag.sh.

Exercises signed annotated tag verification against origin/main:KEYS.asc
and ancestor enforcement on origin/main, plus the live v0.0.40 tag when
present in the local git history.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "verify-release-tag.sh"
EMAIL = "maintainer@example.invalid"


def _run(
    cmd: list[str], cwd: Path, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    merged = os.environ.copy()
    if env:
        merged.update(env)
    return subprocess.run(cmd, cwd=cwd, env=merged, capture_output=True, text=True)


def _keygen(directory: Path, name: str) -> tuple[Path, str]:
    key = directory / name
    subprocess.run(
        ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)],
        check=True,
    )
    pub = key.with_suffix(".pub").read_text(encoding="utf-8").strip()
    parts = pub.split()
    return key, f"{EMAIL} {parts[0]} {parts[1]}\n"


class VerifyReleaseTag(unittest.TestCase):
    def _fixture(self) -> tuple[Path, Path, Path, Path]:
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        trusted_key, trusted_entry = _keygen(base, "trusted")
        rogue_key, rogue_entry = _keygen(base, "rogue")
        repo = base / "repo"
        repo.mkdir()
        for cmd in (
            ["git", "init", "-q", "-b", "main"],
            ["git", "config", "user.name", "Test Maintainer"],
            ["git", "config", "user.email", EMAIL],
            ["git", "config", "gpg.format", "ssh"],
            ["git", "config", "commit.gpgsign", "false"],
            ["git", "config", "tag.gpgSign", "false"],
        ):
            subprocess.run(cmd, cwd=repo, check=True)
        (repo / "KEYS.asc").write_text(trusted_entry, encoding="utf-8")
        subprocess.run(["git", "add", "KEYS.asc"], cwd=repo, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "chore: init"], cwd=repo, check=True)
        subprocess.run(
            ["git", "update-ref", "refs/remotes/origin/main", "HEAD"],
            cwd=repo,
            check=True,
        )
        (base / "rogue.asc").write_text(rogue_entry, encoding="utf-8")
        return base, repo, trusted_key, rogue_key

    def _verify(
        self, base: Path, repo: Path, tag: str, sha: str | None = None
    ) -> subprocess.CompletedProcess[str]:
        runner_temp = base / "runner_temp"
        runner_temp.mkdir(exist_ok=True)
        env = {"RUNNER_TEMP": str(runner_temp)}
        if sha is not None:
            env["GITHUB_SHA"] = sha
        else:
            env.pop("GITHUB_SHA", None)
        merged = {k: v for k, v in os.environ.items() if k != "GITHUB_SHA"}
        merged.update(env)
        return subprocess.run(
            [str(SCRIPT), tag], cwd=repo, env=merged, capture_output=True, text=True
        )

    def test_valid_signed_tag_on_main_passes(self) -> None:
        base, repo, trusted_key, _ = self._fixture()
        subprocess.run(
            [
                "git",
                "-c",
                f"user.signingkey={trusted_key}",
                "tag",
                "-s",
                "v0.0.1",
                "-m",
                "crypto-service-sdk-rust v0.0.1",
            ],
            cwd=repo,
            check=True,
        )
        head = _run(["git", "rev-parse", "HEAD"], repo).stdout.strip()
        res = self._verify(base, repo, "v0.0.1", head)
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_side_branch_commit_with_injected_key_fails(self) -> None:
        base, repo, _, rogue_key = self._fixture()
        rogue_entry = (base / "rogue.asc").read_text(encoding="utf-8")
        subprocess.run(["git", "checkout", "-q", "-b", "side"], cwd=repo, check=True)
        (repo / "KEYS.asc").write_text(rogue_entry, encoding="utf-8")
        subprocess.run(["git", "add", "KEYS.asc"], cwd=repo, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "chore: rogue"], cwd=repo, check=True)
        subprocess.run(
            [
                "git",
                "-c",
                f"user.signingkey={rogue_key}",
                "tag",
                "-s",
                "v0.0.2",
                "-m",
                "crypto-service-sdk-rust v0.0.2",
            ],
            cwd=repo,
            check=True,
        )
        side_sha = _run(["git", "rev-parse", "HEAD"], repo).stdout.strip()
        res = self._verify(base, repo, "v0.0.2", side_sha)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("not on origin/main", res.stderr)

    def test_untrusted_signer_even_when_working_tree_keys_modified_fails(self) -> None:
        base, repo, _, rogue_key = self._fixture()
        rogue_entry = (base / "rogue.asc").read_text(encoding="utf-8")
        (repo / "KEYS.asc").write_text(rogue_entry, encoding="utf-8")
        subprocess.run(
            [
                "git",
                "-c",
                f"user.signingkey={rogue_key}",
                "tag",
                "-s",
                "v0.0.3",
                "-m",
                "crypto-service-sdk-rust v0.0.3",
            ],
            cwd=repo,
            check=True,
        )
        head = _run(["git", "rev-parse", "HEAD"], repo).stdout.strip()
        res = self._verify(base, repo, "v0.0.3", head)
        self.assertNotEqual(res.returncode, 0)

    def test_lightweight_wrong_subject_and_unsigned_tags_fail(self) -> None:
        base, repo, trusted_key, _ = self._fixture()
        head = _run(["git", "rev-parse", "HEAD"], repo).stdout.strip()
        subprocess.run(["git", "tag", "v0.0.4"], cwd=repo, check=True)
        self.assertNotEqual(self._verify(base, repo, "v0.0.4", head).returncode, 0)

        subprocess.run(
            ["git", "tag", "-a", "v0.0.5", "-m", "crypto-service-sdk-rust v0.0.5"],
            cwd=repo,
            check=True,
        )
        self.assertNotEqual(self._verify(base, repo, "v0.0.5", head).returncode, 0)

        subprocess.run(
            [
                "git",
                "-c",
                f"user.signingkey={trusted_key}",
                "tag",
                "-s",
                "v0.0.6",
                "-m",
                "wrong subject",
            ],
            cwd=repo,
            check=True,
        )
        self.assertNotEqual(self._verify(base, repo, "v0.0.6", head).returncode, 0)

    def test_live_v0_0_40_tag_when_fetched(self) -> None:
        has_tag = _run(["git", "cat-file", "-t", "refs/tags/v0.0.40"], ROOT)
        has_main = _run(["git", "rev-parse", "--verify", "origin/main"], ROOT)
        if has_tag.returncode != 0 or has_main.returncode != 0:
            return
        ancestor = _run(["git", "merge-base", "--is-ancestor", "v0.0.40", "origin/main"], ROOT)
        if ancestor.returncode != 0:
            return
        sha = _run(["git", "rev-parse", "refs/tags/v0.0.40^{commit}"], ROOT).stdout.strip()
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        res = _run([str(SCRIPT), "v0.0.40"], ROOT, {"GITHUB_SHA": sha, "RUNNER_TEMP": str(tmp)})
        self.assertEqual(res.returncode, 0, res.stderr)


if __name__ == "__main__":
    unittest.main()
