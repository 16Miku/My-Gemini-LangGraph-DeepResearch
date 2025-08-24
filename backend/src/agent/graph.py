# graph.py
import os # 导入 os 模块，用于访问环境变量。

# 从当前 agent 包导入之前定义的工具模式和状态类。
from agent.tools_and_schemas import SearchQueryList, Reflection
from dotenv import load_dotenv # 从 dotenv 模块导入 load_dotenv，用于从 .env 文件加载环境变量。
from langchain_core.messages import AIMessage # 从 langchain_core.messages 导入 AIMessage，表示 AI 的消息。
from langgraph.types import Send # 从 langgraph.types 导入 Send，用于在 LangGraph 中发送消息，实现并行或条件路由。
from langgraph.graph import StateGraph # 从 langgraph.graph 导入 StateGraph，这是构建状态图的核心类。
from langgraph.graph import START, END # 从 langgraph.graph 导入 START 和 END，表示图的起始和结束节点。
from langchain_core.runnables import RunnableConfig # 从 langchain_core.runnables 导入 RunnableConfig，用于传递运行时配置。
from google.genai import Client # 直接导入 Google GenAI 客户端，用于调用 Gemini API 并获取更详细的元数据，如 grounding_metadata。

# 从当前 agent 包导入之前定义的状态类。
from agent.state import (
    OverallState,        # 整个代理的全局状态。
    QueryGenerationState,# 查询生成节点的输出状态。
    ReflectionState,     # 反思节点的输出状态。
    WebSearchState,      # 网页搜索节点的输入状态。
)
from agent.configuration import Configuration # 从当前 agent 包导入配置类。
from agent.prompts import (
    get_current_date,        # 获取当前日期的辅助函数。
    query_writer_instructions,# 查询生成提示词模板。
    web_searcher_instructions,# 网页搜索提示词模板。
    reflection_instructions,  # 反思提示词模板。
    answer_instructions,      # 答案生成提示词模板。
)
from langchain_google_genai import ChatGoogleGenerativeAI # 导入 LangChain 对 Google Gemini 聊天的封装。
from agent.utils import (
    get_citations,           # 获取引用的辅助函数。
    get_research_topic,      # 获取研究主题的辅助函数。
    insert_citation_markers, # 插入引用标记的辅助函数。
    resolve_urls,            # 解析（缩短）URL 的辅助函数。
)

# --- 初始化和配置 ---
load_dotenv() # 加载 .env 文件中的环境变量，例如 GEMINI_API_KEY。

if os.getenv("GEMINI_API_KEY") is None:
    # 在程序启动时检查 GEMINI_API_KEY 是否已设置。如果未设置，则抛出错误并终止。
    # 这是为了确保后续对 Gemini API 的调用能够成功认证。
    raise ValueError("GEMINI_API_KEY is not set")

# 初始化 Google GenAI 客户端。
# 这个客户端直接用于调用 Gemini 模型，特别是当需要访问 LangChain 封装可能不直接暴露的底层特性时（如 grounding_metadata）。
genai_client = Client(api_key=os.getenv("GEMINI_API_KEY"))


# ==============================================================================
# ===                            图的节点定义 (Nodes)                          ===
# ==============================================================================
# 在 LangGraph 中，每个节点都是一个 Python 函数。
# 它接收当前状态 (state) 和运行时配置 (config) 作为输入，
# 执行特定的任务，并返回一个字典，用于更新全局状态。

