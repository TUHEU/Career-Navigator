"""Cameroon services: travel planner, saved trips, health guidance, service queues, placements."""
import pytest

pytestmark = pytest.mark.api
S = "/api/services"


def test_travel_meta_and_search(seeker):
    meta = seeker.get(f"{S}/travel/meta").json()
    assert len(meta["cities"]) >= 40 and {"id", "name", "lat", "lon"} <= set(meta["cities"][0])
    hits = seeker.post(f"{S}/travel/search", json={"q": "kribi"}).json()["results"]
    assert hits and hits[0]["name"].lower().startswith("kribi")


def test_intercity_journey_has_geometry_and_rain_slows_it(seeker):
    dry = seeker.post(f"{S}/travel/journey", json={"from": "city:yaounde", "to": "city:douala", "hour": 8}).json()
    assert 200 < dry["km"] < 300 and len(dry["geometry"]) > 10 and dry["waypoints"][0]["kind"] == "start" and dry["arrival"]
    rain = seeker.post(f"{S}/travel/journey", json={"from": "city:yaounde", "to": "city:douala", "hour": 8, "rain": True}).json()
    assert rain["minutes"] > dry["minutes"]


def test_city_traffic_slows_local_streets_at_rush_hour(seeker):
    places = seeker.post(f"{S}/travel/search", json={"q": "", "city": "yaounde", "limit": 12}).json()["results"]
    a, b = places[0]["id"], places[-1]["id"]
    rush = seeker.post(f"{S}/travel/journey", json={"from": a, "to": b, "hour": 8}).json()
    night = seeker.post(f"{S}/travel/journey", json={"from": a, "to": b, "hour": 3}).json()
    assert rush["multiplier"] > night["multiplier"] and rush["minutes"] > night["minutes"], "rush hour must be slower than night inside the city"


@pytest.mark.parametrize("body", [{"from": "nowhere", "to": "city:douala"}, {"from": "city:yaounde", "to": "city:douala", "hour": "noon"}])
def test_journey_validation(seeker, body):
    assert seeker.post(f"{S}/travel/journey", json=body).status_code == 400


def test_multi_stop_departure_nearest_and_recommend(seeker):
    plan = seeker.post(f"{S}/travel/plan", json={"start": "city:yaounde", "stops": ["city:douala", "city:kribi", "city:bafoussam"]}).json()
    assert len(plan["legs"]) >= 3 and plan["geometry"] and plan["total_minutes"] > 0
    dep = seeker.post(f"{S}/travel/departure", json={"from": "city:yaounde", "to": "city:douala"}).json()
    assert dep["best_time"] and len(dep["profile"]) >= 10
    near = seeker.post(f"{S}/travel/nearest", json={"from": "city:yaounde", "types": ["health"]}).json()
    assert near["to"]["name"] and near["geometry"]
    assert seeker.post(f"{S}/travel/recommend", json={"interests": ["food"], "city": "yaounde"}).json()["results"]


def test_trip_lifecycle_share_and_optimize(seeker, mentor):
    t = seeker.post(f"{S}/trips", json={"title": "Coast", "start_date": "2026-12-20", "end_date": "2026-12-22", "stops": [{"place": "city:douala", "day": 1}, {"place": "city:kribi", "day": 2}]}).json()
    assert t["route"]["km"] > 100 and len(t["route"]["days"]) == 2
    assert [x["title"] for x in seeker.get(f"{S}/trips").json()["trips"]] == ["Coast"]
    assert seeker.put(f"{S}/trips/{t['id']}", json={"title": "Coast v2"}).json()["title"] == "Coast v2"
    assert seeker.post(f"{S}/trips/{t['id']}/optimize", json={}).json()["saved_minutes"] >= 0
    token = seeker.post(f"{S}/trips/{t['id']}/share", json={"enable": True}).json()["share_token"]
    assert mentor.get(f"{S}/trips/shared/{token}").status_code == 200 and mentor.get(f"{S}/trips/{t['id']}").status_code == 404      # shared ≠ editable
    seeker.post(f"{S}/trips/{t['id']}/share", json={"enable": False})
    assert mentor.get(f"{S}/trips/shared/{token}").status_code == 404
    assert seeker.delete(f"{S}/trips/{t['id']}").status_code == 200 and seeker.get(f"{S}/trips").json()["trips"] == []


