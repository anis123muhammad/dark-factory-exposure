# Factory Record — Exposure Stage 1

## 1. Purpose and scope

This file records how the three-seat BAND Desktop factory was configured and used to produce the Exposure Stage 1 result, along with the evidence and limitations reported by the team.

The factory is intended to demonstrate agent collaboration and produce a working service—not merely a chat transcript, prompt collection, or UI mockup. The human team configures and dispatches work, manages Git, runs Docker and the event harness, and reviews evidence. Challenge implementation is produced by the BAND coding agents.

This record covers **Exposure Stage 1 only**. It does not claim that Stages 2–4 are implemented or complete.

## 2. Factory seats and mandates

| Seat | Mandate | Harness / model family recorded in repository |
|---|---|---|
| Factory Coordinator | `mandates/factory-coordinator.md` | Claude Code |
| Dossier Builder | `mandates/dossier-builder.md` | Claude Code |
| Independent Reviewer | `mandates/independent-reviewer.md` | Codex |

The mandate files are the persistent role instructions. Stage-specific Exposure requirements belong in the dispatched task/specification, not in generic mandates.

The intended collaboration pattern is:
1. The coordinator receives the stage task and shared repository location.
2. Work is divided between implementation and review responsibilities.
3. Agents exchange context and deliverables through BAND room messages and handoffs.
4. The independent reviewer checks the result against the specification and reports evidence-based findings.
5. Implementation fixes are committed and verification is repeated during practice.
6. The human team records repository, build, harness, and submission evidence.

The room log (`room.json`) is the evidence artifact for the actual session. Reviewers should inspect the raw room log rather than infer reciprocal collaboration solely from the presence of three mandate files.

## 3. Human responsibilities

Human responsibilities are operational and evidentiary:

- Configure BAND seats, mandates, task dispatch, and the shared result repository.
- Keep the kickoff/specification source separate from the result repository.
- Inspect Git history, changed files, stage-folder completeness, and commit boundaries.
- Run clean Docker builds and the event-provided harness.
- Review QA output, failures, and the independent review.
- Maintain `README.md`, `FACTORY.md`, mandates, `room.json`, and `usage.json`.
- Check repository and room evidence for credentials before submission.

The final judged run must be autonomous after dispatch. Practice-time diagnosis and agent-directed fixes are not evidence that a human may intervene during the judged run.

## 4. Implementation and packaging history

The recorded Stage 1 implementation chain is:

```text
1d4100a → d8192ba → c453d42
```

- `1d4100a`: first commit in the recorded implementation chain.
- `d8192ba`: adds rejection of imported log lines with unknown callers.
- `c453d42`: validates exact imported log-line keys and route-allowed callers. This is the tested Stage 1 revision identified by the QA handoff.

The packaging/documentation commit is separate:

- `3f2d78e`: packages `FACTORY.md` and the `mandates/` directory while preserving `room.json`, `usage.json`, and the tested Stage 1 implementation.
- The handoff reports `git diff c453d42..3f2d78e -- stage-1/` as empty. Therefore the Stage 1 folder was unchanged between the tested implementation and the packaging commit.
- `4247943`: later telemetry cleanup; removes the incorrect Dec 20 `gpt-5.6-luna` entry from `usage.json`.

- `cd8d4f9`: documentation revision referenced in the demo video description.
- `71cfce2`: `main` head prior to this status update (after adding Section 13 disclosure, README link, and team roles).

The `main` branch head prior to this status update is `71cfce2` (following telemetry cleanup `4247943` and video-referenced docs commit `cd8d4f9`).

**Reproducibility rule:** cite `c453d42` when referring to the tested Stage 1 implementation; cite `3f2d78e` when referring to the packaged documentation/factory snapshot; cite `4247943` only for the subsequent telemetry cleanup. Do not call these one interchangeable “tested commit.”

## 5. Run window and time accounting

The team handoff records the run window as:

**22 December 2026, 04:44 PM–05:43 PM PKT**

This is **59 minutes of elapsed wall-clock time**. It is not a measurement of active human work, agent execution time, or model runtime. No such finer-grained timing should be inferred from this window.

## 6. QA evidence reported by Larry

The results below are transcribed from the QA handoff and are attributed to that report. They should not be represented as an independent rerun by the documentation author.

### 6.1 Reported PASS checks at `c453d42`

| Area | Reported result |
|---|---|
| Clean container build | Stage 1 Docker build with `--no-cache` and successful boot |
| Health check, `PORT=8080` | HTTP 200; 0.428 s |
| Health check, `PORT=9090` | HTTP 200; 0.515 s |
| Network-isolated health check | HTTP 200; 0.379 s with `--network none`, `PORT=9090`, outbound blocked |
| Abrupt restart durability | 10/10; state, rotated tokens, replays, and identical export reportedly survived |
| Section 13 export/import/reset | Passed; 12 tampered documents returned HTTP 422 and application state remained unchanged |
| API contract and concurrency | Passed |
| Concurrent write/retry | 50-way test passed; reported maximum latency 0.074 s |

### 6.2 Reported package-harness checks at `3f2d78e`

The official offline harness reportedly passed:
- Gate 1.
- Gate 2.
- The mandate portion of Gate 4.

The handoff reports exit code `0` in UTF-8 mode.

### 6.3 Secrets review

The QA handoff reports a PASS for a secrets scan across repository files and the five-commit history.

This is recorded as **QA-reported PASS**, not as a new independent scan performed while editing these documents. Any final submission process should retain the scan output or rerun the approved scanner against the exact final repository state.

## 7. Open verification gaps

### 7.1 Official isolated Gate 3 — NOT RUN

The official isolated command was reported as:

```bash
harness run --track exposure --all --mode isolated
```

