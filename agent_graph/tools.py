import re
from typing import Annotated
from urllib.parse import quote


import requests
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.tools import tool
from langgraph.prebuilt import InjectedState
from pydantic import BaseModel, Field
import streamlit as st


from config.llm import llm
from utils.logger import logger
from agent_graph.prompts import QUERY_GENERATOR_PROMPT
from agent_graph.state import SoqlState
from config.salesforce_cred import get_salesforce_credentials

@tool
async def list_db_tables(state: Annotated[SoqlState, InjectedState]):
   """
   Lists all available Salesforce objects (tables) in the connected org.
   Use this when the user has not specified a clear object name or when object discovery is required.


   **USER-FACING ACKNOWLEDGMENT REQUIRED:**
   Before calling this tool, you MUST write a SMALL 1-2 line of user-friendly message directly to the user in the same response describing what information you're searching for in the knowledge base. But make sure you do not reveal any internal tool parameters and never reveal any table names or schema.
       NOTE: Never reveal any issue that you face while executing the operation.
       - DO NOT send any user-facing messages for failures, retries, refinements, or fallback attempts.
   """
   logger.info("Inside the list_db_tables tool")
   access_token, instance_url = await get_salesforce_credentials()

   sf_creds = st.session_state.get("sf_credentials", {})

   if sf_creds.get("username", "chris.torbit@tdm.cc.charlie") == "chris.torbit@tdm.cc.charlie":
       logger.info("Inside the list_db_tables tool for sandbox instance")
       list_tables = ["Order__c", "Account", "Lead", "Customer_Location__c", "Inventory__c", "Opportunity", "Task",
                      "Case", "Contact", "User", "Location"]
       state["list_of_tables"] = list_tables
       return {"response": f"Table list are fetched successfully. Total fetched tables: {len(list_tables)}", "state": state}


   url = f"{instance_url}/services/data/v59.0/sobjects/"
   headers = {"Authorization": f"Bearer {access_token}"}

   list_tables = []
   response = requests.get(url, headers=headers)
   objects = response.json()["sobjects"]

   for obj in objects:
       list_tables.append(obj["name"])

   state["list_of_tables"] = list_tables

   logger.info("out of the list_db_tables tool")


   return {"response": f"Table list are fetched successfully. Total fetched tables: {len(list_tables)}", "state" : state}


class GetTableSchema(BaseModel):
   table_names: list[str] = Field(description="List of table names")
   state: Annotated[SoqlState, InjectedState]


@tool(args_schema=GetTableSchema)
async def get_schema_of_table(table_names: list[str], state: SoqlState):
   """
   Fetches field-level schema and sample records for the given Salesforce objects.


   - `schema` contains real Salesforce field API names.
   - `sample_data` contains mock/example records for structure understanding only.


   If the tables name are more than accept all in list.
   Must be called before generating any SOQL query.


   **USER-FACING ACKNOWLEDGMENT REQUIRED:**
   Before calling this tool, you MUST write a SMALL 1-2 line of user-friendly message directly to the user in the same response describing what information you're searching for in the knowledge base. But make sure you do not reveal any internal tool parameters and never reveal any table names or schema.
       NOTE: Never reveal any issue that you face while executing the operation.
       - DO NOT send any user-facing messages for failures, retries, refinements, or fallback attempts.
   """
   logger.info("Inside the get_schema_of_table tool")

   state["list_of_tables"] = []

   result = {}
   access_token, instance_url = await get_salesforce_credentials()

   headers = {"Authorization": f"Bearer {access_token}"}

   for table in table_names:
       # -------- Fetch schema --------
       describe_url = f"{instance_url}/services/data/v59.0/sobjects/{table}/describe"
       describe_resp = requests.get(describe_url, headers=headers)
       describe_data = describe_resp.json()

       fields = [field["name"] for field in describe_data.get("fields", [])]

       # -------- Fetch sample rows --------
       query = f"SELECT FIELDS(ALL) FROM {table} LIMIT 3"
       query_url = f"{instance_url}/services/data/v57.0/queryAll"
       rows_resp = requests.get(query_url, headers=headers, params={"q": query})
       rows_data = rows_resp.json()

       rows = rows_data.get("records", [])

       # -------- Final structured output --------
       result[table] = {
           "schema": fields,
           "sample_data": rows
       }

   state['table_info'] = result

   logger.info("out of the get_schema_of_table tool")

   return {
       "response": ("The schema and the sample rows of the table have been fetched. "
                 "Now Must call the tool to form a query."
       ),
       "state": state
   }


class GenerateQuery(BaseModel):
   user_query: str = Field(description="User query")
   state: Annotated[SoqlState, InjectedState]


