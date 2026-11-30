import os
import sqlite3
import sys
from pathlib import Path

if sqlite3.sqlite_version_info < (3, 35, 0):
    import pysqlite3

    sys.modules["sqlite3"] = pysqlite3

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_chroma import Chroma

# 加载文档
source = Path(__file__).resolve().parent / 'rag_source' / 'mcp_intro.md'
doc = [Document(page_content=source.read_text(encoding='utf-8'), metadata={'source': './rag_source/mcp_intro.md'})]


# 配置切分器参数
chunk = RecursiveCharacterTextSplitter(
    chunk_size=200,
    chunk_overlap=20,
    separators=['\n\n','\n','。','，','']
)
# 对加载过后的文档进行切分
chunks = chunk.split_documents(doc)


# 加载本地模型
db = HuggingFaceEmbeddings(
    model_name=os.getenv('EMBEDDING_MODEL', 'BAAI/bge-base-zh-v1.5'),
    model_kwargs={'device': 'cpu'},
)
# 对转换向量库
chroma = Chroma.from_documents(
    documents=chunks,
    embedding=db,
)

print('向量库创建成功')



def rag_search_func():
    results = chroma.similarity_search_with_score('stdio transport的优点是什么',k=2)
    for docs,source in results:
        print('文本内容',docs.page_content)
        print('文档来源',docs.metadata['source'])
