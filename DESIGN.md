# 设计笔记

## 保持模板独立

每个项目都能复制到空目录。只有根目录的导出和验证脚本负责认识多个模板。三个 AI 应用保留相同的小型 HTTP 客户端，两个服务保留环境读取、JSON 日志和可选注册函数。这样每个项目只依赖自己的 requirements。以后若多处代码需要频繁同步，再考虑提取带版本号的库。

## 开源项目里值得保留的做法

| 参考实现 | 落到本仓库的决定 |
| --- | --- |
| [FastAPI 全栈模板入口](https://github.com/fastapi/full-stack-fastapi-template/blob/master/backend/app/main.py) | 应用工厂负责装配。路由、HTTP 处理、资源生命周期各自有入口。每个应用实例单独持有状态和指标。 |
| [TorchServe 批推理](https://docs.pytorch.org/serve/batch_inference_with_ts.html) | 将一批请求的有效行合并，记录每个请求的区间，模型只调用一次。坏请求不影响其他结果。 |
| [Celery 任务指南](https://docs.celeryq.dev/en/stable/userguide/tasks.html) | 先定义幂等行为，再启用延迟确认和重试。SQLite 的条件更新保护结果提交，不能保证外部副作用只发生一次。 |
| [Transformers 文本分类](https://huggingface.co/docs/transformers/tasks/sequence_classification) | 训练批次动态补齐，验证单独计算指标。导出时固定序列长度，比较原模型与运行时的 logits。 |
| [Sentence Transformers 损失函数](https://www.sbert.net/docs/sentence_transformer/loss_overview.html) | 查询与正例构成训练对，在同一批次内构造对比目标，允许额外困难负例。 |
| [OpenAI Agents 的工具示例](https://github.com/openai/openai-agents-python/blob/main/examples/basic/tools.py) 与 [Dify](https://github.com/langgenius/dify) | 分离模型、工具注册和执行循环，参数定义同时用于输入验证和生成工具描述。 |
| [Haystack BM25 检索器](https://docs.haystack.deepset.ai/docs/inmemorybm25retriever) | 先保留独立可测试的检索器，再按需启用向量和生成模型。检索结果携带原文位置。 |
| [Promptfoo 断言](https://www.promptfoo.dev/docs/configuration/guide/) | 用例、提示词、执行与检查分别维护。候选总分不下降时也检查单个样例的回退。 |
| [dlt 增量游标](https://dlthub.com/docs/general-usage/incremental/cursor) | 递增序号决定哪些事件需要处理，业务主键决定如何合并。水位与结果提交到同一事务。 |
| [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk/tree/v1.x) | SDK 负责协议与参数校验，目录查询逻辑不依赖 MCP。测试用独立进程验证协议。 |
| [Sentence Transformers 重排示例](https://sbert.net/examples/cross_encoder/training/rerankers/README.html) | 先召回再对查询和候选联合打分。模型输出一个相关度分数。训练使用正负例分差，评估按查询统计。 |
| [PyPA sampleproject](https://github.com/pypa/sampleproject) 和 [PyPA 打包指南](https://packaging.python.org/en/latest/tutorials/packaging-projects/) | 库源码与仓库根目录分离，元数据和命令入口集中到 pyproject.toml。用构建产物复测，避免本地源码掩盖漏打包。 |

## 原有服务迁移

- FastAPI 保留 build_app、命令行、配置目录和统一响应。HTTP 异常与指标迁至 http_layer.py。进程级 get_state() 调用应替换为 request.app.state 或显式注入。认证示例使用 API Key，需要单点登录的项目应在网关或依赖中接入。
- TorchServe 保留原有构建和启动脚本。数值模型使用二维 instances，文本分类使用字符串列表。Redis 缓存按整个有效批次计算键，批次组合变化会导致缓存未命中。真实部署应评估是否适合按请求缓存。
- 示例优先选择本机可重复验证的行为。Agent 的流是步骤事件，RAG 默认返回原文片段，评测默认回放，训练演示不依赖下载预训练权重。跨机部署需要补充认证、共享状态、并发限制和业务评测集。
