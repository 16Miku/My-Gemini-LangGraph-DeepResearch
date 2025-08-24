# state.py
from __future__ import annotations # 导入 futures 模块的 annotations，用于支持更现代的类型提示语法。

from dataclasses import dataclass, field # 导入 dataclass 和 field，用于创建简单的数据类。
from typing import TypedDict # 导入 TypedDict，用于创建具有固定键和类型的字典类型。

from langgraph.graph import add_messages # 从 langgraph.graph 导入 add_messages，这是 LangGraph 提供的一个特殊函数，
                                        # 用于处理消息列表的更新，确保消息是追加而不是覆盖。
from typing_extensions import Annotated # 导入 Annotated，允许为类型提示添加额外的元数据，LangGraph 会利用这些元数据。

import operator # 导入 operator 模块，这里主要使用 operator.add 来指定列表的合并行为。


class OverallState(TypedDict):
    """
    OverallState 定义了整个智能代理在执行过程中共享的全局状态。
    它是一个 TypedDict，意味着它是一个字典，但其键和对应的值都有明确的类型定义。
    这个状态对象会在 LangGraph 图的各个节点之间传递，并被修改和更新。
    """
    # 'messages': 存储对话历史。
    # Annotated[list, add_messages] 表示 'messages' 是一个列表。
    # 当更新 'messages' 字段时，LangGraph 会调用 add_messages 的逻辑，
    # 将新的消息追加到现有列表中，而不是替换整个列表。
    messages: Annotated[list, add_messages]

    # 'search_query': 存储所有已生成的搜索查询。
    # Annotated[list, operator.add] 表示 'search_query' 也是一个列表。
    # 当更新它时，LangGraph 会使用 operator.add (即列表拼接) 的逻辑，
    # 将新的查询列表追加到现有查询列表中。
    search_query: Annotated[list, operator.add]

    # 'web_research_result': 存储每次网页搜索后由 LLM 生成的摘要。
    # 同样使用 operator.add 进行列表拼接。
    web_research_result: Annotated[list, operator.add]

    # 'sources_gathered': 存储所有收集到的信息来源（例如，URL、标题等）。
    # 同样使用 operator.add 进行列表拼接。
    sources_gathered: Annotated[list, operator.add]

    # 'initial_search_query_count': 一个整数，表示在研究开始时应生成多少个初始搜索查询。
    initial_search_query_count: int

    # 'max_research_loops': 一个整数，表示代理可以进行的最大研究循环次数。
    # 用于防止无限循环，确保代理在达到一定深度后停止。
    max_research_loops: int

    # 'research_loop_count': 一个整数，记录当前已执行的研究循环次数。
    research_loop_count: int

    # 'reasoning_model': 一个字符串，存储当前用于推理（如反思或最终答案生成）的语言模型名称。
    reasoning_model: str


class ReflectionState(TypedDict):
    """
    ReflectionState 定义了“反思”节点（reflection node）的特定输出状态。
    这个状态是 'OverallState' 的一个子集，或者说是 'reflection' 节点主要关注和更新的部分。
    """
    # 'is_sufficient': 一个布尔值，表示当前收集到的信息是否足以回答用户问题。
    is_sufficient: bool

    # 'knowledge_gap': 一个字符串，描述当前信息存在的不足或需要澄清的地方。
    knowledge_gap: str

    # 'follow_up_queries': 一个字符串列表，包含为了填补知识空白而建议的后续搜索查询。
    # 同样使用 operator.add 进行列表拼接。
    follow_up_queries: Annotated[list, operator.add]

    # 'research_loop_count': 反思后更新的研究循环次数。
    research_loop_count: int

    # 'number_of_ran_queries': 已经执行过的搜索查询的总数。
    number_of_ran_queries: int


class Query(TypedDict):
    """
    Query 定义了单个搜索查询的结构，包括查询字符串本身和生成该查询的理由。
    """
    query: str      # 搜索查询字符串。
    rationale: str  # 生成此查询的理由。


class QueryGenerationState(TypedDict):
    """
    QueryGenerationState 定义了“查询生成”节点（generate_query node）的特定输出状态。
    """
    search_query: list[Query] # 一个 Query 对象的列表，表示生成的搜索查询及其理由。
                            # 注意这里是 list[Query]，而不是 List[str]，
                            # 这表明它期望一个更复杂的结构，但实际代码中可能简化为 List[str]。


class WebSearchState(TypedDict):
    """
    WebSearchState 定义了“网页搜索”节点（web_research node）的特定输入状态。
    每个并行的网页搜索任务都会接收一个这样的状态。
    """
    search_query: str # 本次网页搜索要使用的具体查询字符串。
    id: str           # 一个唯一的标识符，用于区分并行的搜索任务，尤其是在处理引用时会用到。


@dataclass(kw_only=True)
class SearchStateOutput:
    """
    SearchStateOutput 是一个数据类，目前在提供的项目中没有直接被 LangGraph 状态图使用，
    但它可能用于定义最终的、格式化的研究报告输出结构，或者作为未来扩展的预留。
    使用 @dataclass 装饰器可以自动生成 __init__、__repr__ 等方法，简化数据类的定义。
    'kw_only=True' 意味着所有的字段都必须以关键字参数的形式传递。
    """
    running_summary: str = field(default=None)  # 'running_summary' 字段，表示最终的研究报告。
                                                # 默认值为 None。



