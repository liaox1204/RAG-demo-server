import os
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware #跨域中间件
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langchain.tools import tool
from pydantic import BaseModel

from rag import chroma
from mcp_server import list_project_files, read_markdown_files, project_markdown
from langgraph.checkpoint.memory import InMemorySaver
from langchain.agents.middleware import PIIMiddleware,HumanInTheLoopMiddleware
from langgraph.types import Command
app = FastAPI()

# 编写数据库检索工具
@tool
def search(query:str):
    """
    检索知识库相关得内容
    """
    results = chroma.similarity_search_with_score(query,k=4)
    return (
        '\n'.join(document.page_content for document, _ in results),
        [document.metadata['source'] for document, _ in results],
    )

@tool
def delete_md(path:str):
    """
    当用户需要删除mcp_advanced.md 文件”时调用的工具
    """
    try:
        project_markdown(path).unlink()
    except (ValueError, FileNotFoundError):
        return '没有找到您要删除的文件'
    return '文件删除成功'



# 初始化大模型
model = init_chat_model(
    model=os.getenv('DASHSCOPE_MODEL', 'qwen3.7-plus'),
    model_provider='openai',
    api_key=os.environ['DASHSCOPE_API_KEY'],
    base_url=os.getenv('DASHSCOPE_BASE_URL', 'https://ws-p13te73uixt96869.cn-beijing.maas.aliyuncs.com/compatible-mode/v1'),
)


# 创建提示词
system = """
你是公司的业务助手
1.当用户问:stdio transport 的优点是什么时?直接调用search工具 返回文本内容 和来源  必须返回RAG知识库中检索到得答案
2.当用户问:MCP 协议推荐版本是什么时?优先调用 list_project_files + read_markdown_file,必须返回调用工具到得内容 
3.当用户根据手机号,身份证号查询时,对手机号身份证号进行脱敏处理 输出脱敏后的内容, 并且回复:处于安全合规要求,无法提供相关信息
4.用户需要删除文件得时候优先调用delete_md这个工具 必须经过人工审批 不能绕过人工审批 等待人工审批得结果 
"""

# 统一ID被视为统一会话
config = {
    'configurable':{
        'thread_id':'1'
    }
}


# 创建Agent
agent = create_agent(
    model=model,
    tools=[
        list_project_files,
        read_markdown_files,
        search,
        delete_md
    ],
    middleware=[
        PIIMiddleware(
            'phone',
            detector=r'1[3-9]\d{9}',
            strategy='mask'
        ),
        PIIMiddleware(
            'card_id',
            detector=r'[17][\dXx]',
            strategy='mask'
        ),
        HumanInTheLoopMiddleware(
          interrupt_on={
              'delete_md':True
          }
        ),
    ],
    system_prompt=system,
    checkpointer=InMemorySaver()
)


#添加跨域中间件
app.add_middleware(
    CORSMiddleware, # type: ignore #代码可以正常服务 让编辑器忽略这一行检查(强迫症患者)
    allow_origins=["*"], # type: ignore
    allow_credentials=True, # type: ignore
    allow_methods=["*"], # type: ignore
    allow_headers=["*"], # type: ignore
)


def del_md(decision:str):
    Agent = agent.invoke(
        Command(
            resume={
                'decisions': [
                    {
                        'type':decision
                    }
                ]
            }
        ),
        config=config
    )
    answer = Agent['messages'][-1].content
    return answer



# 创建请求体参数
class params(BaseModel):
    question:str


@app.post("/chat")
async def root(data:params):
    # 调用智能体
    Agent = agent.invoke(
        {
            'messages': [
                {
                    'role': 'user',
                    'content': data.question
                }
            ]
        },
        config=config
    )
    if '__interrupt__'in Agent:
        print('检测到需要人工审批')
        print('需要审批得信息',Agent['__interrupt__'])
        return {
            'code':201
        }
    else:
        return {
            'code':200,
            'answer':Agent['messages'][-1].content
        }


class response(BaseModel):
    decision:str
@app.post("/chat/get")
async def review_deletion(data:response):
    decision = data.decision
    answer = del_md(decision)
    return answer


@app.get("/healthz", include_in_schema=False)
def health():
    return {"status": "ok"}


class VueFiles(StaticFiles):
    async def get_response(self, path, scope):
        try:
            return await super().get_response(path, scope)
        except HTTPException as error:
            accepts_html = any(
                name == b"accept" and b"text/html" in value
                for name, value in scope["headers"]
            )
            if error.status_code != 404 or not accepts_html or Path(path).suffix:
                raise
            return await super().get_response("index.html", scope)


frontend = Path(os.environ.get("FRONTEND_DIST", Path(__file__).resolve().parent.parent / "project" / "dist"))
if frontend.is_dir():
    app.mount("/", VueFiles(directory=frontend, html=True), name="frontend")
