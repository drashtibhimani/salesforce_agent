import streamlit as st

chat = st.Page("views/chat.py", title="Chat", icon="💬")
credentials=st.Page("views/credentials.py",title="Salesforce Credentials",icon="🔒")
pages=st.navigation([chat, credentials])
pages.run()