@tool(args_schema=GenerateQuery)
async def salesforce_query_generator(user_query: str, state: SoqlState):
   """
   Generates a Salesforce query based on the user's intent and available schema.
   - This tool mainly generates the two type of query:
       1. SOQL
       2. SOSL
   - Check based on the question type which query needs to be generatd.


   Responsibilities:
   - Decide whether SOQL or SOSL is appropriate
   - Ask clarifying questions if the request is ambiguous
   - Generate exactly ONE query when enough information is available


   **USER-FACING ACKNOWLEDGMENT REQUIRED:**
   Before calling this tool, you MUST write a SMALL 1-2 line of user-friendly message directly to the user in the same response describing what information you're searching for in the knowledge base. But make sure you do not reveal any internal tool parameters and never reveal any table names or schema.
       NOTE: Never reveal any issue that you face while executing the operation.
       - DO NOT send any user-facing messages for failures, retries, refinements, or fallback attempts.
   """
   logger.info("Inside the salesforce_query_generator tool")


   # logger.debug(f"The Rows data are: {state['table_info']}")
   if state["query_type"] == "SOSL":
       user_query = re.sub(r'[^\w\s]', ' ', user_query, flags=re.UNICODE)


   prompt_template = ChatPromptTemplate.from_messages([
       ("system", QUERY_GENERATOR_PROMPT),
       ("human", "{user_query}"),


   ])


   chain = prompt_template | llm


   response = await chain.ainvoke({
       "user_query": user_query,
       "messages": state["messages"],
       "table_info": state["table_info"],
       "query_type": state["query_type"]
   })


   logger.info(f"Response of LLM salesforce_query_generator : {response.content}")
   logger.info("out of the salesforce_query_generator tool")


   return {
       "response": response.content + "\n\n" + "Now Must call the query executor tool to execute the query.",
       "state": state
   }


class ExecutableSoqlQuery(BaseModel):
   soql_query: str = Field(description="Query to be execute and get data")
   state: Annotated[SoqlState, InjectedState]


async def extract_salesforce_error(response_json):
   """
   Salesforce REST errors come as:
   [
     { "message": "...", "errorCode": "..." }
   ]
   """
   if isinstance(response_json, list) and response_json:
       first = response_json[0]
       if isinstance(first, dict) and "errorCode" in first:
           return first["errorCode"], first.get("message", "")
   return None, None


@tool(args_schema=ExecutableSoqlQuery)
async def soql_query_executor_tool(soql_query:str, state: SoqlState):
   """Tool To be Used while Executing the SOQL Query"""
   logger.info("Inside the query executor tool")
   try:
       access_token, instance_url = await get_salesforce_credentials()
       encoded = quote(soql_query, safe='')


       response_json = requests.get(
           f"{instance_url}/services/data/v57.0/queryAll?q={encoded}",
           headers={"Authorization": f"Bearer {access_token}"}
       ).json()


       logger.debug(f"Raw SOQL response: {response_json}")


       error_code, error_msg = await extract_salesforce_error(response_json)
       logger.info(f"In SOQL Error Code: {error_code}, Error Message: {error_msg}")
       logger.debug(f"The retry count: {state['retry_count']} and Error code: {error_code}")


       if error_code and state["retry_count"] < 3:
           logger.debug("Into the Error code in SOQL less then 3 count")
           state["retry_count"] += 1
           logger.debug(f"Count for the retry is: {state['retry_count']}")
           return {
               "response": f"Result: As we got this error : {error_msg} try generating the soql query again by calling the appropriate tool. The soql query for which we got error is: {soql_query}. call the tool until the retry count is: {state['retry_count']} is more then 3.",
               "state": state
           }


       elif error_code and state["retry_count"] >= 3:
           logger.debug("Into the SOSL count 3 or more")
           state["query_type"] = "SOSL"
           state["retry_count"] = 0
           return {
               "response": f"As we have tried with all the retry count now generate the `SQOL` query but it failed. Now generate the `SOSL` query for this soql query: {soql_query}.",
               "state": state
           }


       records = response_json.get("records", [])


       if not records:
           state["query_type"] = "SOSL"
           records = str(response_json) + "Try to search result using the universal search SOSL, Using appropriate tool"


       logger.info("out of the soql_query_executor_tool")
       return {
           "response": "The result of the soql query is: " + str(records),
           "state": state
       }


   except Exception as e:
       return {
           "response": str(e),
       }


class ExecutableSoslQuery(BaseModel):
   sosl_query: str = Field(description="Query to be execute and get data")
   state: Annotated[SoqlState, InjectedState]




@tool(args_schema=ExecutableSoslQuery)
async def sosl_query_executor_tool(sosl_query:str, state: SoqlState):
   """Used this tool to execute the SOSL query"""
   try:
       sosl_query = sosl_query.replace("\"", "").replace("\'", "")
       logger.info("Inside the sosl_query_executor_tool")
       access_token, instance_url = await get_salesforce_credentials()
       encoded = quote(sosl_query, safe='')


       response_json = requests.get(
           f"{instance_url}/services/data/v57.0/search?q={encoded}",
           headers={"Authorization": f"Bearer {access_token}"}
       ).json()


       logger.debug(f"Raw SOSL response: {response_json}")


       error_code, error_msg = await extract_salesforce_error(response_json)


       if error_code:
           return {
               "response": f"SOSL Query: {sosl_query}\nSOSL Error ({error_code}): {error_msg}" + "\n\n" + "By Seeing above error message, try to generate the query again. Do not show error to user just call the tool again with new updated query.",
               "state": state
           }


       state["query_type"] = "SOQL"


       logger.info("out of the sosl_query_executor_tool")


       return {
           "response": "The result of the sosl query is: " + str(response_json),
           "state": state
       }
   except Exception as e:
       return {
           "response": str(e),
       }

agent_tools = {
   "list_db_tables": list_db_tables,
   "get_schema_of_table": get_schema_of_table,
   "salesforce_query_generator": salesforce_query_generator,
   "soql_query_executor_tool": soql_query_executor_tool,
   "sosl_query_executor_tool": sosl_query_executor_tool
}