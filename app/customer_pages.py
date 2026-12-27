import os
import requests
import pandas as pd
import plotly.express as px
import streamlit as st
from db import run_query

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")


# ---------------------------------------------------------------
# Products page
# ---------------------------------------------------------------
def products_page():
    st.header("Products")
    customer_id = st.session_state["customer_id"]

    # 1. recommendations from the customer's own purchase history
    st.subheader("Recommended for you")
    recommended = run_query("""SELECT p.product_name, p.category, ROUND(p.price_amount) AS price_rs, p.avg_rating
                               FROM product_catalog p
                               WHERE p.category IN (SELECT DISTINCT p2.category FROM orders o
                                                    JOIN product_catalog p2 ON p2.product_id = o.product_id
                                                    WHERE o.customer_id = :id)
                                 AND p.product_id NOT IN (SELECT product_id FROM orders
                                                          WHERE customer_id = :id AND product_id IS NOT NULL)
                                 AND p.stock_qty > 0 AND p.avg_rating IS NOT NULL
                               ORDER BY p.avg_rating DESC LIMIT 5""", {"id": customer_id})
    if len(recommended) == 0:
        st.info("Place a few orders and we will recommend products from the categories you buy.")
    else:
        st.caption("Top rated products from categories you have bought before")
        st.dataframe(recommended, width="stretch", hide_index=True)

    # 2. search and filter
    st.subheader("Browse the catalogue")
    categories = ["All"] + run_query("SELECT DISTINCT category FROM product_catalog ORDER BY category")["category"].tolist()
    highest = int(run_query("SELECT MAX(price_amount) AS highest FROM product_catalog").iloc[0]["highest"])

    left, middle, right = st.columns(3)
    search = left.text_input("Search by name", key="product_search")
    category = middle.selectbox("Category", categories, key="product_category")
    max_price = right.slider("Maximum price (Rs)", 0, highest, highest, key="product_price")

    products = run_query("""SELECT product_id, product_name, category, sub_category,
                                   ROUND(price_amount) AS price_rs, avg_rating, stock_qty, weight_kg
                            FROM product_catalog
                            WHERE LOWER(product_name) LIKE :s AND (:c = 'All' OR category = :c)
                              AND price_amount <= :m
                            ORDER BY avg_rating DESC NULLS LAST LIMIT 50""",
                         {"s": "%" + search.lower() + "%", "c": category, "m": max_price})
    if len(products) == 0:
        st.warning("No products match your search.")
        return
    st.dataframe(products.drop(columns=["product_id"]), width="stretch", hide_index=True)

    # 3. one product: details and review summary
    st.subheader("Product details and reviews")
    name = st.selectbox("Choose a product", products["product_name"].tolist(), key="product_pick")
    chosen = products[products["product_name"] == name].iloc[0]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Price", "Rs " + f"{chosen['price_rs']:,.0f}")
    c2.metric("Rating", "-" if pd.isna(chosen["avg_rating"]) else str(chosen["avg_rating"]))
    c3.metric("In stock", int(chosen["stock_qty"]))
    c4.metric("Weight", str(chosen["weight_kg"]) + " kg")

    reviews = run_query("SELECT rating, review_text, sentiment_label FROM customer_reviews WHERE product_id = :id",
                        {"id": chosen["product_id"]})
    if len(reviews) == 0:
        st.info("No reviews yet for this product.")
    else:
        left, right = st.columns(2)
        sentiment = reviews["sentiment_label"].value_counts().reset_index()
        sentiment.columns = ["sentiment", "reviews"]
        left.plotly_chart(px.bar(sentiment, x="sentiment", y="reviews",
                                 title=str(len(reviews)) + " reviews, average rating " + str(round(reviews["rating"].mean(), 2))),
                          width="stretch")
        right.write("What customers say")
        for comment in reviews["review_text"].dropna().value_counts().head(3).index.tolist():
            right.write("- " + comment)


# ---------------------------------------------------------------
# My orders page
# ---------------------------------------------------------------
def predict_eta(order):
    # send the order details to the FastAPI ETA endpoint
    numbers = ["distance_km", "package_weight", "quantity", "length_cm", "width_cm", "height_cm"]
    flags = ["is_fragile", "is_hazmat", "cold_chain_required"]
    words = ["transport_mode", "delivery_priority", "weather_condition_at_dest"]

    payload = {}
    for column in numbers:
        payload[column] = None if pd.isna(order[column]) else float(order[column])
    for column in flags:
        payload[column] = None if pd.isna(order[column]) else bool(order[column])
    for column in words:
        payload[column] = None if pd.isna(order[column]) else str(order[column])

    answer = requests.post(API_URL + "/predict/eta", json=payload, timeout=20)
    answer.raise_for_status()
    return answer.json()["eta_hours"]


def date_text(order_date, hours):
    # order date + a number of hours = a date we can show to the customer
    if pd.isna(order_date) or hours is None or pd.isna(hours):
        return "-"
    return (pd.to_datetime(order_date) + pd.to_timedelta(float(hours), unit="h")).strftime("%d %b %Y, %I:%M %p")


def my_orders_page():
    st.header("My orders")
    customer_id = st.session_state["customer_id"]
    orders = run_query("""SELECT order_id, order_date, destination_city, transport_mode, delivery_priority,
                                 order_status, promised_eta_hours
                          FROM orders WHERE customer_id = :id ORDER BY order_date DESC""", {"id": customer_id})
    if len(orders) == 0:
        st.info("You have no orders yet.")
        return
    st.dataframe(orders, width="stretch", hide_index=True)

    st.subheader("Track an order")
    order_id = st.selectbox("Choose an order", orders["order_id"].tolist(), key="track_pick")
    order = run_query("SELECT * FROM orders WHERE order_id = :id AND customer_id = :c",
                      {"id": order_id, "c": customer_id}).iloc[0]

    st.write(str(order["origin_city"]) + " to " + str(order["destination_city"]) +
             " | mode: " + str(order["transport_mode"]) + " | priority: " + str(order["delivery_priority"]))

    try:
        predicted_hours = predict_eta(order)
    except requests.exceptions.RequestException:
        predicted_hours = None

    c1, c2, c3 = st.columns(3)
    c1.metric("Status", str(order["order_status"]))
    c2.metric("Ordered on", date_text(order["order_date"], 0))
    if pd.isna(order["actual_delivery_hours"]):
        c3.metric("Delivered on", "not delivered yet")
    else:
        c3.metric("Delivered on", date_text(order["order_date"], order["actual_delivery_hours"]))

    c1, c2 = st.columns(2)
    c1.metric("Promised by (" + str(order["promised_eta_hours"]) + " h)",
              date_text(order["order_date"], order["promised_eta_hours"]))
    if predicted_hours is None:
        c2.metric("Predicted by", "API is off")
    else:
        c2.metric("Predicted by (" + str(predicted_hours) + " h)", date_text(order["order_date"], predicted_hours))

    history = run_query("""SELECT event_seq, event_type, event_timestamp, location_city, remarks
                           FROM delivery_logs WHERE order_id = :id ORDER BY event_timestamp""", {"id": order_id})
    st.write("Delivery history")
    if len(history) == 0:
        st.info("No delivery events yet.")
    else:
        st.dataframe(history, width="stretch", hide_index=True)