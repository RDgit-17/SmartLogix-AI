import os
from dotenv import load_dotenv, find_dotenv
from langchain_core.tools import tool
from langchain.agents import create_agent

import chatbot          # the file above: SQL tools, FAQ search, maintenance model

load_dotenv(find_dotenv())


# ---------------------------------------------------------------
# 1. Wrap our functions as LangChain tools
#    (the text inside """ """ is what the LLM reads to decide when to use a tool)
# ---------------------------------------------------------------
@tool
def track_order(order_id: str) -> str:
    """Get the status and delivery history of ONE order. Input: the order ID, like ORD-004548."""
    return chatbot.track_order(order_id)


@tool
def search_faq(question: str) -> str:
    """Answer general questions about delivery policies: cancelling, returns, damaged parcels, drone limits, delays, payment."""
    return chatbot.search_faq(question)


@tool
def fleet_status(hub_code: str = "") -> str:
    """Count the vehicles by type and status (Active, Idle, Maintenance, Retired). Optional input: a hub code like HUB-DEL."""
    return chatbot.fleet_status(hub_code)


@tool
def delivery_exceptions(hub_code: str = "") -> str:
    """Show failed delivery attempts and returns grouped by exception code. Optional input: a hub code like HUB-DEL."""
    return chatbot.delivery_exceptions(hub_code)


@tool
def drone_health(drone_id: str) -> str:
    """Get the latest readings of one drone and the predicted chance that it needs maintenance. Input: the drone ID, like VEH-0019."""
    return chatbot.drone_health(drone_id)


@tool
def product_info(name: str) -> str:
    """Get the details of ONE product: price, rating, stock and weight. Input: the product name."""
    return chatbot.product_info(name)


@tool
def compare_products(name1: str, name2: str) -> str:
    """Compare two products side by side. Input: the two product names."""
    return chatbot.compare_products(name1, name2)


@tool
def review_summary(name: str) -> str:
    """Summarise the customer reviews of a product: count, average rating, sentiment and common comments. Input: the product name."""
    return chatbot.review_summary(name)


@tool
def recommend_products(category: str, max_price: float = 1000000) -> str:
    """Recommend the best rated products in a category (Electronics, Furniture, Groceries ...), optionally under a maximum price."""
    return chatbot.recommend_products(category, max_price)


# ---------------------------------------------------------------
# 2. Choose the LLM: Gemini (default) or Ollama, from the .env file
# ---------------------------------------------------------------
def get_llm():
    provider = os.getenv("LLM_PROVIDER", "gemini").lower()

    if provider == "ollama":
        from langchain_ollama import ChatOllama
        return ChatOllama(model=os.getenv("LLM_MODEL"), temperature=0)

    from langchain_core.rate_limiters import InMemoryRateLimiter
    from langchain_google_genai import ChatGoogleGenerativeAI
    limiter = InMemoryRateLimiter(requests_per_second=0.08, check_every_n_seconds=0.2, max_bucket_size=1)
    return ChatGoogleGenerativeAI(model=os.getenv("LLM_MODEL"), google_api_key=os.getenv("LLM_API_KEY"),
                                  temperature=0, max_retries=4, rate_limiter=limiter)

# ---------------------------------------------------------------
# 3. The three agents
# ---------------------------------------------------------------
llm = None
agents = {}

def build_agents():
    global llm, agents
    if llm is None:
        llm = get_llm()

    agents["support"] = create_agent(
        llm,
        tools=[track_order, search_faq],
        system_prompt="You are the Customer Support Agent of SmartLogix, a logistics company. "
                      "If the question is not about SmartLogix orders, deliveries, returns or policies, reply only: 'I can only help with SmartLogix topics.' "
                      "Otherwise always call a tool first. Then answer using the tool result: repeat its key facts exactly "
                      "(status, cities, delivery mode, times). If you used search_faq, state its answer sentences. If you used track_order or my_orders, give only the order facts and never mention any policy. "
                      "Never add advice, apologies or facts that are not in the tool result. Keep the answer to 2 or 3 sentences.")

    agents["logistics"] = create_agent(
        llm,
        tools=[fleet_status, delivery_exceptions, drone_health],
        system_prompt="You are the Logistics Monitoring Agent of SmartLogix. "
                      "If the question is not about the fleet, deliveries or drones, reply only: 'I can only help with SmartLogix topics.' "
                      "Otherwise always call a tool first. State every number from the tool result exactly, including the predicted "
                      "maintenance chance in percent. For a drone, say it needs maintenance attention if that chance is 50% or more, "
                      "otherwise say it looks fine. Never add facts that are not in the tool result. Keep the answer to 3 sentences.")

    agents["recommendation"] = create_agent(
        llm,
        tools=[product_info, compare_products, review_summary, recommend_products],
        system_prompt='''The catalog categories are Electronics (smartphones, mobile phones, headphones, tablets, smartwatches, laptops), Apparel, 
                        Furniture, Groceries, Industrial, Pharma, Books and Home Appliance. Any question about recommending, comparing or buying these items is on topic, and 
                        a mobile phone means a smartphone, so call recommend_products with the category. Prices are in rupees. 
                        Only if the question is clearly not about products, such as sports or news, reply only: 'I can only help with SmartLogix topics.'''
                      "If the question is not about products, prices or reviews, reply only: 'I can only help with SmartLogix topics.' "
                      "Otherwise always call a tool first. Quote product names, prices and ratings exactly as the tool returns them. "
                      "Never add facts that are not in the tool result. Keep the answer short.")


# ---------------------------------------------------------------
# 4. The router: picks which agent should handle the question
# ---------------------------------------------------------------
def pick_agent(question):
    q = question.lower()
    logistics_words = ["fleet", "vehicle", "maintenance", "health", "exception", "failed deliver", "how many"]
    recommendation_words = ["product", "recommend", "compare", "review", "price", "under ", "best ", "cheapest"]

    for word in logistics_words:
        if word in q:
            return "logistics"
    for word in recommendation_words:
        if word in q:
            return "recommendation"
    return "support"


def chat(question, show_steps=True):
    if len(agents) == 0:
        build_agents()

    agent_name = pick_agent(question)
    result = agents[agent_name].invoke({"messages": [{"role": "user", "content": question}]})

    if show_steps:
        print("[agent:", agent_name, "]")
        for message in result["messages"]:
            if getattr(message, "tool_calls", None):
                for call in message.tool_calls:
                    print("[tool:", call["name"], "| input:", call["args"], "]")

    return result["messages"][-1].text