# Dark Factory — Exposure Stage 1

A three-seat BAND Desktop software factory and its Stage 1 implementation of **Exposure**, a security and software-inventory service.

> **Submission status:** Stage 1 implementation was tested at `c453d42`. The submission package was assembled at `3f2d78e`. These are intentionally recorded as separate revisions. The official isolated Gate 3 run remains **NOT RUN**; see [QA status](#qa-and-verification-status).

## Contents

- [What is Exposure?](#what-is-exposure)
- [Stage 1 scope](#stage-1-scope)
- [Factory and agent seats](#factory-and-agent-seats)
- [Repository layout](#repository-layout)
- [Run locally with Docker](#run-locally-with-docker)
- [Verify the service](#verify-the-service)
- [QA and verification status](#qa-and-verification-status)
- [Revision and evidence record](#revision-and-evidence-record)
- [Telemetry limitations](#telemetry-limitations)
- [Security and submission notes](#security-and-submission-notes)

## What is Exposure?

Exposure is a security and software-inventory service for an organization. It records the software packages used by deployments, receives security advisories about vulnerable versions, identifies affected deployments, calculates exposure risk, and proposes upgrades that fit maintenance windows.

The service recommends patch actions; it does not install upgrades itself.

## Stage 1 scope

Stage 1 is the **Core API** stage. Its purpose is to provide the backend foundation for inventory, releases, advisories, scans, exposure/risk calculations, and patch planning.

The Stage 1 deliverable is an API service. A browser dashboard is not required for this stage. Later-stage features—additional package ecosystems, dashboard UI, dependency-aware planning, and advanced advisory/history events—must not be represented as completed Stage 1 functionality.

## Factory and agent seats

The factory uses three distinct BAND seats with separate mandates:

| Seat | Mandate file | Assigned role / harness |
|---|---|---|
| Factory Coordinator | `mandates/factory-coordinator.md` | Claude Code |
| Dossier Builder | `mandates/dossier-builder.md` | Claude Code |
| Independent Reviewer | `mandates/independent-reviewer.md` | Codex |

The human team configures the room, dispatches the stage task, checks repository history, runs Docker and the event harness, and reviews evidence. The BAND agents are responsible for producing the challenge implementation and coordinating implementation/review work in the room.

The final judged run is expected to be autonomous after task dispatch. Practice-time debugging and verification should not be confused with live human assistance during a judged run.

## Repository layout

```text
.
├── README.md
├── FACTORY.md
├── mandates/
│   ├── factory-coordinator.md
│   ├── dossier-builder.md
│   └── independent-reviewer.md
├── room.json
├── usage.json
└── stage-1/
    ├── Dockerfile
    ├── RUN.md
    └── app.py
```

`README.md` explains the product and how to run it. `FACTORY.md` records factory setup, workflow, evidence, QA, revision boundaries, and known gaps. The mandate files define the persistent roles of the three seats. `room.json` is the room evidence artifact, and `usage.json` is the machine-readable usage record.

## Run locally with Docker

Requirements:

- Docker installed and running.
- A terminal opened at the repository root.

Build the Stage 1 image:

```bash
docker build --no-cache -t exposure-stage1 ./stage-1
```

Start the service:

```bash
docker run --rm -e PORT=8080 -p 8080:8080 exposure-stage1
```

The service listens on the port supplied through `PORT`. The documented default example uses port `8080`.

For a second local port, map host port `9090` to container port `9090` and set `PORT=9090`:

```bash
docker run --rm -e PORT=9090 -p 9090:9090 exposure-stage1
```

See [`stage-1/RUN.md`](stage-1/RUN.md) for the concise judge/harness run instructions. The service uses a request journal at `/app/data/journal.log`; the run instructions describe it as fsynced and replayed at startup so state can survive abrupt container restarts.

## Verify the service

After starting the container, check its health endpoint:

```bash
curl -i http://localhost:8080/health
```

Expected result from the recorded QA run: HTTP `200`.

For full challenge verification, use the event-provided harness and the official Stage 1 specification. A health check alone is not proof of complete specification compliance.

## QA and verification status

The following results are transcribed from the team's QA handoff/report. They are not a claim that every check was independently rerun while preparing this documentation.

### Reported PASS results at tested revision `c453d42`

- Clean Stage 1 Docker build using `--no-cache`, followed by successful service boot.
- `GET /health` returned HTTP `200` in the recorded runs:
  - `0.428 s` with `PORT=8080`.
  - `0.515 s` with `PORT=9090`.
  - `0.379 s` with `--network none`, `PORT=9090`, and outbound networking blocked.
- Abrupt-restart durability: `10/10`; state, rotated tokens, replays, and identical export reportedly survived.
- Section 13 export/import/reset checks passed. Twelve tampered documents reportedly returned HTTP `422` while application state remained unchanged.
- API contract and concurrency checks passed.
- A 50-way concurrent write/retry test passed; reported maximum latency was `0.074 s`.
- The official offline harness on packaged revision `3f2d78e` reportedly passed Gates 1 and 2 and the mandate portion of Gate 4 (exit code `0`, UTF-8 mode).
- Secrets scan across repository files and the five-commit history was reported as PASS by the QA handoff. This documentation does not claim an independent second scan.

### Not run / still open

- **Official isolated Gate 3: NOT RUN.** The reported command, `harness run --track exposure --all --mode isolated`, exited `3` with a `ConnectTimeout` on the custom internal Docker network. The QA report attributed the environment issue to Windows-host Docker networking / an `iptables FORWARD DROP` condition. This is neither a Gate 3 PASS nor a product FAIL. Re-run on a clean Linux or WSL2 Docker host.
- An unofficial `--mode host` run reportedly passed `8/8` on both `c453d42` and `3f2d78e`. This does **not** replace the official isolated Gate 3 run.
- The full maximum data-envelope test (20 teams / 300 deployments / 3,000 releases / 600 advisories) was not run.
**Submission artifacts:** PDF deck (~5 MB) is ready, and the demo video is live at [https://youtu.be/IpsJvYQyhJc](https://youtu.be/IpsJvYQyhJc) (3:50, Unlisted)
  
**Overall gate position:** **HOLD** pending the official isolated Gate 3 run. Do not describe the overall submission as fully verified until the outstanding checks are completed.

## Revision and evidence record

Keep the implementation test point separate from the packaging point:

| Revision | Meaning |
|---|---|
| `1d4100a` | First commit in the recorded Stage 1 implementation chain |
| `d8192ba` | Rejects imported log lines with unknown callers |
| `c453d42` | Tested Stage 1 implementation; validates exact imported log-line keys and route-allowed callers |
| `3f2d78e` | Packaging commit adding factory documentation/mandates while preserving the tested Stage 1 folder |
| `4247943` | Follow-up telemetry cleanup; removed the incorrect Dec 20 `gpt-5.6-luna` usage entry |

The implementation chain is recorded as `1d4100a → d8192ba → c453d42`. The reported comparison `git diff c453d42..3f2d78e -- stage-1/` was empty, meaning no Stage 1 files changed between the tested implementation and the packaging commit.

The current `main` revision observed after the telemetry cleanup was `4247943`. For a reproducible reference to the Stage 1 test result, use `c453d42`; for the assembled documentation/package snapshot, use `3f2d78e`. Do not conflate either with the later telemetry-only cleanup commit.

## Telemetry limitations

Four local JSONL logs were reported for the run window: three Claude Code logs and one Codex log. However, `python -m harness usage` returned `0 session(s)` for both folders.

As a result:

- `usage.json` currently records `sessions: 0` and an empty `models` map.
- No defensible token total, model-usage total, or cost figure is available from the parser output.
- The stale/mismatched Dec 20 `gpt-5.6-luna` entry was removed in commit `4247943`.
- Do not interpret the empty model map as proof that no model usage occurred.

The only time figure available in the handoff is the elapsed run window: **22 December 2026, 04:44 PM–05:43 PM PKT (59 minutes wall-clock elapsed)**. This is not measured active coding time or model runtime.

## Security and submission notes

- Do not commit API keys, access tokens, passwords, `.env` files, or credentials embedded in room logs.
- Keep the official isolated Gate 3 status explicit; host-mode results are not a substitute.
- Preserve `room.json`, `usage.json`, mandates, and the complete Stage 1 folder in the result repository.
- Check that each claimed stage is independently buildable and runnable. Only Stage 1 is claimed here.
- The final judged run must follow the event's autonomy rules.
- **Disclosure:** See [Autonomy & Prior Submission Disclosure in `FACTORY.md`](FACTORY.md#13-autonomy--prior-submission-disclosure) for the full `room.json` human-input sequence and separate disclosure of the earlier Dossier submission.



## Human Team & Roles
- **Muhammad Anis** (`anis123muhammad`) — Factory Lead: room setup, Stage 1 dispatch, GitHub management, usage log audit, and final submission.
- **Larry D. Ross** (`ldr-Fulcrum`) — Technical QA & Verification: clean Docker builds, `--network none`, restart durability, §13 tamper repros, concurrency, and secrets scan.
- **Raghvendra Dubey** (`raghvendradubey01`) — Documentation & Package Review: `README.md`, `FACTORY.md`, revision boundary tracking, and offline layout/gate review.
- **DengYan He** (`hed1an`) — Media & Submission Deck: final PDF presentation (~5 MB) and demo video.

## Current status at documentation time

- Stage 1 implementation: tested at `c453d42` according to the QA handoff.
- Package/documentation snapshot: `3f2d78e`.
- Follow-up telemetry cleanup: `4247943`.
- Official isolated Gate 3: **NOT RUN**.
- Overall readiness: **HOLD** until the remaining official verification and submission items are completed.
