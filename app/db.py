import os
import pandas as pd
import streamlit as st
from dotenv import load_dotenv, find_dotenv
from urllib.parse import quote_plus
from sqlalchemy import create_engine, text

load_dotenv(find_dotenv())


@st.cache_resource
def get_engine():
    user = os.getenv("DB_USER")
    password = quote_plus(os.getenv("DB_PASSWORD"))
    host = os.getenv("DB_HOST")
    port = os.getenv("DB_PORT")
    name = os.getenv("DB_NAME")
    return create_engine(f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{name}")


def run_query(sql, params=None):
    return pd.read_sql(text(sql), get_engine(), params=params)