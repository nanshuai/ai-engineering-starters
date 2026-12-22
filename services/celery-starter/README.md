# 可恢复清洗任务

在本目录使用 Python 3.10+。首次运行用 `conda env create -f environment.yml` 和 `conda activate celery-starter`，已有独立环境可执行 `python -m pip install -r requirements.txt`。用 `python -m unittest -v` 验证。

```powershell
python main.py
python main.py demo --id sample --items "  Foo  " "Bar"
python main.py status --id sample
```

默认用 Celery 本地 apply 执行任务。测试还会启动内存 broker 和真实的单线程 worker。拆分进程时，在两个终端设置同一个 CELERY_BROKER_URL，例如本机专用 Redis 的 redis://127.0.0.1:6379/5。两个进程应使用同一个 Python 环境、同一个 JOBS_DB 绝对路径。

```powershell
# 终端一
python -m celery -A worker:app worker --pool=solo -l INFO
# 终端二
python main.py submit --id cleanup-01 --items "  Foo  " "Bar"
python main.py status --id cleanup-01
python main.py cancel --id cleanup-01
```

jobs.py 使用 SQLite 保存任务、进度与结果。重复投递使用相同业务 ID 和相同内容，提交时校验进度。取消在每条结果写入前生效，不会中断正在执行的外部调用。终态 done、cancelled 不再执行。崩溃或投递失败后可执行 `python main.py resume --id cleanup-01` 重新投递未完成的任务。失败重试耗尽后任务保留最后一次进度，具体异常查看 worker 日志。

替换 worker.clean 即可接业务。默认对超时和 SQLite 临时错误做退避重试。单条计算可能执行多次，写外部服务时需使用业务幂等键。此版针对单机小任务，大批量请拆成逐项结果表，多机换共享数据库。
