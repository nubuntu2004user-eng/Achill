import json
import os

from fastapi import FastAPI
from fastapi.responses import StreamingResponse

from AgentLogic.AgentVars import AgentVars
from AgentLogic.ConfigPersistence import load_config, write_config
from AgentLogic.agent import Agent

root_dir = os.path.dirname(os.path.abspath(__file__)) + "/"

agent_data = load_config(root_dir)
agent = Agent(data= agent_data)
app = FastAPI()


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
        media_type="text/plain"
    )


@app.get("/v1/sessions")
async def list_sessions():
    return agent.list_sessions()

@app.delete("/v1/sessions")
async def delete_session(session_id:int):
    return agent.delete_thread(session_id)

@app.get("/v1/config")
async def get_config():
    return agent_data

@app.post("/v1/config")
async def change_config(key:str , value:str):
    if key == "api_key":
        agent_data.api_key = value
    elif key == "model":
        agent_data.model = value
    elif key == "provider":
        agent_data.provider = value
    elif key == "base_url":
        agent_data.base_url = value
    else: return "Wrong key"
    return f"Changed {key} to {value}"

@app.post("/v1/save_config")
async def save_config():
    write_config(root_dir , agent_data)
    return "Persisted changes to disk"