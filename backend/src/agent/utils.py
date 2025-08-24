# utils.py
from typing import Any, Dict, List # 导入类型提示所需的 Any, Dict, List。
from langchain_core.messages import AnyMessage, AIMessage, HumanMessage # 导入 LangChain 消息类型。


def get_research_topic(messages: List[AnyMessage]) -> str:
    """
    从对话消息列表中提取出当前的研究主题。
    如果只有一条消息，直接取其内容；如果有历史消息，则将所有消息拼接起来作为上下文。

    Args:
        messages (List[AnyMessage]): 包含用户问题和（可选）AI 历史回复的消息列表。

    Returns:
        str: 提取出的研究主题或完整的对话上下文。
    """
    # 检查消息列表的长度。
    if len(messages) == 1:
        # 如果只有一条消息，直接将最后一条消息（即用户初始问题）的内容作为研究主题。
        research_topic = messages[-1].content
    else:
        # 如果有多条消息，表示存在对话历史，需要将所有消息拼接起来。
        research_topic = ""
        for message in messages:
            if isinstance(message, HumanMessage):
                # 如果是人类（用户）发送的消息，添加 "User: " 前缀。
                research_topic += f"User: {message.content}\n"
            elif isinstance(message, AIMessage):
                # 如果是 AI（助手）发送的消息，添加 "Assistant: " 前缀。
                research_topic += f"Assistant: {message.content}\n"
    return research_topic


def resolve_urls(urls_to_resolve: List[Any], id: int) -> Dict[str, str]:
    """
    将从 Google Search API 返回的原始（通常很长）URL 映射到简短的、唯一的内部 URL。
    这样做是为了在将这些 URL 作为引用传递给 LLM 时，能够节省 token 数量，提高效率和降低成本。
    每个原始 URL 会被映射到一个形如 "https://vertexaisearch.cloud.google.com/id/{任务ID}-{索引}" 的短 URL。

    Args:
        urls_to_resolve (List[Any]): 包含原始 URL 信息的对象列表，通常来自 Gemini 模型的 grounding_metadata。
        id (int): 一个唯一的任务 ID，用于确保不同研究任务生成的短 URL 也是唯一的。

    Returns:
        Dict[str, str]: 一个字典，键是原始 URL，值是对应的短 URL。
    """
    prefix = f"https://vertexaisearch.cloud.google.com/id/"
    # 从传入的对象列表中提取出所有的原始 URL 字符串。
    # 假设每个对象都有一个 .web.uri 属性。
    urls = [site.web.uri for site in urls_to_resolve]

    resolved_map = {}
    # 遍历所有提取出的 URL，并为每个唯一的 URL 创建一个短链接。
    for idx, url in enumerate(urls):
        if url not in resolved_map:
            # 如果这个原始 URL 还没有对应的短链接，就创建一个。
            # 短链接的格式是：前缀 + 任务ID + 当前URL在列表中的索引。
            resolved_map[url] = f"{prefix}{id}-{idx}"

    return resolved_map


def insert_citation_markers(text: str, citations_list: List[Dict[str, Any]]) -> str:
    """
    根据提供的引用信息，将 Markdown 格式的引用标记插入到文本中。
    为了避免在插入过程中因文本长度变化导致索引失效，引用是按结束位置倒序处理的。

    Args:
        text (str): 原始文本字符串，LLM 生成的答案或摘要。
        citations_list (list): 包含引用信息的字典列表。每个字典应包含 'start_index',
                               'end_index' 和 'segments'（包含引用链接详情）。

    Returns:
        str: 插入了引用标记后的文本。
    """
    # 将引用列表按 'end_index' 降序排序。如果 'end_index' 相同，则按 'start_index' 降序。
    # 这种排序策略确保我们从文本的末尾开始插入标记。
    # 从后往前插入可以保证前面未处理的引用索引仍然相对于原始文本是正确的。
    sorted_citations = sorted(
        citations_list, key=lambda c: (c["end_index"], c["start_index"]), reverse=True
    )

    modified_text = text
    for citation_info in sorted_citations:
        end_idx = citation_info["end_index"]
        marker_to_insert = ""
        # 为当前引用位置构建所有的 Markdown 格式链接标记。
        for segment in citation_info["segments"]:
            # 格式如：[标题](短URL)
            marker_to_insert += f" [{segment['label']}]({segment['short_url']})"
        
        # 将构建好的引用标记字符串插入到 modified_text 的指定结束位置。
        # modified_text[:end_idx] 是文本从开头到 end_idx 之前的部分。
        # modified_text[end_idx:] 是文本从 end_idx 开始到结尾的部分。
        modified_text = (
            modified_text[:end_idx] + marker_to_insert + modified_text[end_idx:]
        )

    return modified_text


