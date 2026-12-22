# Exposure Stage 1

Build and start (stdlib Python only, no setup):

    docker build -t exposure-stage1 .
    docker run --rm -e PORT=8080 -p 8080:8080 exposure-stage1

State is an fsynced request journal at `/app/data/journal.log` (replayed on start), so it survives
abrupt restarts of the container. `GET /health` is `200` immediately.
