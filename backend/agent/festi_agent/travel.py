from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Any

import httpx

from .utils import (
    ensure_aware,
    haversine_km,
    human_dt,
    iso,
    normalize_location,
    now_in,
    parse_datetime,
    human_date,
)

MODES = {
    "driving": {"speed_kmh": 28, "road_factor": 1.35, "label": "driving"},
    "cab": {"speed_kmh": 28, "road_factor": 1.35, "label": "cab"},
    "car": {"speed_kmh": 28, "road_factor": 1.35, "label": "driving"},
    "bike": {"speed_kmh": 30, "road_factor": 1.3, "label": "two-wheeler"},
    "two-wheeler": {"speed_kmh": 30, "road_factor": 1.3, "label": "two-wheeler"},
    "transit": {"speed_kmh": 18, "road_factor": 1.4, "label": "public transport"},
    "bus": {"speed_kmh": 18, "road_factor": 1.4, "label": "bus"},
    "train": {"speed_kmh": 40, "road_factor": 1.2, "label": "train"},
    "walking": {"speed_kmh": 4.8, "road_factor": 1.2, "label": "walking"},
    "walk": {"speed_kmh": 4.8, "road_factor": 1.2, "label": "walking"},
    "cycling": {"speed_kmh": 14, "road_factor": 1.2, "label": "cycling"},
}


def _loc(value: Any) -> dict[str, Any]:
    return normalize_location(value)


def _coords(loc: dict[str, Any]) -> tuple[float, float] | None:
    if "lat" in loc and "lng" in loc:
        try:
            return float(loc["lat"]), float(loc["lng"])
        except (TypeError, ValueError):
            return None
    return None


def _osrm_route(origin: dict[str, Any], destination: dict[str, Any], base_url: str | None) -> dict[str, Any] | None:
    if not base_url:
        return None
    start, end = _coords(origin), _coords(destination)
    if not start or not end:
        return None
    try:
        url = f"{base_url.rstrip('/')}/route/v1/driving/{start[1]},{start[0]};{end[1]},{end[0]}"
        response = httpx.get(url, params={"overview": "false"}, timeout=5.0)
        response.raise_for_status()
        route = response.json()["routes"][0]
        return {"distance_km": route["distance"] / 1000.0, "duration_minutes": route["duration"] / 60.0, "source": "osrm"}
    except Exception:
        return None


def _city_tokens(name: str) -> set[str]:
    stop = {"the", "and", "near", "at", "in", "road", "street", "hall", "house", "home", "venue"}
    return {token for token in re.findall(r"[a-z]+", (name or "").lower()) if len(token) > 2 and token not in stop}


