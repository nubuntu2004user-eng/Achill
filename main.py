import json
import os

from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware

from AgentLogic.ConfigPersistence import load_config, write_config
from AgentLogic.RAG import embed
from AgentLogic.agent import Agent

root_dir = os.path.dirname(os.path.abspath(__file__)) + "/"

agent_data = load_config(root_dir)
agent = Agent(data= agent_data)
app = FastAPI()
origins = [
    "http://localhost:8080",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ResumeRequest(BaseModel):
    decisions: list[dict]
@app.get("/v1/health")
async def status():
    return  agent.get_status()


@app.get("/v1/simple_prompt")
async def simple_prompt(prompt:str):
    return agent.simple_prompt(prompt)

@app.post("/v1/sessions")
async def start_new_session(session_id:int , prompt:str):
    return StreamingResponse(
        agent.prompt_agent(session_id, prompt),
        media_type="text/event-stream"
    )
@app.post("/v1/sessions/{session_id}/resume")
async def resume_session(session_id:int  , body: ResumeRequest):
    return StreamingResponse(
        agent.resume_agent(session_id , body.decisions),
        media_type="text/event-stream"
    )


@app.get("/v1/sessions")
async def list_sessions():
    return agent.list_sessions()

@app.delete("/v1/sessions")
async def delete_session(session_id:int):
    return agent.delete_thread(session_id)

@app.get("/v1/config")
async def get_config():
    return agent_data.to_dict()

@app.post("/v1/config")
async def change_config(key:str , value:str):
    if key == "api_key":
        agent_data.api_key = value
        agent.create_chat()
    elif key == "model":
        agent_data.model = value
        agent.create_chat()
    elif key == "provider":
        agent_data.provider = value
        agent.create_chat()
    elif key == "base_url":
        agent_data.base_url = value
        agent.create_chat()
    elif key == "interrupt_fs_read":
        agent_data.interrupt_fs_read = value.lower() == "true"
    elif key == "interrupt_fs_write":
        agent_data.interrupt_fs_write = value.lower() == "true"
    elif key == "interrupt_shell":
        agent_data.interrupt_shell = value.lower() == "true"
    elif key == "system_prompt":
        agent_data.system_prompt = value
    else: return "Wrong key"
    return f"Changed {key} to {value}"

@app.post("/v1/save_config")
async def save_config():
    write_config(root_dir , agent_data)
    return "Persisted changes to disk"

@app.post("/v1/add_to_rag")
async def add_to_rag(filename:str , content:str):
    agent.add_to_kb(doc_name=filename , doc_content=content)
    return "Successfully added to RAG and reembedded"

@app.post("/v1/reembed")
async def refresh_rag():
    embed(data=agent.data)
    return "Successfully reembedded RAG"