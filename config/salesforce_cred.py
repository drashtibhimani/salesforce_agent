import os
import time
import requests
import streamlit as st
from dotenv import load_dotenv
from utils.logger import logger


load_dotenv(override=True)


MAX_RETRIES = 3
RETRY_DELAY_SECONDS = 30




async def get_salesforce_credentials():
   """
   Authenticate with Salesforce and return (access_token, instance_url)


   Priority:
   1. Streamlit session credentials (user-provided)
   2. Environment variables (.env) fallback
   """


   sf_creds = st.session_state.get("sf_credentials")


   if sf_creds:
       logger.info("Using Salesforce credentials from Streamlit session")


       required_keys = [
           "grant_type",
           "client_id",
           "client_secret",
           "username",
           "password",
           "request_url",
       ]


       missing = [k for k in required_keys if k not in sf_creds]
       if missing:
           raise RuntimeError(
               f"Missing Salesforce session credentials: {missing}"
           )


       params = {
           "grant_type": sf_creds["grant_type"],
           "client_id": sf_creds["client_id"],
           "client_secret": sf_creds["client_secret"],
           "username": sf_creds["username"],
           "password": sf_creds["password"],
       }


       url = sf_creds["request_url"]


   else:
       logger.warning(
           "Salesforce session credentials not found. Falling back to environment variables."
       )


       params = {
           "grant_type": os.getenv("GRANT_TYPE"),
           "client_id": os.getenv("CLIENT_ID"),
           "client_secret": os.getenv("CLIENT_SECRET"),
           "username": os.getenv("USERNAME"),
           "password": os.getenv("PASSWORD"),
       }


       url = os.getenv("REQUEST_URL")


       if not url:
           raise RuntimeError(
               "REQUEST_URL not configured in environment variables"
           )


   last_exception = None


   for attempt in range(1, MAX_RETRIES + 1):
       try:
           logger.info(f"Salesforce auth attempt {attempt}/{MAX_RETRIES}")


           response = requests.post(
               url,
               params=params,
               timeout=30,
           )


           logger.info(
               f"Salesforce auth response status={response.status_code}"
           )


           response.raise_for_status()
           data = response.json()


           if "access_token" not in data or "instance_url" not in data:
               raise ValueError(f"Invalid auth response: {data}")


           logger.info("Salesforce authentication successful")


           return data["access_token"], data["instance_url"]


       except Exception as e:
           last_exception = e
           logger.error(
               f"Salesforce auth failed on attempt {attempt}: {e}",
               exc_info=True,
           )


           if attempt < MAX_RETRIES:
               sleep_time = RETRY_DELAY_SECONDS * attempt
               logger.info(f"Retrying in {sleep_time} seconds...")
               time.sleep(sleep_time)


   logger.critical("Salesforce authentication failed after all retries")
   raise RuntimeError("Unable to authenticate with Salesforce") from last_exception
