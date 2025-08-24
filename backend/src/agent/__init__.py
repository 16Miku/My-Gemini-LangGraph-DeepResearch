# __init__.py
# 从当前包的 graph.py 模块中导入名为 graph 的对象。
# 这使得在其他地方可以通过 `from agent import graph` 来访问这个编译好的 LangGraph 图。
from agent.graph import graph

# __all__ 是一个特殊列表，它定义了当使用 `from package import *` 语句时，
# 哪些名称（变量、函数、类等）应该被导入到当前命名空间。
# 这里，我们明确指定只导出 `graph` 对象。
__all__ = ["graph"]

