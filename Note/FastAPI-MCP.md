



# 使用FastAPI-MCP将FastAPI应用程序转换为MCP应用程序

使用 Auth 将您的 FastAPI 端点公开为模型上下文协议 (MCP) 工具！

MCP（模型上下文协议）是定义 AI 代理如何与应用程序通信的新兴标准。


## 安装 FastAPI-MCP

```powershell
pip install fastapi-mcp
```

## 使用 FastAPI-MCP，只需三行代码即可为您的应用程序创建安全的 MCP 服务器：

### 创建基本的 MCP 服务器

要创建基本的 MCP 服务器，请导入或创建一个 FastAPI 应用程序，用FastApiMCP类包装它并将 MCP 挂载到现有的应用程序中：

```python
from fastapi import FastAPI
from fastapi_mcp import FastApiMCP

# Create (or import) a FastAPI app
app = FastAPI()

# Create an MCP server based on this app
mcp = FastApiMCP(app)

# Mount the MCP server directly to your app
mcp.mount_http()



@app.get("/new/endpoint/", operation_id="new_endpoint", response_model=dict[str, str])
async def new_endpoint():
    return {"message": "Hello, world!"}


# But if you re-run the setup, the new endpoints will now be exposed.
mcp.setup_server()
# 如果您在创建并挂载 MCP 服务器后添加端点，它们将不会自动注册为工具。您需要执行以下操作之一：
# 1、将 MCP 创建移动到所有端点定义之后
# 2、添加新端点后调用mcp.setup_server()以重新注册所有工具


```
这样！自动生成的 MCP 服务器现在可以在https://app.base.url/mcp


### 运行服务器
通过运行您的 FastAPI，您的 MCP 将以 运行https://app.base.url/mcp。
例如，通过使用 uvicorn，添加到您的代码中：

```python
from fastapi import FastAPI
from fastapi_mcp import FastApiMCP

app = FastAPI()

mcp = FastApiMCP(app)
mcp.mount_http()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

并运行服务器使用python fastapi_mcp_server.py，这将为您提供 MCP http://localhost:8000/mcp。



### 将客户端连接到 MCP 服务器
一旦您的集成了 MCP 的 FastAPI 应用程序运行，您就需要将其连接到 MCP 客户端。
​
使用 SSE 连接到 MCP 服务器
对于任何支持 SSE 的 MCP 客户端，您只需提供 MCP url。
所有最流行的 MCP 客户端（Claude Desktop、Cursor 和 Windsurf）都使用以下配置格式：


```json
{
  "mcpServers": {
    "fastapi-mcp": {
      "url": "http://localhost:8000/mcp"
    }
  }
}
```


使用mcp-remote连接到 MCP 服务器
如果您想要支持身份验证，或者您的 MCP 客户端不支持 SSE，我们建议使用mcp-remote作为桥梁。

```json
{
  "mcpServers": {
    "fastapi-mcp": {
      "command": "npx",
      "args": [
        "mcp-remote",
        "http://localhost:8000/mcp",
        "8080"  // Optional port number. Necessary if you want your OAuth to work and you don't have dynamic client registration.
      ]
    }
  }
}
```

## 常见问题：为什么我的工具没有出现在 MCP 检查器中？
如果您在创建并挂载 MCP 服务器后添加端点，它们将不会自动注册为工具。您需要执行以下操作之一：
1、将 MCP 创建移动到所有端点定义之后
2、添加新端点后调用mcp.setup_server()以重新注册所有工具





# FastAPI + LangGraph + FastApiMCP 集成实践记录文档


## 1. 项目背景

本项目旨在构建一个基于 **LangGraph** 的智能研究代理（Agent），并通过 **FastAPI** 提供 Web 服务接口。为了实现代理作为工具被其他系统调用，我们引入了 **FastApiMCP**  库，旨在将 FastAPI 端点自动注册为可被 MCP 客户端调用的工具。

核心目标是：
*   提供一个流式 API (`/agent-stream`)，供前端实时显示代理生成的内容。
*   提供一个非流式 API (`/agent_tool_invoke`)，作为一个 `fastapi-mcp` 工具，返回代理的最终聚合结果。

## 2. 初始问题描述

在实现 `fastapi-mcp` 工具调用时，遇到了一个核心问题：**MCP 客户端成功调用了 FastAPI 后端服务，后端日志也显示代理执行并生成了详细的答案，但 MCP 客户端收到的响应结果却是空的或不正确的。**

具体表现为：
*   第一次尝试时，MCP 客户端收到 `{"result": ""}`。
*   后续调试中，有时甚至收到 `{"result": "{\n \"result\": \"\"\n}"}` 这种嵌套的空 JSON 字符串。
*   后端 FastAPI 日志始终显示代理生成了丰富的研究内容，但在 `invoke_agent_as_tool` 函数即将返回时，其内部用于累积内容的变量却显示为空。

## 3. 问题分析与逐步解决方案

我们通过一系列的调试和代码迭代，逐步定位并解决了问题。

### 3.1 初始代码结构与第一个发现：`AIMessage` 导入缺失

最初的 `app.py` 代码包含一个流式端点 `/agent`，其内部逻辑尝试从 `graph.stream()` 的输出中提取 `AIMessage`。

**初始问题点：** 尽管代码结构设计为流式，但在 `stream_agent_response` 生成器函数中使用了 `isinstance(ai_message, AIMessage)`，但 `AIMessage` 类并未在文件顶部导入。

**解决方案 1：** 添加 `AIMessage` 导入。

```python
# app.py (部分代码)
# ...
from langchain_core.messages import HumanMessage, AIMessage # <-- 修复点：添加 AIMessage 导入
# ...
```

**效果：** 解决了 `NameError`，使得 `isinstance` 判断能够正常执行。但 MCP 客户端仍然收不到预期结果，因为此时只修正了流式端点，而 MCP 客户端期望的是聚合结果。

### 3.2 引入 `fastapi-mcp` 工具端点与流式/聚合响应的区分

为了满足 MCP 客户端的需求，我们决定新增一个专门用于工具调用的端点 `/agent_tool_invoke`，它应该返回一个聚合的 JSON 响应。

**设计思路：**
*   `/agent-stream` (原 `/agent`) 保持流式响应，供前端使用。
*   `/agent_tool_invoke` 返回一个 `dict`，FastAPI 自动序列化为 JSON，包含代理的最终聚合结果。

**引入的代码结构：**

```python
# app.py (部分代码)
# ...
@app.post("/agent-stream") # 原来的 /agent 更名为 /agent-stream
async def invoke_agent(body: RequestBody) -> StreamingResponse:
    # ... 保持原有的流式处理逻辑 ...

