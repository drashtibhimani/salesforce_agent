import streamlit as st
from uuid import uuid4
import asyncio

from langchain_core.messages import HumanMessage, AIMessage, AIMessageChunk, SystemMessage
from agent_graph.graph import SoqlGraph
from agent_graph.state import SoqlState

from utils.logger import logger

def build_initial_state():
   return SoqlState(
       messages=[],
       table_info={},
       query_type="SOQL",
       retry_count=0,
       list_of_tables=[],
       summary=""
   )

def show_thinking():
   if not st.session_state.show_thinking:
       st.session_state.show_thinking = True
       st.session_state.thinking_box = st.sidebar.success("⌛ Please hold on while I run the tool...")

def hide_thinking():
   if st.session_state.show_thinking:
       st.session_state.show_thinking = False
       if st.session_state.thinking_box:
           try:
               st.session_state.thinking_box.empty()
           except:
               pass
       st.session_state.thinking_box = None

def reset_soql_session():
   st.session_state.thread_id = uuid4()
   st.session_state.graph = SoqlGraph().build_graph().graph
   st.session_state.state = build_initial_state()

def is_displayable_ai_message(msg: AIMessage) -> bool:
   return bool(msg.content and msg.content.strip())

st.set_page_config(page_title="SOQL Agent", layout="wide")

st.title("🚀 Salesforce Agent")
st.caption("Ask questions and generate SOQL queries interactively")


if "thread_id" not in st.session_state:
   reset_soql_session()


if "graph" not in st.session_state:
   reset_soql_session()


if "state" not in st.session_state:
   reset_soql_session()


if "show_thinking" not in st.session_state:
   st.session_state.show_thinking = False


if "thinking_box" not in st.session_state:
   st.session_state.thinking_box = None


if "messages" not in st.session_state:
   st.session_state.messages = []


config = {
   "configurable": {
       "thread_id": st.session_state.thread_id
   },
   "recursion_limit": 100
}


for author, message_text in st.session_state.messages:
   with st.chat_message(author):
       st.markdown(message_text)

user_input = st.chat_input("Type your question here...")

if user_input:
   logger.info(msg="User Query: {}".format(user_input))

   with st.chat_message("user"):
       st.markdown(user_input)

   st.session_state.state["messages"].append(
       HumanMessage(content=user_input)
   )

   st.session_state.messages.append(("user", user_input))

   async def stream_messages(state_input):
       assistant_container = None
       text_placeholder = None
       partial_text = ""

       async for type_msg, payload in st.session_state.graph.astream(
               input=state_input,
               stream_mode=["messages", "updates"],
               config=config,
       ):

           if type_msg != "messages":
               continue

           msg, meta = payload
           node = meta.get("langgraph_node")

           if not isinstance(msg, (AIMessage, AIMessageChunk)):
               continue

           if node != "agent_node":
               continue

           if msg.tool_calls:
               show_thinking()

               if partial_text:
                   st.session_state.messages.append(("assistant", partial_text))
                   partial_text = ""

               assistant_container = None
               text_placeholder = None
               continue

           token = msg.content
           if not token:
               continue

           if assistant_container is None:
               assistant_container = st.chat_message("assistant")
               text_placeholder = assistant_container.empty()

           partial_text += token
           text_placeholder.markdown(partial_text)

       if partial_text:
           st.session_state.messages.append(("assistant", partial_text))


       hide_thinking()

   asyncio.run(stream_messages(st.session_state.state))