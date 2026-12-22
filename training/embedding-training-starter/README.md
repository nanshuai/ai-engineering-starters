# 轻量双塔向量训练

在本目录使用 Python 3.10+。首次运行用 `conda env create -f environment.yml` 和 `conda activate embedding-training-starter`，已有独立环境可执行 `python -m pip install -r requirements.txt`。用 `python -m unittest -v` 验证。

```powershell
python main.py
python main.py --data data --epochs 30 --batch-size 8 --output output/run2
```

使用共享字符向量表、求和与 L2 归一化编码查询和文档。默认 CPU 训练，可选 --device cuda。这个小模型用于演示训练与检索的接口，适合替换为预训练编码器。

- train.jsonl 每行提供 query、positive，允许附加 negative。其他样本的正例会充当批内负例，同一文档在候选中只保留一次。每批至少需要两个不同的候选。请避免把同义正确答案混作负例。
- valid.jsonl 使用独立查询和目标文档。以训练和验证文档并集为候选，计算 Recall@1、Recall@3 和 MRR，按验证 MRR 保留输出。示例数据仅用于测试。
- output/report.json 保存最佳轮次与指标，output/vectors.json 包含 char-sum-v1 格式字符向量。可直接传给 RAG 模板的 --vectors。替换编码器时需要同时替换 RAG 的 encoder。
