from langchain_core.runnables import RunnableSequence
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from config.llm import llm
from agent_graph.tools import list_db_tables, get_schema_of_table, salesforce_query_generator, soql_query_executor_tool, sosl_query_executor_tool
from agent_graph.prompts import AGENT_PROMPT
from utils.logger import logger


def get_agent_runnable():

   logger.info("Inside the Agent Runnable")
   agent_prompt_template = ChatPromptTemplate.from_messages([
       ("system", AGENT_PROMPT),
       MessagesPlaceholder("messages")]
   )

   agent_runnable = RunnableSequence(
       agent_prompt_template,
       llm.bind_tools([list_db_tables, get_schema_of_table, salesforce_query_generator, soql_query_executor_tool, sosl_query_executor_tool])
   )

   logger.info("Agent Runnable Build")

   return agent_runnable

agent_runnable = get_agent_runnable()