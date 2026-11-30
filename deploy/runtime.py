"""Server settings for the original FastAPI sources."""

import os
import sqlite3
import sys
from functools import wraps
from pathlib import Path
from unittest.mock import patch

if sqlite3.sqlite_version_info < (3, 35, 0):
    import pysqlite3

    sys.modules["sqlite3"] = pysqlite3

from langchain.chat_models import init_chat_model
from langchain_huggingface import HuggingFaceEmbeddings

source = Path(__file__).resolve().parent.parent / "fastapi"
sys.path.insert(0, str(source))

import mcp_server


def deployed_chat_model(*args, **options):
    options["api_key"] = os.environ["DASHSCOPE_API_KEY"]
    if "DASHSCOPE_BASE_URL" in os.environ:
        options["base_url"] = os.environ["DASHSCOPE_BASE_URL"]
    if "DASHSCOPE_MODEL" in os.environ:
        options["model"] = os.environ["DASHSCOPE_MODEL"]
    return init_chat_model(*args, **options)


def deployed_embeddings(*args, **options):
    options["model_name"] = os.getenv("EMBEDDING_MODEL", "BAAI/bge-base-zh-v1.5")
    options["model_kwargs"] = {"device": "cpu"}
    return HuggingFaceEmbeddings(*args, **options)


original_read = mcp_server.read_markdown_files


@wraps(original_read)
def read_project_markdown(file_path: str):
    public_data = source / "data"
    path = (public_data / file_path).resolve()
    if path.parent != public_data or path.suffix.lower() != ".md":
        raise ValueError("只能读取项目 data 目录内的 Markdown 文件")
    return original_read(file_path)


with (
    patch.object(mcp_server, "read_markdown_files", read_project_markdown),
    patch("langchain.chat_models.init_chat_model", deployed_chat_model),
    patch("langchain_huggingface.HuggingFaceEmbeddings", deployed_embeddings),
):
    from main import app


@app.get("/healthz", include_in_schema=False)
def health():
    return {"status": "ok"}
