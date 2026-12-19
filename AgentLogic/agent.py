from langchain.agents import create_agent
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.sqlite import SqliteSaver
from langchain_core.utils.uuid import uuid7
from AgentLogic.AgentVars import AgentVars


class Agent:

    data:AgentVars
    def __init__(self, data:AgentVars):
        self.data = data
        self.create_chat()

    def get_status(self) -> str:
        return self.data.status

    def create_chat(self) -> str:
        if self.data.provider == "gemini":
            self.data.chat_client = ChatGoogleGenerativeAI(model=self.data.model , api_key=self.data.api_key)
            return "successfully created gemini chat instance"
        if self.data.provider == "openai":
            self.data.chat_client = ChatOpenAI(model=self.data.model , api_key=self.data.api_key)
            return "successfully created openai chat instance "
        if self.data.provider == "openai compactible":
            self.data.chat_client = ChatOpenAI(
                model=self.data.model,
                api_key=self.data.api_key,
                base_url=self.data.base_url
            )
        return "failed to create chat instance"

    def simple_prompt(self , prompt:str):
        result = self.data.chat_client.invoke(input=prompt)
        return result.content

    def prompt_agent(self , session_id:int , prompt:str):
        self.create_chat()
        with SqliteSaver.from_conn_string(self.data.db_location) as checkpointer:
            agent = create_agent(
                self.data.chat_client,
                checkpointer=  checkpointer)

            config = {"configurable": {"thread_id": session_id}}
            for chunk in agent.stream(
                    {"messages": [{"role": "user", "content": prompt}]},
                    config=config,
                    stream_mode="messages",
                    version="v2",
            ):
                if chunk["type"] == "messages":
                    token, metadata = chunk["data"]
                    if token.text:
                        yield token.text

    def delete_thread(self , session_id:int):
        with SqliteSaver.from_conn_string(self.data.db_location) as checkpointer:
            checkpointer.delete_thread(str(session_id))
        return f"Successfully deleted thread {session_id}"

    def list_sessions(self):
        with SqliteSaver.from_conn_string(self.data.db_location) as checkpointer:
            result = list(checkpointer.list(None))
        return result
