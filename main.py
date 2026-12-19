from fastapi import FastAPI
from fastapi.responses import StreamingResponse

from AgentLogic.AgentVars import AgentVars
from AgentLogic.agent import Agent


data = AgentVars( #this is solution just for the early stage of development later it will be replaced with proper persistence handler
    api_key="none",
    provider="openai compactible",
    base_url="http://127.0.0.1:9931",
    model="gemma-4-E2B-it-Q4_K_S.gguf"
)
agent = Agent(data= data)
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