import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from db import run_query
from routing import plan, naive_distance


def route_optimization_page():
    st.header("Route optimization")
    st.write("Plans delivery routes for a batch of orders, using each vehicle's capacity, range, speed and the order deadlines.")

    cities = run_query("""SELECT destination_city, COUNT(*) AS orders FROM orders
                          GROUP BY destination_city ORDER BY orders DESC LIMIT 30""")["destination_city"].tolist()
    hubs = run_query("SELECT DISTINCT hub_code FROM fleet_vehicles ORDER BY hub_code")["hub_code"].tolist()

    left, right = st.columns(2)
    city = left.selectbox("Delivery city", cities, index=cities.index("Delhi") if "Delhi" in cities else 0)
    hub = right.selectbox("Hub (which vehicles to use)", hubs, index=hubs.index("HUB-DEL") if "HUB-DEL" in hubs else 0)

    types = st.multiselect("Vehicle types", ["Drone", "Bike", "Van", "Truck", "Air Cargo", "Ship"],
                           default=["Drone", "Bike", "Van"])
    left, right = st.columns(2)
    order_count = left.slider("Number of orders", 5, 40, 30)
    max_weight = right.slider("Maximum package weight (kg)", 1, 100, 25)

    if st.button("Plan routes"):
        batch = run_query("""SELECT order_id, destination_lat, destination_lon, package_weight, delivery_priority
                             FROM orders
                             WHERE destination_city = :c AND destination_lat IS NOT NULL
                               AND destination_lon IS NOT NULL AND package_weight IS NOT NULL
                               AND package_weight <= :w
                             ORDER BY order_id LIMIT :n""", {"c": city, "w": max_weight, "n": order_count})

        fleet = run_query("""SELECT vehicle_id, vehicle_type, capacity_kg, max_range_km, avg_speed_kmph
                             FROM fleet_vehicles WHERE hub_code = :h AND fleet_status = 'Active'""", {"h": hub})
        fleet = fleet[fleet["vehicle_type"].isin(types)]
        fleet = fleet.dropna(subset=["capacity_kg", "max_range_km", "avg_speed_kmph"])

        if len(batch) == 0:
            st.warning("No orders found for these settings.")
            return
        if len(fleet) == 0:
            st.warning("No active vehicles of these types at this hub.")
            return

        with st.spinner("Planning routes (about 10 seconds)..."):
            table, served, total_km, routes, depot = plan(batch, fleet)
            naive_km = naive_distance(batch)

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Orders served", f"{served} of {len(batch)}")
        c2.metric("Vehicles used", len(table))
        c3.metric("Total distance", f"{total_km} km")
        if served == len(batch) and naive_km > 0:
            c4.metric("Saved vs one vehicle in file order", f"{round(100 * (1 - total_km / naive_km))}%")
        else:
            c4.metric("Saved vs one vehicle in file order", "n/a")

        if served < len(batch):
            st.warning("Some orders could not be served within the vehicles' range, capacity or deadlines. "
                       "Try adding more vehicle types, such as Van or Bike.")

        st.dataframe(table, width="stretch")

        # map: one line per vehicle, starting and ending at the depot
        fig = go.Figure()
        for vehicle_id, rows in routes.items():
            lats = [depot[0]] + [batch["destination_lat"][r] for r in rows] + [depot[0]]
            lons = [depot[1]] + [batch["destination_lon"][r] for r in rows] + [depot[1]]
            names = ["Depot"] + [batch["order_id"][r] for r in rows] + ["Depot"]
            fig.add_trace(go.Scattermap(lat=lats, lon=lons, mode="lines+markers", name=vehicle_id, text=names))
        fig.add_trace(go.Scattermap(lat=[depot[0]], lon=[depot[1]], mode="markers", name="Depot",
                                    marker=dict(size=14, color="black")))
        fig.update_layout(map_style="open-street-map", map_center=dict(lat=depot[0], lon=depot[1]), map_zoom=10,
                          height=550, margin=dict(l=0, r=0, t=0, b=0))
        st.plotly_chart(fig, width="stretch")