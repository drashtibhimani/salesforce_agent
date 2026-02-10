import streamlit as st
from uuid import uuid4


from graph import SoqlGraph
from state import SoqlState


st.set_page_config(page_title="Salesforce Credentials", layout="centered")


st.title("🔐 Salesforce Credentials")
st.caption("Enter your Salesforce login details")




def build_initial_state():
   return SoqlState(
       messages=[],
       table_info={},
       query_type="SOQL",
       retry_count=0
   )




def reset_soql_session():
   st.session_state.thread_id = uuid4()
   st.session_state.graph = SoqlGraph().build_graph().graph
   st.session_state.state = build_initial_state()
   st.session_state.messages = []


if "sf_credentials" not in st.session_state:
   st.session_state.sf_credentials = {}


ENV_URLS = {
   "Production": "https://login.salesforce.com/services/oauth2/token",
   "Sandbox": "https://test.salesforce.com/services/oauth2/token",
   "Developer": "https://login.salesforce.com/services/oauth2/token"
}


# -------------------------------
# Credentials Form
# -------------------------------


with st.form("sf_credentials_form"):
   environment = st.selectbox(
       "Environment",
       options=list(ENV_URLS.keys()),
       index=list(ENV_URLS.keys()).index(
           st.session_state.sf_credentials.get("environment", "Production")
       )
   )


   grant_type = st.text_input(
       "Grant Type",
       value=st.session_state.sf_credentials.get("grant_type", "password")
   )


   client_id = st.text_input(
       "Client ID",
       value=st.session_state.sf_credentials.get("client_id", "")
   )


   client_secret = st.text_input(
       "Client Secret",
       type="password",
       value=st.session_state.sf_credentials.get("client_secret", "")
   )


   username = st.text_input(
       "Username",
       value=st.session_state.sf_credentials.get("username", "")
   )


   password = st.text_input(
       "Password",
       type="password",
       value=st.session_state.sf_credentials.get("password", "")
   )


   submitted = st.form_submit_button("Save Credentials")


if submitted:
   if not all([grant_type, client_id, client_secret, username, password]):
       st.error("❌ All fields are required")
   else:
       st.session_state.sf_credentials = {
           "environment": environment,
           "request_url": ENV_URLS[environment],
           "grant_type": grant_type,
           "client_id": client_id,
           "client_secret": client_secret,
           "username": username,
           "password": password,
       }


       # 🔁 Reset ONLY chat-related state
       reset_soql_session()


       st.success(f"✅ Credentials saved for **{environment}** environment")
       st.rerun()


if st.session_state.sf_credentials:
   env = st.session_state.sf_credentials.get("environment", "Unknown")
   st.info(f"Salesforce credentials are configured for **{env}**.")