def generate_query(state: OverallState, config: RunnableConfig) -> QueryGenerationState:
    """
    LangGraph 节点：根据用户的初始问题生成一系列优化的搜索查询。
    这个节点使用 Gemini 1.5 Flash 模型来创建这些查询。

    Args:
        state (OverallState): 当前的全局状态，其中包含用户的原始问题（在 messages 中）。
        config (RunnableConfig): 运行时配置，可以包含 LLM 提供商设置等。

    Returns:
        QueryGenerationState: 一个包含生成的搜索查询列表的字典，用于更新状态。
    """

    print("\n--- Entering generate_query node ---")
    print(f"Initial user message: {get_research_topic(state['messages'])}")



    # 从运行时配置中加载代理的配置参数（如模型名称、查询数量等）。
    configurable = Configuration.from_runnable_config(config)

    # 检查状态中是否已经指定了初始搜索查询的数量。
    # 如果没有，则使用配置文件中定义的默认值。
    if state.get("initial_search_query_count") is None:
        state["initial_search_query_count"] = configurable.number_of_initial_queries

    # 初始化 LangChain 的 ChatGoogleGenerativeAI 模型实例。
    # 使用配置中指定的查询生成模型。
    llm = ChatGoogleGenerativeAI(
        model=configurable.query_generator_model, # 使用配置中指定的模型。
        temperature=1.0, # 设置生成温度，较高的温度会使输出更具创造性，较低则更确定。
        max_retries=2,   # 设置 API 调用失败时的最大重试次数。
        api_key=os.getenv("GEMINI_API_KEY"), # 从环境变量获取 API 密钥。
    )
    # 使用 .with_structured_output() 方法，强制 LLM 的输出符合 SearchQueryList Pydantic 模型定义的结构。
    # 这对于确保 LLM 输出的可靠性和可解析性至关重要。
    structured_llm = llm.with_structured_output(SearchQueryList)

    # 格式化提示词。将当前日期、研究主题和要生成的查询数量填充到 `query_writer_instructions` 模板中。
    current_date = get_current_date()
    formatted_prompt = query_writer_instructions.format(
        current_date=current_date,
        research_topic=get_research_topic(state["messages"]), # 从状态消息中提取研究主题。
        number_queries=state["initial_search_query_count"],
    )
    
    # 调用结构化 LLM 生成搜索查询。
    result = structured_llm.invoke(formatted_prompt)


    print(f"Generated queries: {result.query}")
    print("--- Exiting generate_query node ---\n")
    
    # 返回一个字典，其键 'search_query' 的值是 LLM 生成的查询列表。
    # LangGraph 会将这个字典合并到全局状态中。
    return {"search_query": result.query}


def continue_to_web_research(state: QueryGenerationState):
    """
    LangGraph 节点：这是一个特殊的条件路由函数，用于将生成的搜索查询分发到多个并行的网页搜索任务。
    它不执行实际的业务逻辑，而是根据 `generate_query` 的输出，决定下一步的流程走向。
    """


    print("\n--- Entering continue_to_web_research node ---")
    print(f"Queries to dispatch: {state['search_query']}")
    print("--- Exiting continue_to_web_research node ---\n")


    # 遍历 `state["search_query"]` 中的每一个查询。
    # 对于每个查询，生成一个 `Send` 指令。
    # `Send` 指令会告诉 LangGraph 将特定的数据发送到指定的节点。
    # 这里，我们将每个搜索查询及其一个唯一的 ID 发送到 "web_research" 节点。
    # 这样，所有搜索查询都可以并行执行。
    return [
        Send("web_research", {"search_query": search_query, "id": int(idx)})
        for idx, search_query in enumerate(state["search_query"])
    ]


