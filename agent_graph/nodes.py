from langgraph.graph import END
from langgraph.types import Command
from langchain_core.messages import ToolMessage, RemoveMessage


from config.llm import llm, llm_4o_mini
from utils.logger import logger
from agent_graph.runnables import agent_runnable
from utils.summarize_context import should_summarize, summarize_message_history
from agent_graph.state import SoqlState
from agent_graph.tools import agent_tools

async def agent_node(state: SoqlState):
   logger.info("Inside Agent Node")


   logger.info(f"Length of messages in agent node: {len(state['messages'])}")
   params = {
       "messages": state["messages"],
       "table_info": state.get("table_info", {}),
       "list_of_tables": "",
       "summary": ""
   }


   if state.get("list_of_tables"):
       tables = "\n".join(f"- {t}" for t in state["list_of_tables"])
       params["list_of_tables"] = f"List of tables:\n{tables}"


   if state.get("summary"):
       params["summary"] = (
           "Here is the summary so far (never expose to user):\n"
           f"{state['summary']}"
       )


   response = await agent_runnable.ainvoke(params)
   state["messages"] = state["messages"] + [response]


   if response.tool_calls:
       return Command(
           update={"messages": state["messages"]},
           goto="tool_node"
       )
   else:
       # Just routing logic here
       if should_summarize(state["messages"]):
           return Command(
               update={"messages": state["messages"]},
               goto="summarize_node")
       return Command(
           update={"messages": state["messages"]},
           goto=END
       )


async def summarize_node(state: SoqlState):
   logger.info("Inside Summarize Node")


   final_messages, messages_to_remove, summary = await summarize_message_history(
       state["messages"],
       llm_4o_mini
   )


   state["messages"] = final_messages
   state["summary"] = summary


   if messages_to_remove:
       state["messages"] = [
           RemoveMessage(id=m.id) for m in messages_to_remove
       ] + state["messages"]


   logger.debug(f"Messages after summarization: {len(state['messages'])}")


   return Command(
       update={
           "messages": state["messages"],
           "summary": state["summary"]
       },
       goto=END
   )


async def tool_node(state: SoqlState):
   logger.info(msg="Inside the Tool Node")


   tool_calls = state.get("messages", [])[-1].tool_calls


   for tool_call in tool_calls:
       tool_name = tool_call["name"]
       tool_args = tool_call["args"].copy()
       tool_call_id = tool_call["id"]


       logger.info(msg=f"@tool args `{tool_args}`")
       logger.debug(f"Tool to be executed: {tool_name}")


       tool = agent_tools[tool_name]
       updated_tool_call_args = {**tool_args, "state": state}


       tool_result = await tool.ainvoke(updated_tool_call_args)


       state.update(tool_result.get("state", {}))


       state["messages"] = state["messages"] + [
           ToolMessage(
               content=str(tool_result["response"]),
               tool_call_id=tool_call_id
           )
       ]


   return Command(
       update=state,
       goto="agent_node"
   )
