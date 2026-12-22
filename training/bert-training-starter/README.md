# BERT 文本分类

在本目录使用 Python 3.10+。首次运行用 `conda env create -f environment.yml` 和 `conda activate bert-training-starter`，已有独立环境可执行 `python -m pip install -r requirements.txt`。用 `python -m unittest -v` 验证。

```powershell
python main.py
python main.py --epochs 12 --resume
python main.py --pretrained ./my-bert --lr 0.00003 --output output/finetune
```

默认从零训练一个单层小型 BERT，只用于跑通流程。第三条命令用于已有的本地 BERT 权重目录，需包含可加载的 fast tokenizer、[PAD] 和模型配置。可加 --device cuda。训练不访问模型仓库。

1. data 下的 train.jsonl、valid.jsonl 每行包含 text、label。请先按业务实体或日期划分训练集和验证集，脚本会检查重复文本、空值和未知类别。示例数据很小，分数不能衡量线上效果。
2. 使用 --length、--batch-size、--epochs、--seed 调参。训练按批动态补齐，按验证集宏 F1 选择最佳权重。output/report.json 保存标签顺序、准确率、宏 F1 和误分样本。
3. output/last.pt 包含优化器、模型和已完成的轮数。--resume 使用相同数据和超参数，--epochs 表示目标总轮数。更换基础权重时使用新输出目录。
4. output/best 为最佳模型。默认导出 output/bundle，包含 model.onnx、tokenizer.json 和 task.json。ONNX 使用固定序列长度和可变批量。脚本对照原生模型检查 logits。可用 --no-export 跳过导出。

将完整 bundle 放入推理项目可访问的位置，设置 MODEL_FILE 指向其中的 model.onnx。TorchServe 模板会带上同目录的两个 JSON。task.json 包含少量验证文本作为联调用例，打包前请确认样本可对外使用。