def web_research(state: WebSearchState, config: RunnableConfig) -> OverallState:
    """
    LangGraph 节点：使用 Google Search API 工具执行网页搜索，并结合 Gemini 模型对搜索结果进行总结。
    这个节点会接收 `continue_to_web_research` 分发过来的单个搜索查询，并并行执行。

    Args:
        state (WebSearchState): 当前的局部状态，包含要执行的搜索查询和任务 ID。
        config (RunnableConfig): 运行时配置，可以包含搜索 API 设置等。

    Returns:
        OverallState: 一个包含搜索结果摘要、收集到的来源和更新后的研究循环计数器的字典。
    """


    print(f"\n--- Entering web_research node for query ID: {state['id']} ---")
    print(f"Researching query: {state['search_query']}")


    configurable = Configuration.from_runnable_config(config)
    # 格式化提示词，将当前日期和具体的搜索主题填充到 `web_searcher_instructions` 模板中。
    formatted_prompt = web_searcher_instructions.format(
        current_date=get_current_date(),
        research_topic=state["search_query"], # 这里的 research_topic 是当前这个并行任务的搜索查询。
    )


    print(f"Prompt for web search LLM: {formatted_prompt[:200]}...") # 打印部分提示词

    # 在调用 Gemini API 之前
    print("--- Calling genai_client.models.generate_content ---")


    # 直接使用 `google.genai.Client` 调用 Gemini 模型。
    # 这样做是为了能够访问模型响应中包含的 `grounding_metadata`（溯源元数据），
    # 这些元数据对于提取引用信息至关重要，而 LangChain 的高层封装可能不会完全暴露这些。
    response = genai_client.models.generate_content(
        model=configurable.query_generator_model, # 使用配置中指定的模型。
        contents=formatted_prompt, # 传递格式化后的提示词。
        config={
            "tools": [{"google_search": {}}], # 关键：告诉模型它可以使用 'google_search' 工具。
                                            # 模型会根据提示词和自身能力决定是否调用此工具。
            "temperature": 0, # 温度设为 0，以获得更确定和事实性的搜索摘要。
        },
    )


    # 在调用 Gemini API 之后
    print("--- Finished genai_client.models.generate_content ---")
    print(f"Gemini response text (first 200 chars): {response.text[:200]}...")

    
    # --- 处理搜索结果和引用 ---
    # 1. 解析并缩短 URL：将 Google 搜索结果中可能很长的原始 URL 映射到简短的内部 ID URL。
    resolved_urls = resolve_urls(
        response.candidates[0].grounding_metadata.grounding_chunks, state["id"]
    )
    # 2. 提取引用：从 Gemini 模型的响应中提取出所有引用信息（文本位置、对应来源）。
    citations = get_citations(response, resolved_urls)
    # 3. 插入引用标记：将 Markdown 格式的引用标记插入到 LLM 生成的文本摘要中。
    modified_text = insert_citation_markers(response.text, citations)
    # 4. 收集所有来源：将所有用于引用的原始来源信息（包括标题、短 URL 和原始 URL）收集起来。
    sources_gathered = [item for citation in citations for item in citation["segments"]]


    print(f"Sources gathered count: {len(sources_gathered)}")
    print(f"Web research result (first 200 chars): {modified_text[:200]}...")
    print(f"--- Exiting web_research node for query ID: {state['id']} ---\n")


    # 返回一个字典，用于更新全局状态。
    # 注意：这里的 `search_query` 和 `web_research_result` 被包装成列表，
    # 并与 `operator.add` 结合使用，意味着它们会被追加到全局状态中。
    return {
        "sources_gathered": sources_gathered,
        "search_query": [state["search_query"]], # 将本次搜索的查询词添加到全局查询列表中。
        "web_research_result": [modified_text], # 将本次搜索结果的摘要添加到全局结果列表中。
    }


def reflection(state: OverallState, config: RunnableConfig) -> ReflectionState:
    """
    LangGraph 节点：分析当前的搜索结果摘要，识别知识空白，并决定是否需要生成后续的搜索查询。
    这个节点在所有并行的 `web_research` 任务完成后被调用。LangGraph 会自动合并并行任务的结果。

    Args:
        state (OverallState): 当前的全局状态，其中包含所有已收集的搜索结果摘要。
        config (RunnableConfig): 运行时配置。

    Returns:
        ReflectionState: 一个包含反思结果（是否充足、知识空白、后续查询）的字典。
    """


    print("\n--- Entering reflection node ---")
    print(f"Current research loop count: {state.get('research_loop_count', 0) + 1}")
    print(f"Summaries to reflect on: {len(state['web_research_result'])} summaries")


    configurable = Configuration.from_runnable_config(config)
    # 递增研究循环计数器。如果状态中没有这个字段，则初始化为 0 再加 1。
    state["research_loop_count"] = state.get("research_loop_count", 0) + 1
    
    # 获取用于反思的语言模型名称。如果状态中没有指定，则使用配置中的默认值。
    reasoning_model = state.get("reasoning_model", configurable.reflection_model)

    # 格式化提示词，将当前日期、研究主题和所有已收集的摘要填充到 `reflection_instructions` 模板中。
    current_date = get_current_date()
    formatted_prompt = reflection_instructions.format(
        current_date=current_date,
        research_topic=get_research_topic(state["messages"]),
        summaries="\n\n---\n\n".join(state["web_research_result"]), # 将所有摘要用分隔符连接起来。
    )
    
    # 初始化用于反思的 LLM 实例。
    llm = ChatGoogleGenerativeAI(
        model=reasoning_model,
        temperature=1.0,
        max_retries=2,
        api_key=os.getenv("GEMINI_API_KEY"),
    )
    # 强制 LLM 的输出符合 Reflection Pydantic 模型定义的结构。
    result = llm.with_structured_output(Reflection).invoke(formatted_prompt)


    print(f"Reflection result: is_sufficient={result.is_sufficient}, knowledge_gap='{result.knowledge_gap}', follow_up_queries={result.follow_up_queries}")
    print("--- Exiting reflection node ---\n")



    # 返回反思结果，用于更新全局状态。
    return {
        "is_sufficient": result.is_sufficient,
        "knowledge_gap": result.knowledge_gap,
        "follow_up_queries": result.follow_up_queries,
        "research_loop_count": state["research_loop_count"], # 更新后的循环计数。
        "number_of_ran_queries": len(state["search_query"]), # 当前已运行的查询总数。
    }