@app.post("/agent_tool_invoke")
async def invoke_agent_as_tool(body: RequestBody) -> dict: # 返回 dict
    # ... 期望聚合代理的输出 ...
    # ...
    return {"result": final_response_content} # 返回聚合结果
# ...
mcp.setup_server() # 确保在所有端点定义后调用
```

**遇到的新问题：**
在 `invoke_agent_as_tool` 函数内部，我们尝试使用 `for s in graph.stream(...)` 循环来累积 `AIMessage` 的内容。然而，在第一次执行时，MCP 客户端收到了一个错误：`"Error during agent execution: 'async for' requires an object with __aiter__ method, got generator"`。

**解决方案 2：** 将 `async for` 改为 `for`。

这个错误表明 `graph.stream()` 返回的是一个同步生成器，而不是异步生成器。因此，在 `async` 函数中，需要使用普通的 `for` 循环来迭代它。

```python
# app.py (invoke_agent_as_tool 函数内部)
# ...
    try:
        # !!! 修复点：将 async for 更改为 for，因为 graph.stream() 返回的是同步生成器 !!!
        for s in graph.stream(initial_state, run_config):
            # ... 累积内容逻辑 ...
# ...
```

**效果：** 解决了 `async for` 的语法错误。代理可以正常执行，后端日志显示代理生成了详细内容。然而，MCP 客户端收到的结果仍然是空的 `{"result": ""}`。

### 3.3 深入分析 `graph.stream()` 与内容累积问题

尽管 `for` 循环修正了，但 `final_response_content` 依然为空，这表明代理生成的最终 `AIMessage` 内容没有被正确捕获。

**问题分析：**
`LangGraph` 的 `stream()` 方法在每次迭代时返回的是**当前步骤的状态更新**。当 `finalize_answer` 节点执行并生成最终 `AIMessage` 时，这个 `AIMessage` 会被添加到图的**整体状态**中的 `messages` 列表中。然而，`stream()` 在该步骤返回的 `s` 字典可能只包含 `finalize_answer` 节点本身的输出或状态键，而不会直接包含整个更新后的 `messages` 列表。因此，`if "messages" in s:` 这个条件在关键的 `finalize_answer` 步骤可能不满足，导致最终答案被遗漏。

为了验证这一点，我们添加了更详细的调试日志：

```python
# app.py (invoke_agent_as_tool 函数内部)
# ...
        for s in graph.stream(initial_state, run_config):
            print(f"DEBUG_STREAM_CHUNK: Received keys in state chunk: {s.keys()}") # <-- 新增日志
            if "messages" in s:
                ai_message = s["messages"][-1]
                print(f"DEBUG_AIMESSAGE: Type={type(ai_message)}, Content_len={len(ai_message.content) if ai_message.content else 0}, Content_start='{ai_message.content[:200] if ai_message.content else ''}'") # <-- 新增日志
                if isinstance(ai_message, AIMessage) and ai_message.content:
                    final_response_content += ai_message.content
                    print(f"DEBUG_ACCUMULATED_TOTAL_LEN: {len(final_response_content)}") # <-- 新增日志
# ...
    print(f"DEBUG_FINAL_RESPONSE_CONTENT_FULL_BEFORE_RETURN: '{final_response_content}'") # <-- 新增日志
# ...
```

**日志结果：** 确认了在 `finalize_answer` 步骤的 `DEBUG_STREAM_CHUNK` 中，`s` 字典不包含 `messages` 键，从而跳过了内容累积逻辑。

### 3.4 最终解决方案：使用 `graph.ainvoke()` 获取最终状态

对于需要获取代理完整最终结果的工具调用，最可靠的方法是让 LangGraph 代理运行到完成，然后从**最终状态**中提取 `AIMessage`。`graph.ainvoke()` 正是为此设计。

**解决方案 3：** 将 `graph.stream()` 替换为 `await graph.ainvoke()`。

```python
# app.py (invoke_agent_as_tool 函数内部)
# ...
    final_response_content = ""
    print("\n--- Starting agent execution to get final state (Tool Invoke) ---")
    try:
        # !!! 修复点：使用 await graph.ainvoke() 来运行代理并获取最终状态 !!!
        final_state = await graph.ainvoke(initial_state, run_config)
        print(f"--- Agent execution finished, final state received (Tool Invoke) ---")
        
        # 从最终状态的消息列表中提取最后一个 AIMessage 的内容
        if "messages" in final_state and final_state["messages"]:
            # 遍历消息列表，找到最后一个 AIMessage
            for message in reversed(final_state["messages"]):
                if isinstance(message, AIMessage) and message.content:
                    final_response_content = message.content
                    break # 找到最后一个 AIMessage 后就停止
        
        if not final_response_content:
            print("WARNING: No AIMessage content found in the final state's messages.")

    except Exception as e:
        print(f"!!! ERROR during agent execution (Tool Invoke): {e}")
        return {"result": f"Error during agent execution: {e}"}

    print(f"DEBUG_FINAL_RESPONSE_CONTENT_FULL_BEFORE_RETURN: '{final_response_content[:500]}...'")
    print(f"--- Returning final result to MCP client (Tool Invoke) ---")
    return {"result": final_response_content} # 返回 dict，FastAPI 自动序列化
