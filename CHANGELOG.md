<!-- SPDX-FileCopyrightText: 2026 Sebastien Rousseau -->
<!-- SPDX-License-Identifier: Apache-2.0 OR MIT -->

# Changelog

All notable changes to this crate are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions move in
`0.0.1` steps, in lockstep with the Crypto Service SDKs.

## [0.0.42] - 2026-12-05

### Changed

- The crate moves to `0.0.42`, in lockstep with crypto-service
  `0.0.42`; there is no change to the client API or its behaviour.
- `ci/server.ref` advances to crypto-service `main` at `eaa8100`, the
  merge of its `0.0.42` work. The OpenAPI contract and the conformance
  kit are byte-identical to `0.0.41`, so `conformance/` is unchanged.
- Locked `pin-project-lite` moves from the yanked `0.2.17` to `0.2.19`
  in `Cargo.lock` and `fuzz/Cargo.lock`.

## [0.0.41] - 2026-11-30

### Added

- `docs/ASSURANCE.md`, the assurance case: threat model, trust
  boundaries, secure design principles and the weaknesses countered,
  each with its code or test; and `docs/security-review-2026-11.md`,
  the review against it.
- `docs/ROADMAP.md` covers the year to November 2027 and states the
  non-goals; `CONTRIBUTING.md` states what a review checks; ADR 5
  records the outcome of the `0.0.40` crates.io bootstrap publish.
- Every source file states its copyright in an `SPDX-FileCopyrightText`
  line.

### Changed

- Release files are reproducible: the release jobs package with the
  toolchain in `mise.toml`, and `scripts/dist.sh` writes the SBOM with
  the commit's timestamp, no random serial number and no build path.
  `docs/REPRODUCING.md` rebuilds a release and gives the expected
  checksums (0.0.40's `.crate` reproduces bit for bit).
- The publish job uses trusted publishing only (the bootstrap token path
  that published 0.0.40 is removed), and `scripts/verify-release-tag.sh`
  verifies that release tags target a commit on `main` and carry an SSH
  signature accepted by `origin/main:KEYS.asc`.
- `make versions` checks `fuzz/Cargo.lock` with `--locked` and verifies
  that runtime dependency versions match `Cargo.lock`.
- `ci/server.ref` advances to crypto-service `v0.0.41` (`a80399e`);
  locked dependencies move to `url` `2.5.9` (`RUSTSEC-2026-0592`),
  `zeroize` `1.9.2` and `regex` `1.13.2`.

### Fixed

- `send_raw` refuses a path that does not start with `/` with
  `Error::Config`, sending nothing. Appended to the base URL, a path such
  as `.evil.example/x` or `@evil.example/x` named another host, which
  then received the client's credentials.
- `ApiError`'s `Display` escapes control characters in the problem's
  `title` and `type` (`char::escape_default`), so server-written error
  text cannot inject newlines or terminal escape sequences into logs,
  while leaving `Problem`'s fields unchanged.
- `mkdocs.yml` omits the `API reference (main)` nav link until GitHub
  Pages is enabled.

## [0.0.40] - 2026-11-16

The first release: a typed client for crypto-server's v2 API at commit
`3e8ecfd` (`ci/server.ref`).

### Added

- `Client`, async on Tokio, with one method per v2 operation (59) and the
  probes `root`, `health`, `live` and `ready`; `blocking::Client` behind
  the `blocking` feature with the same methods.
- Request and answer types with the encodings the OpenAPI document
  states: `Hex`, `Base64`, and `SecretBytes` / `SecretString` for key
  material, passwords and plaintexts (zeroised on drop, redacted in
  `Debug`). `HpkeData` and `KmsEncryptRequest::bytes` never leave an
  encoding to the server's guess.
- The resilience contract shared by the SDKs: per-attempt `timeout`
  (30 s), overall `deadline`, `RetryPolicy` (off by default; full jitter;
  `Retry-After` honoured up to the maximum delay; stateful routes retried
  only after `429` or `503`), `traceparent` (fixed or per call), and a
  replaceable `Transport`.
- `Error::Api` with the RFC 9457 `Problem` (an `about:blank` stand-in for
  a body that is not one), `Error::Transport` with `timed_out`,
  `Error::Decode` naming only a position, `Error::Config`.
- `send_raw` for the v1 routes, `/metrics` and anything newer.
- The conformance kit vendored from crypto-service with its checksums,
  run through the typed methods against a live server (119 vectors),
  seven examples, criterion benches, two cargo-fuzz targets, and CI with
  coverage, complexity, cargo-deny, CodeQL, Scorecard and a release
  workflow publishing to crates.io.
