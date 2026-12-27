# SmartLogix AI

This logistics project is a single web app. The data is cleaned and stored in a PostgreSQL database. Machine learning models, delivery route planning, drone damage detection and a support chatbot are included.

## Features

**Customer login**
- **My orders:** order list, tracking history, promised and predicted delivery time.
- **Products:** recommendations from purchase history, search and filters, review summaries.
- **Support chat:** order tracking, policy questions, product questions, and cancel or refund requests with confirmation.

**Company login**
- **Dashboards:** delivery monitoring, fleet status, drone health, customer orders, delivery analytics.
- **Drone maintenance:** check one drone or rank all drones by maintenance risk.
- **Route optimization:** plans routes using vehicle capacity, range, speed and order deadlines, shown on a map.
- **Damage detection:** upload a drone photo; the damage is boxed, logged and stored in S3.

## Tools used

| Area | Tools |
|---|---|
| App and API | Streamlit, FastAPI |
| Database | PostgreSQL (AWS RDS) |
| Machine learning | scikit-learn |
| Computer vision | Ultralytics YOLO |
| Optimization | Google OR-Tools |
| Chatbot | LangChain, Gemini or Ollama, sentence-transformers |
| Cloud | AWS EC2, RDS, S3 |

## Folders in this project

| Folder | Contents |
|---|---|
| `app/` | Streamlit pages |
| `api/` | FastAPI prediction endpoints |
| `chatbot/` | Agents, database tools and FAQ search |
| `cleaning/` | Data cleaning notebooks |
| `model_building/` | Model training notebooks |
| `models/` | Saved models |
| `SQL/` | Table creation, links and checks |
| `data/` | Raw and cleaned data |
| `yolo/` | Damage detection work |
| `docs/` | Documentation |

## Running the project locally

Python 3.12 is used. All commands are run from the main project folder.

### 1. Install packages

```bash
python -m venv .venv
.venv\Scripts\activate            # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Create a `.env` file

```
DB_USER=
DB_PASSWORD=
DB_HOST=
DB_PORT=5432
DB_NAME=

COMPANY_USER=
COMPANY_PASSWORD=

# gemini or ollama
LLM_PROVIDER=gemini
LLM_MODEL=
# only needed for gemini
LLM_API_KEY=

# optional: without a bucket, photos are saved locally only
S3_BUCKET=
AWS_REGION=
```

### 3. Prepare the data and database

1. Put the raw files in `data/raw/` and run the notebooks in `cleaning/`. Run `product_catalog.ipynb` **before** `orders.ipynb`.
2. Run `SQL/table_creation.sql`.
3. Load the cleaned CSV files from `data/clean/` into the tables.
4. Run `SQL/tables_linking.sql`, then `SQL/new_tables.sql`.
5. Check the result with `SQL/row_count_check.sql`.

### 4. Run

Use two terminals:

```bash
uvicorn api.main:app --host 127.0.0.1 --port 8000
```

```bash
streamlit run app/app.py
```

Open http://localhost:8501. Customers log in with a customer ID. Company users log in with the username and password from `.env`. The API documentation is at http://127.0.0.1:8000/docs.

## Deployment guide (AWS)

| Service | Used for |
|---|---|
| EC2 (Ubuntu 24.04) | runs the Streamlit app and the FastAPI server |
| RDS (PostgreSQL) | database |
| S3 | stores uploaded drone damage photos |
| IAM | access for uploading to S3 |

The app is opened on port 8501. The API runs on port 8000 and can only be reached from inside the server.

The project and the `.env` file are copied to the server, and the app is started with these commands:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-server.txt
nohup uvicorn api.main:app --host 127.0.0.1 --port 8000 > api.log 2>&1 &
nohup streamlit run app/app.py --server.address 0.0.0.0 --server.port 8501 --server.headless true > app.log 2>&1 &
```

Note: in the security groups, port 8501 must be open for the app, and port 5432 must be open from the server to RDS.

## Model results

| Task | Method | Result on test data |
|---|---|---|
| Delivery mode | Hist Gradient Boosting | 94% accuracy (macro F1 0.81) |
| Delivery time | Hist Gradient Boosting | 1.27 h average error, R² 0.977 |
| Drone maintenance | Hist Gradient Boosting, balanced classes | 93% recall, 88% precision |
| Review sentiment | TF-IDF and Logistic Regression | 100% accuracy on 54 reviews |

**Route optimization:** reordering the stops of 100 recorded routes reduced the total distance by 16.9% (4,384 km to 3,643 km).

## Chatbot

On AWS, **Google Gemini** is used for the chatbot through LangChain. On a laptop, Ollama can be used instead. This is set in the `.env` file:

```
LLM_PROVIDER=gemini
LLM_MODEL=gemini-3.5-flash     # any current Gemini model ID
LLM_API_KEY=your-key           # from Google AI Studio
```

The right tool (such as FAQ search or product search) is picked by Gemini, and the reply is written from the tool result. Calls to Gemini are limited in `chatbot/langchain_agents.py`, so a reply can take a few seconds.

- Order tracking, cancel and refund are handled directly by the database, not by Gemini.
- Before a cancel or refund, the order owner is checked and a confirmation is asked for.
- For policy questions, 13 FAQs are searched by meaning.
- If Gemini is not working, answers are still given from the database or the FAQs.

## Limitations

- A 100% score was reached for sentiment, but only 266 different review texts were available. A lower score is likely on real reviews.
- Only 16% of Ship orders are caught by the delivery mode model, because very few of them are available.
- Only the customer ID is needed to log in. This is fine for a demo, but a password is needed in a real app.
- Results with low confidence (from 5%) are accepted in damage detection, so wrong results are possible.
- Traffic data is cleaned and stored, but it is not used in route planning.
- Predictive maintenance is built for drones only.

## Future work

- Email alerts for shipment status changes using AWS Lambda.
- Use of traffic data in route planning.
- API endpoints for route planning, order tracking and product recommendation.

## Documentation

The system design is described in [docs/architecture.md](docs/architecture.md).
