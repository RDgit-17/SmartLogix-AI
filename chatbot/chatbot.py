import os
import pickle
import numpy as np
import pandas as pd
from dotenv import load_dotenv, find_dotenv
from urllib.parse import quote_plus
from sqlalchemy import create_engine, text

# ---------------------------------------------------------------
# 1. Settings and database connection (everything comes from .env)
# ---------------------------------------------------------------
load_dotenv(find_dotenv())

user = os.getenv("DB_USER")
password = quote_plus(os.getenv("DB_PASSWORD"))
host = os.getenv("DB_HOST")
port = os.getenv("DB_PORT")
name = os.getenv("DB_NAME")

engine = create_engine(f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{name}")

MODELS_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "models")


# ---------------------------------------------------------------
# 2. SQL tools
# ---------------------------------------------------------------
def track_order(order_id):
    order_id = order_id.strip().upper()
    order = pd.read_sql(text("SELECT * FROM orders WHERE order_id = :id"), engine, params={"id": order_id})
    if len(order) == 0:
        return "I could not find order " + order_id

    o = order.iloc[0]
    logs = pd.read_sql(text("SELECT event_type, event_timestamp, location_city FROM delivery_logs WHERE order_id = :id ORDER BY event_timestamp"),
                       engine, params={"id": order_id})

    answer = "Order " + order_id + " | status: " + str(o['order_status']) + " | " + str(o['origin_city']) + " to " + str(o['destination_city'])
    answer = answer + " | priority: " + str(o['delivery_priority']) + " | mode: " + str(o['transport_mode'])
    answer = answer + " | promised delivery time: " + str(o['promised_eta_hours']) + " hours"

    if len(logs) > 0:
        last = logs.iloc[-1]
        answer = answer + "\nLatest event: " + str(last['event_type']) + " at " + str(last['event_timestamp']) + " (" + str(last['location_city']) + ")"
        answer = answer + "\nHistory: " + ", ".join(logs['event_type'].tolist())
    return answer


def find_product(name):
    return pd.read_sql(text("SELECT * FROM product_catalog WHERE LOWER(product_name) LIKE :n LIMIT 1"),
                       engine, params={"n": "%" + name.lower() + "%"})


def product_info(name):
    p = find_product(name)
    if len(p) == 0:
        return "I could not find a product called " + name
    p = p.iloc[0]
    return (p['product_name'] + " (" + p['product_id'] + ") | " + p['category'] + " - " + p['sub_category'] +
            " | price: Rs " + str(round(p['price_amount'])) + " | rating: " + str(p['avg_rating']) +
            " | stock: " + str(p['stock_qty']) + " | weight: " + str(p['weight_kg']) + " kg")


def compare_products(name1, name2):
    a = find_product(name1)
    b = find_product(name2)
    if len(a) == 0 or len(b) == 0:
        return "I could not find one of the two products."
    table = pd.concat([a, b])[['product_name', 'category', 'price_amount', 'avg_rating', 'stock_qty', 'weight_kg']]
    return table.to_string(index=False)


def review_summary(name):
    p = find_product(name)
    if len(p) == 0:
        return "I could not find a product called " + name
    product_id = p.iloc[0]['product_id']
    r = pd.read_sql(text("SELECT rating, review_text, sentiment_label FROM customer_reviews WHERE product_id = :id"),
                    engine, params={"id": product_id})
    if len(r) == 0:
        return "No reviews yet for " + p.iloc[0]['product_name']
    counts = r['sentiment_label'].value_counts().to_dict()
    common = r['review_text'].dropna().value_counts().head(3).index.tolist()
    return (p.iloc[0]['product_name'] + ": " + str(len(r)) + " reviews, average rating " + str(round(r['rating'].mean(), 2)) +
            "\nSentiment: " + str(counts) + "\nCommon comments: " + " | ".join(common))


def recommend_products(category, max_price=1000000):
    p = pd.read_sql(text("""SELECT product_name, category, ROUND(price_amount) AS price_rs, avg_rating FROM product_catalog
                            WHERE LOWER(category) = :c AND price_amount <= :m AND stock_qty > 0
                            AND avg_rating IS NOT NULL
                            ORDER BY avg_rating DESC LIMIT 3"""),
                    engine, params={"c": category.lower(), "m": max_price})
    if len(p) == 0:
        return "No products found for " + category
    lines = []
    for _, r in p.iterrows():
        lines.append(r['product_name'] + " (" + r['category'] + ") | price: Rs " + str(int(r['price_rs'])) + " | rating: " + str(r['avg_rating']))
    return "\n".join(lines)

# ---------------------------------------------------------------
# 3. Tools for the logistics monitoring agent
# ---------------------------------------------------------------
def fleet_status(hub_code=""):
    sql = "SELECT vehicle_type, fleet_status, COUNT(*) AS vehicles FROM fleet_vehicles"
    params = {}
    if hub_code != "":
        sql = sql + " WHERE hub_code = :h"
        params = {"h": hub_code.strip().upper()}
    sql = sql + " GROUP BY vehicle_type, fleet_status ORDER BY vehicle_type, fleet_status"
    table = pd.read_sql(text(sql), engine, params=params)
    if len(table) == 0:
        return "No vehicles found for hub " + hub_code
    return table.to_string(index=False)


