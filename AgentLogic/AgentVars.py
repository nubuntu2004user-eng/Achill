import os
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI

class AgentVars:
    api_key:str
    provider:str
    base_url:str
    status:str
    model:str
    system_prompt:str
    chat_client:ChatOpenAI | ChatGoogleGenerativeAI | ChatOllama
    root_dir = os.path.dirname(os.path.abspath(__file__))[:-10]
    db_location = root_dir + "data/Achill.db"
    interrupt_fs_read:bool
    interrupt_fs_write:bool
    interrupt_shell:bool

    def __init__(self , api_key:str , provider:str , base_url:str , model:str, system_prompt:str = ""):
        self.api_key = api_key
        self.provider = provider
        self.base_url = base_url
        self.model = model
        self.status = "running"
        self.system_prompt = system_prompt
        self.interrupt_shell = True
        self.interrupt_fs_write = True
        self.interrupt_fs_read = False

    def to_dict(self):
        return {
            "api_key": self.api_key,
            "provider": self.provider,
            "base_url": self.base_url,
            "model": self.model,
            "system_prompt": self.system_prompt,
            "interrupt_fs_read": self.interrupt_fs_read,
            "interrupt_fs_write": self.interrupt_fs_write,
            "interrupt_shell": self.interrupt_shell,
        }
