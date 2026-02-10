from uuid import uuid4
import asyncio
from langchain_core.messages import HumanMessage, AIMessage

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

def is_displayable_ai_message(msg: AIMessage) -> bool:
   return bool(msg.content and msg.content.strip())

def print_chat_history(messages):
   print("\n--- Chat History ---")
   for msg in messages:
       if isinstance(msg, HumanMessage):
           print(f"\nUSER: {msg.content}")
       elif isinstance(msg, AIMessage) and is_displayable_ai_message(msg):
           print(f"\nASSISTANT: {msg.content}")
   print("--------------------\n")

async def main():
   print("\n🚀 SOQL Agent (CLI Mode)")
   print("Type 'exit' or 'quit' to stop.\n")

   thread_id = uuid4()
   graph = SoqlGraph().build_graph().graph
   state = build_initial_state()

   config = {
       "configurable": {
           "thread_id": thread_id
       }
   }

   while True:
       user_input = input("You: ").strip()
       logger.info(msg=f"User input: {user_input}")

       if user_input.lower() in {"exit", "quit"}:
           print("\n👋 Exiting SOQL Agent. Bye!")
           break

       state["messages"].append(
           HumanMessage(content=user_input)
       )

       print("\n[Thinking...]\n")

       state = await graph.ainvoke(state, config=config)

       new_messages = state["messages"][-1]
       rendered = False

       if isinstance(new_messages, AIMessage) and is_displayable_ai_message(new_messages):
           print(f"Assistant: {new_messages.content}\n")
           rendered = True

       if not rendered:
           print("Assistant: (No displayable response generated)\n")

if __name__ == "__main__":
   asyncio.run(main())
