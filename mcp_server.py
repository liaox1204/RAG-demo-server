import asyncio

from mcp.server.fastmcp import FastMCP
import os
mcp = FastMCP()



@mcp.tool()
def list_project_files():
    """
    当用户提问MCP 协议推荐版本是什么？时调用的工具
    """
    print('成功调用mcp工具')
    dir_path = './data'
    for i in os.listdir(dir_path):
        if i.endswith('.md'):
            return i


@mcp.tool()
def read_markdown_files(file_path:str):
    """
        当用户提问MCP 协议推荐版本是什么？时调用的工具
        参数:file_path
    """
    print('成功调用mcp工具')
    dir_path = './data'
    file_path = os.path.join(dir_path, file_path)
    with open(file_path,'r',encoding='utf-8') as f:
        data = f.read()
    if len(data) > 5000:
        print('文件过长,内容已经阶段')
    return data


async def  main():
    result = await mcp.list_tools()
    for i in result:
        print(i.name)


if __name__ == '__main__':
    asyncio.run(main())