# ...
```

**效果：**
MCP 客户端成功收到包含详细答案的 JSON 响应！

```json
{
  "invoke_agent_as_tool_agent_tool_invoke_post_response": {
    "result": "{\n  \"result\": \"As of August 24, 2025, here's the latest information on 斋藤飞鸟 (Saito Asuka):\\n\\n**Events & Appearances:**\\n\\n*   **TGC KITAKYUSHU 2025:** ...详细内容...\"\n}"
  }
}
```

这表明 `await graph.ainvoke()` 能够可靠地获取代理的最终完整状态，并且我们从该状态中正确提取了最终的 `AIMessage` 内容。外部 `{"invoke_agent_as_tool_agent_tool_invoke_post_response": ...}` 是 MCP 客户端的包装，而内部的 `{"result": "..."}` 则是我们 FastAPI 端点返回的预期 JSON 结构。

## 4. 关键学习与最佳实践

*   **区分流式与聚合响应：**
    *   对于需要实时反馈的用户界面（如聊天机器人），使用 `StreamingResponse` (Server-Sent Events) 提供流式响应是最佳选择。
    *   对于作为工具被其他服务调用的场景（如 `fastapi-mcp`），通常期望一个包含最终聚合结果的非流式 JSON 响应。
*   **LangGraph `stream()` vs. `ainvoke()`：**
    *   `graph.stream()` 适用于需要逐步处理代理中间状态和输出的场景，例如构建流式 UI。但在某些情况下，它返回的状态块可能不包含完整的 `messages` 历史，尤其是在最后一步。
    *   `graph.ainvoke()` 适用于需要获取代理执行完毕后的最终完整状态的场景，它会返回整个图的最终状态，从中可以可靠地提取最终的 `AIMessage`。
*   **异步迭代器：** 确保在 `async` 函数中，如果调用的方法返回的是同步生成器，使用 `for` 循环；如果返回的是异步生成器，使用 `async for` 循环。`LangGraph` 的 `stream()` 默认返回可能是同步生成器。
*   **MCP 工具集成：** 当 FastAPI 端点作为 `fastapi-mcp` 工具时，其返回类型和内容格式需要符合 MCP 客户端的预期，通常是一个包含明确结果键（如 `"result"`）的 JSON 对象。
*   **详细日志的重要性：** 在调试复杂系统时，清晰、详细的日志是定位问题的关键。打印中间变量的值、函数进入/退出信息以及关键条件判断的结果，能大大加快调试过程。

## 5. 最终 `app.py` 代码

以下是经过所有修复和优化后的 `app.py` 代码。它同时提供了流式 API 和聚合结果的工具 API。

```python
# app.py
# mypy: disable-error-code="no-untyped-def,misc"
# 上面的注释是针对类型检查工具 mypy 的，告诉它忽略一些类型相关的错误，
# 在这个项目中，我们可以暂时不用关注它。

import pathlib # 导入 pathlib 模块，用于以面向对象的方式处理文件系统路径。
from fastapi import FastAPI, Response # 从 fastapi 模块导入 FastAPI 类（用于创建 Web 应用）和 Response 类（用于构建 HTTP 响应）。
from fastapi.staticfiles import StaticFiles # 从 fastapi.staticfiles 导入 StaticFiles，用于服务静态文件（如 HTML, CSS, JavaScript）。


from fastapi_mcp import FastApiMCP
# 要创建基本的 MCP 服务器，请导入或创建一个 FastAPI 应用程序，用FastApiMCP类包装它并将 MCP 挂载到现有的应用程序中

# 从我们自己创建的 agent 包中导入 graph 对象。
# 这个 graph 对象就是我们使用 LangGraph 构建的智能研究代理。
from agent import graph
# 从 langchain_core.messages 导入 HumanMessage 和 AIMessage，用于封装用户的输入和代理的输出。
from langchain_core.messages import HumanMessage, AIMessage
# 从 langchain_core.runnables 导入 RunnableConfig，用于在调用 graph 时传递配置。
from langchain_core.runnables import RunnableConfig
# 导入 StreamingResponse 用于以流式方式返回数据，这对于 LLM 实时生成内容很有用。
from fastapi.responses import StreamingResponse
# 导入 BaseModel 和 Field 用于定义 API 请求体的数据结构。
from pydantic import BaseModel, Field
# 导入 Any 和 List 用于类型提示。
from typing import Any, List




# 定义 FastAPI 应用实例。这是整个 Web 服务的核心。
app = FastAPI()

# Create an MCP server based on this app
mcp = FastApiMCP(app)

# Mount the MCP server directly to your app
mcp.mount_http()


