"""TodayService: ranked attention cards computed from existing stores.

Card contract (spec page 25): title / why_now / scope / evidence refs /
next action. Groups, in ranking order: authority (pending decisions,
failed jobs) < deadline (due/overdue, approaching commitments) <
commitment (active-project focus, blocked work) < suggestion (proposed
tasks). Dismissals persist per card id; a dismissed suggestion stays gone
until its underlying signal changes identity.
"""

from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

from haven.attention.domain import attention_item_from_projection

_GROUP_RANK = {"authority": 0, "deadline": 1, "commitment": 2, "suggestion": 3}

_DEFAULT_CLOCK = lambda: datetime.now(timezone.utc)  # noqa: E731


def _aware_now(clock) -> datetime:
    value = clock()
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Today clock must return a timezone-aware datetime")
    return value


class TodayService:
    def __init__(
        self,
        *,
        director,
        identity,
        tasks_store,
        projects_store,
        comms,
        model_jobs,
        dismiss_path: str | Path,
        clock=_DEFAULT_CLOCK,
    ) -> None:
        self._director = director
        self._identity = identity
        self._tasks = tasks_store
        self._projects = projects_store
        self._comms = comms
        self._model_jobs = model_jobs
        self._dismiss_path = Path(dismiss_path)
        self._clock = clock
        self._lock = threading.Lock()
        self._dismissed = self._load_dismissed()

    def set_director(self, director) -> None:
        self._director = director

    def _load_dismissed(self) -> set[str]:
        try:
            data = json.loads(self._dismiss_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return set()
        if not isinstance(data, dict):
            return set()
        return {str(item) for item in data.get("dismissed", [])}

    def _save_dismissed(self) -> None:
        self._dismiss_path.parent.mkdir(parents=True, exist_ok=True)
        self._dismiss_path.write_text(
            json.dumps({"dismissed": sorted(self._dismissed)}, indent=2), encoding="utf-8"
        )

    # -- the projection ------------------------------------------------------------

    def cards(self) -> dict:
        visible = self._identity.visible_scope_ids()
        now = _aware_now(self._clock)
        cards: list[dict] = []
        unavailable: set[str] = set()
        cards.extend(self._authority_cards(now, unavailable))
        cards.extend(self._deadline_cards(visible, now, unavailable))
        cards.extend(self._commitment_cards(visible, now))
        cards.extend(self._suggestion_cards(visible, now))
        live = [card for card in cards if card["card_id"] not in self._dismissed]
        live.sort(key=lambda card: (_GROUP_RANK[card["group"]], card["at"] or "", card["card_id"]))
        canonical = [self._with_attention(card, region="attention", now=now) for card in live]
        return {
            "ok": True,
            "cards": canonical,
            "attention_cards": [card["attention"] for card in canonical],
            "dismissed_count": len(self._dismissed),
            "complete": not unavailable,
            "unavailable_sources": sorted(unavailable),
        }

    def focus(self) -> dict:
        """The single highest-consequence continuation (spec 18): overdue
        work first, then due-today, then the most recently active project
        with open tasks. Reuses the same card shape `cards()` already
        produces so native rendering needs no second contract -- Needs You
        covers "what is blocked on me", this covers "what should I do
        first", and the two are never merged (spec 18's own rule)."""

        visible = self._identity.visible_scope_ids()
        now = _aware_now(self._clock)
        unavailable: set[str] = set()
        deadlines = [
            card for card in self._deadline_cards(visible, now, unavailable) if card["card_id"] not in self._dismissed
        ]
        overdue = sorted((c for c in deadlines if c["why_now"] == "Overdue"), key=lambda c: c["at"])
        due_today = sorted((c for c in deadlines if c["why_now"] == "Due today"), key=lambda c: c["at"])
        active_projects = sorted(
            (
                card
                for card in self._commitment_cards(visible, now)
                if card["card_id"].startswith("project:") and card["card_id"] not in self._dismissed
            ),
            key=lambda c: c["at"],
            reverse=True,
        )
        candidates = overdue + due_today + active_projects
        item = self._with_attention(candidates[0], region="focus", now=now) if candidates else None
        result = {"ok": True, "item": item, "complete": not unavailable, "unavailable_sources": sorted(unavailable)}
        if item is not None:
            result["attention_cards"] = [item["attention"]]
        return result

    def upcoming(self, *, limit: int = 6) -> dict:
        """Chronological, bounded, purely time-bound evidence (spec 19) --
        due tasks and calendar commitments only, never failures or blocked
        work (those belong to Needs You). Whichever condition `focus()`
        already surfaced as the one primary continuation is excluded here,
        so Today never renders the same underlying condition twice in one
        viewport (spec 3.4's dedup rule, applied across regions too)."""

        visible = self._identity.visible_scope_ids()
        now = _aware_now(self._clock)
        focus = self.focus()
        focus_id = (focus.get("item") or {}).get("card_id")
        unavailable = set(focus.get("unavailable_sources", ()))
        items = [
            card
            for card in self._deadline_cards(visible, now, unavailable)
            if card["card_id"] not in self._dismissed and card["card_id"] != focus_id
        ]
        items.sort(key=lambda c: c["at"])
        canonical = [self._with_attention(item, region="upcoming", now=now) for item in items[:limit]]
        return {
            "ok": True,
            "items": canonical,
            "attention_cards": [item["attention"] for item in canonical],
            "complete": not unavailable,
            "unavailable_sources": sorted(unavailable),
        }

    def dismiss(self, *, card_id: str | None) -> dict:
        if not isinstance(card_id, str) or not card_id.strip():
            return {"ok": False, "error": "a non-empty 'card_id' is required"}
        with self._lock:
            self._dismissed.add(card_id.strip())
            self._save_dismissed()
        return {"ok": True, "dismissed": card_id.strip()}

    # -- signal collectors ------------------------------------------------------------

    def _with_attention(self, card: dict, *, region: str, now: datetime) -> dict:
        enriched = dict(card)
        enriched["attention"] = attention_item_from_projection(
            enriched,
            region=region,
            scope_id=str(enriched.get("scope_id") or self._identity.personal_scope_id),
            now=now,
        ).to_dict()
        return enriched

    def _authority_cards(self, now: datetime, unavailable: set[str]) -> list[dict]:
        cards = []
        try:
            pending = self._director.state().get("pending")
            if not isinstance(pending, list):
                raise ValueError("invalid pending confirmation result")
        except Exception:
            pending = []
            unavailable.add("home_authority")
        for request in pending:
            if (not isinstance(request, dict) or not isinstance(request.get("request_id"), str) or
                    not request["request_id"].strip() or
                    (request.get("title") is not None and not isinstance(request.get("title"), str)) or
                    (request.get("detail") is not None and not isinstance(request.get("detail"), str)) or
                    (request.get("expires_at") is not None and not isinstance(request.get("expires_at"), str))):
                unavailable.add("home_authority")
                continue
            cards.append(
                {
                    "card_id": f"pending:{request['request_id']}",
                    "group": "authority",
                    "title": request.get("title", "A decision is waiting"),
                    "why_now": request.get("detail") or "Your approval is required before anything changes.",
                    "scope_id": self._identity.personal_scope_id,
                    "evidence_refs": [request["request_id"]],
                    "next_action": {"label": "Review in Home", "route": "home"},
                    "suggestion": False,
                    "at": request.get("expires_at") or "",
                }
            )
        try:
            jobs = self._model_jobs.list()
            if not isinstance(jobs, (list, tuple)):
                raise TypeError("invalid model job result")
        except Exception:
            jobs = ()
            unavailable.add("models")
        for job in jobs:
            try:
                state = job.state.value
                updated_at = job.updated_at
                if not isinstance(updated_at, datetime) or updated_at.tzinfo is None or updated_at.utcoffset() is None:
                    raise ValueError("model job time must be timezone-aware")
                if not isinstance(job.job_id, str) or not job.job_id.strip():
                    raise ValueError("model job identity is unavailable")
                if state != "failed":
                    continue
                title = f"Download failed: {job.manifest_id or job.url}"
                detail = job.error or "The model download failed and needs your decision."
                if not isinstance(detail, str):
                    raise ValueError("invalid model job detail")
            except (AttributeError, TypeError, ValueError):
                unavailable.add("models")
                continue
            cards.append(
                {
                    "card_id": f"job:{job.job_id}",
                    "group": "authority",
                    "title": title,
                    "why_now": detail,
                    "scope_id": self._identity.personal_scope_id,
                    "evidence_refs": [job.job_id],
                    "next_action": {"label": "Open models", "route": "models"},
                    "suggestion": False,
                    "at": updated_at.isoformat(),
                }
            )
        return cards

    def _deadline_cards(self, visible: tuple[str, ...], now: datetime, unavailable: set[str]) -> list[dict]:
        cards = []
        end_of_today = now.replace(hour=23, minute=59, second=59, microsecond=999999)
        for scope_id in visible:
            for task in self._tasks.list_by_scope(scope_id):
                if task.is_terminal or task.due_at is None or task.due_at > end_of_today:
                    continue
                overdue = task.due_at < now
                cards.append(
                    {
                        "card_id": f"task-due:{task.task_id}",
                        "group": "deadline",
                        "title": task.title,
                        "why_now": "Overdue" if overdue else "Due today",
                        "scope_id": scope_id,
                        "evidence_refs": [f"task:{task.task_id}"],
                        "next_action": {"label": "Open task", "route": "tasks"},
                        "suggestion": False,
                        "at": task.due_at.isoformat(),
                    }
                )
        try:
            calendar = self._comms.list_events()
            if not isinstance(calendar, dict) or calendar.get("ok") is not True:
                raise ValueError("calendar observation unavailable")
            events = calendar.get("events")
            if not isinstance(events, list):
                raise ValueError("calendar observation has invalid events")
            status = calendar.get("status")
            source_errors = calendar.get("source_errors")
            if (not isinstance(status, dict) or status.get("ok") is not True or
                    status.get("configured") is not True or not isinstance(source_errors, list) or source_errors or
                    not isinstance(status.get("sources"), list) or not status.get("sources") or
                    any(not isinstance(source, dict) or source.get("read") is not True
                        for source in status.get("sources", ()))):
                unavailable.add("calendar")
        except Exception:
            events = []
            unavailable.add("calendar")
        for event in events:
            try:
                start = datetime.fromisoformat(event["start_at"])
                if start.tzinfo is None or start.utcoffset() is None:
                    raise ValueError("calendar time must be timezone-aware")
                if not isinstance(event.get("event_id"), str) or not isinstance(event.get("title"), str) or not isinstance(event.get("resource_id"), str):
                    raise ValueError("calendar event is incomplete")
            except (AttributeError, KeyError, TypeError, ValueError):
                unavailable.add("calendar")
                continue
            if start < now or start > now + timedelta(hours=48):
                continue
            cards.append(
                {
                    "card_id": f"event:{event['event_id']}",
                    "group": "deadline",
                    "title": event["title"],
                    "why_now": f"Coming up: {event['start_at'][:16].replace('T', ' ')}"
                    + (f" · {event['location']}" if event.get("location") else ""),
                    "scope_id": self._identity.personal_scope_id,
                    "evidence_refs": [event["resource_id"]],
                    "next_action": {"label": "Open calendar", "route": "communications"},
                    "suggestion": False,
                    "at": event["start_at"],
                }
            )
        return cards

    def _commitment_cards(self, visible: tuple[str, ...], now: datetime) -> list[dict]:
        cards = []
        for scope_id in visible:
            for task in self._tasks.list_by_scope(scope_id):
                if task.state != "blocked" or task.is_terminal:
                    continue
                cards.append(
                    {
                        "card_id": f"task-blocked:{task.task_id}",
                        "group": "commitment",
                        "title": task.title,
                        "why_now": f"Blocked by {len(task.dependency_ids)} unfinished dependency(ies).",
                        "scope_id": scope_id,
                        "evidence_refs": [f"task:{task.task_id}"],
                        "next_action": {"label": "Open task", "route": "tasks"},
                        "suggestion": False,
                        "at": task.updated_at.isoformat(),
                    }
                )
            for project in self._projects.list_by_scope(scope_id):
                if project.status != "active":
                    continue
                tasks = [
                    task
                    for task in self._tasks.list_by_scope(scope_id)
                    if task.project_id == project.project_id
                ]
                open_tasks = [task for task in tasks if not task.is_terminal]
                if not open_tasks:
                    continue
                cards.append(
                    {
                        "card_id": f"project:{project.project_id}",
                        "group": "commitment",
                        "title": project.title,
                        "why_now": f"{len(open_tasks)} open task(s), "
                        f"{sum(1 for task in tasks if task.state == 'done')} done.",
                        "scope_id": scope_id,
                        "evidence_refs": [f"project:{project.project_id}"],
                        "next_action": {"label": "Open project", "route": "projects"},
                        "suggestion": False,
                        "at": project.updated_at.isoformat(),
                    }
                )
        return cards

    def _suggestion_cards(self, visible: tuple[str, ...], now: datetime) -> list[dict]:
        cards = []
        for scope_id in visible:
            for task in self._tasks.list_by_scope(scope_id):
                if task.state != "proposed":
                    continue
                cards.append(
                    {
                        "card_id": f"task-proposed:{task.task_id}",
                        "group": "suggestion",
                        "title": task.title,
                        "why_now": "Suggested by HAVEN — accept to make it a commitment.",
                        "scope_id": scope_id,
                        "evidence_refs": list(task.source_refs) or [f"task:{task.task_id}"],
                        "next_action": {"label": "Review in Tasks", "route": "tasks"},
                        "suggestion": True,
                        "at": task.created_at.isoformat(),
                    }
                )
        return cards


__all__ = ["TodayService"]
