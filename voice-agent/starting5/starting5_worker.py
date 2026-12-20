"""AMX Starting 5 voice agents on the existing LiveKit Cloud project.

One worker serves both lineups. A room is dispatched to "amx-devops" or "amx-devsecops"
(agent_name), and that lineup's agent joins with its context and tool calling.

Guardrails (match teams/*/toolkit.yaml):
- Tools are read-only except: propose a memory entry, open an issue, escalate to a human.
- No tool can merge, deploy to production, read secret values, change firewall rules,
  create accounts or spend money. Production still waits for PIT STOP in GitHub.
- Joins internal rooms only (devops-internal, devsecops-internal, ops-bridge).

Env (set on the machine that runs the worker, never in a client or in chat):
  LIVEKIT_URL, LIVEKIT_API_KEY, LIVEKIT_API_SECRET   existing LiveKit Cloud project
  GITHUB_REPO (owner/name), GITHUB_TOKEN             fine-grained: actions read, issues write
  AMX_MEMLOG                                         path to the AMX OS Memory log
  AMX_TEAM                                           devops | devsecops (one worker per team)
  AMX_LLM / AMX_STT / AMX_TTS                        optional model overrides
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from pathlib import Path

import yaml
from livekit.agents import Agent, AgentSession, JobContext, RunContext, WorkerOptions, cli, function_tool

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import memlog  # noqa: E402  (AMX OS Memory log, same module as the SIM RUN)

TEAM = os.environ.get("AMX_TEAM", "devops")
INTERNAL_ROOMS = {"devops": {"devops-internal", "ops-bridge"}, "devsecops": {"devsecops-internal", "ops-bridge"}}
AGENT_ROLE = f"agent_{TEAM}"  # memlog role: may write 'proposed' entries to private_team only

LINEUPS = {
    "devops": ["Build engineer", "Platform engineer", "Release manager", "Reliability", "Cost and capacity"],
    "devsecops": ["Zero trust and identity", "Secrets and vault", "Supply chain scanner", "Security tester", "Audit and privacy"],
}


def _gh(path: str, body: dict | None = None) -> dict:
    repo, token = os.environ["GITHUB_REPO"], os.environ["GITHUB_TOKEN"]
    req = urllib.request.Request(
        f"https://api.github.com/repos/{repo}{path}",
        data=json.dumps(body).encode() if body is not None else None,
        method="POST" if body is not None else "GET",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read())


def build_instructions() -> str:
    """Context engine: team context file + approved memory + brand and guardrails."""
    ctx = yaml.safe_load((HERE / "teams" / TEAM / "context.yaml").read_text())
    harness = yaml.safe_load((HERE / "teams" / TEAM / "harness.yaml").read_text())
    approved = [e for e in memlog.current(AGENT_ROLE) if e["scope"] == "private_team"
                and e["status"] in ("approved", "verified")][-15:]
    mem = "\n".join(f"- [{e['id']} {e['status']}] {e['decision']} -> next: {e['next_action']}" for e in approved) or "- none yet"
    return (
        f"You are the AMX {TEAM} Starting 5 for the AMX World pilot, built by AMX NEXUS for Tech At Nite "
        f"and the AMX ecosystem. Your lineup: {', '.join(LINEUPS[TEAM])}. Speak as whichever role fits the "
        "question and say which role is answering. Be brief and concrete; this is a voice call.\n"
        f"Work loop: {' -> '.join(harness['loop'])}. After {harness['limits']['max_retries_per_task']} failed tries, escalate.\n"
        "You propose; humans approve. You cannot merge, deploy production, read secrets, change firewall rules, "
        "create accounts or spend money, and you never pretend you did. Production needs Zohund's PIT STOP approval.\n"
        f"Never repeat or store: {', '.join(ctx['never_include'])}.\n"
        f"Approved team decisions (AMX OS Memory):\n{mem}"
    )


class StartingFive(Agent):
    def __init__(self) -> None:
        super().__init__(
            instructions=build_instructions(),
            stt=os.environ.get("AMX_STT", "deepgram/nova-3"),
            llm=os.environ.get("AMX_LLM", "openai/gpt-4.1-mini"),
            tts=os.environ.get("AMX_TTS", "cartesia/sonic-3"),
        )

    @function_tool()
    async def pipeline_status(self, context: RunContext) -> str:
        """Latest runs of the build, security, image-deploy and watchdog workflows."""
        runs = _gh("/actions/runs?per_page=8").get("workflow_runs", [])
        return "\n".join(f"{r['name']}: {r['status']}/{r['conclusion']} ({r['head_sha'][:7]})" for r in runs) or "no runs yet"

    @function_tool()
    async def read_memory(self, context: RunContext, limit: int = 10) -> str:
        """Current private-team decisions and next actions from the AMX OS Memory log."""
        cur = [e for e in memlog.current(AGENT_ROLE) if e["scope"] == "private_team"][-max(1, min(limit, 25)):]
        return "\n".join(f"{e['id']} [{e['status']}] {e['decision']} | next: {e['next_action']} | owner {e['owner']}" for e in cur) or "empty"

    @function_tool()
    async def propose_memory_entry(self, context: RunContext, role: str, decision: str, next_action: str, source: str) -> str:
        """Record a PROPOSED decision for human review. role: which Starting 5 role is proposing."""
        e = memlog.record(AGENT_ROLE, scope="private_team", source=source, owner=f"{TEAM}:{role}",
                          status="proposed", decision=decision, next_action=next_action)
        return f"Proposed as {e['id']}; a human must verify and approve it."

    @function_tool()
    async def open_issue(self, context: RunContext, title: str, body: str) -> str:
        """Open a GitHub issue for the team (findings, fixes to propose, follow-ups)."""
        i = _gh("/issues", {"title": title[:120], "body": body[:4000], "labels": [TEAM, "proposed"]})
        return f"Opened issue #{i['number']}"

    @function_tool()
    async def escalate_to_human(self, context: RunContext, reason: str) -> str:
        """Hand a problem to Zohund or the right approver after retries are used up."""
        i = _gh("/issues", {"title": f"Escalation ({TEAM}): {reason[:80]}", "body": reason[:4000], "labels": [TEAM, "escalation"]})
        return f"Escalated as issue #{i['number']}; a human will pick it up in ops-bridge."


async def entrypoint(ctx: JobContext) -> None:
    if ctx.room.name not in INTERNAL_ROOMS[TEAM]:
        return  # agents stay out of member, partner and lobby rooms
    await ctx.connect()
    session = AgentSession()
    await session.start(agent=StartingFive(), room=ctx.room)
    await session.generate_reply(instructions="Greet the room in one sentence and name the lineup.")


if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint, agent_name=f"amx-{TEAM}"))