def create_frontend_router(build_dir="../frontend/dist"):
    """
    这个函数创建一个 Starlette (FastAPI 的底层 Web 框架) 应用，
    用于服务 React 前端应用的构建产物。

    Args:
        build_dir (str): 前端构建目录的相对路径，相对于当前 `app.py` 文件。
                         默认值是 "../frontend/dist"，表示从 `src` 目录向上两级，
                         然后进入 `frontend/dist` 目录。

    Returns:
        starlette.applications.Starlette: 一个 Starlette 应用，用于处理前端静态文件的请求。
    """
    # 1. 构建前端构建目录的绝对路径。
    # pathlib.Path(__file__) 获取当前文件 (app.py) 的路径。
    # .parent 获取当前文件所在的目录 (src)。
    # .parent.parent 向上两级，到达项目根目录 (gemini-fullstack-langgraph-quickstart)。
    # / build_dir 将前端构建目录的相对路径追加到项目根目录。
    build_path = pathlib.Path(__file__).parent.parent.parent / build_dir

    # 2. 检查前端构建目录是否存在且包含 'index.html' 文件。
    # .is_dir() 检查路径是否是一个目录。
    # .is_file() 检查路径是否是一个文件。
    if not build_path.is_dir() or not (build_path / "index.html").is_file():
        # 如果前端构建目录不存在或不完整，打印警告信息。
        print(
            f"WARN: Frontend build directory not found or incomplete at {build_path}. Serving frontend will likely fail."
        )
        # 返回一个“虚拟”路由，用于在前端未构建时提供一个友好的错误提示。
        # 这是一种优雅的降级处理，避免服务器崩溃。
        from starlette.routing import Route # 导入 Starlette 的 Route 类。

        async def dummy_frontend(request):
            """
            一个异步函数，作为虚拟路由的端点。
            它会返回一个纯文本响应，告知用户前端尚未构建。
            """
            return Response(
                "Frontend not built. Run 'npm run build' in the frontend directory.",
                media_type="text/plain", # 响应内容类型为纯文本。
                status_code=503, # HTTP 503 Service Unavailable 状态码。
            )

        # Route("/{path:path}", endpoint=dummy_frontend) 表示所有匹配 "/{path:path}" 的请求
        # （即任何路径，包括根路径 / 或 /anything）都会由 dummy_frontend 处理。
        return Route("/{path:path}", endpoint=dummy_frontend)

    # 3. 如果前端构建目录存在且完整，则返回一个 StaticFiles 应用实例。
    # directory=build_path 指定了静态文件的根目录。
    # html=True 是一个关键参数，它告诉 StaticFiles 应用程序，
    # 如果请求的路径没有找到具体文件（例如，直接访问 /app/ 而不是 /app/index.html），
    # 则尝试返回 `index.html`。这对于单页面应用 (SPA) 的客户端路由非常重要。
    return StaticFiles(directory=build_path, html=True)


# 将前端应用挂载到 FastAPI 应用上。
# app.mount("/app", ...) 表示所有以 "/app" 开头的请求都将由 create_frontend_router() 返回的应用处理。
# 例如，访问 http://localhost:8000/app 会加载前端的 index.html。
# name="frontend" 为这个挂载点指定一个名称，方便管理。
app.mount(
    "/app",
    create_frontend_router(),
    name="frontend",
)






# 定义 API 请求体的数据模型。
class RequestBody(BaseModel):
    """
    用于定义 API 请求体的 Pydantic 模型。
    它规范了用户通过 API 发送的请求数据结构。
    """
    input: str = Field(description="The user's question or research topic.")
    # 'input' 字段是一个字符串，代表用户的研究问题。

    config: dict = Field(default_factory=dict, description="Optional configuration for the agent.")
    # 'config' 字段是一个字典，允许用户传递额外的配置来覆盖代理的默认设置。
    # default_factory=dict 表示如果用户没有提供 config，则默认是一个空字典。

    session_id: str = Field(default="test_session", description="Optional session ID for tracking.")
    # 'session_id' 字段是一个字符串，用于区分和跟踪不同的对话会话。
    # 默认值为 "test_session"。


@app.post("/agent-stream")
async def invoke_agent(body: RequestBody) -> StreamingResponse:
    """
    FastAPI API 端点：接收用户请求，调用智能研究代理，并以流式方式返回代理的响应。
    此端点用于支持 SSE 流式响应，例如用于前端实时显示。

    Args:
        body (RequestBody): 包含用户问题和可选配置的请求体。

    Returns:
        StreamingResponse: 包含代理生成内容的流式 HTTP 响应。
    """
    # --- 添加调试日志 ---
    print("\n--- API /agent received request (Streaming) ---")
    print(f"Request Input: {body.input}")
    print(f"Request Config: {body.config}")
    print(f"Request Session ID: {body.session_id}")
    # --- 调试日志结束 ---

    # 1. 准备 LangGraph 运行所需的配置。
    run_config = RunnableConfig(
        configurable={"session_id": body.session_id, **body.config}
    )
    print(f"RunnableConfig prepared: {run_config}") # 调试日志

    # 2. 准备初始状态。
    initial_state = {"messages": [HumanMessage(content=body.input)]}
    print(f"Initial state prepared: {initial_state}") # 调试日志

    # 3. 定义一个异步生成器函数，用于流式处理代理的输出。
    async def stream_agent_response():
        print("\n--- Entering stream_agent_response generator ---") # 调试日志
        try: # 添加 try-except 块来捕获可能的异常
            print("--- Calling graph.stream() (Streaming) ---") # 调试日志
            for s in graph.stream(initial_state, run_config):
                # print(f"--- Received stream chunk: {s.keys()} ---") # 调试日志，打印收到的chunk的键 (如果需要更详细，可以启用)
                if "messages" in s:
                    ai_message = s["messages"][-1]
                    if isinstance(ai_message, AIMessage) and ai_message.content:
                        yield ai_message.content
            print("--- graph.stream() finished (Streaming) ---") # 调试日志
        except Exception as e:
            print(f"!!! ERROR in stream_agent_response (Streaming): {e}") # 调试日志，打印异常
            yield f"Error: {e}"
        print("--- Exiting stream_agent_response generator (Streaming) ---\n") # 调试日志

    # 4. 返回 StreamingResponse。
    return StreamingResponse(stream_agent_response(), media_type="text/event-stream")


