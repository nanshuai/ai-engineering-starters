# 增量数据管道

在本目录使用 Python 3.10+。首次运行用 `conda env create -f environment.yml` 和 `conda activate data-pipeline-starter`，已有独立环境可执行 `python -m pip install -r requirements.txt`。用 `python -m unittest -v` 验证。

```powershell
python main.py
python main.py
python main.py --source events.jsonl --batch-size 2 --output output/rebuild
```

默认使用标准库。首次处理三行，再次运行处理零行。每行 JSON 包含全局严格递增正整数 seq、业务分区 date、实体 id、名称 name。修正历史数据时追加更大 seq 的事件，保留原 date 和 id。一个输出目录只对应一条事件流和一个写入进程。

- extract 流式读取并检查顺序。每次扫描全文件，仅处理水位之后的记录。生产数据源可改为按 seq 范围查询。
- clean 执行日期校验、空值检查和名称规范化。替换此函数可以接入业务清洗。
- load 按日期和 ID 更新 SQLite。单批写入与水位更新处于同一事务。失败后修正错误行并重跑，未提交的整批会重试。
- 每次生成各日期的 UTF-8 JSONL 快照，先写临时文件再替换。导出中断时重跑即可重建。修改已提交历史的处理逻辑时请用新输出目录完整回放。
