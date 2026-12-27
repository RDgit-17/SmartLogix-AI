import os
import sys
import pandas as pd
import plotly.express as px
import streamlit as st
from db import run_query


# ---------------------------------------------------------------
# Dashboard 1: Delivery monitoring
# ---------------------------------------------------------------
@st.cache_data(ttl=300)
def load_orders():
    return run_query("""SELECT order_id, order_date, origin_hub, transport_mode, delivery_priority,
                               order_status, promised_eta_hours, actual_delivery_hours
                        FROM orders""")


def delivery_dashboard():
    st.subheader("Delivery monitoring")
    orders = load_orders()

    hubs = ["All"] + sorted(orders["origin_hub"].dropna().unique().tolist())
    hub = st.selectbox("Hub", hubs, key="delivery_hub")
    if hub != "All":
        orders = orders[orders["origin_hub"] == hub]

    # numbers at the top
    total = len(orders)
    delivered = int((orders["order_status"] == "Delivered").sum())
    finished = orders.dropna(subset=["actual_delivery_hours", "promised_eta_hours"])
    if len(finished) > 0:
        on_time = (finished["actual_delivery_hours"] <= finished["promised_eta_hours"]).mean() * 100
        avg_hours = finished["actual_delivery_hours"].mean()
    else:
        on_time = 0
        avg_hours = 0

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total orders", f"{total:,}")
    c2.metric("Delivered", f"{delivered:,}")
    c3.metric("On-time deliveries", f"{on_time:.1f}%")
    c4.metric("Average delivery time", f"{avg_hours:.1f} h")

    left, right = st.columns(2)

    with left:
        status = orders["order_status"].value_counts().reset_index()
        status.columns = ["order_status", "orders"]
        st.plotly_chart(px.bar(status, x="order_status", y="orders", title="Orders by status"),
                        width="stretch")

    with right:
        orders = orders.assign(month=pd.to_datetime(orders["order_date"]).dt.to_period("M").astype(str))
        monthly = orders.groupby("month").size().reset_index(name="orders")
        st.plotly_chart(px.line(monthly, x="month", y="orders", title="Orders per month"),
                        width="stretch")

    left, right = st.columns(2)

    with left:
        by_mode = finished.groupby("transport_mode")[["promised_eta_hours", "actual_delivery_hours"]].mean().reset_index()
        by_mode = by_mode.melt(id_vars="transport_mode", var_name="type", value_name="hours")
        st.plotly_chart(px.bar(by_mode, x="transport_mode", y="hours", color="type", barmode="group",
                               title="Promised vs actual delivery time (hours)"),
                        width="stretch")

    with right:
        sql = "SELECT exception_code, COUNT(*) AS events FROM delivery_logs WHERE event_type IN ('Failed Attempt', 'Rto Initiated')"
        params = {}
        if hub != "All":
            sql = sql + " AND hub_code = :h"
            params = {"h": hub}
        sql = sql + " GROUP BY exception_code ORDER BY events DESC LIMIT 8"
        exceptions = run_query(sql, params)
        if len(exceptions) == 0:
            st.info("No delivery exceptions for this hub.")
        else:
            st.plotly_chart(px.bar(exceptions, x="exception_code", y="events",
                                   title="Top delivery exceptions (failed attempts and returns)"),
                            width="stretch")


# ---------------------------------------------------------------
# Dashboard 2: Fleet status
# ---------------------------------------------------------------
@st.cache_data(ttl=300)
def load_fleet():
    return run_query("""SELECT vehicle_id, vehicle_type, model_name, capacity_kg, hub_code,
                               fleet_status, odometer_km, last_service_date, ownership
                        FROM fleet_vehicles""")


