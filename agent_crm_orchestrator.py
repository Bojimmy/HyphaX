#!/usr/bin/env python3
"""
Hybrid Agent CRM orchestrator for Hudson's Home Staging.

Implements:
- lead deduplication
- priority scoring and banding
- assignment and SLA setup
- immediate queue routing (P0/P1)
- escalation simulation based on ack timing
- orphan/overdue sweepers
- audit logging
"""

from __future__ import annotations

import argparse
import copy
import datetime as dt
import json
import os
from typing import Any, Dict, List, Tuple


PRIORITY_SLA_MINUTES = {
    "P0": 5,
    "P1": 30,
    "P2": 240,
    "P3": 1440,
}

ESCALATION_THRESHOLDS = {
    "P0": (5, 10),
    "P1": (30, 60),
    "P2": (240, 480),
    "P3": (1440, 2880),
}


def now_utc() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def parse_iso(value: str | None) -> dt.datetime:
    if not value:
        return now_utc()
    v = value.strip()
    if v.endswith("Z"):
        v = v[:-1] + "+00:00"
    return dt.datetime.fromisoformat(v)


def iso(ts: dt.datetime) -> str:
    return ts.astimezone(dt.timezone.utc).isoformat().replace("+00:00", "Z")


def norm_email(v: str | None) -> str:
    return (v or "").strip().lower()


def norm_phone(v: str | None) -> str:
    return "".join(ch for ch in (v or "") if ch.isdigit())


def norm_addr(v: str | None) -> str:
    return " ".join((v or "").lower().split())


