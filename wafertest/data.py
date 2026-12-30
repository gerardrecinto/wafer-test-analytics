"""Seeded synthetic wafer sort data. Nothing here comes from a real fab."""
import datetime
import random

SEED = 7
LOTS = 8
WAFERS = 6
RADIUS = 8

# name -> (unit, low limit, high limit)
PARAMS = {
    "vth": ("V", 0.40, 0.50),
    "iddq": ("uA", 0.0, 14.0),
    "fmax": ("MHz", 1850.0, 2600.0),
}
BINS = {1: "pass", 2: "open_short", 3: "leakage", 4: "speed", 5: "vth", 6: "functional"}


def generate(seed=SEED):
    """Return (lots, die). Planted: iddq creeps up from L05, L03 W04 has an
    edge ring of speed fails, tester T2 reads vth 4 mV high."""
    rng = random.Random(seed)
    lots, die = [], []
    for n in range(1, LOTS + 1):
        lot = f"L{n:02d}"
        product = "SYN-A" if n % 2 else "SYN-B"
        tester = "T1" if n in (1, 2, 5, 6) else "T2"
        start = datetime.date(2030, 1, 7) + datetime.timedelta(weeks=n - 1)
        lots.append((lot, product, tester, start.isoformat()))
        creep = max(0, n - 4) * 1.0
        for wafer in range(1, WAFERS + 1):
            for x in range(-RADIUS, RADIUS + 1):
                for y in range(-RADIUS, RADIUS + 1):
                    r2 = x * x + y * y
                    if r2 > RADIUS * RADIUS:
                        continue
                    vth = rng.gauss(0.450, 0.016) + (0.004 if tester == "T2" else 0.0)
                    iddq = rng.gauss(8.0, 2.0) + creep
                    fmax = rng.gauss(2100.0, 95.0)
                    if lot == "L03" and wafer == 4 and r2 >= 30:
                        fmax -= 320.0
                    vth, iddq, fmax = round(vth, 4), round(max(iddq, 0.1), 3), round(fmax, 1)
                    die.append((lot, wafer, x, y, _bin(rng, vth, iddq, fmax), vth, iddq, fmax))
    return lots, die


def _bin(rng, vth, iddq, fmax):
    """First failing test wins, in test-flow order."""
    if rng.random() < 0.008:
        return 2
    if iddq > PARAMS["iddq"][2]:
        return 3
    if not PARAMS["vth"][1] <= vth <= PARAMS["vth"][2]:
        return 5
    if rng.random() < 0.015:
        return 6
    if not PARAMS["fmax"][1] <= fmax <= PARAMS["fmax"][2]:
        return 4
    return 1
