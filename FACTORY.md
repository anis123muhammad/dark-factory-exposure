# Factory Overview

This repository contains the output of a reusable 3-seat BAND Desktop software factory.

## Seats & Mandates
- **Factory Coordinator** (mandates/factory-coordinator.md) — Claude Code
- **Dossier Builder** (mandates/dossier-builder.md) — Claude Code
- **Independent Reviewer** (mandates/independent-reviewer.md) — Codex

## Workflow
1. One clean dispatch provides the task and specification to the Factory Coordinator.
2. Seats coordinate exclusively via literal @handle messages inside the room.
3. Implementation commits to the target folder with Dockerfile and RUN.md.
4. Independent verification runs against the specification before reporting completion.

## Cost, Time & Failure Handling
- Measured token usage is recorded in usage.json.
- Detailed review notes and final measured figures will be updated from the verified room log and harness output.