The attempt exited with code `3` and a `ConnectTimeout` on the custom internal Docker network. The QA report attributed the issue to Windows-host Docker networking / an `iptables FORWARD DROP` condition.

Interpretation:
- This is **not a Gate 3 PASS**.
- It is also **not evidence that the Exposure service itself failed the Gate 3 assertions**; the reported attempt failed at the network/connectivity layer.
- The official isolated run remains outstanding and should be rerun on a clean Linux or WSL2 Docker host.

### 7.2 Host-mode result does not replace isolated mode

An unofficial `--mode host` run reportedly passed `8/8` on both `c453d42` and `3f2d78e`. Record this only as supplementary evidence. It does not satisfy or replace the official isolated Gate 3 requirement.

### 7.3 Maximum data-envelope test — NOT RUN

The full maximum data-envelope scenario was not run:

- 20 teams
- 300 deployments
- 3,000 releases
- 600 advisories

Do not claim capacity or performance at this maximum envelope without a completed test and retained output.

### 7.4 Presentation artifacts

PDF deck (~5 MB) is ready, and the demo video is live at `https://youtu.be/IpsJvYQyhJc` (3:50, Unlisted).

## 8. Usage telemetry and accounting gap

The team reported four local JSONL logs for 22 December:
- Three Claude Code logs.
- One Codex log.

However, running:

```bash
python -m harness usage
```

returned `0 session(s)` for both folders.

Consequences:
- `usage.json` records `sessions: 0`.
- `usage.json` has an empty `models` map.
- Parsed token totals, model totals, and cost are unavailable.
- The empty parser output must not be interpreted as proof of zero model usage.
- No token or cost figures should be invented or estimated from the elapsed wall-clock window.

A stale/mismatched Dec 20 `gpt-5.6-luna` usage entry was removed in commit `4247943`. The resulting `usage.json` is clean of that incorrect entry, but the telemetry gap remains unresolved until the JSONL logs can be parsed or otherwise reconciled using the official usage procedure.

## 9. Repository package checklist

Expected result-repository layout:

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

The repository layout was checked against this expected structure in the team handoff. A final reviewer should verify the exact tree at the final submission SHA, not rely only on this documentation.

## 10. Failure handling and recovery

The factory's intended practice-time recovery loop is:

1. Capture the failing command, exit code, and relevant output.
2. Identify whether the failure is in application behavior, container build/run, harness setup, or host networking.
3. Send the evidence and acceptance criteria to the responsible BAND seat.
4. Have the agent investigate and commit a scoped fix.
5. Rebuild from a clean state and rerun the relevant check.
6. Ask the independent reviewer to verify the corrected behavior.
7. Record the fix commit and the exact verification result.

For the isolated Gate 3 timeout, the next action is to rerun the official isolated command on a clean Linux/WSL2 Docker host and preserve the complete output. Do not relabel the prior timeout as a pass.

For the usage parser gap, preserve the original JSONL logs, validate the expected log format and parser invocation, and update `usage.json` only from reproducible parsed evidence.

## 11. Current readiness statement

| Item | Status |
|---|---|
| Stage 1 implementation at `c453d42` | Tested per QA handoff |
| Stage 1 unchanged in packaging commit `3f2d78e` | Reported empty Stage 1 diff |
| Packaging / documentation commit `3f2d78e` | Recorded |
| Telemetry cleanup `4247943` | Recorded |
| Video-referenced docs commit `cd8d4f9` | Recorded (referenced in demo video description) |
| `main` head `71cfce2` (prior to this update) | Recorded (Section 13 disclosure + README link + team roles) |
| Gates 1 and 2, mandate portion of Gate 4 | Reported PASS on packaged revision |
| Official isolated Gate 3 | **NOT RUN** |
| Maximum data-envelope test | **NOT RUN** |
| Secrets scan | QA-reported PASS; preserve/re-run evidence at final SHA |
| Usage tokens / cost | Unavailable; parser returned zero sessions |
| Presentation PDF/video | PDF (~5 MB) ready; video live (`https://youtu.be/IpsJvYQyhJc`, 3:50, Unlisted) |

**Overall status: HOLD.** The Stage 1 implementation has reported passing evidence, but the official isolated Gate 3 run and remaining submission items must be completed before claiming full readiness.

## 12. Evidence discipline

- Attribute QA results to Larry's report unless the raw output is available and independently checked.
- Keep c453d42, 3f2d78e, 4247943, cd8d4f9, and 71cfce2 distinct.
- Distinguish a failed test assertion from an infrastructure/connectivity failure.
- Never substitute host-mode success for isolated-mode verification.
- Never invent model, token, cost, or active-work-time metrics.
- Preserve raw room, harness, Docker, and secrets-scan evidence with the final submission.

## 13. Autonomy & Prior Submission Disclosure

*Human-input sequence (room.json):* 11:48:42 UTC pre-dispatch roster check; 11:49:59 UTC Stage 1 dispatch (1d4100a built 11:53:57 UTC); 12:32:53 UTC follow-up asking the Coordinator to have Reviewer and Builder exchange @handle replies in the room (Gate 2); 12:33–12:43 UTC two unrewritten §13 repair commits (d8192ba, c453d42) and two approved "Permission needed" prompts from Independent Reviewer (12:36:45 and 12:41:46 UTC).

We recognise the post-dispatch follow-up and permission approvals are human input beyond the single dispatch and may affect autonomy scoring. An eligibility ruling was requested from the organizers before submission; no reply arrived before the deadline, so the full sequence is disclosed here transparently.

*Prior Dossier submission:* An earlier Dark Factory Dossier (Stage 1) submission was created separately in its own repository. This Exposure Stage 1 submission uses a fresh repository, room, and evidence chain, with no Dossier code or evidence reused.

