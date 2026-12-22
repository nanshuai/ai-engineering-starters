# AI Engineering Starters

[简体中文](README.md) · **English** · [MIT](LICENSE) · [CI runs](https://github.com/nanshuai/ai-engineering-starters/actions/workflows/ci.yml)

Start a Python project from one of 12 standalone templates for services, model training, AI applications, and data engineering. Each template has its own dependencies, tests, and sample data or demo. You can export a single template and run it outside this repository.

The examples use small local models, synthetic data, or recorded responses by default. The sample questions and documents are mainly in Chinese. You can run the first example without an API key.

## Run an order lookup

From the root of a Git clone, run these commands with Python 3.10 or later and Conda. The destination directory must be new.

```sh
python starter.py
python starter.py agent ../my-agent
cd ../my-agent
conda env create -f environment.yml
conda activate agent-starter
python -m unittest -v
python main.py "Where is order A102?"
```

The first command lists the available templates. The second exports the selected directory from the current Git commit, leaving uncommitted edits behind. If you downloaded a ZIP, copy [the agent directory](ai-apps/agent-starter/) and the root LICENSE file together. If you already have a virtual environment, replace both Conda commands with `python -m pip install -r requirements.txt`.

Look for a `tool` event naming `lookup_order`, followed by an `answer` event containing `已发货` (“shipped”). The demo uses a local order catalog. To change the lookup behavior, edit [tools_registry.py](ai-apps/agent-starter/tools_registry.py).

## Choose a template

Use the name in the first column with `python starter.py NAME DESTINATION`. Each link opens the template's detailed guide in Chinese. Run the example commands from the corresponding template directory after installing its dependencies.

| Template | What it demonstrates | First command |
| --- | --- | --- |
| **Services** | | |
| [fastapi](services/fastapi-starter/README.md) | HTTP routes, API keys, connection pools, tracing, and Prometheus metrics | `python api_serve_apm.py` |
| [torchserve](services/torchserve-starter/README.md) | Package a numeric model or text classifier as a model archive (MAR) | `python deploy.py build` |
| [celery](services/celery-starter/README.md) | Track, cancel, and resume a cleanup job with SQLite checkpoints | `python main.py` |
| [mcp-server](services/mcp-server-starter/README.md) | Call a tool, expose resources, and register a prompt over MCP stdio | `python client.py` |
| **Model training** | | |
| [bert-training](training/bert-training-starter/README.md) | Train a text classifier, inspect mistakes, resume training, and export ONNX | `python main.py` |
| [embedding-training](training/embedding-training-starter/README.md) | Train character embeddings with contrastive loss and evaluate retrieval | `python main.py` |
| [reranker-training](training/reranker-training-starter/README.md) | Train a BERT cross-encoder to rank pairs of documents for a query | `python main.py` |
| **AI applications** | | |
| [agent](ai-apps/agent-starter/README.md) | Validate tool calls, keep session history, and stream step events | `python main.py` |
| [rag](ai-apps/rag-starter/README.md) | Retrieve passages with source references, optional vectors, and reranking | `python main.py` |
| [llm-evaluation](ai-apps/llm-evaluation-starter/README.md) | Compare prompt variants and fail a run on individual regressions | `python main.py` |
| **Data engineering** | | |
| [data-pipeline](data-engineering/data-pipeline-starter/README.md) | Process incremental events and rebuild daily JSONL snapshots | `python main.py` |
| [python-package](data-engineering/python-package-starter/README.md) | Build a source distribution and wheel for a text-cleaning library and CLI | `python -m build --no-isolation` |

## Connect the templates

The examples below use the original repository layout. Run each block from the repository root in PowerShell with the required dependencies installed. Switch Python environments when changing projects if needed.

### 1. Check a BERT classifier inside a TorchServe archive

Training writes the ONNX model, tokenizer, labels, and example predictions to `output/bundle`. The smoke test loads the archive and checks its predictions against the saved examples.

```powershell
Push-Location training/bert-training-starter
python main.py
Pop-Location

Push-Location services/torchserve-starter
$env:MODEL_FILE = "../../training/bert-training-starter/output/bundle/model.onnx"
$env:MODEL_NAME = "intent"
python deploy.py build
python deploy.py smoke
Pop-Location
```

Clear the two model variables or open a new shell before building the default numeric example. The [TorchServe repository](https://github.com/pytorch/serve) is archived. This template supports existing deployments. Its [model adapters](services/torchserve-starter/src/models.py) can be reused separately.

### 2. Retrieve documents with learned embeddings

```powershell
Push-Location training/embedding-training-starter
python main.py
Pop-Location

Push-Location ai-apps/rag-starter
python main.py "如何申请退票" --vectors ../../training/embedding-training-starter/output/vectors.json
Pop-Location
```

The question asks how to request a refund. Check that the first source is `refund.md`. Omit `--vectors` to compare against keyword retrieval alone.

### 3. Rerank the retrieved documents

After the embedding example, train a cross-encoder and use it to score the candidates. The response keeps the original retrieval score and adds `rerank_score`.

```powershell
Push-Location training/reranker-training-starter
python main.py
Pop-Location

Push-Location ai-apps/rag-starter
python -m pip install -r requirements-rerank.txt
python main.py "退票和改签" --top-k 2 --vectors ../../training/embedding-training-starter/output/vectors.json --reranker ../../training/reranker-training-starter/output/best
Pop-Location
```

## Run checks

| Scope | Working directory | Command |
| --- | --- | --- |
| One template | Its own directory | `python -m unittest -v` |
| Selected templates | Repository root | `python verify.py agent rag` |
| All templates and integrations | Repository root | `python verify.py --integration` |

The verification script uses the current Python interpreter by default. To use separate environments, set `PYTHON_<NAME>` to the relevant Python executable. Uppercase the template name and replace hyphens with underscores. For example, use `PYTHON_BERT_TRAINING` and `PYTHON_TORCHSERVE`. Install the optional reranking dependencies in the RAG environment before running the full suite.

## Before using real data

- The Agent, RAG, and evaluation CLIs contact a model endpoint only when you pass `--live`. Set `LLM_BASE_URL`, `LLM_MODEL`, and, if required, `LLM_API_KEY` in the environment. Review which inputs, documents, or conversation history will be sent.
- Keep credentials, session databases, training outputs, and evaluation reports out of Git. Review the validation examples in a BERT bundle before sharing it.
- The demo datasets exercise the code paths. Evaluate models on your own held-out data before using them in a product.

See the [design notes](DESIGN.md) for architectural decisions and upstream references (in Chinese).

## Continuous integration

The [CI workflow](.github/workflows/ci.yml) uses read-only repository permissions and local examples. It needs no model API keys or external databases.

- Pushes and pull requests trigger a Gitleaks scan of the checked-out Git history, Ruff checks, export checks, and tests for eight lightweight templates.
- Changes to training, TorchServe, RAG, the export or verification scripts, or the workflows also trigger CPU tests for four model templates and all three integrations. New branches and runs without a usable comparison commit get the full suite.
- To run everything manually, choose **Actions → CI → Run workflow** on GitHub. CI does not publish packages, upload models, or deploy services.

**Secrets.** CI runs after a push. To check staged changes before committing, install Gitleaks and run `gitleaks git --staged --redact=100`. If a real credential enters Git, revoke or rotate it first, then clean up the affected commits. Deleting the current value leaves it in the history.

## License

Original code in this repository is available under the [MIT License](LICENSE). The export command includes a copy of the license in each project. Keep the copyright and permission notices when distributing copies or substantial portions of the code. Third-party dependencies, external models, and datasets retain their own terms.
