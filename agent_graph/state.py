from typing import List, Any

from typing_extensions import Annotated, TypedDict
from langchain_core.messages import AnyMessage
from langgraph.graph import add_messages

class SoqlState(TypedDict):
   messages : Annotated[List[AnyMessage], add_messages]
   table_info: dict
   query_type: str
   retry_count: int
   list_of_tables: list
   summary: str
