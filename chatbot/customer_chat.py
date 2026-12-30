import re
import os
import json
import boto3
import pandas as pd
from sqlalchemy import text
from langchain_core.tools import tool
from langchain.agents import create_agent

import chatbot
import langchain_agents


def read(sql, params):
    return pd.read_sql(text(sql), chatbot.engine, params=params)


# ---------------------------------------------------------------
# 1. Order tools that only see the logged-in customer's own orders
# ---------------------------------------------------------------
def list_my_orders(customer_id):
    orders = read("""SELECT o.order_id, o.order_date, p.product_name, o.order_status
                     FROM orders o LEFT JOIN product_catalog p ON p.product_id = o.product_id
                     WHERE o.customer_id = :c ORDER BY o.order_date DESC LIMIT 10""", {"c": customer_id})
    if len(orders) == 0:
        return "You have no orders yet."
    orders["order_date"] = pd.to_datetime(orders["order_date"]).dt.strftime("%d %b %Y")
    return "Your latest orders:\n" + orders.to_string(index=False)


def track_my_order(order_id, customer_id):
    order_id = order_id.strip().upper()
    mine = read("SELECT order_id FROM orders WHERE order_id = :o AND customer_id = :c", {"o": order_id, "c": customer_id})
    if len(mine) == 0:
        return "I could not find order " + order_id + " in your account."
    return chatbot.track_order(order_id)


def get_status(order_id, customer_id):
    row = read("SELECT order_status FROM orders WHERE order_id = :o AND customer_id = :c", {"o": order_id, "c": customer_id})
    if len(row) == 0:
        return None
    return str(row.iloc[0]["order_status"])


# ---------------------------------------------------------------
# 2. Cancel and refund: check the rules first, change data only after the customer confirms
# ---------------------------------------------------------------
def check_cancel(order_id, customer_id):
    status = get_status(order_id, customer_id)
    if status is None:
        return "I could not find order " + order_id + " in your account.", False
    if status.lower() == "pending":
        return "Order " + order_id + " is Pending and has not been picked up yet, so it can be cancelled. Do you want to cancel it?", True
    if status.lower() == "cancelled":
        return "Order " + order_id + " is already cancelled.", False
    return "Order " + order_id + " is " + status + ", so it can no longer be cancelled. Orders can be cancelled only before pickup.", False


def check_refund(order_id, customer_id):
    status = get_status(order_id, customer_id)
    if status is None:
        return "I could not find order " + order_id + " in your account.", False
    old = read("SELECT refund_id, status FROM refund_requests WHERE order_id = :o AND customer_id = :c",
               {"o": order_id, "c": customer_id})
    if len(old) > 0:
        return "A refund request (number " + str(old.iloc[0]["refund_id"]) + ") already exists for this order. Its status is " + str(old.iloc[0]["status"]) + ".", False
    if status.lower() in ["delivered", "returned", "cancelled"]:
        return "Order " + order_id + " is " + status + ", so you can request a refund. Do you want to submit a refund request?", True
    return "Order " + order_id + " is " + status + ". Refunds can be requested after the order is delivered, returned or cancelled.", False

def notify(order_id, status):
    # asks the AWS Lambda function to send an email; the app never stops if this fails
    try:
        name = os.getenv("LAMBDA_NAME")
        if not name:
            return
        client = boto3.client("lambda", region_name=os.getenv("AWS_REGION"))
        client.invoke(FunctionName=name, InvocationType="Event",
                      Payload=json.dumps({"order_id": order_id, "status": status}))
    except Exception:
        pass


def run_action(pending, customer_id):
    order_id = pending["order_id"]
    if pending["kind"] == "cancel":
        with chatbot.engine.begin() as connection:
            result = connection.execute(text("""UPDATE orders SET order_status = 'Cancelled'
                                                WHERE order_id = :o AND customer_id = :c AND LOWER(order_status) = 'pending'"""),
                                        {"o": order_id, "c": customer_id})
        if result.rowcount == 0:
            return "Order " + order_id + " could not be cancelled because its status has changed."
        notify(order_id, "Cancelled")
        return "Order " + order_id + " has been cancelled."

    with chatbot.engine.begin() as connection:
        row = connection.execute(text("""INSERT INTO refund_requests (order_id, customer_id, reason)
                                         VALUES (:o, :c, :r) RETURNING refund_id"""),
                                 {"o": order_id, "c": customer_id, "r": pending["reason"]}).fetchone()
    notify(order_id, "Refund requested")    
    return "Refund request number " + str(row[0]) + " has been submitted for order " + order_id + ". Its status is Requested."


def find_action(question):
    # "cancel ORD-123" or "refund ORD-123" -> (kind, order id); anything else -> None
    found = re.search(r"ORD-\d+", question, re.IGNORECASE)
    if found is None:
        return None
    q = question.lower()
    if "cancel" in q:
        return "cancel", found.group(0).upper()
    if "refund" in q or "return" in q:
        return "refund", found.group(0).upper()
    return None


# ---------------------------------------------------------------
# 3. The agents for a customer (built for the logged-in customer)
# ---------------------------------------------------------------
llm = None