def evaluate_research(
    state: ReflectionState,
    config: RunnableConfig,
) -> OverallState:
    """
    LangGraph 路由函数：根据反思节点的结果，决定下一步是继续进行网页研究，还是结束研究并生成最终答案。
    这是控制研究循环的关键逻辑。

    Args:
        state (ReflectionState): 当前的局部状态，包含反思节点的结果。
        config (RunnableConfig): 运行时配置。

    Returns:
        str 或 List[Send]: 如果继续研究，返回一系列 Send 指令；如果结束，返回 "finalize_answer" 字符串。
    """


    print("\n--- Entering evaluate_research node ---")
    print(f"Is sufficient: {state['is_sufficient']}, current loop: {state['research_loop_count']}")



    configurable = Configuration.from_runnable_config(config)
    # 获取最大研究循环次数。如果状态中没有，则使用配置中的默认值。
    max_research_loops = (
        state.get("max_research_loops")
        if state.get("max_research_loops") is not None
        else configurable.max_research_loops
    )


    next_step = "finalize_answer" if state["is_sufficient"] or state["research_loop_count"] >= max_research_loops else "web_research (follow-up)"
    print(f"Next step: {next_step}")
    print("--- Exiting evaluate_research node ---\n")
    
    # 决策逻辑：
    # 如果 LLM 认为信息已充足 (is_sufficient 为 True)，
    # 或者已达到预设的最大研究循环次数，
    if state["is_sufficient"] or state["research_loop_count"] >= max_research_loops:
        # 则结束研究，流程跳转到 "finalize_answer" 节点。
        return "finalize_answer"
    else:
        # 否则，表示信息不足，需要继续研究。
        # 为反思节点生成的每一个后续查询 (follow_up_queries) 创建一个 `Send` 指令，
        # 将它们并行地发送回 "web_research" 节点，开始新一轮的搜索。
        return [
            Send(
                "web_research",
                {
                    "search_query": follow_up_query,
                    # 为后续查询生成新的唯一 ID，以区分不同的搜索任务。
                    "id": state["number_of_ran_queries"] + int(idx),
                },
            )
            for idx, follow_up_query in enumerate(state["follow_up_queries"])
        ]


