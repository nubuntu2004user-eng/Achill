import pathlib
from pathlib import Path

from langchain_core.tools import tool


@tool
def list_directory(dir:Path):
    """Use this tool to list subdirectories and files"""
    try:
        result = list(dir.iterdir())
        return result
    except Exception as e:
        return f"Failed to iterate over the directory due tue the following error: {e}"
@tool
def get_home_dir():
    """Use this tool to get absolute path to home directory"""
    return pathlib.Path.home()
@tool
def find_file(filename:str):
    """Use this tool to find file or folder on the filesystem note it searches from the home directory of user and can find file by fragment of its name e.g query "config" will find app_config.py also it's not case sensitive for query use the name of the file itself or its fragment"""
    p = pathlib.Path.home().glob('**/*')
    result = []
    for x in p:
        if filename.lower() in x.name.lower():
            result.append(x)
    if result:
        return result
    return "File or directory not found or not reachable"

@tool
def write_file(file:Path , content:str):
    """Use this tool to write file as file pass absolute file directory and its name with extension  """
    try:
        with open(file , "w") as file:
            file.write(content)
        return "Wrote to file successfully"
    except Exception as e:
        return f"Error: {e}"
