from langchain_community.document_loaders import TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_chroma import Chroma

# 加载文档
result = TextLoader(
    './rag_source/mcp_intro.md',
    encoding='utf-8',
)

doc = result.load()
print('加载过后的文档',len(doc))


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
    model_name='D:/models/bge-base-zh-v1.5'
)
# 对转换向量库
chroma = Chroma.from_documents(
    documents=chunks,
    embedding=db,
    persist_directory='./chroma'
)

print('向量库创建成功')



def rag_search_func():
    results = chroma.similarity_search_with_score('stdio transport的优点是什么',k=2)
    for docs,source in results:
        print('文本内容',docs.page_content)
        print('文档来源',docs.metadata['source'])
