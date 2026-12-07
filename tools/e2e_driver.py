"""Drive an AIPAF mission against one target and print a compact audit trail.

usage: python e2e_driver.py <target> <steps> [objective]

Operator duties implemented here (nothing else):
  * start one mission in the declared scope;
  * approve every action that waits for approval (AIPAF_AUTO_APPROVE=1);
  * when the mission reports "stalled", decide -- as a human operator would --
    whether the mission keeps its learned state and continues under an explicit
    directive, or is abandoned. The decision is the framework call
    ``mission_manager.revive()``; the cap is AIPAF_MAX_REVIVALS (default 3).
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import time

from aipaf.cli import _build, _open_store, _update_graph
from aipaf.config import load_config


def show_actions(store, mission_id, since_id=None):
    rows = []
    for a in store.list("action", mission_id):
        if since_id is not None and a.get("id") == since_id:
            continue
        rows.append(a)
    return rows


async def _approve_pending(mm, store, mission_id: str) -> None:
    """Act as the operator: approve every action that is waiting for one."""
    for row in store.list("action", mission_id):
        if row.get("status") != "PENDING_APPROVAL":
            continue
        action_id, tool = row["id"], row["tool"]
        try:
            approved = await mm.executor.approve_and_run(mission_id, action_id)
            print(f"  APPROVED {action_id} tool={tool} -> {approved.status.value} "
                  f"err={(approved.error or '')[:120]}", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"  APPROVE_FAILED {action_id} tool={tool} "
                  f"{type(e).__name__}: {e}", flush=True)


async def _revive(mm, mission_id: str, reason: str, revivals: int) -> bool:
    """Operator decision after a stall: keep mission state, continue once more."""
    try:
        mm.revive(mission_id, reason=reason)
    except Exception as e:  # noqa: BLE001
        print(f"REVIVE_FAILED {type(e).__name__}: {e}", flush=True)
        return False
    print(f"  REVIVED #{revivals} reason={reason}", flush=True)
    return True


async def main() -> int:
    target = sys.argv[1]
    steps = int(sys.argv[2]) if len(sys.argv) > 2 else 6
    objective = os.environ.get("AIPAF_OBJECTIVE") or (
        sys.argv[3] if len(sys.argv) > 3 else (
            f"Authorized penetration test of {target}: run the full MITRE ATT&CK cycle - "
            "recon (ports/services/web fingerprints), enumeration, vulnerability validation, "
            "then exploitation to obtain a foothold, privilege escalation and persistence."
        )
    )
    max_revivals = int(os.environ.get("AIPAF_MAX_REVIVALS", "3"))

    cfg = load_config()
    store = _open_store(str(cfg.paths.db_path))
    model = os.environ.get("AIPAF_MODEL") or cfg.llm.model
    print(f"MODEL={model}", flush=True)
    mm, *_ = _build(store, "ollama", model, mission_id=None)

    # The operator declares the scope, not the mission: the URL the client gave
    # plus the host itself (any port) plus the host's own IP, because services
    # such as control panels, FTP and SSH listen on ports the URL never names.
    scope_targets = [target]
    host = target.split("://", 1)[-1].split("/", 1)[0].split(":", 1)[0].lower()
    if host:
        scope_targets.append(host)
    for extra in os.environ.get("AIPAF_SCOPE", "").split(","):
        extra = extra.strip()
        if extra and extra not in scope_targets:
            scope_targets.append(extra)

    mission = mm.create_mission(
        name=f"E2E {target}",
        objective=objective,
        scope={"targets": scope_targets},
    )
    print(f"SCOPE={scope_targets}", flush=True)
    print(f"MISSION={mission.id} target={target}", flush=True)

    seen: set[str] = set()
    revivals = 0
    provider_retries = 0
    for i in range(1, steps + 1):
        print(f"--- step {i} ---", flush=True)
        _t0 = time.time()
        try:
            actions = await mm.step(mission.id)
        except Exception as e:  # noqa: BLE001
            print(f"STEP_ERROR {type(e).__name__}: {e}", flush=True)
            break
        outcome = mm.last_step_outcome
        print(f"OUTCOME={outcome} actions={len(actions)} "
              f"elapsed={time.time() - _t0:.1f}s", flush=True)
        for a in actions:
            print(
                f"  {a.id} {a.status.value} tool={a.tool} tech={a.technique} "
                f"target={a.arguments.get('target') if isinstance(a.arguments, dict) else a.arguments}",
                flush=True,
            )
        seen.update(a.id for a in actions)
        try:
            n = _update_graph(store, mission.id)
            if n:
                print(f"  graph: +{n} paths", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"  graph error: {type(e).__name__}", flush=True)
        if os.environ.get("AIPAF_AUTO_APPROVE") == "1":
            await _approve_pending(mm, store, mission.id)
        cur = mm.get_mission(mission.id)
        print(f"  mission_status={cur.status} phase={(cur.budget or {}).get('phase')}", flush=True)

        if outcome == "stalled":
            if revivals < max_revivals:
                revivals += 1
                if await _revive(mm, mission.id, "operator auto-revive after stall", revivals):
                    continue
            print(f"  stalled and revivals exhausted ({revivals}/{max_revivals}) -> stop", flush=True)
            break
        if outcome in {"provider_error", "provider_timeout"} and provider_retries < 2:
            # A human operator does not close the engagement because one planning
            # request came back broken: they ask again. The runtime now repairs a
            # malformed tool call itself, so a repeat here means the provider is
            # genuinely unwell -- two retries, then stop and report.
            provider_retries += 1
            print(f"  PROVIDER_RETRY {provider_retries}/2 after {outcome}", flush=True)
            await asyncio.sleep(10)
            continue
        if outcome in {"stopped", "completed", "provider_error", "provider_timeout"}:
            print("  stopping the loop", flush=True)
            break

    print("=== ACTIONS (persisted) ===", flush=True)
    for a in store.list("action", mission.id):
        print(f"{a.get('status'):20s} {a.get('tool'):22s} {a.get('technique')}  {str(a.get('target'))[:60]}", flush=True)

    final = mm.get_mission(mission.id)
    print("=== KILL CHAIN ===", flush=True)
    print(json.dumps((final.budget or {}).get("kill_chain", {}), ensure_ascii=False)[:2000],
          flush=True)

    print("=== ENTITIES ===", flush=True)
    for kind in ("host", "port", "service", "technology", "vulnerability", "credential",
                 "session", "user", "attack_path", "observation"):
        items = store.list(kind, mission.id)
        print(f"{kind}: {len(items)}", flush=True)
        if kind in ("service", "technology", "vulnerability", "session", "credential"):
            for it in items[:12]:
                print("   ", json.dumps({k: it.get(k) for k in
                      ("name", "version", "product", "port", "host_address", "session_type",
                       "username", "severity", "title", "status") if it.get(k)}, ensure_ascii=False)[:200], flush=True)
    print("=== LAST EVENTS ===", flush=True)
    for row in store.audit_tail(mission.id, 40) if hasattr(store, "audit_tail") else []:
        print("   ", row, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
