import io
import os
import boto3
from datetime import datetime

import requests
import streamlit as st
from dotenv import load_dotenv
from PIL import Image, ImageDraw
from sqlalchemy import text

from db import get_engine, run_query

load_dotenv()
API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")
SAVE_FOLDER = "uploads/damage"


def save_log(drone_id, image_name, saved_path, damage_class, confidence):
    sql = text(
        "INSERT INTO drone_damage_logs (drone_id, image_name, s3_path, damage_class, confidence) "
        "VALUES (:drone_id, :image_name, :s3_path, :damage_class, :confidence)"
    )
    with get_engine().begin() as conn:
        conn.execute(sql, {
            "drone_id": drone_id,
            "image_name": image_name,
            "s3_path": saved_path,
            "damage_class": damage_class,
            "confidence": confidence,
        })


def draw_box(image_bytes, box, label):
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    draw = ImageDraw.Draw(image)
    width = max(3, image.size[0] // 120)
    draw.rectangle(box, outline=(255, 0, 0), width=width)
    draw.text((box[0] + 5, box[1] + 5), label, fill=(255, 0, 0))
    return image


def damage_page():
    st.header("Drone damage detection")
    st.write("Upload a photo of a drone or one of its parts. The model draws a box around the damage it finds.")

    drone_id = st.text_input("Drone ID", value="VEH-0019")
    photo = st.file_uploader("Drone photo", type=["jpg", "jpeg", "png"])

    if photo is not None:
        photo_bytes = photo.getvalue()

        if st.button("Detect damage"):
            try:
                reply = requests.post(
                    API_URL + "/predict/damage",
                    files={"file": (photo.name, photo_bytes, photo.type)},
                    timeout=60,
                )
                found = reply.json()["boxes"]
            except Exception as error:
                st.error("Could not reach the API. Is uvicorn running? " + str(error))
                return

            if len(found) == 0:
                st.image(photo_bytes, width=450)
                st.info("The model could not find anything in this photo. Try a clearer, closer photo.")
                return

            best = found[0]
            damage_class = best["damage_class"]
            confidence = best["confidence"]
            label = damage_class.replace("_", " ") + " " + str(confidence) + "%"

            st.image(draw_box(photo_bytes, best["box"], label), width=450)

            if damage_class == "healthy_drone":
                st.success(f"Healthy drone ({confidence}% sure)")
            else:
                st.error(f"Damage found: {damage_class.replace('_', ' ')} ({confidence}% sure)")

            st.write("Top guesses")
            st.dataframe(
                [{"class": b["damage_class"], "confidence %": b["confidence"]} for b in found],
                hide_index=True,
                width="stretch",
            )

            os.makedirs(SAVE_FOLDER, exist_ok=True)
            saved_name = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + photo.name
            with open(os.path.join(SAVE_FOLDER, saved_name), "wb") as f:
                f.write(photo_bytes)
            saved_path = SAVE_FOLDER + "/" + saved_name

            bucket = os.getenv("S3_BUCKET")
            if bucket:
                try:
                    s3 = boto3.client("s3", region_name=os.getenv("AWS_REGION"))
                    s3.put_object(Bucket=bucket, Key="damage/" + saved_name, Body=photo_bytes)
                    saved_path = "s3://" + bucket + "/damage/" + saved_name
                except Exception as error:
                    st.warning("Could not upload to S3, kept the local copy. " + str(error))

            save_log(drone_id, saved_name, saved_path, damage_class, confidence)
            st.caption("Result saved to the damage log.")

    st.subheader("Recent detections")
    recent = run_query(
        "SELECT log_id, drone_id, damage_class, confidence, detected_at "
        "FROM drone_damage_logs ORDER BY detected_at DESC LIMIT 10",
        {},
    )
    st.dataframe(recent, hide_index=True, width="stretch")