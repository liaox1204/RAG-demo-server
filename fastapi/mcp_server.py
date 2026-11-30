import asyncio
from pathlib import Path

from mcp.server.fastmcp import FastMCP
mcp = FastMCP()

DATA_DIR = Path(__file__).resolve().parent / "data"


def project_markdown(name: str) -> Path:
    file_path = (DATA_DIR / name).resolve()
    if file_path.parent != DATA_DIR or file_path.suffix != ".md":
        raise ValueError("只允许访问 data 目录中的 Markdown 文件")
    return file_path


@mcp.tool()
def list_project_files():
    """
    当用户提问MCP 协议推荐版本是什么？时调用的工具
    """
    print('成功调用mcp工具')
    for file_path in DATA_DIR.glob("*.md"):
        if file_path.is_file() and not file_path.is_symlink():
            return file_path.name


@mcp.tool()
def read_markdown_files(file_path:str):
    """
        当用户提问MCP 协议推荐版本是什么？时调用的工具
        参数:file_path
    """
    print('成功调用mcp工具')
    data = project_markdown(file_path).read_text(encoding="utf-8")
    if len(data) > 5000:
        print('文件过长,内容已经阶段')
    return data


async def  main():
    result = await mcp.list_tools()
    for i in result:
        print(i.name)


if __name__ == '__main__':
    asyncio.run(main())

