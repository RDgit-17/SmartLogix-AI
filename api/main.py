import os
import sys
import pickle
import pandas as pd
from typing import Optional
from fastapi import FastAPI
from pydantic import BaseModel
import io
from fastapi import File, UploadFile
from PIL import Image
from ultralytics import YOLO


app = FastAPI(title="SmartLogix AI API")

# ---------------------------------------------------------------
# 1. Load the saved models once, when the API starts
# ---------------------------------------------------------------
MODELS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "models")


def load(file_name):
    return pickle.load(open(os.path.join(MODELS, file_name), "rb"))


mode_model = load("delivery_mode.pkl")
mode_info = load("delivery_mode_info.pkl")
eta_model = load("eta_pred.pkl")
eta_info = load("eta_pred_info.pkl")
maintenance_model = load("maintenance_model.pkl")
maintenance_info = load("maintenance_model_info.pkl")
sentiment_model = load("sentiment_model.pkl")
sentiment_tfidf = load("sentiment_tfidf.pkl")
damage_detector = YOLO("models/damage_detector.pt")

# ---------------------------------------------------------------
# 2. Turn one request into the same table shape the model was trained on
# ---------------------------------------------------------------
def prepare(values, info):
    row = {}
    for col in info["num_cols"] + info.get("bool_cols", []):
        value = values.get(col)
        if value is None:
            value = info["num_fill"][col]              # missing -> the training median
        row[col] = float(value)
    for col in info["cat_cols"]:
        value = values.get(col)
        if value is None:
            value = info["cat_fill"][col]              # missing -> the most common training value
        row[col] = value
    table = pd.DataFrame([row])
    table = pd.get_dummies(table, columns=info["cat_cols"])
    return table.reindex(columns=info["columns"], fill_value=0)


# ---------------------------------------------------------------
# 3. What each endpoint expects (the fields of the request)
# ---------------------------------------------------------------
class ModeRequest(BaseModel):
    distance_km: float
    package_weight: float
    quantity: Optional[float] = None
    order_value_inr: Optional[float] = None
    length_cm: Optional[float] = None
    width_cm: Optional[float] = None
    height_cm: Optional[float] = None
    is_fragile: Optional[bool] = None
    is_hazmat: Optional[bool] = None
    cold_chain_required: Optional[bool] = None
    delivery_priority: Optional[str] = None
    payment_mode: Optional[str] = None
    weather_condition_at_dest: Optional[str] = None
    origin_city: Optional[str] = None
    destination_city: Optional[str] = None
    destination_state: Optional[str] = None


class EtaRequest(BaseModel):
    distance_km: float
    package_weight: float
    transport_mode: str
    quantity: Optional[float] = None
    length_cm: Optional[float] = None
    width_cm: Optional[float] = None
    height_cm: Optional[float] = None
    is_fragile: Optional[bool] = None
    is_hazmat: Optional[bool] = None
    cold_chain_required: Optional[bool] = None
    delivery_priority: Optional[str] = None
    weather_condition_at_dest: Optional[str] = None


class MaintenanceRequest(BaseModel):
    flight_duration_min: Optional[float] = None
    cumulative_flight_hours: Optional[float] = None
    battery_cycles: Optional[float] = None
    battery_start_pct: Optional[float] = None
    battery_end_pct: Optional[float] = None
    battery_health_pct: Optional[float] = None
    motor_temp_c: Optional[float] = None
    vibration_rms: Optional[float] = None
    payload_kg: Optional[float] = None
    max_altitude_m: Optional[float] = None
    wind_speed_kmph: Optional[float] = None
    rotor_rpm_avg: Optional[float] = None
    route_deviation_m: Optional[float] = None
    gps_signal_quality: Optional[str] = "Good"
    error_codes: Optional[str] = "No error"


class SentimentRequest(BaseModel):
    text: str


class ChatRequest(BaseModel):
    question: str


# ---------------------------------------------------------------
# 4. The endpoints
# ---------------------------------------------------------------
@app.get("/")
def home():
    return {"message": "SmartLogix AI API is running. Open /docs to try every endpoint."}


@app.post("/predict/mode")
def predict_mode(request: ModeRequest):
    table = prepare(request.model_dump(), mode_info)
    chances = mode_model.predict_proba(table)[0]
    ranked = sorted(zip(mode_model.classes_, chances), key=lambda pair: pair[1], reverse=True)
    return {"recommended_mode": ranked[0][0],
            "confidence": round(float(ranked[0][1]), 3),
            "all_modes": {name: round(float(p), 3) for name, p in ranked}}


@app.post("/predict/eta")
def predict_eta(request: EtaRequest):
    table = prepare(request.model_dump(), eta_info)
    hours = float(eta_model.predict(table)[0])
    return {"eta_hours": round(hours, 1)}


@app.post("/predict/maintenance")
def predict_maintenance(request: MaintenanceRequest):
    table = prepare(request.model_dump(), maintenance_info)
    chance = float(maintenance_model.predict_proba(table)[0][1])
    return {"maintenance_needed": chance >= 0.5,
            "probability": round(chance, 3)}


@app.post("/predict/sentiment")
def predict_sentiment(request: SentimentRequest):
    vector = sentiment_tfidf.transform([request.text])
    return {"sentiment": str(sentiment_model.predict(vector)[0])}


@app.post("/chat")
def chat_endpoint(request: ChatRequest):
    chatbot_folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chatbot")
    if chatbot_folder not in sys.path:
        sys.path.append(chatbot_folder)                 # so Python can find langchain_agents.py
    from langchain_agents import chat
    return {"answer": chat(request.question, show_steps=False)}

@app.post("/predict/damage")
async def predict_damage(file: UploadFile = File(...)):
    data = await file.read()
    image = Image.open(io.BytesIO(data)).convert("RGB")
    result = damage_detector(image, conf=0.05, verbose=False)[0]
    found = []
    for box in result.boxes:
        x1, y1, x2, y2 = [round(float(v)) for v in box.xyxy[0]]
        found.append({
            "damage_class": result.names[int(box.cls)],
            "confidence": round(float(box.conf) * 100, 1),
            "box": [x1, y1, x2, y2],
        })
    found.sort(key=lambda b: b["confidence"], reverse=True)
    return {"boxes": found[:3]}