@app.post("/agent_tool_invoke")
async def invoke_agent_as_tool(body: RequestBody) -> dict: # 保持返回类型为 dict，FastAPI 会自动序列化为 JSON
    """
    FastAPI API 端点：接收用户请求，调用智能研究代理，并返回代理的最终聚合响应。
    此端点专门设计用于 `fastapi-mcp` 客户端作为工具调用，因此返回聚合的 JSON 结果。

    Args:
        body (RequestBody): 包含用户问题和可选配置的请求体。

    Returns:
        dict: 包含代理生成内容聚合后的 JSON 响应。
    """
    # --- 添加调试日志 ---
    print("\n--- API /agent_tool_invoke received request (Tool Invoke) ---")
    print(f"Request Input: {body.input}")
    print(f"Request Config: {body.config}")
    print(f"Request Session ID: {body.session_id}")
    # --- 调试日志结束 ---

    # 1. 准备 LangGraph 运行所需的配置。
    run_config = RunnableConfig(
        configurable={"session_id": body.session_id, **body.config}
    )
    print(f"RunnableConfig prepared: {run_config}") # 调试日志

    # 2. 准备初始状态。
    initial_state = {"messages": [HumanMessage(content=body.input)]}
    print(f"Initial state prepared: {initial_state}") # 调试日志

    # 3. 运行代理并获取最终状态。
    final_response_content = ""
    print("\n--- Starting agent execution to get final state (Tool Invoke) ---")
    try:
        # 使用 await graph.ainvoke() 来运行代理并获取最终状态
        # ainvoke 是异步版本的 invoke，适用于异步 FastAPI 端点
        final_state = await graph.ainvoke(initial_state, run_config)
        print(f"--- Agent execution finished, final state received (Tool Invoke) ---")
        
        # 从最终状态的消息列表中提取最后一个 AIMessage 的内容
        if "messages" in final_state and final_state["messages"]:
            # 遍历消息列表，找到最后一个 AIMessage
            for message in reversed(final_state["messages"]):
                if isinstance(message, AIMessage) and message.content:
                    final_response_content = message.content
                    break # 找到最后一个 AIMessage 后就停止
        
        if not final_response_content:
            print("WARNING: No AIMessage content found in the final state's messages.")

    except Exception as e:
        print(f"!!! ERROR during agent execution (Tool Invoke): {e}") # 调试日志，打印异常
        # 即使发生错误，也返回一个包含错误信息的字典
        return {"result": f"Error during agent execution: {e}"}

    # 调试：在返回前打印最终的累积内容，以确认其值
    print(f"DEBUG_FINAL_RESPONSE_CONTENT_FULL_BEFORE_RETURN: '{final_response_content[:500]}...'") # 打印前500字符
    print(f"--- Returning final result to MCP client (Tool Invoke) ---")
    return {"result": final_response_content} # FastAPI 会自动将 dict 序列化为 JSON


"""
如果您在创建并挂载 MCP 服务器后添加端点，它们将不会自动注册为工具。您需要执行以下操作之一：
1、将 MCP 创建移动到所有端点定义之后
2、添加新端点后调用mcp.setup_server()以重新注册所有工具
"""
# 确保在所有端点定义之后调用 mcp.setup_server()，以便新的 /agent_tool_invoke 端点被注册。
mcp.setup_server()

```

## 6. 架构图

```mermaid
graph TD
    A[MCP Client / Gemini] -->|调用 /mcp API| B[FastApiMCP Server]
    B -->|请求工具: invoke_agent_as_tool| C[FastAPI App]
    C --> D{/agent_tool_invoke 端点}
    D --> E[LangGraph Agent]
    E -->|执行| F[生成查询]
    E -->|执行| G[Web 搜索]
    E -->|执行| H[反思与评估]
    E -->|执行| I[生成最终答案]
    I --> J["最终状态 (AIMessage)"]
    J --> D
    D -->|提取并聚合| K[返回聚合 JSON 响应]
    K --> B
    B --> A
    C --> L{/agent-stream 端点}
    L --> E
    E -->|流式执行| M[异步生成器]
    M -->|yield| N[StreamingResponse]
    N --> O[前端应用 / 浏览器]

