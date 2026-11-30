#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Sebastien Rousseau
# SPDX-License-Identifier: Apache-2.0 OR MIT
#
# Verifies that a release tag is a signed annotated tag with subject
# `crypto-service-sdk-rust <tag>`, that its target commit is an ancestor
# of `origin/main`, and that its SSH signature verifies against
# `origin/main:KEYS.asc` written to `$RUNNER_TEMP` (never the checkout's
# working-tree `KEYS.asc`).
#
#   GITHUB_SHA=<commit> RUNNER_TEMP=/tmp/... scripts/verify-release-tag.sh v0.0.40
set -euo pipefail

tag="${1:?usage: verify-release-tag.sh <tag>}"
if [ "$(git cat-file -t "refs/tags/$tag" 2>/dev/null || true)" != tag ]; then
  echo "::error::$tag is a lightweight or missing tag; releases need a signed annotated tag" >&2
  exit 1
fi

tag_commit="$(git rev-parse --verify "refs/tags/$tag^{commit}")"
sha="${GITHUB_SHA:-$tag_commit}"
if [ "$sha" != "$tag_commit" ]; then
  echo "::error::GITHUB_SHA ($sha) does not match $tag commit ($tag_commit)" >&2
  exit 1
fi
if ! git merge-base --is-ancestor "$sha" origin/main; then
  echo "::error::$tag ($sha) is not on origin/main" >&2
  exit 1
fi

subject="$(git tag -l --format='%(contents:subject)' "$tag")"
if [ "$subject" != "crypto-service-sdk-rust $tag" ]; then
  echo "::error::tag message is '$subject', expected 'crypto-service-sdk-rust $tag'" >&2
  exit 1
fi
if ! git tag -l --format='%(contents:signature)' "$tag" | grep -q 'BEGIN SSH SIGNATURE'; then
  echo "::error::$tag carries no SSH signature" >&2
  exit 1
fi

tmp_dir="${RUNNER_TEMP:-}"
cleanup_dir=""
if [ -z "$tmp_dir" ]; then
  cleanup_dir="$(mktemp -d)"
  tmp_dir="$cleanup_dir"
fi
trap 'if [ -n "$cleanup_dir" ]; then rm -rf "$cleanup_dir"; fi' EXIT

keys_file="$tmp_dir/allowed_signers"
git show origin/main:KEYS.asc > "$keys_file"
git -c "gpg.ssh.allowedSignersFile=$keys_file" verify-tag "$tag"
