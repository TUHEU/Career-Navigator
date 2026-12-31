"""Cameroon services: travel planner, saved trips, health guidance, service queues and placements."""
from __future__ import annotations

import csv
import io
from typing import Any, Callable

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from ..compute import call
from ..engine import get_engine
from ..engine.domains.itineraries import TripStore
from ..engine.errors import NotFound
from ..security import audit, current_user, member, now_iso, require, uid
from ..store import store

router = APIRouter(prefix="/services", tags=["services"])
WAGE_FLOOR = 36270  # monthly minimum wage reference (XAF) used by the placements report


def run(fn: Callable[[], Any]):
    """Translate engine errors into clean HTTP errors."""
    try:
        return fn()
    except NotFound as exc:
        raise HTTPException(404, str(exc) or "Not found")
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(400, str(exc.args[0]) if exc.args else "Invalid request")


def _ctx(b: dict) -> tuple[float, bool, bool]:
    try:
        hour = float(b.get("hour", 9))
    except (TypeError, ValueError):
        raise HTTPException(400, "Hour must be a number")
    return max(0, min(23.75, hour)), bool(b.get("rain")), bool(b.get("weekend"))


# ---- compute-heavy endpoints run on the engine microservice (or in-process when ENGINE_URL is not set)
@router.get("/travel/meta")
def travel_meta(user: dict = Depends(current_user)):
    return call("travel_meta")


@router.post("/travel/search")
def travel_search(b: dict[str, Any], user: dict = Depends(current_user)):
    return call("travel_search", b)


@router.post("/travel/journey")
def travel_journey(b: dict[str, Any], user: dict = Depends(current_user)):
    return call("travel_journey", b)


@router.post("/travel/plan")
def travel_plan(b: dict[str, Any], user: dict = Depends(current_user)):
    return call("travel_plan", b)


@router.post("/travel/departure")
def travel_departure(b: dict[str, Any], user: dict = Depends(current_user)):
    return call("travel_departure", b)


@router.post("/travel/nearest")
def travel_nearest(b: dict[str, Any], user: dict = Depends(current_user)):
    return call("travel_nearest", b)


@router.post("/travel/recommend")
def travel_recommend(b: dict[str, Any], user: dict = Depends(current_user)):
    return call("travel_recommend", b)


# -------------------------------------------------------------------- trips
def _trip_summary(t: dict) -> dict:
    days = sorted({s["day"] for s in t["stops"]})
    return {**{k: t[k] for k in ("id", "title", "description", "start_date", "end_date", "shared", "updated_at")}, "stops": len(t["stops"]), "days": len(days),
            "cities": list(dict.fromkeys(s["city_name"] or s["city"] for s in t["stops"]))}


def _with_route(t: dict, b: dict) -> dict:
    e = get_engine()
    hour = float(b.get("hour", 9)) if isinstance(b.get("hour", 9), (int, float)) else 9
    return {**t, "route": e.national.itinerary_route(t["stops"], max(0, min(23.75, hour)), bool(b.get("rain")))}


def _stops(b: dict) -> list:
    return TripStore.clean_stops(b.get("stops") or [], get_engine().national.endpoint)


@router.get("/trips")
def trips(user: dict = Depends(member)):
    return {"trips": [_trip_summary(t) for t in get_engine().trips.list(user["id"])]}


@router.post("/trips")
def trip_create(b: dict[str, Any], user: dict = Depends(member)):
    e = get_engine()
    return run(lambda: _with_route(e.trips.create(user["id"], b.get("title"), b.get("description"), b.get("start_date"), b.get("end_date"), _stops(b)), b))


@router.get("/trips/{tid}")
def trip_get(tid: str, user: dict = Depends(member)):
    return run(lambda: _with_route(get_engine().trips.get(user["id"], tid), {}))


@router.put("/trips/{tid}")
def trip_update(tid: str, b: dict[str, Any], user: dict = Depends(member)):
    patch = {k: b[k] for k in ("title", "description", "start_date", "end_date") if k in b}
    return run(lambda: _with_route(get_engine().trips.update(user["id"], tid, patch, _stops(b) if "stops" in b else None), b))


@router.delete("/trips/{tid}")
def trip_delete(tid: str, user: dict = Depends(member)):
    return run(lambda: get_engine().trips.delete(user["id"], tid))


@router.post("/trips/{tid}/share")
def trip_share(tid: str, b: dict[str, Any], user: dict = Depends(member)):
    return run(lambda: get_engine().trips.share(user["id"], tid, bool(b.get("enable", True))))


