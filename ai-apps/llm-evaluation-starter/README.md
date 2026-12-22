# 提示词回归评测

在本目录使用 Python 3.10+。首次运行用 `conda env create -f environment.yml` 和 `conda activate llm-evaluation-starter`，已有独立环境可执行 `python -m pip install -r requirements.txt`。用 `python -m unittest -v` 验证。

```powershell
python main.py
python main.py --min-pass 0.95 --output output/check.json
python main.py --live --output output/live.json
```

prompts.json 定义多组提示词，cases.jsonl 每行包含唯一 id、input 和至少一种断言。equals 精确匹配去除前后空白的输出，contains 需要全部出现，excludes 要求全部不出现。

默认读取 replay.json 中预先写好的答案，验证评测逻辑。修改提示词不会自动改变回放结果。--live 对每个提示词与样本组合发起一次请求，会发送样本文本并可能产生费用。输出包含模式、提示词、每条回答、失败原因、耗时与 token 数。回放耗时没有模型性能含义。

候选通过率低于 --min-pass，或基线已通过的任意用例在候选中失败，进程都返回 1。可以用 --baseline 和 --candidate 指定比较对象。

### 接入模型

默认离线。在线模式需要 LLM_BASE_URL（包含 API 前缀，例如 http://127.0.0.1:8000/v1）及 LLM_MODEL，按需注入 LLM_API_KEY。chat.py 调用兼容 Chat Completions 的 /chat/completions 路径。请勿提交密钥、会话库或包含业务数据的报告。
