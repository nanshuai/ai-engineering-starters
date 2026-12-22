# FastAPI 服务模板

默认使用 Conda 的 dataclub 环境。进入本目录执行以下命令。如果尚未创建环境，先执行 `conda env create -f environment.yml`。

```powershell
conda activate dataclub
# 首次配置或依赖缺失时执行
python -m pip install -r requirements.txt
python -m unittest -v
python api_serve_apm.py
```

浏览器访问 http://127.0.0.1:8000/docs 。在另一窗口验证业务接口。

```powershell
Invoke-RestMethod http://127.0.0.1:8000/starter/echo -Method Post -ContentType application/json -Body '{"text":"hello"}'
```

## 从模板创建服务

1. 修改 configs/{test,stage,product}/project.yaml 的 name、prefix、origins 等字段。ENV 默认 test。端口优先级为命令行 --port、环境变量 PORT、YAML。HOST 同理。
2. 在 api.py 新增请求模型和路由，复用 BaseRequest、BaseResponse 和 response。异常和请求追踪由 http_layer.py 统一处理。X-Trace-Id 可传入或自动生成，cost_time 为毫秒，X-Process-Time 为秒。
3. stage 和 product 启动前必须注入 API_KEY。业务接口使用 X-API-Key 请求头。健康检查 /starter/health、监控 /starter/metrics 和文档默认开放，请在网关限制访问。容器运行可用 `docker build -t starter-api .` 和 `docker run --rm -p 127.0.0.1:8000:8000 starter-api`。
4. 可用 `uvicorn api_serve_apm:build_app --factory` 启动。每个进程各自持有连接池和定时任务。heartbeat_seconds 大于 0 时启用 APScheduler 示例。跨进程仅执行一次的任务请放在独立调度服务。

## 资源和监控

默认不需要外部服务。通过部署环境注入 DATABASE_URL（如 sqlite:///demo.db 或 mysql+pymysql 驱动的 URL）、REDIS_URL、NEBULA_HOSTS（host:port，多个用逗号分隔）。使用图数据库前安装 nebula3-python==3.8.3 并注入 NEBULA_USER 和 NEBULA_PASSWORD。多实例可用 DATABASE_URL__REPORT 等变量，连接名为 report。

```python
state = request.app.state
row = await state.async_db_manager.query_one("default", "SELECT :n AS n", {"n": 1})
await state.redis_unified_async_manager.set("default", "demo", "1", ttl=60)
```

resources.py 提供 SQL 查询、批量写入、Redis 流水线和图查询。异步接口通过 asyncio.to_thread 复用同步池，应用退出统一释放。默认池名为 default。同步接口使用 sync_db_manager、redis_unified_sync_manager、sync_nebula_manager。路由使用 request.app.state，非请求代码显式传入资源。原有 get_state() 调用需迁移，多个应用实例不再共享进程全局变量。

runtime.py 读取部署变量，输出 JSON 日志。非 test 且 TYPE 非 jean 时，可设置 MONITOR_URL 接收启动注册 JSON。字段包括 project_name、framework、metrics_port、path 和环境信息。未设置时只暴露 Prometheus 接口。
