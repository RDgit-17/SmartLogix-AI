import os
import streamlit as st
from db import run_query
from dashboards import delivery_dashboard, fleet_dashboard, drone_dashboard, customer_orders_dashboard, analytics_dashboard
from maintenance_page import drone_maintenance_page
from routes_page import route_optimization_page
from customer_pages import my_orders_page, products_page
from chat_page import chat_page
from damage_page import damage_page

st.set_page_config(page_title="SmartLogix AI", layout="wide")


# ---------------------------------------------------------------
# 1. Login page (two roles: customer and company)
# ---------------------------------------------------------------
def login_page():
    st.title("SmartLogix AI")
    st.write("Please log in to continue.")
    customer_tab, company_tab = st.tabs(["Customer login", "Company login"])

    with customer_tab:
        customer_id = st.text_input("Customer ID", key="customer_id_box")
        if st.button("Login as customer"):
            customer_id = customer_id.strip().upper()
            found = run_query("SELECT customer_id, customer_name FROM customers WHERE customer_id = :id",
                              {"id": customer_id})
            if len(found) == 0:
                st.error("Customer ID not found.")
            else:
                st.session_state["role"] = "customer"
                st.session_state["customer_id"] = found.iloc[0]["customer_id"]
                st.session_state["name"] = found.iloc[0]["customer_name"]
                st.rerun()

    with company_tab:
        username = st.text_input("Username", key="company_user_box")
        password = st.text_input("Password", type="password", key="company_password_box")
        if st.button("Login as company"):
            if username == os.getenv("COMPANY_USER") and password == os.getenv("COMPANY_PASSWORD"):
                st.session_state["role"] = "company"
                st.session_state["name"] = "SmartLogix Operations"
                st.rerun()
            else:
                st.error("Wrong username or password.")


# ---------------------------------------------------------------
# 2. Customer pages
# ---------------------------------------------------------------
def customer_orders_page():
        my_orders_page()


def customer_products_page():
        products_page()

def customer_chat_page():
        chat_page()


# ---------------------------------------------------------------
# 3. Company pages
# ---------------------------------------------------------------
def company_dashboards_page():
    st.header("Dashboards")
    tab1, tab2, tab3, tab4, tab5 = st.tabs(["Delivery monitoring", "Fleet status", "Drone health",
                                            "Customer orders", "Delivery analytics"])
    with tab1:
        delivery_dashboard()
    with tab2:
        fleet_dashboard()
    with tab3:
        drone_dashboard()
    with tab4:
        customer_orders_dashboard()
    with tab5:
        analytics_dashboard()


def company_drone_page():
    drone_maintenance_page()


def company_route_page():
    route_optimization_page()


def company_damage_page():
    damage_page()


# ---------------------------------------------------------------
# 4. Main: show the login page, or the pages for the logged-in role
# ---------------------------------------------------------------
if "role" not in st.session_state:
    login_page()
else:
    st.sidebar.title("SmartLogix AI")
    st.sidebar.write("Logged in as: " + st.session_state["name"])
    st.sidebar.write("Role: " + st.session_state["role"])

    if st.session_state["role"] == "customer":
        pages = {"My orders": customer_orders_page,
                 "Products": customer_products_page,
                 "Support chat": customer_chat_page}
    else:
        pages = {"Dashboards": company_dashboards_page,
                 "Drone maintenance": company_drone_page,
                 "Route optimization": company_route_page,
                 "Damage detection": company_damage_page}

    choice = st.sidebar.radio("Go to", list(pages.keys()))

    if st.sidebar.button("Log out"):
        st.session_state.clear()
        st.rerun()

    pages[choice]()