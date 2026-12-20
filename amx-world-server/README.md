# AMX World dedicated server stage

1. `amx-world-server-build`: studio PC runner (labels windows, amx-build) builds UE 5.8 from source on D:, packages the Linux server at low priority, stops if `D:\AMX-Build\ON_AIR` exists. Setup: `runner/SETUP.md`.
2. `amx-world-server-deploy`: Docker image, trivy scan, push to GHCR, staging slot (UDP 7778) on the existing VPS runner, then production (UDP 7777) after PIT STOP approval on the `production` environment. `deploy/slot.sh` does health checks and auto-rollback.
3. `amx-world-server-watchdog`: restart, then roll back, then open an incident.

Needs Zohund before first run: runner installs on the PC, `/opt/amx-world/bin/slot.sh` + `compose.yml` on the VPS (root-owned, runner may sudo only that script), UDP 7777/7778 on the firewall, a backed-up staging copy of AMX World with a Server target (repo variable AMX_UPROJECT).