@router.post("/trips/{tid}/optimize")
def trip_optimize(tid: str, b: dict[str, Any], user: dict = Depends(member)):
    def go():
        e = get_engine()
        t = e.trips.get(user["id"], tid)
        new, saved = e.national.optimise_days(t["stops"], float(b.get("hour", 9)), bool(b.get("rain")))
        t = e.trips.update(user["id"], tid, {}, new)
        return {**_with_route(t, b), "saved_minutes": saved}
    return run(go)


@router.get("/trips/shared/{token}")
def trip_shared(token: str, user: dict = Depends(current_user)):
    return run(lambda: _with_route(get_engine().trips.shared(token), {}))


# ------------------------------------------------------------------- health
@router.get("/health-guidance/meta")
def health_meta(user: dict = Depends(current_user)):
    return call("health_meta")


@router.post("/health-guidance/triage")
def health_triage(b: dict[str, Any], user: dict = Depends(current_user)):
    return call("health_triage", b)


# ------------------------------------------------------------------- queues
@router.get("/queues/meta")
def queue_meta(user: dict = Depends(current_user)):
    return call("queue_meta")


@router.post("/queues/recommend")
def queue_recommend(b: dict[str, Any], user: dict = Depends(current_user)):
    return call("queue_recommend", b)


@router.post("/queues/schedule")
def queue_schedule(b: dict[str, Any], user: dict = Depends(current_user)):
    return call("queue_schedule", b)


@router.post("/queues/tune")
def queue_tune(user: dict = Depends(current_user)):
    return call("queue_tune")


# --------------------------------------------------------------- placements
class PlacementIn(BaseModel):
    jobTitle: str = Field(min_length=2, max_length=140)
    team: str = Field(min_length=3, max_length=100)
    place: str = Field(min_length=2, max_length=120)
    startDate: str
    people: int = Field(ge=1, le=10000)
    monthlyPay: int = Field(ge=0, le=100_000_000)
    consent: bool
    consentName: str = Field(min_length=2, max_length=140)
    consentDate: str


def _own(user: dict) -> list[dict]:
    return [p for p in store.data["placements"] if user["role"] == "administrator" or p.get("owner_id") == user["id"] or p.get("demo")]


@router.get("/placements")
def placements(user: dict = Depends(require("recruiter", "administrator"))):
    rows = _own(user)
    return {"records": rows, "wage_floor": WAGE_FLOOR, "summary": {"total": len(rows), "people": sum(p["people"] for p in rows),
            "above_floor": sum(1 for p in rows if p["monthlyPay"] >= WAGE_FLOOR)}}


@router.post("/placements")
def add_placement(body: PlacementIn, user: dict = Depends(require("recruiter", "administrator"))):
    from datetime import date
    if not body.consent:
        raise HTTPException(400, "Consent must be recorded before saving a placement")
    try:
        date.fromisoformat(body.startDate); date.fromisoformat(body.consentDate)
    except ValueError:
        raise HTTPException(400, "Dates must use YYYY-MM-DD")
    with store.tx() as db:
        item = {"id": uid(), **body.model_dump(), "demo": False, "owner_id": user["id"], "created_at": now_iso()}
        db["placements"].insert(0, item)
        audit(db, "Placement recorded", user, body.jobTitle)
    return item


@router.delete("/placements/{pid}")
def delete_placement(pid: str, user: dict = Depends(require("recruiter", "administrator"))):
    with store.tx() as db:
        p = next((x for x in db["placements"] if x["id"] == pid), None)
        if not p or p.get("demo") or (user["role"] != "administrator" and p.get("owner_id") != user["id"]):
            raise HTTPException(404, "Placement not found or not removable")
        db["placements"].remove(p)
    return {"ok": True}


@router.post("/placements/export")
def export_placements(user: dict = Depends(require("recruiter", "administrator"))):
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["jobTitle", "team", "place", "startDate", "people", "monthlyPay", "wageFloor", "payVsMinimum", "consentRecorded"])
    for p in _own(user):
        w.writerow([p["jobTitle"], p["team"], p["place"], p["startDate"], p["people"], p["monthlyPay"], WAGE_FLOOR, "Above" if p["monthlyPay"] >= WAGE_FLOOR else "Below", bool(p["consent"])])
    return Response(out.getvalue().encode("utf-8-sig"), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="placements.csv"'})
