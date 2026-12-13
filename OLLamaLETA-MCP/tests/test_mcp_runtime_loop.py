from __future__ import annotations

import asyncio
from types import SimpleNamespace

import mcp_runtime


class FakeRegistry:
    instances = []

    def __init__(self, config: dict, result_limit: int):
        self.ollama_tools = [{"type": "function", "function": {"name": "web__get_weather"}}]
        self.tools = {"web__get_weather": (None, "get_weather")}
        self.calls = []
        type(self).instances.append(self)

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def call(self, name: str, arguments: dict) -> str:
        self.calls.append((name, arguments))
        return '{"temperature_c": -8, "conditions": "Пасмурно"}'


class FakeMessage:
    def __init__(self, content: str = "", tool_calls=None):
        self.content = content
        self.tool_calls = tool_calls or []

    def model_dump(self, exclude_none=True):
        return {
            "role": "assistant",
            "content": self.content,
            "tool_calls": [
                {
                    "function": {
                        "name": call.function.name,
                        "arguments": call.function.arguments,
                    }
                }
                for call in self.tool_calls
            ],
        }


class FakeOllama:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def chat(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(message=self.responses.pop(0))


def _tool_call():
    function = SimpleNamespace(
        name="web__get_weather",
        arguments={"location": "Самара"},
    )
    return SimpleNamespace(function=function)


def test_repeated_identical_tool_call_is_executed_once_and_finalized(
    monkeypatch, tmp_path
):
    FakeRegistry.instances.clear()
    monkeypatch.setattr(mcp_runtime, "MCPToolRegistry", FakeRegistry)
    config = tmp_path / "MCP.json"
    config.write_text('{"servers": []}', encoding="utf-8")
    client = FakeOllama([
        FakeMessage(tool_calls=[_tool_call()]),
        FakeMessage(tool_calls=[_tool_call()]),
        FakeMessage(content="В Самаре пасмурно, температура −8 °C."),
    ])
    messages = [{"role": "user", "content": "Подскажи погоду в Самаре"}]

    answer = asyncio.run(mcp_runtime.chat_with_mcp(
        client, "test-model", messages, 0.4, str(config), max_rounds=6
    ))

    assert answer == "В Самаре пасмурно, температура −8 °C."
    assert len(FakeRegistry.instances[0].calls) == 1
    assert len(client.calls) == 3
    assert "tools" in client.calls[0]
    assert "tools" not in client.calls[-1]
    tool_messages = [item for item in messages if item.get("role") == "tool"]
    assert len(tool_messages) == 2
    assert "Повторный идентичный вызов" in tool_messages[-1]["content"]


def test_empty_final_answer_falls_back_to_tool_results(monkeypatch, tmp_path):
    FakeRegistry.instances.clear()
    monkeypatch.setattr(mcp_runtime, "MCPToolRegistry", FakeRegistry)
    config = tmp_path / "MCP.json"
    config.write_text('{"servers": []}', encoding="utf-8")
    client = FakeOllama([
        FakeMessage(tool_calls=[_tool_call()]),
        FakeMessage(content=""),
        FakeMessage(content=""),
    ])
    messages = [{"role": "user", "content": "Погода в Самаре"}]

    answer = asyncio.run(mcp_runtime.chat_with_mcp(
        client, "test-model", messages, 0.4, str(config), max_rounds=1
    ))

    assert "результаты MCP" in answer
    assert "temperature_c" in answer
    assert len(client.calls) == 3
    assert all("tools" not in call for call in client.calls[1:])



def test_explicit_web_search_detection_respects_negative_instruction():
    assert mcp_runtime._explicit_search_query([
        {"role": "user", "content": "Найди в интернете свежие сведения о проекте MCPOL"}
    ]) == "Найди в интернете свежие сведения о проекте MCPOL"
    assert mcp_runtime._explicit_search_query([
        {"role": "user", "content": "Не ищи в интернете, ответь по своим знаниям"}
    ]) is None
    assert mcp_runtime._explicit_search_query([
        {"role": "user", "content": "Почему поиск зависает?"}
    ]) is None


def test_explicit_search_is_executed_before_ollama_answer(monkeypatch, tmp_path):
    class SearchRegistry(FakeRegistry):
        instances = FakeRegistry.instances

        def __init__(self, config: dict, result_limit: int):
            super().__init__(config, result_limit)
            self.ollama_tools = [
                {"type": "function", "function": {"name": "web__web_search"}}
            ]
            self.tools = {"web__web_search": (None, "web_search")}

        async def call(self, name: str, arguments: dict) -> str:
            self.calls.append((name, arguments))
            return '{"query":"MCPOL","count":1,"results":[{"title":"MCPOL"}]}'

    FakeRegistry.instances.clear()
    monkeypatch.setattr(mcp_runtime, "MCPToolRegistry", SearchRegistry)
    config = tmp_path / "MCP.json"
    config.write_text('{"servers": []}', encoding="utf-8")
    client = FakeOllama([
        FakeMessage(content="Поиск выполнен, найден один результат.")
    ])
    messages = [
        {"role": "user", "content": "Найди в интернете информацию о MCPOL"}
    ]

    answer = asyncio.run(mcp_runtime.chat_with_mcp(
        client, "test-model", messages, 0.4, str(config),
        max_rounds=6, think=True, force_explicit_search=True,
    ))

    registry = FakeRegistry.instances[-1]
    assert answer == "Поиск выполнен, найден один результат."
    assert registry.calls == [(
        "web__web_search",
        {"query": "Найди в интернете информацию о MCPOL", "max_results": 6},
    )]
    # Общий THINK включён, но выбор MCP-инструментов идёт без reasoning по умолчанию.
    assert client.calls[0]["think"] is False
    assert "tools" not in client.calls[0]
    assert any(
        item.get("role") == "tool"
        and "MCPOL" in item.get("content", "")
        for item in messages
    )
    assert "MCP TOOL POLICY" in messages[0]["content"]


def test_mcp_think_can_be_enabled_explicitly(monkeypatch, tmp_path):
    FakeRegistry.instances.clear()
    monkeypatch.setattr(mcp_runtime, "MCPToolRegistry", FakeRegistry)
    config = tmp_path / "MCP.json"
    config.write_text('{"servers": []}', encoding="utf-8")
    client = FakeOllama([FakeMessage(content="Готово.")])
    messages = [{"role": "user", "content": "Погода в Самаре"}]

    asyncio.run(mcp_runtime.chat_with_mcp(
        client, "test-model", messages, 0.4, str(config),
        think=True, mcp_think=True,
    ))

    assert client.calls[0]["think"] is True
