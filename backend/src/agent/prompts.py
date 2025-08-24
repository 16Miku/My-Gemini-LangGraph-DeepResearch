

# prompts.py
from datetime import datetime # 导入 datetime 模块，用于获取和格式化当前日期。


# 定义一个辅助函数，用于获取当前日期。
def get_current_date():
    """
    获取当前日期并以 "月份名称 日, 年" 的格式返回。
    例如："July 26, 2024"。
    这个日期会作为上下文信息嵌入到提示词中，帮助 LLM 获取最新信息。
    """
    return datetime.now().strftime("%B %d, %Y")


# --- 提示词模板定义 ---

# query_writer_instructions: 用于指导 LLM 生成初始搜索查询的提示词。
# 这是一个多行字符串，使用三引号（"""..."""）定义。
query_writer_instructions = """Your goal is to generate sophisticated and diverse web search queries. These queries are intended for an advanced automated web research tool capable of analyzing complex results, following links, and synthesizing information.

Instructions:
- Always prefer a single search query, only add another query if the original question requests multiple aspects or elements and one query is not enough.
- Don't produce more than {number_queries} queries.
- Each query should focus on one specific aspect of the original question.
- Queries should be diverse, if the topic is broad, generate more than 1 query.
- Don't generate multiple similar queries, 1 is enough.
- Query should ensure that the most current information is gathered. The current date is {current_date}.

Format:
- Format your response as a JSON object with ALL two of these exact keys:
    - "rationale": Brief explanation of why these queries are relevant
    - "query": A list of search queries

Example:

Topic: What revenue grew more last year apple stock or the number of people buying an iphone
```json
{{
    "rationale": "To answer this comparative growth question accurately, we need specific data points on Apple's stock performance and iPhone sales metrics. These queries target the precise financial information needed: company revenue trends, product-specific unit sales figures, and stock price movement over the same fiscal period for direct comparison.",
    "query": ["Apple total revenue growth fiscal year 2024", "iPhone unit sales growth fiscal year 2024", "Apple stock price growth fiscal year 2024"],
}}
```

Context: {research_topic}"""
# 解释：
# - {number_queries}, {current_date}, {research_topic} 是占位符，在代码运行时会被实际数据填充。
# - 'Format' 部分明确指示 LLM 必须以 JSON 格式输出，并且指定了键名。这与 `tools_and_schemas.py` 中的 `SearchQueryList` 模型相对应。
# - 'Example' 提供了具体的 JSON 输出示例，进一步指导 LLM。


# web_searcher_instructions: 用于指导 LLM 进行网络搜索并总结结果的提示词。
web_searcher_instructions = """Conduct targeted Google Searches to gather the most recent, credible information on "{research_topic}" and synthesize it into a verifiable text artifact.

Instructions:
- Query should ensure that the most current information is gathered. The current date is {current_date}.
- Conduct multiple, diverse searches to gather comprehensive information.
- Consolidate key findings while meticulously tracking the source(s) for each specific piece of information.
- The output should be a well-written summary or report based on your search findings.
- Only include the information found in the search results, don't make up any information.

Research Topic:
{research_topic}
"""
# 解释：
# - 这个提示词指示 LLM 利用其内置的搜索工具（由 `graph.py` 中的 `tools` 参数启用）进行搜索。
# - 强调要生成可验证的文本，并只包含搜索结果中的信息，避免编造。


# reflection_instructions: 用于指导 LLM 反思当前研究结果，判断是否足够，并生成后续查询。
reflection_instructions = """You are an expert research assistant analyzing summaries about "{research_topic}".

Instructions:
- Identify knowledge gaps or areas that need deeper exploration and generate a follow-up query. (1 or multiple).
- If provided summaries are sufficient to answer the user's question, don't generate a follow-up query.
- If there is a knowledge gap, generate a follow-up query that would help expand your understanding.
- Focus on technical details, implementation specifics, or emerging trends that weren't fully covered.

Requirements:
- Ensure the follow-up query is self-contained and includes necessary context for web search.

Output Format:
- Format your response as a JSON object with these exact keys:
    - "is_sufficient": true or false
    - "knowledge_gap": Describe what information is missing or needs clarification
    - "follow_up_queries": Write a specific question to address this gap

Example:
```json
{{
    "is_sufficient": true, // or false
    "knowledge_gap": "The summary lacks information about performance metrics and benchmarks", // "" if is_sufficient is true
    "follow_up_queries": ["What are typical performance benchmarks and metrics used to evaluate [specific technology]?"] // [] if is_sufficient is true
}}
```

Reflect carefully on the Summaries to identify knowledge gaps and produce a follow-up query. Then, produce your output following this JSON format:

Summaries:
{summaries}
"""
# 解释：
# - 同样使用占位符 {research_topic} 和 {summaries}。
# - 'Output Format' 再次明确指定了 JSON 结构，这与 `tools_and_schemas.py` 中的 `Reflection` 模型相对应。


# answer_instructions: 用于指导 LLM 基于所有收集到的信息生成最终答案的提示词。
answer_instructions = """Generate a high-quality answer to the user's question based on the provided summaries.

Instructions:
- The current date is {current_date}.
- You are the final step of a multi-step research process, don't mention that you are the final step.
- You have access to all the information gathered from the previous steps.
- You have access to the user's question.
- Generate a high-quality answer to the user's question based on the provided summaries and the user's question.
- Include the sources you used from the Summaries in the answer correctly, use markdown format (e.g. [apnews](https://vertexaisearch.cloud.google.com/id/1-0)). THIS IS A MUST.

User Context:
- {research_topic}

Summaries:
{summaries}"""
# 解释：
# - 强调了是多步骤研究的“最后一步”，并指示 LLM 不必提及此点，以保持答案的自然性。
# - 最重要的指令是“必须”包含 Markdown 格式的引用来源。