def estimate_travel(
    origin: Any,
    destination: Any,
    mode: str = "driving",
    depart_at: str | datetime | None = None,
    arrive_by: str | datetime | None = None,
    buffer_minutes: int = 10,
    tz_name: str | None = None,
    osrm_base_url: str | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Estimate travel duration and departure time between two places.

    Uses OSRM when configured + coordinates are present, otherwise haversine distance
    or a same-city heuristic. Always clearly marked as an estimate.
    """
    start_loc, end_loc = _loc(origin), _loc(destination)
    mode_key = (mode or "driving").lower()
    profile = MODES.get(mode_key, MODES["driving"])
    now = ensure_aware(now, tz_name) if now else now_in(tz_name)
    notes: list[str] = []
    source = "heuristic"

    start_name = start_loc.get("name") or start_loc.get("address") or "starting point"
    end_name = end_loc.get("name") or end_loc.get("address") or "destination"

    if not end_name:
        return {"ok": False, "error": "Destination is required to estimate travel time."}

    if start_name and start_name.strip().lower() == end_name.strip().lower():
        distance_km, duration = 0.0, 0
        source = "same-place"
    else:
        osrm = _osrm_route(start_loc, end_loc, osrm_base_url) if profile["label"] == "driving" else None
        if osrm:
            distance_km = osrm["distance_km"]
            duration = int(round(osrm["duration_minutes"]))
            source = osrm["source"]
            notes.append("Road route from the routing service; traffic can add time.")
        elif _coords(start_loc) and _coords(end_loc) and start_loc and end_loc:
            start, end = _coords(start_loc), _coords(end_loc)
            straight = haversine_km(start[0], start[1], end[0], end[1])
            distance_km = straight * profile["road_factor"]
            duration = int(round(distance_km / profile["speed_kmh"] * 60))
            source = "haversine"
            notes.append("Estimated from map coordinates without live traffic.")
        else:
            start_tokens, end_tokens = _city_tokens(start_name), _city_tokens(end_name)
            if start_name and end_name and start_tokens and end_tokens and not (start_tokens & end_tokens):
                distance_km = 30.0
                notes.append("Cities or areas look different; assumed a 30 km inter-city trip.")
            elif not start_name:
                distance_km = 8.0
                notes.append("Starting point was not given; assumed an 8 km trip within the city.")
            else:
                distance_km = 9.0
                notes.append("Assumed a 9 km trip within the same city; add map coordinates for a closer estimate.")
            duration = int(round(distance_km / profile["speed_kmh"] * 60))
            source = "heuristic"

    duration_with_buffer = duration + max(0, int(buffer_minutes or 0))
    depart_dt = parse_datetime(depart_at, tz_name, now=now) if depart_at else None
    arrive_dt = parse_datetime(arrive_by, tz_name, now=now) if arrive_by else None

    result: dict[str, Any] = {
        "ok": True,
        "origin": start_name,
        "destination": end_name,
        "mode": profile["label"],
        "distance_km": round(distance_km, 1),
        "travel_minutes": duration,
        "buffer_minutes": max(0, int(buffer_minutes or 0)),
        "total_minutes": duration_with_buffer,
        "source": source,
        "notes": notes,
    }
    if depart_dt:
        arrival = depart_dt + timedelta(minutes=duration_with_buffer)
        result.update(
            depart_at=iso(depart_dt),
            depart_at_label=human_dt(depart_dt, tz_name),
            estimated_arrival=iso(arrival),
            estimated_arrival_label=human_dt(arrival, tz_name),
        )
    if arrive_dt:
        leave_by = arrive_dt - timedelta(minutes=duration_with_buffer)
        result.update(
            arrive_by=iso(arrive_dt),
            arrive_by_label=human_dt(arrive_dt, tz_name),
            depart_by=iso(leave_by),
            depart_by_label=human_dt(leave_by, tz_name),
            leave_in_minutes=int((leave_by - now).total_seconds() // 60),
        )
    if not depart_dt and not arrive_dt:
        result["note"] = "Give a start time or arrival time to get a leave-by recommendation."
    return result


def _event_bounds(event: dict[str, Any], tz_name: str | None) -> tuple[datetime | None, datetime | None]:
    start = parse_datetime(event.get("start"), tz_name)
    end = parse_datetime(event.get("end"), tz_name)
    if start and not end:
        end = start + timedelta(days=1) if event.get("all_day") else start + timedelta(hours=1)
    return start, end


def detect_conflicts(
    events: list[dict[str, Any]],
    tz_name: str | None = None,
    include_travel: bool = False,
    origin: Any = None,
    buffer_minutes: int = 10,
    osrm_base_url: str | None = None,
) -> list[dict[str, Any]]:
    """Find overlapping events and (optionally) tight travel transitions."""
    timed: list[dict[str, Any]] = []
    for event in events:
        if event.get("all_day"):
            continue
        start, end = _event_bounds(event, tz_name)
        if start and end:
            timed.append({"event": event, "start": start, "end": end})
    timed.sort(key=lambda item: item["start"])
    conflicts: list[dict[str, Any]] = []

    # Every overlapping pair (not only neighbours) so nested events are caught.
    overlapping_pairs: set[tuple[int, int]] = set()
    for i in range(len(timed)):
        for j in range(i + 1, len(timed)):
            prev, cur = timed[i], timed[j]
            prev_event, cur_event = prev["event"], cur["event"]
            overlap_minutes = int((min(prev["end"], cur["end"]) - max(prev["start"], cur["start"])).total_seconds() // 60)
            if overlap_minutes > 0:
                overlapping_pairs.add((i, j))
                conflicts.append(
                    {
                        "type": "overlap",
                        "severity": "high",
                        "event_a": {"id": prev_event.get("id"), "title": prev_event.get("title"), "start": iso(prev["start"]), "end": iso(prev["end"]), "location": prev_event.get("location")},
                        "event_b": {"id": cur_event.get("id"), "title": cur_event.get("title"), "start": iso(cur["start"]), "end": iso(cur["end"]), "location": cur_event.get("location")},
                        "overlap_minutes": overlap_minutes,
                        "message": f"'{cur_event.get('title')}' starts {overlap_minutes} min before '{prev_event.get('title')}' ends.",
                    }
                )

    if include_travel:
        for index in range(1, len(timed)):
            if (index - 1, index) in overlapping_pairs:
                continue
            prev, cur = timed[index - 1], timed[index]
            prev_event, cur_event = prev["event"], cur["event"]
            location_a = prev_event.get("location") or origin
            location_b = cur_event.get("location")
            if location_a and location_b:
                route = estimate_travel(
                    location_a, location_b, mode="driving",
                    arrive_by=cur["start"], buffer_minutes=buffer_minutes,
                    tz_name=tz_name, osrm_base_url=osrm_base_url,
                )
                if route.get("ok"):
                    depart_by = parse_datetime(route["depart_by"], tz_name)
                    if depart_by and depart_by < prev["end"]:
                        tight_minutes = int((prev["end"] - depart_by).total_seconds() // 60)
                        conflicts.append(
                            {
                                "type": "travel",
                                "severity": "medium" if tight_minutes <= 30 else "high",
                                "event_a": {"id": prev_event.get("id"), "title": prev_event.get("title"), "end": iso(prev["end"])},
                                "event_b": {"id": cur_event.get("id"), "title": cur_event.get("title"), "start": iso(cur["start"])},
                                "travel_minutes": route["travel_minutes"],
                                "depart_by": route["depart_by"],
                                "depart_by_label": route["depart_by_label"],
                                "tight_minutes": tight_minutes,
                                "message": f"To reach '{cur_event.get('title')}' on time you must leave '{prev_event.get('title')}' by {route['depart_by_label']}, {tight_minutes} min before it ends.",
                            }
                        )
    return conflicts


def plan_day(
    events: list[dict[str, Any]],
    day: date | None = None,
    origin: Any = None,
    tz_name: str | None = None,
    buffer_minutes: int = 10,
    osrm_base_url: str | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Order a day's events, add leave-by times and flag clashes."""
    now = ensure_aware(now, tz_name) if now else now_in(tz_name)
    if day:
        filtered = []
        for event in events:
            start, _ = _event_bounds(event, tz_name)
            if start and start.date() == day:
                filtered.append(event)
    else:
        filtered = list(events)
        day = (parse_datetime(filtered[0]["start"], tz_name).date() if filtered else now.date())

    all_day_events = [
        {"id": event.get("id"), "title": event.get("title"), "category": event.get("category")}
        for event in filtered if event.get("all_day")
    ]
    timed = []
    for event in filtered:
        if event.get("all_day"):
            continue
        start, end = _event_bounds(event, tz_name)
        if start and end:
            timed.append({"event": event, "start": start, "end": end})
    timed.sort(key=lambda item: item["start"])
    if not timed:
        return {
            "ok": True,
            "date": day.isoformat() if day else None,
            "date_label": human_date(day) if day else None,
            "itinerary": [],
            "all_day_events": all_day_events,
            "conflicts": [],
            "total_travel_minutes": 0,
            "recommendation": "No timed events on this day. A good day to keep free or plan around the all-day occasions.",
        }

    itinerary = []
    conflicts = []
    total_travel = 0
    previous = None
    previous_location = origin

    for index, item in enumerate(timed):
        event = item["event"]
        leave_by = None
        travel_info = None
        travel_minutes = 0
        if previous is not None:
            same_place = False
            prev_loc = normalize_location(previous["event"].get("location"))
            cur_loc = normalize_location(event.get("location"))
            if prev_loc and cur_loc and (
                (prev_loc.get("name") or "").strip().lower() == (cur_loc.get("name") or "").strip().lower()
                and (prev_loc.get("name") or "").strip()
            ):
                same_place = True
            if same_place:
                travel_minutes = 0
                leave_by = item["start"] - timedelta(minutes=buffer_minutes)
                travel_info = {"same_location": True, "travel_minutes": 0, "source": "same-place"}
            elif prev_loc or origin:
                route = estimate_travel(
                    previous_location, cur_loc, mode="driving", arrive_by=item["start"],
                    buffer_minutes=buffer_minutes, tz_name=tz_name, now=now,
                    osrm_base_url=osrm_base_url,
                )
                if route.get("ok"):
                    travel_minutes = route["total_minutes"]
                    leave_by = parse_datetime(route["depart_by"], tz_name)
                    travel_info = {
                        "origin": route["origin"], "destination": route["destination"],
                        "travel_minutes": route["travel_minutes"], "buffer_minutes": route["buffer_minutes"],
                        "source": route["source"], "notes": route["notes"],
                    }
            total_travel += travel_minutes
        elif origin and event.get("location"):
            route = estimate_travel(
                origin, event.get("location"), mode="driving", arrive_by=item["start"],
                buffer_minutes=buffer_minutes, tz_name=tz_name, now=now, osrm_base_url=osrm_base_url,
            )
            if route.get("ok"):
                total_travel += route["total_minutes"]
                travel_info = {
                    "origin": route["origin"], "destination": route["destination"],
                    "travel_minutes": route["travel_minutes"], "buffer_minutes": route["buffer_minutes"],
                    "source": route["source"], "notes": route["notes"], "from_start_location": True,
                }

        warnings: list[str] = []
        feasible = True
        leave_now_overdue = False
        if previous is not None:
            if item["start"] < previous["end"]:
                feasible = False
                overlap = int((min(previous["end"], item["end"]) - item["start"]).total_seconds() // 60)
                warnings.append(f"Overlaps '{previous['event'].get('title')}' by about {overlap} min.")
                conflicts.append({
                    "type": "overlap", "severity": "high",
                    "with_event_id": previous["event"].get("id"), "event_id": event.get("id"),
                    "message": warnings[-1],
                })
            elif leave_by and leave_by < previous["end"]:
                feasible = False
                late_by = int((previous["end"] - leave_by).total_seconds() // 60)
                warnings.append(f"Leave '{previous['event'].get('title')}' {late_by} min early to reach on time.")
                conflicts.append({
                    "type": "travel", "severity": "medium",
                    "with_event_id": previous["event"].get("id"), "event_id": event.get("id"),
                    "depart_by": iso(leave_by), "depart_by_label": human_dt(leave_by, tz_name),
                    "message": warnings[-1],
                })
            elif leave_by and leave_by < now and item["start"] > now:
                leave_now_overdue = True
                warnings.append("The recommended departure time has already passed.")
                feasible = False
        if not warnings and leave_by and item["start"] > now and leave_by < now:
            leave_now_overdue = True
            feasible = False
            warnings.append("You should already be on the way to make this event on time.")

        # Last event is not the one to leave early for; all-day events are informational.
        itinerary.append(
            {
                "order": index + 1,
                "event_id": event.get("id"),
                "title": event.get("title"),
                "category": event.get("category"),
                "start": iso(item["start"]),
                "end": iso(item["end"]),
                "start_label": human_dt(item["start"], tz_name),
                "end_label": human_dt(item["end"], tz_name),
                "all_day": bool(event.get("all_day")),
                "location": event.get("location") or {},
                "travel_from_previous": travel_info,
                "leave_by": iso(leave_by) if leave_by else None,
                "leave_by_label": human_dt(leave_by, tz_name) if leave_by else None,
                "leave_from": normalize_location(previous["event"].get("location")).get("name") if previous else normalize_location(origin).get("name") or None,
                "feasible": feasible,
                "leave_now_overdue": leave_now_overdue,
                "warnings": warnings,
            }
        )
        previous = item
        previous_location = event.get("location") or previous_location

    if conflicts:
        recommendation = "There are clashes. Consider arriving late / leaving one early, or move one event."
    elif len(itinerary) == 1:
        recommendation = "Only one timed event — no transitions to manage."
    else:
        recommendation = "All events fit. Leave by the suggested times to arrive on time."
    return {
        "ok": True,
        "date": day.isoformat() if day else None,
        "date_label": human_date(day) if day else None,
        "itinerary": itinerary,
        "all_day_events": all_day_events,
        "conflicts": conflicts,
        "total_travel_minutes": total_travel,
        "recommendation": recommendation,
    }
