# RAG-demo-server

`fastapi/` 提供知识库问答 API，`project/` 是 Vue 前端。生产环境由 FastAPI 在同一地址提供网页和 API。

## 日常更新

在这个目录运行以下命令。推送到 `main` 后，GitHub Actions 会构建前端、检查后端和网页路由，再把同一个提交的产物上传到服务器。服务器通过 systemd 启动服务，检查网页和健康接口，失败时尝试恢复上一版。

```bash
git add .
git commit -m "更新前后端"
git push
```

## 首次上线

1. 沿用仓库已有的 `SERVER_HOST`、`SERVER_USER` 和 `SERVER_SSH_KEY`。SSH 默认使用 22 端口，其他端口在 Actions 的 Variables 中设置 `SERVER_PORT`。
2. 在仓库的 **Settings → Secrets and variables → Actions** 添加 `DASHSCOPE_API_KEY` 和 `SERVER_SSH_FINGERPRINT`。前者使用轮换后的百炼密钥，后者使用服务器 SSH 主机公钥的 `SHA256:…` 指纹。若使用 Ed25519 主机密钥，在服务器上运行 `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` 查看指纹。
3. 服务器需要 Linux、systemd、Python 3.11 或更高版本、`venv`、`curl` 和 `flock`。部署使用现有的 root SSH 账号，或者具备免交互 sudo 权限的部署账号。服务器首次安装依赖需要能访问 PyPI 和 PyTorch CPU 仓库。向量模型默认从 Hugging Face 下载，如服务器已有模型，在 `/etc/rag-demo/config.env` 设置 `EMBEDDING_MODEL=/服务器上的模型目录`。服务用户 `rag-demo` 需要对该目录有读取权限。也可在该文件覆盖 `DASHSCOPE_BASE_URL` 和 `DASHSCOPE_MODEL`。
4. 在 GitHub 的 **Actions** 查看 `Build and deploy FastAPI and Vue`。如果添加 Secret 前已有失败的运行，可在加入 Secret 后选择 **Re-run all jobs**。

新服务监听服务器的 `127.0.0.1:8080`，可通过既有带访问控制的 HTTPS 反向代理接入。当前应用使用共享对话和文件审批状态，适合受控访问。暂时没有域名时，用 SSH 转发验证网页，然后打开本机 `http://127.0.0.1:8080`。

```bash
ssh -N -L 8080:127.0.0.1:8080 用户名@服务器
```

服务日志可用 `sudo journalctl -u rag-demo --no-pager -n 100` 查看。每次发布的 `fastapi/data/` 来自该提交，会话记录保存在后端内存中，重启会清空。

## 本地开发

在 `fastapi/` 下安装 `requirements.txt`，在当前终端设置 `DASHSCOPE_API_KEY`，然后运行 `python -m uvicorn main:app --reload`。可设置 `EMBEDDING_MODEL` 指向已下载的本地模型目录。另开终端，在 `project/` 下运行 `npm ci` 和 `npm run dev`，Vite 会转发聊天请求到本机 8000 端口。
