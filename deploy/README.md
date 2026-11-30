# 服务器部署

向后端仓库的 `main` 推送代码后，GitHub Actions 会在服务器上更新 `/root/RAG-demo-server` 并重启 FastAPI。前端由独立的 `RAG-demo-project` 仓库构建和发布。

`runtime.py` 负责加载用户提供的应用源码，并从服务器配置读取当前 API 密钥和 Linux 模型路径。服务器依赖保存在这个目录的 `requirements.txt`。Nginx 在 `/rag/` 提供前端页面，并为浏览器把原始的本机聊天 URL 转发到同源 API。

网站在 `http://47.99.139.9/rag/`。服务日志可用 `journalctl -u rag-demo` 查看。
