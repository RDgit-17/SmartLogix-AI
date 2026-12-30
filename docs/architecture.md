# SmartLogix AI: Project Architecture

## Overview

```mermaid
flowchart LR
    U[Customer / Company user] --> A[Streamlit app]
    A --> API[FastAPI]
    A --> DB[(PostgreSQL on RDS)]
    A --> C[Chatbot]
    A --> S3[(S3: damage photos)]
    API --> M[Saved models]
    C --> DB
    C --> G[Google Gemini]
```

## Data flow

1. The raw data files are cleaned in the notebooks in `cleaning/`.
2. The cleaned data is loaded into PostgreSQL.
3. The models are trained in `model_building/` and saved in `models/`.
4. Predictions are served by the API in `api/`.
5. The results are shown in the Streamlit app in `app/`.

## Database

| Group | Tables |
|---|---|
| Customers and orders | `customers`, `orders`, `product_catalog`, `customer_reviews` |
| Delivery and fleet | `delivery_logs`, `fleet_vehicles`, `maintenance_history`, `drone_telemetry` |
| Routes and conditions | `gps_routes`, `route_orders`, `route_waypoints`, `traffic_data`, `weather_data` |
| Added by the app | `drone_damage_logs`, `refund_requests` |

The links between the tables are defined in `SQL/tables_linking.sql`.

## API endpoints

| Endpoint | Purpose | Used in the app |
|---|---|---|
| `/predict/eta` | delivery time | My orders |
| `/predict/maintenance` | drone maintenance risk | Drone maintenance |
| `/predict/damage` | drone damage detection | Damage detection |
| `/predict/mode` | delivery mode | API only |
| `/predict/sentiment` | review sentiment | API only |
| `/chat` | chatbot agents | API only |

## Chatbot

1. A question is typed by the customer.
2. Order tracking, cancel and refund requests are handled directly by the database.
3. Other questions are passed to a support agent or a product agent, which uses Gemini.
4. If Gemini is not available, the answer is taken from the database or the FAQs.

## Deployment

```mermaid
flowchart LR
    B[Browser] -->|port 8501| S
    subgraph EC2
        S[Streamlit] -->|port 8000| F[FastAPI]
    end
    S --> R[(RDS PostgreSQL)]
    F --> Mo[Saved models]
    S --> S3[(S3)]
    S --> G[Gemini API]
```

The deployment steps are given in the [README](../README.md#deployment-guide-aws).