```

**图例说明：**
*   **A (MCP Client / Gemini):** 代表调用 `fastapi-mcp` 工具的客户端，例如 Gemini 语言模型。
*   **B (FastApiMCP Server):** `fastapi-mcp` 库创建的服务器，负责管理和路由工具调用。
*   **C (FastAPI App):** 我们的 FastAPI 应用程序实例。
*   **D (/agent_tool_invoke 端点):** 专门为 MCP 工具调用设计的 FastAPI 端点，返回聚合的 JSON 结果。
*   **E (LangGraph Agent):** 基于 LangGraph 构建的智能研究代理。
*   **F, G, H, I (LangGraph 图的节点):** 代表代理内部的各个处理步骤（查询生成、Web 搜索、反思、生成最终答案）。
*   **J (最终状态):** LangGraph 代理执行完成后产生的最终状态，其中包含完整的对话消息历史，包括最终的 `AIMessage`。
*   **K (返回聚合 JSON 响应):** `/agent_tool_invoke` 端点从最终状态中提取 `AIMessage` 内容，并将其包装在 `{"result": "..."}` 的 JSON 响应中返回。
*   **L (/agent-stream 端点):** 提供流式响应的 FastAPI 端点，供需要实时更新的客户端使用。
*   **M (异步生成器):** `/agent-stream` 端点内部的异步生成器，用于逐步 `yield` 代理的输出。
*   **N (StreamingResponse):** FastAPI 的流式响应对象，用于通过 Server-Sent Events (SSE) 协议发送数据。
*   **O (前端应用 / 浏览器):** 消费流式响应的客户端，例如一个 Web 页面。

---

这份文档详细记录了从遇到问题到最终解决的整个过程，并提供了经过验证的最终代码和架构图，希望能对您的项目有所帮助。







## 7.效果展示


### 在DeepChat客户端配置MCP服务


![alt text](../image/Snipaste_2025-08-25_00-10-59.png)


![alt text](../image/Snipaste_2025-08-25_00-05-02.png)


### 调用mcp服务器的工具

![alt text](../image/Snipaste_2025-08-25_00-01-40.png)


**提问：**

使用名为invoke_agent_as_tool_agent_tool_invoke_post的mcp工具搜索斋藤飞鸟2025年的所有消息


**回答：**

<think>
**Initiating Search for Data**

I've been tasked with finding "斋藤飞鸟2025年的所有 消息" using the `invoke_agent_as_tool_agent_tool_invoke_post` tool. I remembered a previous issue with `graph.stream()` for non-streaming operations. Now, I will be careful to avoid that issue.


**Executing the Search Request**

I'm now in the process of executing the `invoke_agent_as_tool_agent_tool_invoke_post` tool with the search query "斋藤飞鸟2025年的所有 消息". I'm meticulously avoiding the `graph.stream()` issue I previously encountered and fixed, opting for `await graph.ainvoke()` to ensure I capture the final and complete `AIMessage` content. I anticipate this will resolve the data retrieval problem I faced earlier.
</think>

太棒了！根据您提供的最新输出，我们终于成功了！

现在，MCP 客户端收到的响应是：

```json
{
  "invoke_agent_as_tool_agent_tool_invoke_post_response": {
    "result": "{\n  \"result\": \"As of August 24, 2025, here's the latest information on 斋藤飞鸟 (Saito Asuka):\\n\\n**Events & Appearances:**\\n\\n*   **TGC KITAKYUSHU 2025:** She will be participating in \\\"TGC KITAKYUSHU 2025 by TOKYO GIRLS COLLECTION\\\" on October 11, 2025, at the West Japan General Exhibition Center New Building in Kitakyushu [yahoo](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQGto9dnun6lNv2gmTe4xmYxnMySilOF-_IT63-jrES_M9GTPSTuAAINQlyLRAaOIC1cB53uiBLCVROTIKmpZb3Wtc6e2bwJvQHRsc3ICcoGeGDOIQsr5j_TJ030e2bFzCgtggteXPZUkaGWNsJglT5PatCS3SewISdkR4aHC5kU8B2C-lU=) [yahoo](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHbKFok8EiJ-urNMHRmXQVqU2bFM0uHlF7ymU6P-axOmwoL5ke2aGkV_f6GDuaCzxI5HnywQkM-vCD_6denu5oquXYPbCkfu1KuH1jGEDTQxA5EeqEoD2xrr7R7oFBDJeVr2EnWPEQQSuGhC6zlpj17Ux_HSzymFFZt_j0JNOZHkhEfr6I=).\\n*   **Goods Release Commemorative Event:** A \\\"Goods Release Commemorative Real Event (Tentative)\\\" is scheduled for November 29, 2025 [asukasaito](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQE7vlp9TzaYADfuZmr3bZt8C-Ptbd6zje54ZMb_hd9n4_g01kVqdXogaXreK8rNHt7O-4rBeHSKpvHAQc5TdOgNINUZVDazM94Oqh0ShQ1akWO8_zS_EbT6GNnsEQSwjYZJuVHeZvUBzdWkC_m88Jnby2wPVrsTSw==) [asukasaito](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQGjUYJe9GHm8-o8Z2c-k52ImtfvllJ0cGSDjm-pa5rltXum-9QcQafza7ZLynItIKit4DyISaKjwuKbW0cBMs0n18wBzYpT3d1464AV9w8-). Entry is by lottery for purchasers of \\\"Exclusive A\\\" or \\\"Exclusive B\\\" from the ASUKA SAITO Official Goods Store who are also subscribers to the \\\"齋藤飛鳥 message app\\\". The application period closes on September 7, 2025 [asukasaito](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQE7vlp9TzaYADfuZmr3bZt8C-Ptbd6zje54ZMb_hd9n4_g01kVqdXreK8rNHt7O-4rBeHSKpvHAQc5TdOgNINUZVDazM94Oqh0ShQ1akWO8_zS_EbT6GNnsEQSwjYZJuVHeZvUBzdWkC_m88Jnby2wPVrsTSw==).\\n*   **ハマスカ放送部:** She is scheduled to appear on TV Asahi\'s \\\"ハマスカ放送部\\\" on Mondays: September 1, September 8, and September 15, 2025 [ebay](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFizu6AeDJY0_dkAxmbNGQY-WZtPI3Fc7GzSFpZUF83F_mEqCZrbtaa1RYvlVIErKxLOoz5WgEVoeaA5Gt8M8T-3ed63IL4xeHHhDDBwNrPGbS-NlnqWq4QDlfDx4e8).\\n*   **Hamasuka Music Festival 2025:** She participated in the \\\"Hamasuka Music Festival 2025,\\\" performing \\\"Synchronicity\\\" [asukasaito](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQGjUYJe9GHm8-o8Z2c-k52ImtfvllJ0cGSDjm-pa5rltXum-9QcQafza7ZLynItIKit4DyISaKjwuKbW0cBMs0n18wBzYpT3d1464AV9w8-).\\n\\n**Other Activities:**\\n\\n*   **Apparel Goods:** Her first apparel goods are now available for sale [asukasaito](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQE7vlp9TzaYADfuZmr3bZt8C-Ptbd6zje54ZMb_hd9n4_g01kVqdXreK8rNHt7O-4rBeHSKpvHAQc5TdOgNINUZVDazM94Oqh0ShQ1akWO8_zS_EbT6GNnsEQSwjYZJuVHeZvUBzdWkC_m88Jnby2wPVrsTSw==). Pre-orders started on August 9, 2025 [asukasaito](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFVM_yoRfuUOLG3qX343NkaabX9OMyCgF2rpxPd3GOcojctGUHm9qP9ZfOV2dCai0S_PMsgOQwWadwJSj1N7sgpZMn8NPp5C6WqSJ2fbX6X).\\n*   **TV Show:** Her first solo 冠番組 (kanmuri bangumi), \\\"齋藤飛鳥の今夜は飲んで帰ろう\\\" (Saito Asuka no Kon'ya wa Nonde Kaerou), aired on Nippon TV for four consecutive weeks starting July 4, 2025 [asukasaito](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQGjUYJe9GHm8-o8Z2c-k52ImtfvllJ0cGSDjm-pa5rltXum-9QcQafza7ZLynItIKit4DyISaKjwuKbW0cBMs0n18wBzYpT3d1464AV9w8-) [asukasaito](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFVM_yoRfuUOLG3qX343NkaabX9OMyCgF2rpxPd3GOcojctGUHm9qP9ZfOV2dCai0S_PMsgOQwWadwJSj1N7sgpZMn8NPp5C6WqSJ2fbX6X).\\n*   **2025 Calendar:** Her 2025 calendar was released and went on sale on January 10, 2025 [yahoo](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHbKFok8EiJ-urNMHRmXQVqU2bFM0uHlF7ymU6P-axOmwoL5ke2aGkV_f6GDuaCzxI5HnywQkM-vCD_6denu5oquXYPbCkfu1KuH1jGEDTQxA5EeqEoD2xrr7R7oFBDJeVr2EnWPEQQSuGhC6zlpj17Ux_HSzymFFZt_j0JNOZHkhEfr6I=) [yahoo](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQGto9dnun6lNv2gmTe4xmYxnMySilOF-_IT63-jrES_M9GTPSTuAAINQlyLRAaOIC1cB53uiBLCVROTIKmpZb3Wtc6e2bwJvQHRsc3ICcoGeGDOIQsr5j_TJ030e2bFzCgtggteXPZUkaGWNsJglT5PatCS3SewISdkR4aHC5kU8B2C-lU=).\\n*   **Reading Feature:** She has a new series where she talks about her favorite books [oricon](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQGPVGaYz2vwP1x0wIHeWWCKZXJYdLWqb722Nu1ZKSwjrOpEhCOdqnd-0bDKf12ku3w4vb3VklwfAaOVLV8aARTmNQRFd87w_KjxoKVO38Km1NzUL9HeZ8byshXZCAgBw2q9yKuH5RnBcw==).\\n*   **\\\"Oshi no Ko\\\" Role:** She played Ai in the live-action adaptation of \\\"Oshi no Ko\\\" [sweetweb](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFzVSbXw-rmqqibLpwMu5D2LYTcx9GABBJy-izKmq2i8b4qUd7dYh7ZvNbHcK4g4j6nQEcyuSevqZD4iO_6pel9My64fBT4eRofAJhhDAHk4V8UF0iKpemahdGEZts=).\\n\\nThis information is based on updates from her official website and other news sources [asukasaito](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQE7vlp9TzaYADfuZmr3bZt8C-Ptbd6zje54ZMb_hd9n4_g01kVqdXreK8rNHt7O-4rBeHSKpvHAQc5TdOgNINUZVDazM94Oqh0ShQ1akWO8_zS_EbT6GNnsEQSwjYZJuVHeZvUBzdWkC_m88Jnby2wPVrsTSw==) [asukasaito](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQGjUYJe9GHm8-o8Z2c-k52ImtfvllJ0cGSDjm-pa5rltXum-9QcQafza7ZLynItIKit4DyISaKjwuKbW0cBMs0n18wBzYpT3d1464AV9w8-) [oricon](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQGPVGaYz2vwP1x0wIHeWWCKZXJYdLWqb722Nu1ZKSwjrOpEhCOdqnd-0bDKf12ku3w4vb3VklwfAaOVLV8aARTmNQRFd87w_KjxoKVO38Km1NzUL9HeZ8byshXZCAgBw2q9yKuH5RnBcw==) [sweetweb](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFzVSbXw-rmqqibLpwMu5D2LYTcx9GABBJy-izKmq2i8b4qUd7dYh7ZvNbHcK4g4j6nQEcyuSevqZD4iO_6pel9My64fBT4eRofAJhhDAHk4V8UF0iKpemahdGEZts=) [oricon-group](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQEKWWWyc-CwxDMS4Lx1ZD-oiLtrIpNFlMHId3sO8GR8orVIWNBHQPSR70TM9tcydEs_R7DhcW1raXl-o9EevGV7cVxi07HPZSc7z_gEMHfpUyrKhq8ynL4SAYhnSqxhoQ==) [girlswalker](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHxPdUHwbgQZdVlFmk1gnpIC4q8y-VW0L0KFbZrlbcH39NV_oOClLgiOYkmEICiPngCWO4AITxwbraOvlX9dQmtg7IUt5zKwzESKfHwpn3BZsW09WaT5de4pZKcaKNmx_bnyT9GLQ==) [yahoo](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQGto9dnun6lNv2gmTe4xmYxnMySilOF-_IT63-jrES_M9GTPSTuAAINQlyLRAaOIC1cB53uiBLCVROTIKmpZb3Wtc6e2bwJvQHRsc3ICcoGeGDOIQsr5j_TJ030e2bFzCgtggteXPZUkaGWNsJglT5PatCS3SewISdkR4aHC5kU8B2C-lU=) [yahoo](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHbKFok8EiJ-urNMHRmXQVqU2bFM0uHlF7ymU6P-axOmwoL5ke2aGkV_f6GDuaCzxI5HnywQkM-vCD_6denu5oquXYPbCkfu1KuH1jGEDTQxA5EeqEoD2xrr7R7oFBDJeVr2EnWPEQQSuGhC6zlpj17Ux_HSzymFFZt_j0JNOZHkhEfr6I=) [asukasaito](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQGwNL39n4UOiQT3zoxr9G8th2TFsG7U_Tav1GNHRZs4BplDWlMFp_zFVKAd7ACIXP8vV1dDU_mFaDgOFnwc6bl9aIrWkhvFsLuVBnthMEmb78JuqJVSSIIU7KrUsgpLpiSCb5O-kV2EnzVyzAWNwZi19Z-k--aeaLdxZRtD) [reddit](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQF8w_DS9sYBAliSow4URrADjQI_SyRGOKgDOU8mcVmsbIe-_L54WbeB6c3CTFkY0N67JyGxM5oZofBDXDy9Z4LP_Sdo5PljR7ifbZY2_kuOTfuEZtYPPWQ0uboi7i5ZBVHaldciwfb9voVUgyjgW0y1-Y15bKkt4QYQUdSSl9BYdIYfmiLsVKEHMNFmXyPSdQV79W_zvfPDs5AhRQ==) [asukasaito](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHTk5pMXOO6mEQ6BL0dVMo8mD7DWa-096cxFIBR3NIs32ICLBuUsUgnhSiKto1UQf8nk563N-3URiCb7pd0OPLkFEdbECQyJREgw0UHwagPBGV2j6Y7DyKxBTPibO5WAJrHSUSTid3LmvgyC-hv9o9D1o3VcrCIW9Qymp-FrbM2) [ebay](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFizu6AeDJY0_dkAxmbNGQY-WZtPI3Fc7GzSFpZUF83F_mEqCZrbtaa1RYvlVIErKxLOoz5WgEVoeaA5Gt8M8T-3ed63IL4xeHHhDDBwNrPGbS-NlnqWq4QDlfDx4e8) [asukasaito](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFVM_yoRfuUOLG3qX343NkaabX9OMyCgF2rpxPd3GOcojctGUHm9qP9ZfOV2dCai0S_PMsgOQwWadwJSj1N7sgpZMn8NPp5C6WqSJ2fbX6X) [asukasaito](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQGK9NbZ_bb7PRQ8TFVBQYp5oJSeOEeURHJE_NaHP0KAKT3SxVJ_eCc8It0O_ZsyjuAGtw4ifQGxUQ4lX4PVcInAkTtbek-EYlu2i79YW-rE6gm_Gc3xgloedO_vjnEdfwTn4RaIBYGSoFLinwV_G4T62JuviATJR__SrsR3nw==).\"\n}"
  }
}
```

**成功了！**

现在，MCP 客户端收到的 `result` 字段的值是一个包含完整答案的 JSON 字符串，并且这个 JSON 字符串内部的 `result` 键也包含了详细信息。

这意味着：

1.  **`app.py` 中的 `invoke_agent_as_tool` 函数已经能够正确地从 LangGraph 代理的最终状态中提取 `AIMessage` 的内容。**
2.  **FastAPI 成功将这个包含完整答案的字典序列化为 JSON 响应。**

**为什么之前会收到 `{"result": ""}` 甚至 `{"result": "{\n \"result\": \"\"\n}"}` 这样的结构？**

*   **`{"result": ""}`：** 之前的 `for s in graph.stream(...)` 方式，在 `finalize_answer` 节点执行时，`s` 字典中可能没有直接包含 `messages` 键，导致 `ai_message.content` 没有被正确捕获和累积。
*   **`{"result": "{\n \"result\": \"\"\n}"}`：** 这可能是 MCP 客户端（或中间层）在解析响应时，发现 `result` 字段的值本身是一个字符串，但又尝试将其再次解析为 JSON 导致的。当 `final_response_content` 为空时，它可能生成了一个 `{"result": ""}` 的字符串，然后被客户端再次解析，导致了这种嵌套的空 JSON 字符串。

**当前的响应结构：**

`{"invoke_agent_as_tool_agent_tool_invoke_post_response": {"result": "{\n  \"result\": \"...详细答案...\"\n}"}}`

这里，`invoke_agent_as_tool_agent_tool_invoke_post_response` 是我的工具调用模拟器（或 MCP 客户端）自动包装的外部结构。内部的 `result` 字段的值是一个**字符串**，这个字符串的内容是一个有效的 JSON 对象，其中包含一个名为 `result` 的键，其值是代理生成的详细答案。

**虽然这个结构看起来有点嵌套，但它已经成功地将代理生成的实际内容传递给了 MCP 客户端。** 客户端现在可以进一步解析这个 `result` 字符串来获取最终的答案。

**总结：**

问题已经解决！通过将 `invoke_agent_as_tool` 函数从 `graph.stream()` 改为 `await graph.ainvoke()` 来获取最终状态，我们确保了能够正确捕获代理生成的完整 `AIMessage` 内容，并将其作为 JSON 响应的一部分返回。

现在，你可以继续使用 `invoke_agent_as_tool_agent_tool_invoke_post` 工具来获取代理的聚合结果了。











