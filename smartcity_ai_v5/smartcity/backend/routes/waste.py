"""backend/routes/waste.py — IoT bin simulation + pickup scheduling."""

import random
import time
from datetime import datetime
from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

router = APIRouter()

BIN_ZONES = {
    "Central Plaza":  {"bins": ["CP-Gate", "CP-Fountain", "CP-Parking"], "bias": 0.75},
    "Market Block":   {"bins": ["MKT-A", "MKT-B", "MKT-C", "MKT-Exit"], "bias": 0.85},
    "North Gate":     {"bins": ["NG-Entry", "NG-Road"],                   "bias": 0.45},
    "South Corridor": {"bins": ["SC-Left", "SC-Right"],                   "bias": 0.50},
    "East Park":      {"bins": ["EP-Main", "EP-Jog"],                     "bias": 0.30},
    "West Residency": {"bins": ["WR-Blk1", "WR-Blk2"],                   "bias": 0.40},
    "Bus Terminal":   {"bins": ["BT-P1", "BT-P2", "BT-Entry"],           "bias": 0.80},
    "Hospital Zone":  {"bins": ["HZ-OPD", "HZ-Park"],                    "bias": 0.55},
}

_dispatched: set[str] = set()


def _fill(seed_offset: int, bias: float) -> float:
    rng = random.Random(int(time.time()) // 300 + seed_offset)
    base = rng.gauss(bias * 100, 14)
    if rng.random() < 0.08: base = rng.uniform(88, 100)
    if rng.random() < 0.10: base = rng.uniform(0, 10)
    return max(0, min(100, round(base, 1)))


def _status(f: float) -> str:
    return ("CRITICAL" if f >= 95 else "FULL" if f >= 80 else
            "HALF" if f >= 50 else "QUARTER" if f >= 25 else "EMPTY")


@router.get("")
async def get_waste(city: str = Query("Udaipur")):
    bins, n = [], 1
    for zone, cfg in BIN_ZONES.items():
        for loc in cfg["bins"]:
            f = _fill(n + hash(city) % 999, cfg["bias"])
            if loc in _dispatched:
                f = random.uniform(1, 8)
            bins.append({
                "id":     f"BIN-{n:03d}",
                "zone":   zone,
                "loc":    loc,
                "fill":   f,
                "status": _status(f),
                "cap":    random.choice([120, 180, 240]),
                "upd":    datetime.now().strftime("%H:%M"),
            })
            n += 1

    # Aggregate zone %
    zone_totals: dict[str, list] = {}
    for b in bins:
        zone_totals.setdefault(b["zone"], []).append(b["fill"])
    zones = {z: round(sum(v) / len(v), 1) for z, v in zone_totals.items()}

    zl = list(zones.values())
    return {
        "city":      city,
        "bins":      bins,
        "zones":     zones,
        "zone_a_pct": zl[0] if len(zl) > 0 else 0,
        "zone_b_pct": zl[1] if len(zl) > 1 else 0,
        "zone_c_pct": zl[2] if len(zl) > 2 else 0,
        "zone_d_pct": zl[3] if len(zl) > 3 else 0,
        "full_count": sum(1 for b in bins if b["status"] in ("FULL", "CRITICAL")),
        "total_bins": len(bins),
        "at":         datetime.now().strftime("%H:%M:%S"),
    }


@router.post("/dispatch")
async def dispatch_pickup(city: str = Query("Udaipur")):
    """Mark all critical bins as dispatched → will read near-empty on next poll."""
    global _dispatched
    _dispatched.clear()
    # Mark current critical bins
    for zone, cfg in BIN_ZONES.items():
        for i, loc in enumerate(cfg["bins"]):
            seed = i + hash(city) % 999 + 1
            f = _fill(seed, cfg["bias"])
            if f >= 80:
                _dispatched.add(loc)

    return {
        "status":     "dispatched",
        "cleared":    len(_dispatched),
        "eta_minutes": len(_dispatched) * 4,
        "at":          datetime.now().strftime("%H:%M:%S"),
    }
