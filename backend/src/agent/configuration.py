# configuration.py
import os # 导入 os 模块，用于访问环境变量。
from pydantic import BaseModel, Field # 从 pydantic 模块导入 BaseModel 和 Field，用于定义带有数据验证功能的配置模型。
from typing import Any, Optional # 导入类型提示所需的 Any 和 Optional。

from langchain_core.runnables import RunnableConfig # 从 langchain_core.runnables 导入 RunnableConfig，
                                                    # 这是 LangChain 中用于传递配置信息的标准对象。


class Configuration(BaseModel):
    """
    Configuration 类定义了智能代理的所有可配置参数。
    它继承自 pydantic.BaseModel，这意味着它不仅是一个数据容器，
    还可以自动进行数据验证，并且可以方便地从字典或 JSON 中创建实例。
    """

    # query_generator_model: 用于生成搜索查询的语言模型名称。
    query_generator_model: str = Field(
        default="gemini-2.0-flash", # 默认使用 Gemini 1.5 Flash 模型，因为它速度快，适合生成查询。
        metadata={
            "description": "The name of the language model to use for the agent's query generation."
        }, # metadata 提供了该字段的描述信息，有助于理解其用途。
    )

    # reflection_model: 用于代理进行反思（评估搜索结果、识别知识空白）的语言模型名称。
    reflection_model: str = Field(
        default="gemini-2.0-flash", # 默认使用 Gemini 1.5 Flash 模型进行反思。
        metadata={
            "description": "The name of the language model to use for the agent's reflection."
        },
    )

    # answer_model: 用于生成最终答案的语言模型名称。
    answer_model: str = Field(
        default="gemini-2.0-flash", # 默认使用 Gemini 1.5 Pro 模型，因为它在复杂推理和生成高质量答案方面表现更优。
        metadata={
            "description": "The name of the language model to use for the agent's answer."
        },
    )

    # number_of_initial_queries: 代理在研究开始时应生成多少个初始搜索查询。
    number_of_initial_queries: int = Field(
        default=3, # 默认生成 3 个初始查询。
        metadata={"description": "The number of initial search queries to generate."},
    )

    # max_research_loops: 代理可以执行的最大研究循环次数。
    # 这是为了防止代理陷入无限循环，确保它在一定时间内完成研究。
    max_research_loops: int = Field(
        default=2, # 默认最大研究循环次数为 2。
        metadata={"description": "The maximum number of research loops to perform."},
    )

    @classmethod # @classmethod 装饰器表示这是一个类方法，它接收类本身作为第一个参数 (cls)。
    def from_runnable_config(
        cls, config: Optional[RunnableConfig] = None
    ) -> "Configuration":
        """
        这是一个工厂方法，用于从 LangChain 的 RunnableConfig 对象创建一个 Configuration 实例。
        它实现了配置的优先级：
        1. LangChain 的 RunnableConfig 中 'configurable' 字典的值（最高优先级）。
        2. 环境变量中的值（次高优先级）。
        3. Pydantic 模型中定义的默认值（最低优先级）。

        Args:
            config (Optional[RunnableConfig]): 可选的 LangChain RunnableConfig 对象，可能包含运行时配置。

        Returns:
            Configuration: 一个根据优先级合并后的配置实例。
        """
        # 从传入的 config 对象中获取 'configurable' 字典。
        # 'configurable' 字典通常包含在运行时动态传递的配置覆盖项。
        configurable = (
            config["configurable"] if config and "configurable" in config else {}
        )

        # 创建一个字典来收集所有配置项的原始值。
        raw_values: dict[str, Any] = {
            # 遍历 Configuration 类中定义的所有字段名 (如 "query_generator_model")。
            name: os.environ.get(name.upper(), configurable.get(name))
            # 对于每个字段名：
            # 1. 尝试从环境变量中获取其大写形式的值 (例如，从 GEMINI_API_KEY 获取值)。
            # 2. 如果环境变量中没有，则尝试从 'configurable' 字典中获取同名字段的值。
            # 3. 如果两者都没有，则 os.environ.get() 和 configurable.get() 都会返回 None。
            for name in cls.model_fields.keys() # cls.model_fields.keys() 获取所有字段名。
        }

        # 过滤掉值为 None 的项。
        # 这样做是为了让 Pydantic 在创建实例时，对那些没有在环境变量或 configurable 中指定的值，
        # 使用其在 `Configuration` 类定义中设置的 `default` 值。
        values = {k: v for k, v in raw_values.items() if v is not None}

        # 使用收集到的值来创建并返回一个 Configuration 实例。
        # `cls(**values)` 是 Python 的字典解包语法，它将字典中的键值对作为关键字参数传递给类的构造函数。
        return cls(**values)