def finalize_answer(state: OverallState, config: RunnableConfig):
    """
    LangGraph 节点：在研究完成后，根据所有收集到的信息和摘要，生成最终的高质量答案。
    这个节点还会对引用进行后处理，将短 URL 替换回原始的长 URL。

    Args:
        state (OverallState): 当前的全局状态，包含所有已收集的摘要和来源。
        config (RunnableConfig): 运行时配置。

    Returns:
        Dict: 一个包含最终答案消息和去重后的来源列表的字典。
    """


    print("\n--- Entering finalize_answer node ---")
    print(f"Finalizing answer with {len(state['web_research_result'])} summaries.")


    configurable = Configuration.from_runnable_config(config)
    # 获取用于生成最终答案的语言模型名称。如果状态中没有，则使用配置中的默认值。
    reasoning_model = state.get("reasoning_model") or configurable.answer_model

    # 格式化提示词，将当前日期、研究主题和所有摘要填充到 `answer_instructions` 模板中。
    current_date = get_current_date()
    formatted_prompt = answer_instructions.format(
        current_date=current_date,
        research_topic=get_research_topic(state["messages"]),
        summaries="\n---\n\n".join(state["web_research_result"]), # 将所有摘要用分隔符连接起来。
    )

    # 初始化用于生成答案的 LLM 实例。
    llm = ChatGoogleGenerativeAI(
        model=reasoning_model,
        temperature=0, # 温度设为 0，以获得更准确和事实性的答案。
        max_retries=2,
        api_key=os.getenv("GEMINI_API_KEY"),
    )
    # 调用 LLM 生成最终答案。
    result = llm.invoke(formatted_prompt)

    # --- 后处理引用 ---
    unique_sources = []
    # 遍历所有收集到的来源信息。
    for source in state["sources_gathered"]:
        # 检查当前短 URL 是否出现在 LLM 生成的答案内容中。
        if source["short_url"] in result.content:
            # 如果出现，则将答案内容中的短 URL 替换回原始的长 URL。
            result.content = result.content.replace(
                source["short_url"], source["value"]
            )
            unique_sources.append(source) # 将实际用到的来源添加到 unique_sources 列表中。


    # print(f"Final answer generated (first 200 chars): {result.content[:200]}...")

    print(f"Final answer generated (first 200 chars): {result.content}...")
    print(f"Unique sources used: {len(unique_sources)}")
    print("--- Exiting finalize_answer node ---\n")



    # 返回一个字典，包含最终的 AI 消息（答案）和去重后的、实际使用的来源列表。
    return {
        "messages": [AIMessage(content=result.content)],
        "sources_gathered": unique_sources,
    }


# ==============================================================================
# ===                            图的构建 (Graph Building)                       ===
# ==============================================================================

# 1. 创建一个 LangGraph 状态图构建器实例。
#    指定 `OverallState` 作为图的全局状态类型，这意味着图中的所有节点都将操作这个类型的状态对象。
builder = StateGraph(OverallState, config_schema=Configuration) # 也指定了配置模式为 Configuration

# 2. 添加所有定义好的节点到图中。
#    每个节点都需要一个唯一的名称（字符串）和对应的 Python 函数。
builder.add_node("generate_query", generate_query)
builder.add_node("web_research", web_research)
builder.add_node("reflection", reflection)
builder.add_node("finalize_answer", finalize_answer)

# 3. 定义图的边（Edges），它们决定了节点之间的流程顺序。

# 设置图的入口点 (Entrypoint)：
# 流程从 `START` 伪节点开始，直接进入 "generate_query" 节点。
builder.add_edge(START, "generate_query")

# 添加条件边 (Conditional Edge)：
# 从 "generate_query" 节点出来后，调用 `continue_to_web_research` 函数。
# 这个函数会返回一个或多个 `Send` 指令，将流程导向 "web_research" 节点。
# `["web_research"]` 表示可能的下一个节点是 "web_research"。
builder.add_conditional_edges(
    "generate_query", continue_to_web_research, ["web_research"]
)

# 添加普通边 (Normal Edge)：
# 当所有并行执行的 "web_research" 节点完成后，它们的输出会被 LangGraph 自动合并，
# 然后流程会进入 "reflection" 节点。
builder.add_edge("web_research", "reflection")

# 添加条件边 (Conditional Edge)：
# 从 "reflection" 节点出来后，调用 `evaluate_research` 函数。
# 这个函数会根据反思结果返回一个字符串，指定下一个节点是 "web_research"（继续研究）
# 还是 "finalize_answer"（结束研究）。
builder.add_conditional_edges(
    "reflection", evaluate_research, ["web_research", "finalize_answer"]
)

# 添加普通边 (Normal Edge)：
# 当 "finalize_answer" 节点完成后，流程会到达 `END` 伪节点，表示整个图的执行结束。
builder.add_edge("finalize_answer", END)

# 4. 编译图。
# `builder.compile()` 方法将所有节点和边组合成一个可执行的 LangChain Runnable 对象。
# `name="pro-search-agent"` 为这个编译后的图指定一个名称。
graph = builder.compile(name="pro-search-agent")

