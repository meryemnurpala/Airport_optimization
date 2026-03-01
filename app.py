import re
import pandas as pd
from flask import Flask, render_template, request, jsonify
from optimizer import run_optimization, time_to_min

app = Flask(__name__)
TIME_RE = re.compile(r"^\d{2}:\d{2}$")

def validate_payload(payload):
    required = ["flight_id", "arrival", "departure", "preferred_gate", "aircraft_type", "passengers"]
    for k in required:
        if k not in payload:
            return f"Eksik alan: {k}"

    fid = str(payload["flight_id"]).strip()
    if not fid:
        return "flight_id boş olamaz"

    arr = str(payload["arrival"]).strip()
    dep = str(payload["departure"]).strip()
    if not TIME_RE.match(arr) or not TIME_RE.match(dep):
        return "arrival/departure HH:MM formatında olmalı (örn 08:10)"

    if time_to_min(dep) <= time_to_min(arr):
        return "departure, arrival'dan sonra olmalı"

    t = str(payload["aircraft_type"]).strip().lower()
    if t not in ["small", "big"]:
        return "aircraft_type small veya big olmalı"

    try:
        pg = int(payload["preferred_gate"])
    except:
        return "preferred_gate sayı olmalı"
    if not (1 <= pg <= 10):
        return "preferred_gate 1-10 arası olmalı"

    try:
        pax = int(payload["passengers"])
    except:
        return "passengers sayı olmalı"
    if pax <= 0:
        return "passengers pozitif olmalı"

    return None

@app.route("/")
def index():
    return render_template("index.html")

def read_flights():
    flights = pd.read_csv("flights.csv")
    if "assigned_gate" not in flights.columns:
        flights["assigned_gate"] = pd.NA
    return flights

def write_flights(flights: pd.DataFrame):
    cols = ["flight_id","arrival","departure","preferred_gate","aircraft_type","passengers","assigned_gate"]
    for c in cols:
        if c not in flights.columns:
            flights[c] = pd.NA
    flights[cols].to_csv("flights.csv", index=False)

@app.route("/api/reset", methods=["POST"])
def api_reset():
    empty = pd.DataFrame(columns=["flight_id","arrival","departure","preferred_gate","aircraft_type","passengers","assigned_gate"])
    empty.to_csv("flights.csv", index=False)
    return jsonify({"status":"ok"})

@app.route("/api/optimize", methods=["POST"])
def api_optimize():
    gates = pd.read_csv("gates.csv")
    distances = pd.read_csv("gate_distances.csv")
    flights = read_flights()

    result = run_optimization(gates, distances, flights, buffer_minutes=0, now_hhmm=None)
    if result.get("status") != "ok":
        return jsonify(result), 409

    out = pd.DataFrame(result["flights"])
    flights_final = flights.drop(columns=["assigned_gate"], errors="ignore").merge(
        out[["flight_id","assigned_gate"]],
        on="flight_id",
        how="left"
    )
    write_flights(flights_final)
    return jsonify(result), 200

@app.route("/api/flights", methods=["POST"])
def api_add_flight():
    payload = request.json or {}
    err = validate_payload(payload)
    if err:
        return jsonify({"status": "error", "message": err}), 400

    gates = pd.read_csv("gates.csv")
    distances = pd.read_csv("gate_distances.csv")
    flights = read_flights()

    fid = str(payload["flight_id"]).strip()
    if not flights.empty and (flights["flight_id"].astype(str) == fid).any():
        return jsonify({"status":"error","message":"Bu flight_id zaten var"}), 400

    new_row = {
        "flight_id": fid,
        "arrival": str(payload["arrival"]).strip(),
        "departure": str(payload["departure"]).strip(),
        "preferred_gate": int(payload["preferred_gate"]),
        "aircraft_type": str(payload["aircraft_type"]).strip().lower(),
        "passengers": int(payload["passengers"]),
        "assigned_gate": pd.NA  # yeni uçuş serbest
    }

    # Uçuşu geçici ekle -> kilitli uçuşları koruyarak optimize et
    flights_try = pd.concat([flights, pd.DataFrame([new_row])], ignore_index=True)

    result = run_optimization(gates, distances, flights_try, buffer_minutes=0, now_hhmm=None)

    # Çözüm yoksa: EKLEME, bekleyin
    if result.get("status") != "ok":
        return jsonify({
            "status": "error",
            "message": result.get("message", "Şu an boş/uygun kapı yok. Bekleyin.")
        }), 409

    # Çözüm varsa: assigned_gate'leri CSV'ye yaz
    out = pd.DataFrame(result["flights"])
    flights_final = flights_try.drop(columns=["assigned_gate"], errors="ignore").merge(
        out[["flight_id","assigned_gate"]],
        on="flight_id",
        how="left"
    )
    write_flights(flights_final)
    return jsonify(result), 200

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
