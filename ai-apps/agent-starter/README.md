# 订单查询 Agent

在本目录使用 Python 3.10+。首次运行用 `conda env create -f environment.yml` 和 `conda activate agent-starter`，已有独立环境可执行 `python -m pip install -r requirements.txt`。用 `python -m unittest -v` 验证。

```powershell
python main.py "查询 A102" --session example
python main.py "现在什么状态" --session example
python -m uvicorn main:app --host 127.0.0.1 --port 8001
```

默认使用可复现的订单示例。第一条消息调用 lookup_order，第二条会从会话中找到订单号。接口 POST /chat 接受 `{"question":"查询 A102","session":"demo"}`，以 SSE 发送 tool、answer 或 error 事件。这里按步骤推送，最终文本一次返回。

- 在 tools_registry.py 注册 Pydantic 入参和只读函数。未注册的函数、非法参数不会执行。接入写操作前，在 invoke 前增加用户权限和人工审批。
- agent.py 限制模型轮数和工具调用次数，汇总模型返回的 token 数。SQLite 只存成功的问答，带入最近六轮。CLI 使用 sessions.db，HTTP 可用 SESSION_DB 指定路径。同一会话应串行调用。
- 接入支持工具调用的模型时，CLI 加 --live，HTTP 服务在启动前设置 AGENT_LIVE=1。真实模式会发送问题、最近会话和工具结果。示例服务没有身份认证，session 仅用于区分记录，仅供本机演示。


### 接入模型

默认离线。在线模式需要 LLM_BASE_URL（包含 API 前缀，例如 http://127.0.0.1:8000/v1）及 LLM_MODEL，按需注入 LLM_API_KEY。chat.py 调用兼容 Chat Completions 的 /chat/completions 路径。请勿提交密钥、会话库或包含业务数据的报告。
