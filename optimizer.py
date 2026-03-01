import re
import pandas as pd
from datetime import datetime
from pulp import (
    LpProblem, LpMinimize, LpVariable, lpSum, LpBinary,
    PULP_CBC_CMD, LpStatus
)

TIME_RE = re.compile(r"^\d{2}:\d{2}$")

def time_to_min(t: str) -> int:
    if not isinstance(t, str):
        raise ValueError(f"Zaman string değil: {t!r}")
    t = t.strip()
    if not TIME_RE.match(t):
        raise ValueError(f"Zaman formatı hatalı (HH:MM): {t!r}")
    h, m = t.split(":")
    hh, mm = int(h), int(m)
    if not (0 <= hh <= 23 and 0 <= mm <= 59):
        raise ValueError(f"Zaman aralığı hatalı: {t!r}")
    return hh * 60 + mm

def overlaps(ai, di, aj, dj) -> bool:
    # [ai,di) ile [aj,dj) çakışıyor mu?
    return not (di <= aj or dj <= ai)

def _build_dist(distances: pd.DataFrame):
    dist = {}
    for _, r in distances.iterrows():
        a = int(r["from_gate"]); b = int(r["to_gate"]); d = float(r["distance"])
        dist[(a, b)] = d
        dist[(b, a)] = d
    return dist

def run_optimization(
    gates: pd.DataFrame,
    distances: pd.DataFrame,
    flights: pd.DataFrame,
    buffer_minutes: int = 0,
    now_hhmm: str | None = None,
):
    """
    now_hhmm:
      - None ise sistem saatini HH:MM olarak alır (yerel saat).
      - Bu 'kilit' mantığı için kullanılır: now < departure ise kilit aktif sayılır.
    """

    if flights.empty:
        return {"status": "ok", "objective": 0, "flights": []}

    flights = flights.copy()

    # assigned_gate kolonu yoksa ekle
    if "assigned_gate" not in flights.columns:
        flights["assigned_gate"] = pd.NA

    # now hesapla
    if now_hhmm is None:
        now_hhmm = datetime.now().strftime("%H:%M")
    now_min = time_to_min(now_hhmm)

    # zamanları dakikaya çevir
    flights["arr_min"] = flights["arrival"].apply(time_to_min)
    flights["dep_min"] = flights["departure"].apply(time_to_min) + int(buffer_minutes)

    gate_ids = [int(x) for x in gates["gate_id"].tolist()]
    big_allowed = {int(r.gate_id): int(r.big_aircraft_allowed) for _, r in gates.iterrows()}

    dist = _build_dist(distances)

    def gate_distance(g1, g2):
        if int(g1) == int(g2):
            return 0.0
        return dist[(int(g1), int(g2))]

    # Kilitli uçuşlar: assigned_gate var AND now < departure
    locked = {}
    for i in flights.index:
        ag = flights.loc[i, "assigned_gate"]
        dep = int(flights.loc[i, "dep_min"])
        if pd.notna(ag) and now_min < dep:
            locked[i] = int(ag)

    # Uygun gate listesi
    allowed_gates = {}
    for i in flights.index:
        t = str(flights.loc[i, "aircraft_type"]).strip().lower()
        if t not in ["small", "big"]:
            return {"status": "error", "message": f"{flights.loc[i,'flight_id']} aircraft_type hatalı (small/big)"}

        if t == "big":
            allowed_gates[i] = [g for g in gate_ids if big_allowed.get(g, 0) == 1]
        else:
            allowed_gates[i] = gate_ids[:]

        if len(allowed_gates[i]) == 0:
            return {
                "status": "error",
                "message": f"{flights.loc[i,'flight_id']} için uygun kapı yok. Beklemeye alınmalı."
            }

    # Eğer kilitli uçuşun gate'i big için uygunsuzsa (veri bozuksa) hata ver
    for i, g in locked.items():
        if g not in allowed_gates[i]:
            return {
                "status": "error",
                "message": f"{flights.loc[i,'flight_id']} kilitli gate={g} ama uçak tipine uygun değil. (Veri hatası)"
            }

    # Çakışma çiftleri
    overlap_pairs = []
    for i in flights.index:
        for j in flights.index:
            if i < j:
                if overlaps(
                    int(flights.loc[i, "arr_min"]), int(flights.loc[i, "dep_min"]),
                    int(flights.loc[j, "arr_min"]), int(flights.loc[j, "dep_min"])
                ):
                    overlap_pairs.append((i, j))

    # Amaç maliyeti
    cost = {}
    for i in flights.index:
        pref = int(flights.loc[i, "preferred_gate"])
        pax = int(flights.loc[i, "passengers"])
        for g in gate_ids:
            cost[(i, g)] = pax * gate_distance(pref, g)

    # MILP
    model = LpProblem("Airport_Gate_Assignment_Locked", LpMinimize)
    x = {(i, g): LpVariable(f"x_{i}_{g}", 0, 1, LpBinary)
         for i in flights.index for g in gate_ids} #Her uçak–kapı kombinasyonu için bir karar değişkeni oluşturuyoruz.

    model += lpSum(cost[(i, g)] * x[(i, g)] for i in flights.index for g in gate_ids)
    #(toplam maliyet) = Σ (yolcu sayısı × kapı mesafesi × atanma durumu)

    # Her uçuş 1 gate
    for i in flights.index:
        model += lpSum(x[(i, g)] for g in gate_ids) == 1

    # Uygunluk (uçak tipi)
    for i in flights.index:
        for g in gate_ids:
            if g not in allowed_gates[i]:
                model += x[(i, g)] == 0

    # 🔒 Kilitli atamalar (uçağı yerinden oynatma)
    for i, locked_gate in locked.items():
        model += x[(i, locked_gate)] == 1
        for g in gate_ids:
            if g != locked_gate:
                model += x[(i, g)] == 0

    # Çakışma (aynı anda aynı gate olamaz)
    for (i, j) in overlap_pairs:
        for g in gate_ids:
            model += x[(i, g)] + x[(j, g)] <= 1

    model.solve(PULP_CBC_CMD(msg=False))
    status = LpStatus[model.status]
    #Modeli CBC çözücüsüne veriyoruz
    #CBC:
    #Branch and Bound kullanır
    #Alt problemlerde Simpleks kullanır

    if status != "Optimal":
        return {
            "status": "error",
            "message": "Şu an boş/uygun kapı yok (kilitli uçuşlar + çakışmalar nedeniyle). Beklemeye devam edin."
        }

    objective = float(model.objective.value())

    flights_out = []
    for i in flights.index:
        chosen = None
        for g in gate_ids:
            if x[(i, g)].value() == 1:
                chosen = int(g)
                break

        fid = str(flights.loc[i, "flight_id"])
        pref = int(flights.loc[i, "preferred_gate"])
        pax = int(flights.loc[i, "passengers"])
        dist_m = float(gate_distance(pref, chosen))
        c = float(pax * dist_m)

        flights_out.append({
            "flight_id": fid,
            "arrival": flights.loc[i, "arrival"],
            "departure": flights.loc[i, "departure"],
            "preferred_gate": pref,
            "assigned_gate": chosen,
            "aircraft_type": flights.loc[i, "aircraft_type"],
            "passengers": pax,
            "walk_meters": dist_m,
            "cost": c,
            "locked": bool(i in locked)
        })

    return {"status": "ok", "objective": objective, "flights": flights_out}
