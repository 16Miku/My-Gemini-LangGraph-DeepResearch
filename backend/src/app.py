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
# !!! 修复点1：添加 AIMessage 导入 !!!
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
    print("\n--- API /agent received request ---")
    print(f"Request Input: {body.input}")
    print(f"Request Config: {body.config}")
    print(f"Request Session ID: {body.session_id}")
    # --- 调试日志结束 ---

    # 1. 准备 LangGraph 运行所需的配置。
    # config 对象可以包含可配置的参数（如模型名称、循环次数）和会话 ID。
    run_config = RunnableConfig(
        configurable={"session_id": body.session_id, **body.config}
    )
    print(f"RunnableConfig prepared: {run_config}") # 调试日志

    # 2. 准备初始状态。
    # 用户的输入被封装成 HumanMessage 列表，作为代理的初始消息。
    initial_state = {"messages": [HumanMessage(content=body.input)]}
    print(f"Initial state prepared: {initial_state}") # 调试日志

    # 3. 定义一个异步生成器函数，用于流式处理代理的输出。
    async def stream_agent_response():
        print("\n--- Entering stream_agent_response generator ---") # 调试日志
        try: # 添加 try-except 块来捕获可能的异常
            # 注意：这里移除了 'async for'，改为普通的 'for' 循环
            # 因为 graph.stream() 在当前版本可能返回的是同步生成器
            print("--- Calling graph.stream() ---") # 调试日志
            for s in graph.stream(initial_state, run_config):
                # print(f"--- Received stream chunk: {s.keys()} ---") # 调试日志，打印收到的chunk的键 (如果需要更详细，可以启用)
                if "messages" in s:
                    # 如果有，取出最新的 AI 消息。
                    # s["messages"][-1] 表示列表中的最后一个元素。
                    ai_message = s["messages"][-1]
                    # 如果这条消息是 AIMessage 类型，并且包含内容，则将其内容作为流的一部分发送。
                    if isinstance(ai_message, AIMessage) and ai_message.content:
                        # yield 返回数据，但不终止函数，以便继续生成后续数据。
                        yield ai_message.content
            print("--- graph.stream() finished ---") # 调试日志
        except Exception as e:
            print(f"!!! ERROR in stream_agent_response: {e}") # 调试日志，打印异常
            # 可以在这里 yield 一个错误消息给客户端，但 curl 可能不会显示
            yield f"Error: {e}"
        print("--- Exiting stream_agent_response generator ---\n") # 调试日志

    # 4. 返回 StreamingResponse。
    # media_type="text/event-stream" 表示使用 Server-Sent Events (SSE) 协议，
    # 允许服务器持续向客户端推送数据。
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
        # !!! 修复点：使用 await graph.ainvoke() 来运行代理并获取最终状态 !!!
        # ainvoke 是异步版本的 invoke，适用于异步 FastAPI 端点
        final_state = await graph.ainvoke(initial_state, run_config)
        print(f"--- Agent execution finished, final state received (Tool Invoke) ---")
        
        # 调试：打印最终状态中的所有消息，以确保内容存在
        # print(f"DEBUG_FINAL_STATE_MESSAGES: {final_state.get('messages')}")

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
    return {"result": final_response_content}




"""
如果您在创建并挂载 MCP 服务器后添加端点，它们将不会自动注册为工具。您需要执行以下操作之一：
1、将 MCP 创建移动到所有端点定义之后
2、添加新端点后调用mcp.setup_server()以重新注册所有工具
"""
# But if you re-run the setup, the new endpoints will now be exposed.
mcp.setup_server()



