# AI Engineering Starters

**简体中文** · [English](README.en.md) · [MIT](LICENSE) · [自动检查](https://github.com/nanshuai/ai-engineering-starters/actions/workflows/ci.yml)

12 个可独立复制的 Python 模板，覆盖服务开发、算法训练、AI 应用与数据工程。每个目录自带中文说明、依赖、示例和测试。训练和推理通过文件交换数据，各模板不导入相邻项目，也不需要内部 Python 包。

## 从一个模板开始

需要 Git 和 Python 3.10+。在克隆的仓库根目录执行以下命令。

```powershell
python starter.py
python starter.py agent ../my-agent
cd ../my-agent
conda env create -f environment.yml
conda activate agent-starter
python -m unittest -v
python main.py "查询订单 A102"
```

第二条命令从当前 Git 提交导出一个干净目录，不包含工作区未提交的改动、数据库、缓存或训练输出。目标路径必须尚不存在。如果下载的是 ZIP，请同时复制模板目录和仓库根目录的 LICENSE。已有独立环境时可在项目目录用 `python -m pip install -r requirements.txt`。

## 选哪个模板

| 类别 | 模板 | 适合解决的问题 | 先改哪里 |
| --- | --- | --- | --- |
| 服务开发 | [FastAPI](services/fastapi-starter/README.md) | 带鉴权、错误协议、连接池和监控的 HTTP 服务 | api.py |
| 服务开发 | [TorchServe](services/torchserve-starter/README.md) | 兼容既有 MAR 部署，支持数值或文本分类 | src/models.py |
| 服务开发 | [Celery](services/celery-starter/README.md) | 可查询、可取消、可重投的长任务 | worker.py |
| 服务开发 | [MCP Server](services/mcp-server-starter/README.md) | 标准输入输出、工具、资源和提示词 | catalog.py |
| 算法训练 | [BERT](training/bert-training-starter/README.md) | 分类微调、断点恢复、误分分析、ONNX 导出 | data/ |
| 算法训练 | [Embedding](training/embedding-training-starter/README.md) | 对比学习、显式负例、检索指标 | data/ |
| 算法训练 | [Reranker](training/reranker-training-starter/README.md) | 查询与文档联合打分、成对排序损失、MRR | data/ |
| AI 应用 | [Agent](ai-apps/agent-starter/README.md) | 工具调用、会话记忆、逐步事件流 | tools_registry.py |
| AI 应用 | [RAG](ai-apps/rag-starter/README.md) | 带出处的关键词、向量混合检索与回答 | docs/ |
| AI 应用 | [LLM 评测](ai-apps/llm-evaluation-starter/README.md) | 对比提示词、发现单条回归、设置通过阈值 | prompts.json、cases.jsonl |
| 数据工程 | [Data pipeline](data-engineering/data-pipeline-starter/README.md) | 增量清洗、去重、事务水位和按日快照 | main.py 中的 clean |
| 数据工程 | [Python 包](data-engineering/python-package-starter/README.md) | 提取清洗函数、构建 sdist 与 wheel、安装测试 | src/text_cleaner/ |

## 三条可直接联调的路径

**意图分类**　在训练目录执行 `python main.py`，把 output/bundle 中的模型、分词器和任务描述一起交给 TorchServe。下面的路径相对于已安装推理依赖的 services/torchserve-starter 目录。

```powershell
$env:MODEL_FILE = "../../training/bert-training-starter/output/bundle/model.onnx"
$env:MODEL_NAME = "intent"
python deploy.py build
python deploy.py smoke
```

**向量检索**　在 training/embedding-training-starter 下执行 `python main.py`。进入 ai-apps/rag-starter，加载刚训练的字符向量。

```powershell
python main.py "如何申请退票" --vectors ../../training/embedding-training-starter/output/vectors.json
```

**召回与重排**　在 training/reranker-training-starter 下执行 `python main.py`，进入 ai-apps/rag-starter 后执行以下命令。去掉 --vectors 也可以对纯关键词检索结果重排。

```powershell
python -m pip install -r requirements-rerank.txt
python main.py "退票和改签" --top-k 2 --vectors ../../training/embedding-training-starter/output/vectors.json --reranker ../../training/reranker-training-starter/output/best
```

## 测试与边界

- 在模板内执行 `python -m unittest -v`。在根目录执行 `python verify.py agent rag` 可选测，`python verify.py --integration` 会按目录分别运行全部单测、数值 MAR 和三条跨项目联调。运行前需要安装相应依赖，包括 RAG 的 requirements-rerank.txt。
- verify.py 默认用当前 Python，可用环境变量分别指定解释器。例如 PYTHON_FASTAPI、PYTHON_CELERY、PYTHON_BERT_TRAINING、PYTHON_TORCHSERVE、PYTHON_MCP_SERVER、PYTHON_RERANKER_TRAINING、PYTHON_RAG、PYTHON_PYTHON_PACKAGE。规则是 PYTHON_ 加模板短名大写，并将连字符替换为下划线。FastAPI 的默认 Conda 环境为 dataclub。
- 默认示例用小型合成数据、模型或回放结果。LLM 请求需要显式启用。不要提交真实凭据、客户数据、会话、模型和评测报告。
- [TorchServe 上游](https://github.com/pytorch/serve) 已归档，保留该目录用于已有部署。新项目可独立复用模型适配层。
- 设计依据、适用范围和迁移建议见 [设计笔记](DESIGN.md)。

## 自动检查

[CI 工作流](.github/workflows/ci.yml) 使用只读仓库权限。默认测试使用示例数据，无需配置模型密钥或外部数据库。

- 每次推送或发起、更新 PR 时，先用 Gitleaks 扫描检出的 Git 历史，再运行 Ruff、模板导出检查和 8 个轻量模板的测试。
- 涉及训练、TorchServe、RAG、导出脚本、验证脚本或工作流的改动，还会在 CPU 上运行 4 个模型模板的测试和三条联调。新分支或找不到比较基准时也会运行全量检查。
- 手动全量验证可在 GitHub 的 **Actions → CI → Run workflow** 中选择分支。不会自动发布包、模型或部署服务。

**密钥处理**　CI 在推送后运行，无法阻止密钥进入 Git。安装 Gitleaks 后可在提交前运行 `gitleaks git --staged --redact=100`。遇到真实泄露，先撤销或轮换密钥，再清理受影响的提交。仅删除最新版本中的值无法清除历史。

## 许可证

本仓库的原创代码采用 [MIT 许可证](LICENSE)。`starter.py` 会把许可证一并导出。分发副本或包含本项目实质性部分的代码时，请保留版权和许可声明。第三方依赖、外部模型及数据集按其各自的条款使用。
