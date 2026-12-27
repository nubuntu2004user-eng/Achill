import json

from AgentLogic.AgentVars import AgentVars


def write_config(root_dir:str , config:AgentVars):
    config_path = root_dir + "data/config.json"
    with open(config_path , "w") as file:
        data = json.dumps(config.to_dict())
        file.write(data)
    return "Wrote successfully"

def load_config(root_dir:str) -> AgentVars:
    config_path = root_dir + "data/config.json"
    with open(config_path , "r") as file:
#        json_data = file.read()
        result = json.load(file)
        output = AgentVars(
            api_key= result["api_key"],
            provider= result["provider"] ,
            model=result["model"],
            base_url=result["base_url"],
            system_prompt=result["system_prompt"]


        )
    return output
