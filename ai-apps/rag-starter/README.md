# 带来源的知识检索

在本目录使用 Python 3.10+。首次运行用 `conda env create -f environment.yml` 和 `conda activate rag-starter`，已有独立环境可执行 `python -m pip install -r requirements.txt`。用 `python -m unittest -v` 验证。

```powershell
python main.py "如何申请退票"
python main.py "如何申请退票" --top-k 2 --vectors ./vectors.json
python main.py "如何申请退票" --live
```

第一条直接可用。把 Markdown 或 TXT 文件放入 docs，或通过 --docs 选择目录。示例内容为虚构数据。检索时按字符切分并保留重叠区，返回相对文件名、起始字符位置和分数。无有效命中会直接提示资料不足。

- retrieval.py 使用中文二元词组和英文单词计算 BM25，加短语匹配奖励。可选的 --vectors 加载 Embedding 模板导出的 char-sum-v1 格式，叠加余弦相似度。阈值和权重应在自己的验证集上调试。
- main.answer 默认抽取排名第一的片段，--live 才会把问题和命中片段交给模型生成回答。来源列表对应候选片段，模型引用的编号应另外核验。
- 本模板每次启动构建内存索引，适合小文档集。替换 Index.search 时保持 text、source、offset、score 字段即可。

### 接入模型

默认离线。在线模式需要 LLM_BASE_URL（包含 API 前缀，例如 http://127.0.0.1:8000/v1）及 LLM_MODEL，按需注入 LLM_API_KEY。chat.py 调用兼容 Chat Completions 的 /chat/completions 路径。请勿提交密钥、会话库或包含业务数据的报告。

## 可选的第二阶段重排

```powershell
python -m pip install -r requirements-rerank.txt
python main.py "退票和改签" --candidates 12 --top-k 2 --reranker ./best
```

best 是 Reranker 训练模板导出的本地 BERT 目录。启用后先检索至多 --candidates 条，再按 rerank_score 降序保留 --top-k 条。score 仍为原检索分数，来源和偏移保持不变。可与 --vectors 同用。未设置 --reranker 时无需 PyTorch 和 Transformers。