def get_citations(response: Any, resolved_urls_map: Dict[str, str]) -> List[Dict[str, Any]]:
    """
    从 Gemini 模型的响应中提取并格式化溯源（grounding）信息，生成引用列表。
    这些引用信息包括文本段落的起止索引，以及对应的网页来源链接。

    Args:
        response (Any): Gemini 模型的原始响应对象，期望包含 grounding_metadata。
        resolved_urls_map (Dict[str, str]): 原始 URL 到短 URL 的映射字典。

    Returns:
        List[Dict[str, Any]]: 一个引用信息的列表，每个字典包含 'start_index', 'end_index', 'segments'。
                              如果响应中没有有效的溯源信息，则返回空列表。
    """
    citations = []

    # 执行一系列安全检查，确保响应对象及其嵌套结构存在且有效。
    if not response or not hasattr(response, "candidates") or not response.candidates:
        return citations

    candidate = response.candidates[0] # 获取第一个（通常是唯一的）候选回复。
    if (
        not hasattr(candidate, "grounding_metadata")
        or not candidate.grounding_metadata
        or not hasattr(candidate.grounding_metadata, "grounding_supports")
        or not candidate.grounding_metadata.grounding_supports
    ):
        return citations # 如果没有溯源支持信息，则直接返回空列表。

    # 遍历模型响应中的每个 grounding_support 对象，每个对象代表一个被引用的文本片段。
    for support in candidate.grounding_metadata.grounding_supports:
        citation = {}

        # 确保引用段落信息（segment）存在。
        if not hasattr(support, "segment") or support.segment is None:
            continue # 如果缺少段落信息，跳过当前支持。

        # 获取引用段落的起始索引，如果不存在则默认为 0。
        start_index = (
            support.segment.start_index
            if support.segment.start_index is not None
            else 0
        )

        # 确保引用段落的结束索引存在，这是创建有效引用的关键。
        if support.segment.end_index is None:
            continue # 如果缺少结束索引，跳过当前支持。

        # 将起始和结束索引添加到 citation 字典中。
        citation["start_index"] = start_index
        citation["end_index"] = support.segment.end_index

        citation["segments"] = []
        # 检查是否有与此引用段落关联的网页片段索引。
        if (
            hasattr(support, "grounding_chunk_indices")
            and support.grounding_chunk_indices
        ):
            # 遍历所有关联的网页片段索引。
            for ind in support.grounding_chunk_indices:
                try:
                    # 根据索引从 grounding_chunks 中获取具体的网页片段（chunk）信息。
                    chunk = candidate.grounding_metadata.grounding_chunks[ind]
                    # 使用之前生成的映射表，获取该原始 URL 对应的短 URL。
                    resolved_url = resolved_urls_map.get(chunk.web.uri, None)
                    # 将网页标题（截取部分）、短 URL 和原始 URL 组合成一个字典，并添加到 segments 列表中。
                    citation["segments"].append(
                        {
                            # 标题通常是 "xxx.com - 页面标题"，这里取 ".com" 之前的部分作为标签。
                            "label": chunk.web.title.split(".")[:-1][0] if chunk.web.title else "Source",
                            "short_url": resolved_url,
                            "value": chunk.web.uri, # 原始 URL
                        }
                    )
                except (IndexError, AttributeError, TypeError, ValueError) as e:
                    # 捕获可能的错误，例如索引越界、属性缺失等，并跳过此片段。
                    # 在实际生产环境中，这里可能需要记录日志。
                    print(f"Error processing grounding chunk: {e}")
                    pass # 继续处理下一个片段或引用。
        citations.append(citation) # 将构建好的引用添加到总的 citations 列表中。
    return citations

