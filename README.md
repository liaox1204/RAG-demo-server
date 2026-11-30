# RAG-demo-server

FastAPI 后端。仓库只包含后端代码和服务部署配置。Vue 前端在 [RAG-demo-project](https://github.com/liaox1204/RAG-demo-project)。

## 提交与部署

在本目录执行 `git add .`、`git commit -m "更新后端"`、`git push`。推送到 `main` 后，Actions 验证 API 和知识库，然后更新服务器的独立 Git 检出 `/opt/rag-demo/backend/repo`，由 systemd 启动并健康检查。

服务器网页入口为 `http://47.99.139.9/rag/`，健康检查为 `/rag/healthz`。Nginx 将聊天请求转发到服务器本机的 FastAPI 8080 端口。服务器环境变量配置位于 `/etc/rag-demo/config.env`，可通过 `EMBEDDING_MODEL` 指向本地向量模型目录。

## 本地开发

用 PyCharm 打开本仓库并选择 Python 3.11 或更高版本的解释器。在 `fastapi/` 中安装 `requirements.txt`，设置 `DASHSCOPE_API_KEY` 后运行 `python -m uvicorn main:app --reload`。本地已有向量模型时，设置 `EMBEDDING_MODEL` 为该目录。
