# SmartLogix AI

This logistics project is a single web app. The data is cleaned and stored in a PostgreSQL database. Machine learning models, delivery route planning, drone damage detection and a support chatbot are included. The project runs on AWS.

## Live demo (AWS)

- App: http://54.153.177.105
- API documentation (FastAPI): http://54.153.177.105:8000/docs

The demo uses HTTP only. If Chrome says "This site doesn't support a secure connection", click **Continue to site**.

- Customer login: customer ID `PUT-A-REAL-CUSTOMER-ID-HERE`
- Company login: shared separately with the evaluator.

The chatbot uses Gemini, so a reply can take 10 to 25 seconds.

## Features

**Customer login**
- **My orders:** order list, tracking history, promised and predicted delivery time.
- **Products:** recommendations, search and filters, review summaries.
- **Support chat:** order tracking, policy questions, product questions, and cancel or refund requests with confirmation. An email is sent after a cancel or refund.

**Company login**
- **Dashboards:** delivery monitoring, fleet status, drone health, customer orders, delivery analytics.
- **Drone maintenance:** check one drone or rank all drones by maintenance risk.
- **Route optimization:** plans routes using vehicle capacity, range, speed and deadlines, shown on a map.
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
| Cloud | AWS EC2, RDS, S3, Lambda, SES |

## Folders in this project

| Folder or file | Contents |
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
| `lambda/` | Code of the AWS Lambda function that sends emails |
| `s3_models.py` | Uploads the models to S3 and downloads them from S3 |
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
AWS_ACCESS_KEY_ID=
AWS_SECRET_ACCESS_KEY=

# optional: name of the Lambda function that sends emails
LAMBDA_NAME=
```

The `.env` file is never uploaded to GitHub.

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
| Elastic IP | a fixed public address for the server |
| RDS (PostgreSQL) | database |
| S3 | stores damage photos (`damage/`) and the model files (`models/`) |
| Lambda + SES | sends an email after an order is cancelled or a refund is requested |
| IAM | access for S3 and Lambda |

**Models in S3.** The model files are stored in the S3 bucket under `models/`. They are uploaded from the laptop and downloaded onto the server, where the API loads them:

```bash
python s3_models.py upload      # run on the laptop
python s3_models.py download    # run on the server
```

**Setting up the server.** The project and the `.env` file are copied to the server. Then:

```bash
sudo apt install -y libgl1 libglib2.0-0t64
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-server.txt
python s3_models.py download
```

**Keeping it running.** The API (port 8000) and the app (port 8501) run as systemd services, so they start by themselves after a reboot. Port 80 is forwarded to 8501. After changing code on the server:

```bash
sudo systemctl restart smartlogix-api smartlogix-app
```

**Security groups.** Ports 80, 8501 and 8000 are open for the app and the API. SSH (22) is open only to the developer's own IP. The database (5432) is open only to the server and the developer's own IP.

**Lambda and SES.** The Lambda function `smartlogix-notify` (code in `lambda/lambda_function.py`) sends an email through Amazon SES. The chatbot calls it after a cancel or a refund.

## Model results

| Task | Method | Result on test data |
|---|---|---|
| Delivery mode | Hist Gradient Boosting | 93% accuracy, ROC-AUC 0.90 |
| Delivery time | Hist Gradient Boosting | 1.3 h average error, R² 0.97 |
| Drone maintenance | Hist Gradient Boosting, balanced classes | 93% recall, 88% precision |
| Review sentiment | TF-IDF and Logistic Regression | 100% accuracy on 54 reviews |
| Damage detection | YOLOv8n | mAP@50 0.50, mean IoU 0.47 |

More detail (confusion matrices, other metrics) is in the notebooks in `model_building/` and `yolo/`.

**Route optimization:** reordering the stops of 100 recorded routes reduced the total distance by 16.9%.

## Chatbot

On AWS, **Google Gemini** is used for the chatbot through LangChain. On a laptop, Ollama can be used instead. This is set in the `.env` file.

- Order tracking, cancel and refund are handled directly by the database, not by Gemini.
- Before a cancel or refund, the order owner is checked and a confirmation is asked for.
- For policy questions, 13 FAQs are searched by meaning.
- Product recommendation questions are answered from the product table.
- If Gemini is not working, answers are still given from the database or the FAQs.

## Limitations

- A 100% score was reached for sentiment, but only 266 different review texts were available. A lower score is likely on real reviews.
- Only about 10% of Ship orders are caught by the delivery mode model, because very few of them are available.
- The damage detection model was trained on only 54 photos, so its scores are a rough guide.
- Only the customer ID is needed to log in. This is fine for a demo, but a password is needed in a real app.
- Traffic data is cleaned and stored, but it is not used in route planning.
- Predictive maintenance is built for drones only.
- The live demo uses HTTP only (no HTTPS).
- The email is sent only after a cancel or a refund. Amazon SES is in sandbox mode, so emails go only to one verified address.
- The data is synthetic, so some orders have a status that does not match their delivery log.

## Documentation

The system design is described in [docs/architecture.md](docs/architecture.md).