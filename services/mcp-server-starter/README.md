# MCP 出行指南服务

用官方 MCP Python SDK 的 FastMCP 注册只读工具、资源模板和提示词。服务通过标准输入输出通信，不监听网络端口。示例指南是虚构数据。

```powershell
python -m pip install -r requirements.txt
python client.py "退票"
python -m unittest -v
```

client.py 使用当前解释器启动 server.py，完成 MCP 握手后调用 search_guide。测试还会读取 guide://articles/refund、获取 support 提示词并检查非法参数。

## 在 MCP 客户端中注册

将下面两个路径换成安装了依赖的 Python 和本项目 server.py 的绝对路径。不要在标准输出打印调试信息。

```json
{
  "mcpServers": {
    "travel-guide": {
      "command": "/path/to/venv/bin/python",
      "args": ["/path/to/mcp-server-starter/server.py"]
    }
  }
}
```

替换 catalog.py 即可接业务数据。资源只接受已登记的文章 ID。接入需要权限的数据前，请在业务层校验访问范围。