def test_trips_validate_stops_and_require_an_account(seeker, guest):
    assert seeker.post(f"{S}/trips", json={"title": "Bad", "stops": [{"place": "mars", "day": 1}]}).status_code == 400
    assert seeker.post(f"{S}/trips", json={"title": "", "stops": []}).status_code == 400
    assert guest.post(f"{S}/trips", json={"title": "x", "stops": []}).status_code == 403
    assert guest.post(f"{S}/travel/search", json={"q": "douala"}).status_code == 200            # the planner itself is open to guests


def test_health_triage_levels(seeker):
    meta = seeker.get(f"{S}/health-guidance/meta").json()
    assert meta["disclaimer"] and meta["locations"]
    emergency = seeker.post(f"{S}/health-guidance/triage", json={"symptoms": ["chest_pain"], "age": "adult", "days": 1, "location": meta["locations"][0]["id"]}).json()
    assert emergency["level"] == "emergency" and emergency["red_flags"] and emergency["facility"] and emergency["disclaimer"]
    mild = seeker.post(f"{S}/health-guidance/triage", json={"symptoms": ["headache"], "age": "adult", "days": 1}).json()
    assert mild["level"] in ("self_care", "clinic") and abs(sum(mild["probabilities"].values()) - 1) < 0.01


@pytest.mark.parametrize("body", [{"symptoms": []}, {"symptoms": ["fever"], "days": "x"}])
def test_health_triage_validation(seeker, body):
    assert seeker.post(f"{S}/health-guidance/triage", json=body).status_code == 400


def test_queue_recommendation_scheduling_and_tuning(seeker):
    meta = seeker.get(f"{S}/queues/meta").json()
    rec = seeker.post(f"{S}/queues/recommend", json={"service": meta["services"][0], "cell": [6, 12]}).json()
    assert rec["best"]["total_minutes"] <= min(o["total_minutes"] for o in rec["options"]) + 1e-6
    sch = seeker.post(f"{S}/queues/schedule", json={"n": 8}).json()
    assert len(sch["plan"]) == 8 and sch["weighted_wait_ga"] <= sch["weighted_wait_fifo"] + 1e-6
    tune = seeker.post(f"{S}/queues/tune").json()
    assert tune["objective_tuned"] <= tune["objective_fifo"] + 1e-6
    assert seeker.post(f"{S}/queues/recommend", json={"service": meta["services"][0], "cell": [1]}).status_code == 400


PLACEMENT = {"jobTitle": "Tester", "team": "QA team", "place": "Yaoundé", "startDate": "2026-12-01", "people": 2, "monthlyPay": 90000, "consent": True, "consentName": "Paul E", "consentDate": "2026-12-01"}


def test_placements_need_consent_and_valid_data(recruiter):
    assert recruiter.post(f"{S}/placements", json={**PLACEMENT, "consent": False}).status_code == 400
    assert recruiter.post(f"{S}/placements", json={**PLACEMENT, "startDate": "01/12/2026"}).status_code == 400
    assert recruiter.post(f"{S}/placements", json={**PLACEMENT, "people": 0}).status_code == 422


def test_placements_report_compares_with_minimum_wage_and_exports(recruiter, seeker):
    before = recruiter.get(f"{S}/placements").json()
    p = recruiter.post(f"{S}/placements", json={**PLACEMENT, "monthlyPay": 10000}).json()
    after = recruiter.get(f"{S}/placements").json()
    assert after["summary"]["total"] == before["summary"]["total"] + 1 and after["summary"]["above_floor"] == before["summary"]["above_floor"]      # below the floor
    csv = recruiter.post(f"{S}/placements/export").content.decode("utf-8-sig")
    assert "Tester" in csv and "Below" in csv and csv.splitlines()[0].startswith("jobTitle")
    assert recruiter.delete(f"{S}/placements/{p['id']}").status_code == 200
    demo = next(r for r in after["records"] if r["demo"])
    assert recruiter.delete(f"{S}/placements/{demo['id']}").status_code == 404              # sample rows are protected
    assert seeker.get(f"{S}/placements").status_code == 403