def dedupe_leads(leads: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    deduped: List[Dict[str, Any]] = []
    index_by_key: Dict[str, int] = {}
    merge_events: List[Dict[str, Any]] = []

    for lead in leads:
        lead_copy = copy.deepcopy(lead)
        keys = []
        email = norm_email(lead_copy.get("email"))
        phone = norm_phone(lead_copy.get("phone"))
        addr = norm_addr(lead_copy.get("property_address"))
        if email:
            keys.append(f"email:{email}")
        if phone:
            keys.append(f"phone:{phone}")
        if addr:
            keys.append(f"addr:{addr}")

        existing_idx = None
        for k in keys:
            if k in index_by_key:
                existing_idx = index_by_key[k]
                break

        if existing_idx is None:
            lead_copy.setdefault("notes", [])
            lead_copy.setdefault("merge_history", [])
            deduped.append(lead_copy)
            idx = len(deduped) - 1
            for k in keys:
                index_by_key[k] = idx
        else:
            canonical = deduped[existing_idx]
            duplicate_id = lead_copy.get("lead_id", "unknown")
            canonical.setdefault("merge_history", []).append(duplicate_id)
            canonical.setdefault("notes", [])

            # Merge non-empty fields into canonical if missing.
            for field in [
                "name",
                "email",
                "phone",
                "property_address",
                "service_type",
                "timeline_days",
                "budget_usd",
                "property_sqft",
                "decision_ready",
                "service_fit",
                "source",
                "urgency_flag",
            ]:
                if canonical.get(field) in (None, "", 0, False) and lead_copy.get(field) not in (None, "", 0, False):
                    canonical[field] = lead_copy[field]

            notes = lead_copy.get("notes", [])
            if isinstance(notes, list):
                canonical["notes"].extend(notes)

            merge_events.append(
                {
                    "canonical_lead_id": canonical.get("lead_id"),
                    "merged_lead_id": duplicate_id,
                    "reason": "dedupe_match",
                }
            )

    return deduped, merge_events


def _score_timeline(days: int | float | None) -> int:
    if days is None:
        return 0
    d = int(days)
    if d <= 3:
        return 35
    if d <= 7:
        return 25
    if d <= 14:
        return 15
    if d <= 30:
        return 8
    return 0


def _score_budget(budget: int | float | None) -> int:
    if budget is None:
        return 0
    b = float(budget)
    if b >= 25000:
        return 25
    if b >= 15000:
        return 15
    if b >= 8000:
        return 8
    return 0


def _score_sqft(sqft: int | float | None) -> int:
    if sqft is None:
        return 0
    s = float(sqft)
    if s >= 5000:
        return 20
    if s >= 3000:
        return 10
    return 0


def classify_priority(score: int) -> str:
    if score >= 85:
        return "P0"
    if score >= 70:
        return "P1"
    if score >= 50:
        return "P2"
    return "P3"


def score_lead(lead: Dict[str, Any]) -> Tuple[int, List[Dict[str, Any]]]:
    factors: List[Dict[str, Any]] = []
    score = 0

    timeline_points = _score_timeline(lead.get("timeline_days"))
    if timeline_points:
        score += timeline_points
        factors.append({"factor": "timeline_days", "points": timeline_points})

    budget_points = _score_budget(lead.get("budget_usd"))
    if budget_points:
        score += budget_points
        factors.append({"factor": "budget_usd", "points": budget_points})

    sqft_points = _score_sqft(lead.get("property_sqft"))
    if sqft_points:
        score += sqft_points
        factors.append({"factor": "property_sqft", "points": sqft_points})

    if lead.get("decision_ready") is True:
        score += 10
        factors.append({"factor": "decision_ready", "points": 10})

    if lead.get("service_fit") is True:
        score += 10
        factors.append({"factor": "service_fit", "points": 10})

    source = (lead.get("source") or "").lower()
    if source in {"referral", "realtor", "repeat_client"}:
        score += 8
        factors.append({"factor": "source_referral_bonus", "points": 8})

    if lead.get("urgency_flag") is True:
        score += 15
        factors.append({"factor": "urgency_flag_bonus", "points": 15})

    if not norm_email(lead.get("email")) and not norm_phone(lead.get("phone")):
        score -= 10
        factors.append({"factor": "missing_contact_penalty", "points": -10})

    score = max(0, min(100, score))
    return score, factors


def assign_owner(priority_band: str, owners: Dict[str, str]) -> Tuple[str, str]:
    primary = owners.get("primary", "unassigned")
    backup = owners.get("backup", "backup_queue")
    if priority_band == "P0":
        return owners.get("p0_owner", primary), backup
    if priority_band == "P1":
        return owners.get("p1_owner", primary), backup
    return owners.get("default_owner", primary), backup


def run_scenario(scenario: Dict[str, Any]) -> Dict[str, Any]:
    ts_now = parse_iso(scenario.get("now"))
    leads_in = scenario.get("leads", [])
    owners = scenario.get("owners", {})
    ack_minutes_by_lead = scenario.get("ack_minutes_by_lead", {})

    audit_log: List[Dict[str, Any]] = []

    def audit(lead_id: str, event_type: str, details: Dict[str, Any]):
        audit_log.append(
            {
                "event_id": f"evt-{len(audit_log) + 1:04d}",
                "lead_id": lead_id,
                "event_type": event_type,
                "actor": "crm_orchestrator",
                "timestamp": iso(now_utc()),
                "details": details,
            }
        )

    deduped, merges = dedupe_leads(leads_in)
    for merge in merges:
        audit(merge["canonical_lead_id"], "dedupe_merge", merge)

    processed: List[Dict[str, Any]] = []
    tasks: List[Dict[str, Any]] = []
    escalations: List[Dict[str, Any]] = []
    orphan_leads: List[str] = []
    overdue_leads: List[str] = []

    priority_counts = {"P0": 0, "P1": 0, "P2": 0, "P3": 0}
    immediate_queue: List[str] = []

    for lead in deduped:
        lead_id = str(lead.get("lead_id", "unknown"))
        score, factors = score_lead(lead)
        band = classify_priority(score)
        priority_counts[band] += 1
        sla = PRIORITY_SLA_MINUTES[band]
        owner, owner_backup = assign_owner(band, owners)
        immediate = band in {"P0", "P1"}
        human_gate_required = band == "P0" or float(lead.get("budget_usd", 0) or 0) >= 25000

        if immediate:
            immediate_queue.append(lead_id)

        if not owner or owner == "unassigned":
            orphan_leads.append(lead_id)

        ack_mins = ack_minutes_by_lead.get(lead_id)
        if ack_mins is not None and ack_mins > sla:
            overdue_leads.append(lead_id)

        first_escalate, second_escalate = ESCALATION_THRESHOLDS[band]
        if ack_mins is None or ack_mins > first_escalate:
            escalations.append(
                {
                    "lead_id": lead_id,
                    "level": 1,
                    "target": owner_backup,
                    "at_minutes": first_escalate,
                    "reason": "ack_timeout",
                }
            )
            audit(lead_id, "escalation_level_1", escalations[-1])

        if ack_mins is None or ack_mins > second_escalate:
            escalations.append(
                {
                    "lead_id": lead_id,
                    "level": 2,
                    "target": owners.get("manager", "manager_queue"),
                    "at_minutes": second_escalate,
                    "reason": "ack_timeout",
                }
            )
            audit(lead_id, "escalation_level_2", escalations[-1])

        followup_due_at = ts_now + dt.timedelta(minutes=sla)

        record = {
            "lead_id": lead_id,
            "name": lead.get("name"),
            "email": lead.get("email"),
            "phone": lead.get("phone"),
            "property_address": lead.get("property_address"),
            "service_type": lead.get("service_type"),
            "timeline_days": lead.get("timeline_days"),
            "budget_usd": lead.get("budget_usd"),
            "property_sqft": lead.get("property_sqft"),
            "source": lead.get("source"),
            "priority_score": score,
            "priority_band": band,
            "priority_factors": factors,
            "sla_minutes": sla,
            "owner": owner,
            "owner_backup": owner_backup,
            "human_gate_required": human_gate_required,
            "stage": "ASSIGNED",
            "stage_history": [
                {"from": None, "to": "NEW", "at": iso(ts_now), "actor": "system", "reason": "intake"},
                {"from": "NEW", "to": "TRIAGED", "at": iso(ts_now), "actor": "qualification_agent", "reason": "priority_scored"},
                {"from": "TRIAGED", "to": "ASSIGNED", "at": iso(ts_now), "actor": "routing_agent", "reason": "owner_assigned"},
            ],
            "next_action": "Immediate follow-up" if immediate else "Standard follow-up",
            "followup_due_at": iso(followup_due_at),
            "notes": lead.get("notes", []),
            "merge_history": lead.get("merge_history", []),
        }
        processed.append(record)
        audit(lead_id, "lead_assigned", {"owner": owner, "priority_band": band, "score": score})

        tasks.append(
            {
                "task_id": f"TASK-{lead_id}",
                "lead_id": lead_id,
                "title": f"Follow up lead {lead_id}",
                "status": "OPEN",
                "priority_band": band,
                "assigned_to": owner,
                "sla_due_at": iso(followup_due_at),
                "immediate_attention": immediate,
            }
        )

    report = {
        "generated_at": iso(now_utc()),
        "scenario_name": scenario.get("scenario_name", "unnamed"),
        "input_lead_count": len(leads_in),
        "deduped_lead_count": len(processed),
        "priority_counts": priority_counts,
        "immediate_attention_queue": immediate_queue,
        "escalation_count": len(escalations),
        "orphan_count": len(orphan_leads),
        "overdue_count": len(overdue_leads),
    }

    return {
        "report": report,
        "leads": processed,
        "tasks": tasks,
        "escalations": escalations,
        "orphan_leads": orphan_leads,
        "overdue_leads": overdue_leads,
        "audit_log": audit_log,
    }


def report_markdown(result: Dict[str, Any]) -> str:
    r = result["report"]
    lines = [
        f"# Agent CRM Test Report: {r['scenario_name']}",
        "",
        f"- Generated: `{r['generated_at']}`",
        f"- Input leads: `{r['input_lead_count']}`",
        f"- Deduped leads: `{r['deduped_lead_count']}`",
        "",
        "## Priority Distribution",
        f"- P0: `{r['priority_counts']['P0']}`",
        f"- P1: `{r['priority_counts']['P1']}`",
        f"- P2: `{r['priority_counts']['P2']}`",
        f"- P3: `{r['priority_counts']['P3']}`",
        "",
        "## Safety Sweepers",
        f"- Immediate attention queue size: `{len(r['immediate_attention_queue'])}`",
        f"- Escalations: `{r['escalation_count']}`",
        f"- Orphans: `{r['orphan_count']}`",
        f"- Overdue: `{r['overdue_count']}`",
        "",
        "## Immediate Queue",
    ]
    for lead_id in r["immediate_attention_queue"]:
        lines.append(f"- `{lead_id}`")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Run Hybrid Agent CRM scenario")
    parser.add_argument("--input", required=True, help="Path to scenario JSON")
    parser.add_argument("--output", required=True, help="Path to output JSON")
    parser.add_argument("--report", required=True, help="Path to markdown report")
    args = parser.parse_args()

    with open(args.input, "r", encoding="utf-8") as f:
        scenario = json.load(f)

    result = run_scenario(scenario)

    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    os.makedirs(os.path.dirname(os.path.abspath(args.report)), exist_ok=True)

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)

    with open(args.report, "w", encoding="utf-8") as f:
        f.write(report_markdown(result))

    print(f"Wrote result JSON: {args.output}")
    print(f"Wrote report MD:  {args.report}")


if __name__ == "__main__":
    main()
