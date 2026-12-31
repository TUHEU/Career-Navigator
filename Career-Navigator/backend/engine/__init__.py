"""Career AI engine: skill graph, A* learning paths, GA study plans, neural job matching, CV reading and ranking."""
from __future__ import annotations

import os
from pathlib import Path
from threading import Lock

from .domains.audit import AuditLog
from .domains.career import CareerAdvisor
from .domains.cv import CvAnalyzer
from .domains.health import HealthTriage
from .domains.itineraries import TripStore
from .domains.national import NationalPlanner
from .domains.queue_sim import QueueDesk
from .domains.trip import TrafficModel, TripPlanner
from .domains.ranking import Ranker

MODEL_DIR = Path(os.environ.get("MODEL_DIR", Path(__file__).resolve().parents[2] / "database" / "models"))
_lock = Lock()
_engine = None


class Engine:
    def __init__(self):
        self.career = CareerAdvisor.build(MODEL_DIR, False)
        self.cv = CvAnalyzer(self.career)
        self.audit = AuditLog(None)
        self.ranker = Ranker.build(self.career, self.cv, MODEL_DIR, False, None, self.audit)
        # Cameroon services (extra modules)
        self.trip = TripPlanner(TrafficModel.build(MODEL_DIR, False))
        self.national = NationalPlanner(self.trip)
        self.health = HealthTriage.build(MODEL_DIR, self.trip, False)
        self.queue = QueueDesk.build(MODEL_DIR, False)
        self.trips = TripStore(Path(os.environ.get("TRIPS_PATH", MODEL_DIR.parent / "trips.json")))


def get_engine() -> Engine:
    global _engine
    with _lock:
        if _engine is None:
            _engine = Engine()
        return _engine
