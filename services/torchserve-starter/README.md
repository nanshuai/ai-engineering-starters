# TorchServe 推理服务模板

需要 Python 3.10 和 Java 17。JAVA_HOME 指向 JDK 根目录。进入本目录创建 CPU 环境，已有对应环境可跳过创建。GPU 环境请另建环境，安装 requirements-gpu.txt，并核对 CUDA、PyTorch 和 ONNX Runtime 的兼容性。

```powershell
conda env create -f environment.yml
conda activate torchserve-starter
python deploy.py build
python deploy.py smoke
python deploy.py local
```

build 根据 deploy.env 生成 model_store/starter.mar 和 metrics.yaml，会覆盖同名构建产物。默认在临时目录生成计算 x + 2y 的 TorchScript 模型。smoke 使用 TorchServe 加载器读取 MAR，检查多请求、非法输入和输出顺序。数值模型测试针对内置示例。文本分类模型通过 task.json 中的样例检查一致性。

local 仅用于 ENV=test 的本机开发，在回环地址关闭令牌鉴权，避免 Windows 上 POSIX 权限设置失败导致令牌文件被删除。只在可信、单用户机器上使用，不要转发端口。另开 PowerShell 窗口测试。

```powershell
Invoke-RestMethod http://127.0.0.1:8080/predictions/starter -Method Post -ContentType application/json -Body '{"instances":[[1,2],[0,3]]}'
Invoke-RestMethod http://127.0.0.1:8082/metrics
```

预期 predictions 为 [5.0, 6.0]。健康检查为 8080/ping，管理端口为 8081。Ctrl+C 停止前台进程。

## 正式启动与替换模型

在支持 POSIX 文件权限的 Linux 环境执行 `bash build_mar.sh` 和 `bash start_serve.sh`，对应 `python deploy.py build` 和 `python deploy.py start`。start 使用 config.properties 和默认令牌鉴权。请求头 Authorization 使用 Bearer 加 key_file.json 中的 inference.key。不要提交或打印令牌。默认只监听本机，部署时按需调整推理监听地址并限制管理和指标端口。仅加载可信的模型包。

- deploy.env 使用简单的 KEY=value 格式，支持同名环境变量覆盖。MODEL_FILE 指定 .pt 或 .onnx 文件。替换模型或配置后重新打包。模型和代码应在相同依赖环境构建与运行。
- src/configs/{test,stage,product}/project.yaml 设置输入列数 features、最大行数 max_rows、缓存 TTL 和指标注册参数。ENV 默认 test。metrics_port 需与 config.properties 对应。
- setup_handler.py 校验每个请求、合并有效输入，只调用一次推理，再分拆结果。无效请求单独返回 400。默认服务端批大小为 1，扩容前需按模型资源设置 batch_size 与 max_batch_delay。src/inference.py 处理输入校验和缓存。src/models.py 内是独立于 TorchServe 的模型适配器。
- src/connections.py 解析 REDIS_URL 和 DATABASE_URL，可用双下划线加实例名。示例只使用 Redis，未设置时直接推理，连接失败时降级。缓存按项目名、模型摘要和输入区分。MySQL 仅提供连接配置读取。
- src/runtime.py 负责环境、日志及可选的 MONITOR_URL 注册。test 和 TYPE=jean 跳过注册。推理日志包含请求 ID、状态、缓存状态及耗时。指标包括 preprocessTime、inferenceTime、postprocessTime。

## 使用 BERT 分类模型

把训练模板输出的完整 bundle 放在本地，例如 output/bundle。保留 model.onnx、tokenizer.json 和 task.json 三个文件，执行以下命令。

```powershell
$env:MODEL_FILE = "output/bundle/model.onnx"
$env:MODEL_NAME = "intent"
python deploy.py build
python deploy.py smoke
python deploy.py local
```

POST /predictions/intent 使用 JSON 请求体 `{"instances":["退票流程","如何改签"]}`。输出 predictions 为标签数组。数值模型接收二维浮点数组。切换回示例时清除上述两个进程环境变量并重新打包。

[TorchServe 上游仓库](https://github.com/pytorch/serve) 已归档。该模板用于兼容既有部署，建议隔离运行，只加载可信 MAR。迁移到其他推理服务时可复用 src/models.py。