def ask_agents(question, customer_id):
    global llm
    if llm is None:
        llm = langchain_agents.get_llm()

    @tool
    def my_orders() -> str:
        """List the logged-in customer's own orders (purchase history): order ID, date, product and status."""
        return list_my_orders(customer_id)

    @tool
    def track_order(order_id: str) -> str:
        """Get the status and delivery history of ONE of the customer's orders. Input: the order ID, like ORD-004548."""
        return track_my_order(order_id, customer_id)

    product_words = ["product", "recommend", "compare", "review", "price", "under ", "best ", "cheapest"]
    if any(word in question.lower() for word in product_words):
        agent = create_agent(
            llm,
            tools=[langchain_agents.product_info, langchain_agents.compare_products,
                   langchain_agents.review_summary, langchain_agents.recommend_products],
            system_prompt="You are the Product Recommendation Agent of SmartLogix. "
                          "If the question is not about products, prices or reviews, reply only: 'I can only help with SmartLogix topics.' "
                          "Otherwise always call a tool first. Quote product names, prices and ratings exactly as the tool returns them. "
                          "Never add facts that are not in the tool result. Keep the answer short.")
    else:
        agent = create_agent(
            llm,
            tools=[my_orders, track_order, langchain_agents.search_faq],
            system_prompt="You are the Customer Support Agent of SmartLogix, a logistics company. "
                          "Any question that contains an order ID like ORD-004548, or that asks about the customer's orders, delivery, cancellation, refunds or policies, is on topic: always call a tool for it. "
                          "Only if the question is clearly about something else, such as sports, news or general knowledge, reply only: 'I can only help with SmartLogix topics.' "
                          "Then answer using the tool result: repeat its key facts exactly. "
                          "If you used search_faq, state its answer sentences. If you used track_order or my_orders, give only the order facts and never mention any policy. "
                          "Never add advice, apologies or facts that are not in the tool result. Keep the answer to 2 or 3 sentences.")

    result = agent.invoke({"messages": [{"role": "user", "content": question}]})
    answer = result["messages"][-1].text
    if answer.strip() == "":
        raise ValueError("empty answer")
    return answer

def looks_like_order_question(question):
    if re.search(r"ORD-\d+", question, re.IGNORECASE):
        return True
    words = ["order", "deliver", "parcel", "package", "refund", "return", "track", "shipment"]
    return any(word in question.lower() for word in words)

def fallback_answer(question, customer_id):
    # used when the AI model is not available: answer straight from the database or the FAQ
    found = re.search(r"ORD-\d+", question, re.IGNORECASE)
    if found is not None:
        return track_my_order(found.group(0), customer_id)
    if any(word in question.lower() for word in ["my order", "orders", "purchase", "history", "bought"]):
        return list_my_orders(customer_id)
    return chatbot.search_faq(question)

def product_fallback(question):
    # answers product questions straight from the database when the AI model refuses
    q = question.lower()
    found = re.search(r"\d[\d,]*", question)
    max_price = float(found.group(0).replace(",", "")) if found else 1000000

    subs = {"Headphones": ["headphone", "earphone"], "Smartwatch": ["watch"], "Laptop": ["laptop"],
            "Tablet": ["tablet"], "Smartphone": ["phone", "mobile"]}
    for sub, words in subs.items():
        if any(w in q for w in words):
            p = read("""SELECT product_name, ROUND(price_amount) AS price_rs, avg_rating FROM product_catalog
                        WHERE sub_category = :s AND price_amount <= :m AND stock_qty > 0 AND avg_rating IS NOT NULL
                        ORDER BY avg_rating DESC LIMIT 3""", {"s": sub, "m": max_price})
            if len(p) == 0:
                return "No " + sub.lower() + " found under Rs " + str(int(max_price))
            lines = []
            for _, r in p.iterrows():
                lines.append(r["product_name"] + " | price: Rs " + str(int(r["price_rs"])) + " | rating: " + str(r["avg_rating"]))
            return "Top rated " + sub.lower() + " under Rs " + str(int(max_price)) + ":  \n" + "  \n".join(lines)

        categories = {"electronics": ["electronic"], "apparel": ["apparel", "cloth", "shirt"], "furniture": ["furniture"],
                  "groceries": ["grocer"], "industrial": ["industrial"], "pharma": ["pharma", "medicine"],
                  "books": ["book"], "home appliance": ["appliance"]}
    for category, words in categories.items():
        if any(w in q for w in words):
            return chatbot.recommend_products(category, max_price).replace("\n", "  \n")
    return None

# ---------------------------------------------------------------
# 4. The one function the page calls
# ---------------------------------------------------------------
def answer_customer(question, customer_id):
    # returns (answer text, pending action or None)
    action = find_action(question)
    if action is not None:
        kind, order_id = action
        if kind == "cancel":
            message, allowed = check_cancel(order_id, customer_id)
        else:
            message, allowed = check_refund(order_id, customer_id)
        if allowed:
            return message, {"kind": kind, "order_id": order_id, "reason": question}
        return message, None

        # order lookups never go through the AI model: answer straight from the database
    found = re.search(r"ORD-\d+", question, re.IGNORECASE)
    if found is not None:
        return track_my_order(found.group(0), customer_id).replace("\n", "  \n"), None

    q = question.lower()
    if any(w in q for w in ["my orders", "my order history", "purchase history", "what did i order", "what did i buy"]):
        return list_my_orders(customer_id), None

    try:
        if any(w in q for w in ["recommend", "best ", "cheapest", "under "]):
            product_answer = product_fallback(question)
        if product_answer is not None:
            return product_answer, None
        answer = ask_agents(question, customer_id)
    except Exception:
        return "(The assistant is busy, so here is the information directly.)\n" + fallback_answer(question, customer_id), None

        # the small model sometimes refuses a question that is clearly on topic: answer it from the database instead
    if "I can only help" in answer:
        product_answer = product_fallback(question)
        if product_answer is not None:
            return product_answer, None
        if looks_like_order_question(question):
            return fallback_answer(question, customer_id), None
    return answer, None