def fleet_dashboard():
    st.subheader("Fleet status")
    fleet = load_fleet()

    types = ["All"] + sorted(fleet["vehicle_type"].dropna().unique().tolist())
    vehicle_type = st.selectbox("Vehicle type", types, key="fleet_type")
    if vehicle_type != "All":
        fleet = fleet[fleet["vehicle_type"] == vehicle_type]

    total = len(fleet)
    active = int((fleet["fleet_status"] == "Active").sum())
    in_maintenance = int((fleet["fleet_status"] == "Maintenance").sum())

    c1, c2, c3 = st.columns(3)
    c1.metric("Total vehicles", f"{total:,}")
    c2.metric("Active", f"{active:,}")
    c3.metric("In maintenance", f"{in_maintenance:,}")

    left, right = st.columns(2)

    with left:
        counts = fleet.groupby(["vehicle_type", "fleet_status"]).size().reset_index(name="vehicles")
        st.plotly_chart(px.bar(counts, x="vehicle_type", y="vehicles", color="fleet_status",
                               title="Vehicles by type and status"),
                        width="stretch")

    with right:
        per_hub = fleet["hub_code"].value_counts().reset_index()
        per_hub.columns = ["hub_code", "vehicles"]
        st.plotly_chart(px.bar(per_hub, x="hub_code", y="vehicles", title="Vehicles per hub"),
                        width="stretch")

    st.write("Vehicle list")
    st.dataframe(fleet, width="stretch")


# ---------------------------------------------------------------
# Dashboard 3: Drone health
# ---------------------------------------------------------------
@st.cache_data(ttl=300)
def load_telemetry():
    return run_query("""SELECT drone_id, flight_timestamp, battery_health_pct, motor_temp_c,
                               vibration_rms, error_codes, maintenance_required
                        FROM drone_telemetry""")


def drone_dashboard():
    st.subheader("Drone health")
    flights = load_telemetry()

    # keep only the latest flight of every drone
    latest = flights.sort_values("flight_timestamp", na_position="first").drop_duplicates("drone_id", keep="last")
    flagged = int(latest["maintenance_required"].fillna(False).astype(bool).sum())

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Drones", f"{len(latest):,}")
    c2.metric("Flights recorded", f"{len(flights):,}")
    c3.metric("Average battery health", f"{latest['battery_health_pct'].mean():.1f}%")
    c4.metric("Need maintenance (last flight)", f"{flagged:,}")

    left, right = st.columns(2)

    with left:
        st.plotly_chart(px.histogram(latest, x="battery_health_pct", nbins=20,
                                     title="Battery health of drones (latest flight)"),
                        width="stretch")

    with right:
        sample = flights.dropna(subset=["motor_temp_c", "vibration_rms"])
        sample = sample.sample(min(2000, len(sample)), random_state=1)
        sample = sample.assign(maintenance_required=sample["maintenance_required"].astype(str))
        st.plotly_chart(px.scatter(sample, x="motor_temp_c", y="vibration_rms", color="maintenance_required",
                                   title="Motor temperature vs vibration"),
                        width="stretch")

    st.write("Ten drones with the lowest battery health")
    worst = latest.sort_values("battery_health_pct").head(10)
    st.dataframe(worst[["drone_id", "battery_health_pct", "motor_temp_c", "vibration_rms", "error_codes"]],
                 width="stretch")

    # check one drone with the maintenance model
    st.write("Check one drone with the maintenance model")
    drone_id = st.selectbox("Drone", sorted(latest["drone_id"].tolist()), key="drone_pick")
    if st.button("Check this drone"):
        sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chatbot"))
        import chatbot
        st.text(chatbot.drone_health(drone_id))



# ---------------------------------------------------------------
# Dashboard 4: Customer orders
# ---------------------------------------------------------------
@st.cache_data(ttl=300)
def load_customer_orders():
    return run_query("""SELECT o.order_id, o.customer_id, o.destination_city, o.payment_mode, o.order_value_inr,
                               c.customer_segment, p.category
                        FROM orders o
                        LEFT JOIN customers c ON c.customer_id = o.customer_id
                        LEFT JOIN product_catalog p ON p.product_id = o.product_id""")


