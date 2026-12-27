import json
from pathlib import Path

from langchain_chroma import Chroma
from langchain_text_splitters import RecursiveCharacterTextSplitter
import pypdf
from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware, ShellToolMiddleware
from langchain_core.documents import Document
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.sqlite import SqliteSaver
from AgentLogic.AgentVars import AgentVars
from AgentLogic.RAG import embed
from AgentLogic.tools import list_directory, get_home_dir, find_file, write_file, search_web, visit_url, read_file_text, \
    read_pdf_text, add_to_knowledge_base
from langgraph.types import Command
from langchain_ollama import OllamaEmbeddings, ChatOllama


def _sse(event:str , data:dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"




class Agent:

    data:AgentVars
    def __init__(self, data:AgentVars):
        self.data = data
        root = Path(self.data.root_dir)
        for rel_dir in (
                "data",
                "kb_docs/achilles",
                "kb_docs/agent_made",
                "kb_docs/linux",
                "kb_docs/user_made",
        ):
            (root / rel_dir).mkdir(parents=True, exist_ok=True)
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
        if self.data.provider == "openai compatible":
            self.data.chat_client = ChatOpenAI(
                model=self.data.model,
                api_key=self.data.api_key,
                base_url=self.data.base_url
            )
            return "successfully created openai chat instance "

        if self.data.provider == "ollama":
            self.data.chat_client = ChatOllama(model=self.data.model , api_key=self.data.api_key, base_url=self.data.base_url)
            return "successfully created ollama chat instance "

        return "failed to create chat instance"

    def simple_prompt(self , prompt:str):
        result = self.data.chat_client.invoke(input=prompt)
        return result.content
    def _stream_agent(self, session_id:int, chat_messages):
        tools = [
            list_directory ,
            get_home_dir ,
            find_file ,
            write_file ,
            search_web ,
            visit_url ,
            read_file_text ,
            read_pdf_text ,
            add_to_knowledge_base ]
        self.create_chat()
        with SqliteSaver.from_conn_string(self.data.db_location) as checkpointer:
            agent = create_agent(
                self.data.chat_client,
                tools= tools ,
                middleware=[ShellToolMiddleware(workspace_root= Path.home()) ,HumanInTheLoopMiddleware(
                    interrupt_on={
                        "list_directory": self.data.interrupt_fs_read,
                        "get_home_dir":self.data.interrupt_fs_read,
                        "read_file_text":self.data.interrupt_fs_read,
                        "read_pdf_text": self.data.interrupt_fs_read,
                        "find_file":self.data.interrupt_fs_read,
                        "write_file":self.data.interrupt_fs_write,
                        "shell":self.data.interrupt_shell,
                        "add_to_knowledge_base":False,
                        "search_web": False,
                        "visit_url":False
                    }
                )],
                checkpointer=  checkpointer)

            config = {"configurable": {"thread_id": str(session_id)}}
            for chunk in agent.stream(
                    chat_messages,
                    config=config,
                    stream_mode=["messages", "updates", "custom"],
                    version="v2",
            ):
                if chunk["type"] == "messages":
                    token, metadata = chunk["data"]
                    if metadata.get("langgraph_node") == "model" and token.text:
                        yield _sse("token", {"text": token.text})
                elif chunk["type"] == "updates":
                    data = chunk["data"]
                    if "model" in data and data["model"]:
                        for msg in data["model"].get("messages", []):
                            for tc in getattr(msg, "tool_calls", []):
                                yield _sse("tool_call", {
                                    "id": tc["id"],
                                    "name": tc["name"],
                                    "args": tc["args"],
                                })
                    if "tools" in data and data["tools"]:
                        for msg in data["tools"].get("messages", []):
                            yield _sse("tool_result", {
                                "id": msg.tool_call_id,
                                "name": msg.name,
                                "content": msg.content,
                            })
                    if "__interrupt__" in data:
                        for interrupt in data["__interrupt__"]:
                            yield _sse("interrupt", {
                                "interrupt_id": interrupt.id,
                                "action_requests": interrupt.value["action_requests"],
                                "review_configs": interrupt.value["review_configs"],
                            })
                elif chunk["type"] == "custom":
                    yield _sse("tool_progress", chunk["data"])
            yield _sse("done", {})
    def prompt_agent(self , session_id:int , prompt:str):
        return self._stream_agent(
            session_id,
            {"messages":[{"role":"user" , "content":prompt}]}
        )
    def resume_agent(self , session_id:int , decisions: list[dict]):
        return self._stream_agent(
            session_id,
            Command(resume={"decisions":decisions})
        )

    def delete_thread(self , session_id:int):
        with SqliteSaver.from_conn_string(self.data.db_location) as checkpointer:
            checkpointer.delete_thread(str(session_id))
        return f"Successfully deleted thread {session_id}"

    def list_sessions(self):
        with SqliteSaver.from_conn_string(self.data.db_location) as checkpointer:
            result = list(checkpointer.list(None))
        return result

    def add_to_kb(self, kb: str, doc_name: str, doc_content: str):
        """Pass filename without extension it will automatically add .md and for kb parameter pass just a name of directory eg kb="my_kb" """
        try:
            with open(self.data.root_dir + "kb_docs/" + kb + "/" + doc_name + ".md", "w") as file:
                file.write(doc_content)
                embed(self.data)
                return "Successfully wrote to kb"
        except Exception as e:
            return f"Failed writing to kb: {e}"

