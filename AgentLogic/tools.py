import os
import pathlib
from pathlib import Path
from bs4 import BeautifulSoup
from ddgs import DDGS
import requests
from langchain_core.tools import tool
from pypdf import PdfReader

from AgentLogic.ConfigPersistence import load_config
from AgentLogic.RAG import embed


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

@tool
def search_web(query:str , max_results:int=5):
    """Use this tool to find URL's from internet that match your query use this tool when you need information that is not in your knowledge base note it will use a search engine so you need to structure query in an according way if no information is found try retrieving this information at least 5 more times with different queries before giving """
    try:
        result = DDGS(timeout=15).text(query=query , max_results=max_results , backend="auto")
        return result
    except Exception as e:
        return f"Failed to make request to this query: {e}"
@tool
def visit_url(url:str)-> str:
    """Use this to visit URLs you found by calling search_web tool"""
    try:
        response = requests.get(url=url , timeout = 10 )
        response.raise_for_status()
        soup = BeautifulSoup(response.text , "html.parser")
        return soup.get_text(strip=True)
    except requests.exceptions.HTTPError as e:
        return f"The following HTTP error occurred: {e}"
    except requests.exceptions.RequestException as e:
        return f"The following request error occurred: {e}"

@tool
def read_file_text(file:Path) -> str:
    """USe this tool to read text contents of the file"""
    try:
        with open(file , "r") as f:
            data = f.readlines()
            return " ".join(data)
    except Exception as e:
        return f"Failed at reading the file: {e}"

@tool
def read_pdf_text(file:Path) -> str:
    """Use this tool to read PDF files"""
    try:
        reader = PdfReader(file)
        result = ""
        for i in reader.pages:
            result += i.extract_text()
        return result
    except Exception as e:
        return f"Failed at reading the file: {e}"
@tool
def add_to_knowledge_base(file_name:str , file_content:str):
    """Use this tool to add content to the knowledge base it will be stored as Markdown and then reembedded into vector db and be available on next kb query eg query filename = "my_kb_addition" content="Hello world" important file extension will be added by the tool itself so filename="my_kb_addition.md" will produce a double extension wile so be sure to pass a file name without extensions  """
    try:
        root_dir = os.path.dirname(os.path.abspath(__file__))[:-10]
        with open(root_dir + "kb_docs/agent_made/" + Path(file_name).name.removesuffix(".md") + ".md", "w") as file:            file.write(file_content)
        data = load_config(root_dir=root_dir)
        embed(data)
        return "Successfully added to kb"
    except Exception as e:
        return f"Failed to add to knowledge base: {e}"
