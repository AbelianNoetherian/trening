"""Calendar projections and portable, offline plan exports."""

import hashlib
from datetime import datetime, timezone

import pandas as pd

import block_plan


def schedule(sessions, registry, start, days=7, *, e1rm=None, overrides=None) -> list[dict]:
    if not 1 <= days <= 366:
        raise ValueError("Choose a calendar range of 1-366 days.")
    entries = []
    for date in pd.date_range(start, periods=days):
        plan = block_plan.resolve_todays_plan(sessions, registry, date, e1rm, overrides)
        session = plan.get("week_plan", {}).get(plan.get("slot"))
        logged = sessions.loc[sessions["date"].eq(date), "session_type"].dropna().tolist()
        entries.append({
            "date": date, "block": plan.get("block_key"), "week": plan.get("week"),
            "slot": plan.get("slot"), "session": session,
            "label": session["slot_name"] if session else ("Rest" if plan["in_block"] else "No plan"),
            "logged": logged, "deload": plan.get("is_deload", False),
            "test": plan.get("is_test", False),
            "note": plan.get("slot_override_reason") or plan.get("rest_day_note") or "",
        })
    return entries


def markdown(entries: list[dict]) -> str:
    lines = ["# Training plan", "", "Loads are reference starting points; follow the plan's effort and stop rules.", ""]
    for entry in entries:
        lines += [f"## {entry['date']:%a %d %b %Y} - {entry['label']}", ""]
        if entry["block"]:
            lines.append(f"Block {entry['block']} / week {entry['week']}")
        if entry["note"]:
            lines.append(entry["note"])
        session = entry["session"]
        if session:
            lines += [f"- **{label}:** {detail}" for label, detail in session["items"]]
            for label, items in session["fallback"]:
                lines += ["", f"### {label}", *[f"- **{name}:** {detail}" for name, detail in items]]
        lines.append("")
    return "\n".join(lines)


def _escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("\r\n", "\n").replace("\r", "\n").replace(
        "\n", "\\n"
    ).replace(";", "\\;").replace(",", "\\,")


def _fold(line: str) -> str:
    parts, current = [], ""
    for char in line:
        if len((current + char).encode("utf-8")) > 75:
            parts.append(current)
            current = " "
        current += char
    return "\r\n".join([*parts, current])


def calendar(entries: list[dict]) -> str:
    """RFC 5545 all-day events; stable IDs, escaped text, UTF-8-safe folding."""
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Trening//Planner v2//EN", "CALSCALE:GREGORIAN"]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for entry in entries:
        if not entry["session"]:
            continue
        key = f"{entry['date']:%Y%m%d}:{entry['block']}:{entry['slot']}"
        uid = hashlib.sha256(key.encode()).hexdigest()[:24]
        description = markdown([entry])
        lines += [
            "BEGIN:VEVENT", f"UID:{uid}@trening.local", f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{entry['date']:%Y%m%d}",
            f"DTEND;VALUE=DATE:{entry['date'] + pd.Timedelta(days=1):%Y%m%d}",
            f"SUMMARY:{_escape(entry['label'])}", f"DESCRIPTION:{_escape(description)}",
            "TRANSP:TRANSPARENT", "END:VEVENT",
        ]
    return "\r\n".join(_fold(line) for line in [*lines, "END:VCALENDAR"]) + "\r\n"