def delivery_exceptions(hub_code=""):
    sql = "SELECT event_type, exception_code, COUNT(*) AS events FROM delivery_logs WHERE event_type IN ('Failed Attempt', 'Rto Initiated')"
    params = {}
    if hub_code != "":
        sql = sql + " AND hub_code = :h"
        params = {"h": hub_code.strip().upper()}
    sql = sql + " GROUP BY event_type, exception_code ORDER BY events DESC LIMIT 8"
    table = pd.read_sql(text(sql), engine, params=params)
    if len(table) == 0:
        return "No delivery exceptions found."
    return table.to_string(index=False)


def drone_health(drone_id):
    drone_id = drone_id.strip().upper()
    flight = pd.read_sql(text("SELECT * FROM drone_telemetry WHERE drone_id = :id ORDER BY flight_timestamp DESC NULLS LAST LIMIT 1"),
                         engine, params={"id": drone_id})
    if len(flight) == 0:
        return "I could not find telemetry for drone " + drone_id

    model = pickle.load(open(os.path.join(MODELS_FOLDER, "maintenance_model.pkl"), "rb"))
    info = pickle.load(open(os.path.join(MODELS_FOLDER, "maintenance_model_info.pkl"), "rb"))

    row = flight[info["num_cols"] + info["cat_cols"]].copy()
    row['error_codes'] = row['error_codes'].fillna("No error")
    for col in info["num_cols"]:
        row[col] = pd.to_numeric(row[col], errors="coerce").fillna(info["num_fill"][col])
    row = pd.get_dummies(row, columns=info["cat_cols"])
    row = row.reindex(columns=info["columns"], fill_value=0)

    chance = model.predict_proba(row)[0][1]
    f = flight.iloc[0]
    answer = "Drone " + drone_id + " | latest flight: " + str(f['flight_timestamp'])
    answer = answer + " | battery health: " + str(f['battery_health_pct']) + "% | motor temp: " + str(f['motor_temp_c']) + " C"
    answer = answer + " | vibration: " + str(f['vibration_rms']) + " | error codes: " + str(f['error_codes'])
    answer = answer + "\nPredicted chance that maintenance is needed: " + str(round(chance * 100)) + "%"
    return answer


# ---------------------------------------------------------------
# 4. FAQ knowledge base and search (RAG)
# ---------------------------------------------------------------
faqs = [
    {"question": "Where is my package? How can I track my order and check delivery status?",
     "answer": "Share your order ID (for example ORD-004548) and the assistant will show the latest delivery status and history."},
    {"question": "How long does delivery take?",
     "answer": "Delivery time depends on the distance, the delivery mode and the priority. Same-Day and Express orders are handled first, and the promised time is shown with each order."},
    {"question": "What delivery modes do you offer?",
     "answer": "We deliver by Drone, Bike, Van, Truck, Air Cargo and Ship. The mode is chosen from the distance, weight and size of the package."},
    {"question": "What is the weight limit for drone delivery?",
     "answer": "Drones carry light packages only, up to about 6 kg, and only over short distances because of battery range."},
    {"question": "What happens if I am not available at the time of delivery?",
     "answer": "The delivery partner records a failed attempt and tries again. After repeated failed attempts, the order may be returned to the sender."},
    {"question": "Can I cancel my order?",
     "answer": "Orders can be cancelled before they are picked up. Once an order is in transit, it can no longer be cancelled."},
    {"question": "How do I return a product?",
     "answer": "Delivered orders can be returned by contacting customer support with the order ID. A pickup will be arranged and the refund is processed after inspection."},
    {"question": "How are fragile items handled?",
     "answer": "Fragile items are marked and packed with extra protection, and they are handled with care at every step."},
    {"question": "Do you deliver hazardous items?",
     "answer": "Hazardous items are shipped only by approved modes and with special handling. They cannot be sent by drone."},
    {"question": "What is cold chain delivery?",
     "answer": "Cold chain delivery keeps products such as medicines and food at a controlled temperature all the way to the customer."},
    {"question": "What should I do if my package arrives damaged?",
     "answer": "Contact customer support with the order ID and a photo of the damage. We will arrange a replacement or a refund."},
    {"question": "What payment methods are accepted?",
     "answer": "We accept the payment modes available at checkout, including online payments and cash on delivery for eligible orders."},
    {"question": "Will weather delay my delivery?",
     "answer": "Bad weather such as storms or heavy rain can delay deliveries, especially by drone. The tracking status will show any delay."},
]

embedder = None
faq_vectors = None


def search_faq(question):
    global embedder, faq_vectors
    if embedder is None:                                   # load the model only the first time
        from sentence_transformers import SentenceTransformer
        embedder = SentenceTransformer("all-MiniLM-L6-v2")
        texts = []
        for f in faqs:
            texts.append(f["question"] + " " + f["answer"])
        faq_vectors = embedder.encode(texts)

    question_vector = embedder.encode([question])[0]
    scores = []
    for v in faq_vectors:
        scores.append(np.dot(question_vector, v) / (np.linalg.norm(question_vector) * np.linalg.norm(v)))

    best = np.argsort(scores)[::-1][:2]
    if scores[best[0]] < 0.3:
        return "No FAQ matches this question."
    answer = ""
    for i in best:
        if scores[i] >= 0.3 and scores[i] >= scores[best[0]] - 0.1:
            answer = answer + "- " + faqs[i]["answer"] + "\n"
    return answer