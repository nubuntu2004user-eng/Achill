import os
import pathlib
from pathlib import Path
from bs4 import BeautifulSoup
from ddgs import DDGS
import requests
from langchain_chroma import Chroma
from langchain_core.embeddings import Embeddings
from langchain_core.tools import tool
from langchain_ollama import OllamaEmbeddings
from pypdf import PdfReader

from AgentLogic.ConfigPersistence import load_config
from AgentLogic.RAG import embed


@tool
def list_directory(dir:Path):
    """List all files and subdirectories directly inside a local directory.

    Pass an absolute directory path (for example '/home/user/Documents'). Does not recurse into subdirectories.
    """
    try:
        result = list(dir.iterdir())
        return result
    except Exception as e:
        return f"Failed to iterate over the directory due tue the following error: {e}"
@tool
def get_home_dir():
    """Return the absolute path to the current user's home directory on this Linux system.

    Call this first whenever you need to build paths inside the user's home folder without guessing the username.
    """
    return pathlib.Path.home()
@tool
def find_file(filename:str):
    """Search recursively under the user's home directory for files or folders matching a name fragment.

    Matching is case-insensitive on the entry name (not the full path). Pass a short filename or substring such as 'config' to find 'app_config.py', without wildcards or directory slashes.
    """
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
    """Create or overwrite a local plain-text file on the user's filesystem.

    Pass the full absolute file path including filename and extension in 'file', and the complete text in 'content'. Use add_to_knowledge_base instead when saving notes or manuals into Achill's knowledge base.
    """
    try:
        with open(file , "w") as file:
            file.write(content)
        return "Wrote to file successfully"
    except Exception as e:
        return f"Error: {e}"

@tool
def search_web(query:str , max_results:int=5):
    """FALLBACK internet search tool for external or live web information.

    Do NOT call this tool first for Linux, Ubuntu, Achilles OS, or saved user topics: always call search_knowledge_base first, and only use search_web if search_knowledge_base has no relevant results or the user explicitly asks for live internet data.
    Format 'query' as concise search-engine keywords. If no useful results appear, retry up to 5 times with refined keyword queries before giving up, then call visit_url on relevant URLs.
    """
    try:
        result = DDGS(timeout=15).text(query=query , max_results=max_results , backend="auto")
        return result
    except Exception as e:
        return f"Failed to make request to this query: {e}"
@tool
def visit_url(url:str)-> str:
    """Fetch a web page by full HTTP/HTTPS URL and return its plain-text content.

    Use this to read promising URLs returned by search_web or when the user supplies a direct URL to inspect.
    """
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
    """Read and return the plain-text contents of a local text, code, Markdown, or configuration file.

    Pass an absolute file path. For PDF documents ('.pdf'), use read_pdf_text instead.
    """
    try:
        with open(file , "r") as f:
            data = f.readlines()
            return " ".join(data)
    except Exception as e:
        return f"Failed at reading the file: {e}"

@tool
def read_pdf_text(file:Path) -> str:
    """Extract and return the text contents of all pages in a local PDF ('.pdf') document.

    Pass an absolute path to the PDF file. For plain-text or Markdown files, use read_file_text instead.
    """
    try:
        reader = PdfReader(file)
        result = ""
        for i in reader.pages:
            result += i.extract_text() or ""
        return result
    except Exception as e:
        return f"Failed at reading the file: {e}"
@tool
def add_to_knowledge_base(file_name:str , file_content:str):
    """Save a Markdown note or reference document into Achill's persistent knowledge base and re-index it for future search_knowledge_base queries.

    Pass a descriptive base name without an extension in 'file_name' (for example 'wifi_fix_notes'; '.md' is appended automatically) and structured Markdown text in 'file_content'. Use this when asked to remember or store information in the knowledge base.
    """
    try:
        root_dir = os.path.dirname(os.path.abspath(__file__))[:-10]
        with open(root_dir + "kb_docs/agent_made/" + Path(file_name).name.removesuffix(".md") + ".md", "w") as file:
            file.write(file_content)
        data = load_config(root_dir=root_dir)
        embed(data)
        return "Successfully added to kb"
    except Exception as e:
        return f"Failed to add to knowledge base: {e}"

@tool
def search_knowledge_base(query:str):
    """PRIMARY INFORMATION TOOL: Search Achill's local knowledge base before using search_web.

    Contains Ubuntu and Linux administration and troubleshooting manuals (filesystem, storage, permissions, sudo, APT, dpkg, Snap, Flatpak, systemd, journalctl, processes, memory, networking, Netplan, NetworkManager, DNS, UFW, Wayland, X11, PipeWire, GPU drivers, GRUB, boot recovery, AppArmor, SSH, udev, power, containers), Achilles OS documentation, and saved user or agent notes.
    Always call this tool FIRST for any Linux, OS configuration, troubleshooting, or previously saved topic. Pass a focused natural-language question or technical keywords in 'query'.
    """
    embeddings: Embeddings
    root_dir = os.path.dirname(os.path.abspath(__file__))[:-10]

    data = load_config(root_dir= root_dir)
    if data.provider == "ollama":
        embeddings = OllamaEmbeddings(model="nomic-embed-text", base_url=data.base_url)
    else:
        return "Did not implemented this provider yet"
    vector_store = Chroma(
        collection_name="achill_rag",
        embedding_function=embeddings,
        persist_directory=data.root_dir + "data/achill_rag.db",
    )
    result = vector_store.similarity_search(query)
    return result