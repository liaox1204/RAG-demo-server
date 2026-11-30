import os
from typing import Literal
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Request, Response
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

def session_config(request: Request, response: Response):
    session_id = request.cookies.get("rag_session")
    try:
        session_id = UUID(session_id).hex if session_id else None
    except ValueError:
        session_id = None
    if session_id is None:
        session_id = uuid4().hex
        response.set_cookie("rag_session", session_id, httponly=True, samesite="lax")
    return {"configurable": {"thread_id": session_id}}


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


def del_md(decision: str, config):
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
def root(data: params, request: Request, response: Response):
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
        config=session_config(request, response)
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


class Review(BaseModel):
    decision: Literal["approve", "reject"]


@app.post("/chat/get")
def review_deletion(data: Review, request: Request, response: Response):
    config = session_config(request, response)
    if not any(task.interrupts for task in agent.get_state(config).tasks):
        raise HTTPException(status_code=409, detail="没有待审批的请求")
    return del_md(data.decision, config)


@app.get("/healthz", include_in_schema=False)
def health():
    return {"status": "ok"}
