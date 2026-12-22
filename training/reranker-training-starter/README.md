# Reranker 训练

将查询与文档拼成 BERT 句对，模型输出一个相关度分数。用正例与负例的分差训练。默认在 CPU 上从零训练小模型，合成示例只用于检查训练和接入流程。

```powershell
python -m pip install -r requirements.txt
python -m unittest -v
python main.py
```

已有本地 BERT 和对应分词器时，可执行 `python main.py --pretrained ./my-bert --epochs 3 --lr 0.00002 --out output/finetune`。模型路径只从本地加载。可设置 --device cuda，--batch-size 按三元组计数，每个三元组会产生两个句对。序列长度上限为 128 个 token。

## 数据与指标

data/train.jsonl 和 data/valid.jsonl 每行一个查询，包含一个正例和至少一个负例。请使用不同的训练和验证查询。推荐用实际召回结果中的易混淆文档构造负例。

```json
{"query":"行李限重","positive":"托运行李额度说明","negatives":["登机时间","客票改期规则"]}
```

验证会对每个查询内的候选排序。和正例同分的负例按排在正例之前处理。训练按平均倒数排名 MRR 保存最佳轮次，output/report.json 同时记录首位命中率。output/best 含模型、配置和分词器，不需要训练代码即可加载。分数仅用于比较同一查询内的候选，不能作为概率。

## 接入检索

将 output/best 整个目录传给 RAG 模板的 --reranker 参数。先用检索器选取候选，再对候选按模型分数排列。线上项目需要业务标注的验证集，示例权重不适合直接上线。
