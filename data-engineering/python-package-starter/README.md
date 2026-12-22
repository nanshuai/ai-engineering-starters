# Python 包模板

示例把文本规范化写成零运行时依赖的库，并提供命令行入口。构建配置统一在 pyproject.toml，源码使用 src 布局。建议在独立环境里执行下列命令。

```powershell
python -m pip install -r requirements.txt
python -m unittest -v
python -m build --no-isolation
python -m pip install -e .
clean-text --casefold " Ｈi   世界 "
```

```python
from text_cleaner import normalize

assert normalize("Ａ   B") == "A B"
```

默认做 Unicode NFKC 规范化并合并空白。可选 casefold 适用于不区分大小写的搜索文本。需要保留原始字符形式的字段请跳过规范化。

## 复用

1. 替换 pyproject.toml 的发行包名、版本、描述、命令入口和 wheel 包路径。
2. 重命名 src/text_cleaner，修改公开函数、CLI 与 test_package.py 的导入及预期值。
3. 运行测试。测试先从源码构建 sdist，再从 sdist 构建 wheel，离线安装到临时目录，验证导入和命令行入口。构建不会发布到 PyPI。

dist/、虚拟环境和本地配置不进入分发包。新增模板文件或资源时请核对 sdist、wheel 两份清单。
