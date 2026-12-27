from pathlib import Path

import pypdf
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_ollama import OllamaEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from AgentLogic.AgentVars import AgentVars


def embed(data:AgentVars):
    if data.provider == "ollama":
        embeddings = OllamaEmbeddings(model="nomic-embed-text", base_url=data.base_url)
        docs = []
        docs_path = Path(data.root_dir + "kb_docs")
        try:
            for x in docs_path.iterdir():
                if x.is_dir():
                    for y in x.iterdir():
                        if y.is_file():
                            if y.name[-3:] == "pdf":
                                reader = pypdf.PdfReader(y.absolute())
                                docs.extend([
                                    Document(
                                        page_content=page.extract_text() or "",
                                        metadata={"source": str(y.absolute()), "page": i},
                                    )
                                    for i, page in enumerate(reader.pages)
                                ])
                            elif y.name[-2:] == "md":
                                with open(y.absolute(), "r") as file:
                                    text = file.readlines()
                                    docs.append(Document(
                                        page_content=" ".join(text),
                                        metadata={"source": str(y.absolute())}
                                    ))
            vector_store = Chroma(
                collection_name="achill_rag",
                embedding_function=embeddings,
                persist_directory=data.root_dir + "data/achill_rag.db",
            )

            text_splitter = RecursiveCharacterTextSplitter(
                chunk_size=1000, chunk_overlap=200, add_start_index=True
            )
            all_splits = text_splitter.split_documents(docs)
            ids = [f"{d.metadata['source']}:{d.metadata.get('page', 0)}:{d.metadata['start_index']}" for d in
                   all_splits]
            vector_store.add_documents(documents=all_splits, ids=ids)
        except Exception as e:
            print(f"Failed to embedd documents:{e}")


