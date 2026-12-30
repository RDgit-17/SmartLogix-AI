import os
import requests
import pandas as pd
import streamlit as st
from db import run_query

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")

NUMBER_FIELDS = [("flight_duration_min", "Flight duration (min)"),
                 ("cumulative_flight_hours", "Total flight hours"),
                 ("battery_cycles", "Battery cycles"),
                 ("battery_start_pct", "Battery at start (%)"),
                 ("battery_end_pct", "Battery at end (%)"),
                 ("battery_health_pct", "Battery health (%)"),
                 ("motor_temp_c", "Motor temperature (C)"),
                 ("vibration_rms", "Vibration (rms)"),
                 ("payload_kg", "Payload (kg)"),
                 ("max_altitude_m", "Max altitude (m)"),
                 ("wind_speed_kmph", "Wind speed (km/h)"),
                 ("rotor_rpm_avg", "Rotor rpm (average)"),
                 ("route_deviation_m", "Route deviation (m)")]


def to_readings(row):
    # turn one telemetry row into the dictionary the API expects
    readings = {}
    for column, label in NUMBER_FIELDS:
        value = row[column]
        readings[column] = None if pd.isna(value) else float(value)
    readings["gps_signal_quality"] = None if pd.isna(row["gps_signal_quality"]) else str(row["gps_signal_quality"])
    readings["error_codes"] = "No error" if pd.isna(row["error_codes"]) else str(row["error_codes"])
    return readings


def ask_api(readings):
    answer = requests.post(API_URL + "/predict/maintenance", json=readings, timeout=20)
    answer.raise_for_status()
    return answer.json()


def drone_maintenance_page():
    st.header("Drone maintenance")
    tab1, tab2 = st.tabs(["Check one drone", "Scan all drones"])

    # ---------- one drone: readings from the database, editable, sent to the API ----------
    with tab1:
        drones = run_query("SELECT DISTINCT drone_id FROM drone_telemetry ORDER BY drone_id")["drone_id"].tolist()
        drone_id = st.selectbox("Drone", drones, key="maint_drone")
        flight = run_query("""SELECT * FROM drone_telemetry WHERE drone_id = :id
                              ORDER BY flight_timestamp DESC NULLS LAST LIMIT 1""", {"id": drone_id}).iloc[0]

        st.write("Latest flight readings (you can change any value and predict again)")
        gps_options = run_query("SELECT DISTINCT gps_signal_quality FROM drone_telemetry WHERE gps_signal_quality IS NOT NULL")["gps_signal_quality"].tolist()
        error_options = run_query("SELECT DISTINCT error_codes FROM drone_telemetry WHERE error_codes IS NOT NULL")["error_codes"].tolist()
        if "No error" not in error_options:
            error_options.append("No error")

        start = to_readings(flight)
        readings = {}
        left, right = st.columns(2)
        for i, (column, label) in enumerate(NUMBER_FIELDS):
            box = left if i % 2 == 0 else right
            value = 0.0 if start[column] is None else start[column]
            readings[column] = box.number_input(label, value=value, key=column + "_" + drone_id)

        gps_now = start["gps_signal_quality"] if start["gps_signal_quality"] in gps_options else gps_options[0]
        readings["gps_signal_quality"] = left.selectbox("GPS signal", gps_options, index=gps_options.index(gps_now),
                                                        key="gps_" + drone_id)
        readings["error_codes"] = right.selectbox("Error code", error_options,
                                                  index=error_options.index(start["error_codes"]) if start["error_codes"] in error_options else 0,
                                                  key="err_" + drone_id)

        if st.button("Predict maintenance"):
            try:
                result = ask_api(readings)
                chance = result["probability"] * 100
                st.metric("Chance that maintenance is needed", f"{chance:.0f}%")
                if result["maintenance_needed"]:
                    st.error("This drone needs maintenance attention.")
                else:
                    st.success("This drone looks fine.")
            except requests.exceptions.RequestException:
                st.error("Could not reach the API. Start it with: uvicorn api.main:app --reload --reload-dir api")

    # ---------- all drones: latest flight of each drone, ranked by risk ----------
    with tab2:
        st.write("Predicts the maintenance chance for the latest flight of every drone, then ranks them.")
        if st.button("Scan all drones"):
            latest = run_query("""SELECT DISTINCT ON (drone_id) * FROM drone_telemetry
                                  ORDER BY drone_id, flight_timestamp DESC NULLS LAST""")
            rows = []
            bar = st.progress(0)
            try:
                for i in range(len(latest)):
                    result = ask_api(to_readings(latest.iloc[i]))
                    rows.append({"drone_id": latest.iloc[i]["drone_id"],
                                 "maintenance_chance_pct": round(result["probability"] * 100),
                                 "needs_maintenance": result["maintenance_needed"]})
                    bar.progress((i + 1) / len(latest))
                ranking = pd.DataFrame(rows).sort_values("maintenance_chance_pct", ascending=False)
                st.metric("Drones needing maintenance", int(ranking["needs_maintenance"].sum()))
                st.dataframe(ranking, width="stretch")
            except requests.exceptions.RequestException:
                st.error("Could not reach the API. Start it with: uvicorn api.main:app --reload --reload-dir api")