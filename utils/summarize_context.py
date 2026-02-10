from langchain_core.messages import HumanMessage, AIMessage, SystemMessage

from utils.logger import logger

MAX_CONVERSATIONS = 5

def count_completed_conversations(messages):
   """
   A conversation is completed when:
   - We hit an AIMessage
   - And it has NO tool_calls
   """

   count = sum(
       1 for m in messages
       if isinstance(m, AIMessage) and not m.tool_calls
   )

   logger.debug(f"Total completed conversations: {count}")

   return count


def split_into_conversations(messages):
   conversations = []
   current = []

   for msg in messages:
       current.append(msg)

       if isinstance(msg, AIMessage) and not msg.tool_calls:
           conversations.append(current)
           current = []

   if current:
       conversations.append(current)

   return conversations


def should_summarize(messages):
   return count_completed_conversations(messages) > MAX_CONVERSATIONS


async def summarize_message_history(messages, llm):
   """Directly return the messages that should remain after summarization"""
   logger.debug("Inside the Summarize Message History")

   # 2. Split into conversations
   conversations = split_into_conversations(messages)
   logger.info(f"Length of conversations: {len(conversations)}")

   # Safety: if not enough conversations, skip
   if len(conversations) <= MAX_CONVERSATIONS:
       return messages, [], None

   # 3. Calculate how many old conversations to summarize
   old_convs = conversations[:-2]
   recent_convs = conversations[-2:]

   messages_to_remove = [m for conv in old_convs for m in conv]

   logger.info(f"Summarizing {len(old_convs)} old conversations, keeping {len(recent_convs)} recent ones")

   # 4. Generate summary from old conversations
   summary_chunks = []
   for conv in old_convs:
       human = next(m for m in conv if isinstance(m, HumanMessage))
       final_ai = [m for m in conv if isinstance(m, AIMessage) and not m.tool_calls][-1]


       summary_chunks.append(f"""
User: {human.content}
Assistant: {final_ai.content}
""")


   summary_prompt = f"""
You are compressing conversation memory for an AI agent.


Summarize these interactions while preserving:
- user intent
- important filters
- important entities
- key results


Conversations:
{''.join(summary_chunks)}
"""
   summary_response = await llm.ainvoke(summary_prompt)

   final_messages = []

   for conv in recent_convs:
       for msg in conv:
           final_messages.append(msg)

   summary = summary_response.content

   logger.info(f"Length of Total messages after summarization: {len(final_messages)}")
   return final_messages, messages_to_remove, summary