def customer_orders_dashboard():
    st.subheader("Customer orders")
    data = load_customer_orders()

    segments = ["All"] + sorted(data["customer_segment"].dropna().unique().tolist())
    segment = st.selectbox("Customer segment", segments, key="orders_segment")
    if segment != "All":
        data = data[data["customer_segment"] == segment]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Customers", f"{data['customer_id'].nunique():,}")
    c2.metric("Orders", f"{len(data):,}")
    c3.metric("Total order value", f"Rs {data['order_value_inr'].sum():,.0f}")
    c4.metric("Average order value", f"Rs {data['order_value_inr'].mean():,.0f}")

    left, right = st.columns(2)

    with left:
        payment = data["payment_mode"].value_counts().reset_index()
        payment.columns = ["payment_mode", "orders"]
        st.plotly_chart(px.bar(payment, x="payment_mode", y="orders", title="Orders by payment mode"),
                        width="stretch")

    with right:
        cities = data["destination_city"].value_counts().head(10).reset_index()
        cities.columns = ["destination_city", "orders"]
        st.plotly_chart(px.bar(cities, x="destination_city", y="orders", title="Top 10 delivery cities"),
                        width="stretch")

    left, right = st.columns(2)

    with left:
        by_category = data.groupby("category")["order_value_inr"].sum().reset_index()
        st.plotly_chart(px.bar(by_category, x="category", y="order_value_inr", title="Order value by product category"),
                        width="stretch")

    with right:
        sentiment = run_query("SELECT sentiment_label, COUNT(*) AS reviews FROM customer_reviews GROUP BY sentiment_label")
        st.plotly_chart(px.bar(sentiment, x="sentiment_label", y="reviews", title="Customer review sentiment"),
                        width="stretch")


# ---------------------------------------------------------------
# Dashboard 5: Delivery analytics
# ---------------------------------------------------------------
@st.cache_data(ttl=300)
def load_delivery_analytics():
    return run_query("""SELECT transport_mode, delivery_priority, weather_condition_at_dest, distance_km,
                               delivery_cost_inr, promised_eta_hours, actual_delivery_hours
                        FROM orders WHERE actual_delivery_hours IS NOT NULL""")


def analytics_dashboard():
    st.subheader("Delivery analytics")
    data = load_delivery_analytics()

    modes = ["All"] + sorted(data["transport_mode"].dropna().unique().tolist())
    mode = st.selectbox("Transport mode", modes, key="analytics_mode")
    if mode != "All":
        data = data[data["transport_mode"] == mode]

    data = data.assign(delay_hours=data["actual_delivery_hours"] - data["promised_eta_hours"],
                       cost_per_km=data["delivery_cost_inr"] / data["distance_km"])

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Average distance", f"{data['distance_km'].mean():,.0f} km")
    c2.metric("Average delivery cost", f"Rs {data['delivery_cost_inr'].mean():,.0f}")
    c3.metric("Average delay", f"{data['delay_hours'].mean():.1f} h")
    c4.metric("Delayed deliveries", f"{(data['delay_hours'] > 0).mean() * 100:.1f}%")

    left, right = st.columns(2)

    with left:
        by_weather = data.groupby("weather_condition_at_dest")["delay_hours"].mean().reset_index()
        st.plotly_chart(px.bar(by_weather, x="weather_condition_at_dest", y="delay_hours",
                               title="Average delay by weather at destination (hours)"),
                        width="stretch")

    with right:
        by_priority = data.groupby("delivery_priority")["delay_hours"].mean().reset_index()
        st.plotly_chart(px.bar(by_priority, x="delivery_priority", y="delay_hours",
                               title="Average delay by delivery priority (hours)"),
                        width="stretch")

    left, right = st.columns(2)

    with left:
        cost = data.groupby("transport_mode")["cost_per_km"].mean().reset_index()
        st.plotly_chart(px.bar(cost, x="transport_mode", y="cost_per_km", title="Average cost per km (Rs)"),
                        width="stretch")

    with right:
        sample = data.sample(min(2000, len(data)), random_state=1)
        st.plotly_chart(px.scatter(sample, x="distance_km", y="actual_delivery_hours", color="transport_mode",
                                   title="Distance vs delivery time"),
                        width="stretch")