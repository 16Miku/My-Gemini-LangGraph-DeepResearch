# tools_and_schemas.py
from typing import List  # 从 typing 模块导入 List 类型，用于表示列表。
from pydantic import BaseModel, Field  # 从 pydantic 模块导入 BaseModel 和 Field。
                                    # BaseModel 用于创建数据模型，Field 用于为模型字段添加额外信息。

class SearchQueryList(BaseModel):
    """
    SearchQueryList 是一个 Pydantic 数据模型。
    它定义了我们期望从语言模型（LLM）获得的搜索查询列表的结构。
    通过这种方式，我们可以确保 LLM 的输出是可预测和结构化的 JSON 格式。
    """
    query: List[str] = Field(
        description="A list of search queries to be used for web research."
        # 'query' 字段是一个字符串列表，代表要执行的多个搜索查询。
        # Field 的 'description' 参数提供了该字段的说明，有助于文档生成和理解。
    )
    rationale: str = Field(
        description="A brief explanation of why these queries are relevant to the research topic."
        # 'rationale' 字段是一个字符串，用于解释生成这些查询的原因或逻辑。
    )


class Reflection(BaseModel):
    """
    Reflection 是另一个 Pydantic 数据模型。
    它定义了我们期望从语言模型（LLM）获得的“反思”结果的结构。
    代理在完成一轮搜索后，会进行反思，判断是否需要更多信息，并可能生成后续查询。
    """
    is_sufficient: bool = Field(
        description="Whether the provided summaries are sufficient to answer the user's question."
        # 'is_sufficient' 字段是一个布尔值（True/False），表示当前收集到的信息是否足以回答用户问题。
    )
    knowledge_gap: str = Field(
        description="A description of what information is missing or needs clarification."
        # 'knowledge_gap' 字段是一个字符串，描述当前信息存在的不足或需要澄清的地方。
        # 如果 is_sufficient 为 True，这个字段可能为空字符串。
    )
    follow_up_queries: List[str] = Field(
        description="A list of follow-up queries to address the knowledge gap."
        # 'follow_up_queries' 字段是一个字符串列表，包含为了填补知识空白而建议的后续搜索查询。
        # 如果 is_sufficient 为 True，这个列表可能为空。
    )

