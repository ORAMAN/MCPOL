"""Настраиваемый MCP-клиент для Ollama (Streamable HTTP)."""
from __future__ import annotations

import asyncio
import json
import logging
import re
import socket
from contextlib import AsyncExitStack
from typing import Any
from urllib.parse import urlsplit

import anyio

from mcp import ClientSession

# В MCP SDK 1.x использовалось старое имя streamablehttp_client.
# В MCP SDK 2.x оно заменено на streamable_http_client.
try:
    from mcp.client.streamable_http import streamablehttp_client as _streamable_http_client
    _MCP_SDK_V2 = False
except ImportError as legacy_import_error:
    try:
        from mcp.client.streamable_http import streamable_http_client as _streamable_http_client
        _MCP_SDK_V2 = True
    except ImportError as current_import_error:
        raise ImportError(
            "Не удалось импортировать Streamable HTTP transport из MCP SDK. "
            "Установите зависимости командой: python -m pip install -r requirements.txt"
        ) from current_import_error

log = logging.getLogger(__name__)


def _get_field(value: Any, *names: str, default: Any = None) -> Any:
    """Читает поле модели MCP с учётом camelCase в SDK 1.x и snake_case в SDK 2.x."""
    for name in names:
        try:
            result = getattr(value, name)
        except (AttributeError, TypeError):
            continue
        if result is not None:
            return result
    return default


def _safe_name(value: str) -> str:
    value = re.sub(r"[^a-zA-Z0-9_-]", "_", value)
    return value[:48] or "server"


def load_mcp_config(path: str) -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as stream:
        data = json.load(stream)
    if not isinstance(data, dict) or not isinstance(data.get("servers", []), list):
        raise ValueError("MCP.json должен содержать массив servers")
    return data


def _tcp_probe(url: str, timeout: float = 2.0) -> tuple[bool, str]:
    """Проверяет доступность TCP-порта MCP endpoint без запуска MCP transport."""
    try:
        parsed = urlsplit(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return False, "некорректный URL"

        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        with socket.create_connection((parsed.hostname, port), timeout=timeout):
            return True, ""
    except (OSError, ValueError) as exc:
        return False, str(exc)


class MCPToolRegistry:
    """Держит соединения с включёнными серверами и реестр разрешённых tools."""

    def __init__(self, config: dict[str, Any], result_limit: int = 20000):
        self.config = config
        self.result_limit = max(1000, int(result_limit))
        self.server_stacks: list[AsyncExitStack] = []
        self.sessions: dict[str, ClientSession] = {}
        self.tools: dict[str, tuple[ClientSession, str]] = {}
        self.ollama_tools: list[dict[str, Any]] = []

    async def _open_transport(
        self,
        url: str,
        headers: dict[str, Any] | None,
        stack: AsyncExitStack,
    ):
        """Открывает Streamable HTTP transport для MCP SDK 1.x или 2.x."""
        if _MCP_SDK_V2:
            # В SDK 2.x headers и timeout передаются через httpx2.AsyncClient,
            # а transport возвращает только read_stream и write_stream.
            import httpx2

            http_client = httpx2.AsyncClient(
                headers=headers or {},
                timeout=httpx2.Timeout(30, read=300),
            )
            await stack.enter_async_context(http_client)
            streams = await stack.enter_async_context(
                _streamable_http_client(url=url, http_client=http_client)
            )
        else:
            # В SDK 1.x transport сам создаёт HTTP-клиент и возвращает три значения.
            streams = await stack.enter_async_context(
                _streamable_http_client(url, headers=headers)
            )

        if len(streams) < 2:
            raise RuntimeError("MCP transport вернул некорректный набор потоков")
        return streams[0], streams[1]

    async def __aenter__(self):
        for server in self.config.get("servers", []):
            if not server.get("enabled", False):
                continue

            name = _safe_name(str(server.get("name", "server")))
            url = str(server.get("url", "")).strip()
            if not url.startswith(("http://", "https://")):
                log.warning("MCP %s: пропущен некорректный URL: %s", name, url)
                continue

            # Проверяем TCP ДО создания Streamable HTTP transport.
            # Ошибка подключения внутри фоновой задачи AnyIO может отменить initialize().
            available, reason = await asyncio.to_thread(_tcp_probe, url, 2.0)
            if not available:
                log.warning(
                    "MCP %s: сервер недоступен (%s). Пропускаю его; "
                    "будет выполнен обычный запрос Ollama.",
                    name,
                    reason,
                )
                continue

            server_stack = AsyncExitStack()
            await server_stack.__aenter__()
            registered_tools: list[tuple[str, tuple[ClientSession, str], dict[str, Any]]] = []

            try:
                headers = server.get("headers") or None
                read, write = await self._open_transport(url, headers, server_stack)
                session = await server_stack.enter_async_context(ClientSession(read, write))
                await session.initialize()

                listed = await session.list_tools()
                allow = set(server.get("allowed_tools") or [])
                for tool in listed.tools:
                    if "*" not in allow and tool.name not in allow:
                        continue

                    exposed = f"{name}__{tool.name}"
                    if exposed in self.tools or any(item[0] == exposed for item in registered_tools):
                        raise ValueError(f"Повтор имени MCP-инструмента: {exposed}")

                    schema = _get_field(tool, "inputSchema", "input_schema")
                    if not isinstance(schema, dict):
                        schema = {"type": "object", "properties": {}}

                    registered_tools.append((
                        exposed,
                        (session, tool.name),
                        {
                            "type": "function",
                            "function": {
                                "name": exposed,
                                "description": (tool.description or f"MCP tool {tool.name}")[:1000],
                                "parameters": schema,
                            },
                        },
                    ))

                if not registered_tools:
                    log.warning(
                        "MCP %s: подключение выполнено, но нет разрешённых инструментов. "
                        "Проверьте allowed_tools в MCP.json.",
                        name,
                    )
                    with anyio.CancelScope(shield=True):
                        await server_stack.aclose()
                    continue

                self.sessions[name] = session
                self.server_stacks.append(server_stack)
                for exposed, entry, ollama_tool in registered_tools:
                    self.tools[exposed] = entry
                    self.ollama_tools.append(ollama_tool)

                log.info(
                    "MCP %s: подключено, разрешено инструментов: %d",
                    name,
                    len(registered_tools),
                )

            except asyncio.CancelledError:
                available_after_error, reason_after_error = await asyncio.to_thread(
                    _tcp_probe, url, 1.0
                )
                with anyio.CancelScope(shield=True):
                    await server_stack.aclose()
                if not available_after_error:
                    log.warning(
                        "MCP %s: соединение потеряно во время инициализации (%s). "
                        "Перехожу к обычному запросу Ollama.",
                        name,
                        reason_after_error,
                    )
                    continue
                raise

            except Exception as exc:
                log.warning("MCP %s: ошибка подключения или инициализации: %s", name, exc)
                try:
                    with anyio.CancelScope(shield=True):
                        await server_stack.aclose()
                except BaseException:
                    log.exception("MCP %s: дополнительная ошибка при закрытии транспорта", name)

        return self

    async def __aexit__(self, exc_type, exc, tb):
        errors: list[BaseException] = []
        for stack in reversed(self.server_stacks):
            try:
                await stack.aclose()
            except BaseException as close_exc:
                errors.append(close_exc)
                log.error("Ошибка закрытия MCP-соединения: %s", close_exc)
        self.server_stacks.clear()
        if errors and exc is None:
            raise ExceptionGroup("Ошибки закрытия MCP-соединений", errors)
        return False

    async def call(self, exposed_name: str, arguments: dict[str, Any]) -> str:
        entry = self.tools.get(exposed_name)
        if not entry:
            return "Ошибка: инструмент не найден или не разрешён в MCP.json."
        session, original_name = entry
        try:
            result = await session.call_tool(original_name, arguments)
            chunks: list[str] = []
            for item in (_get_field(result, "content", default=[]) or []):
                item_text = _get_field(item, "text")
                if item_text is not None:
                    chunks.append(str(item_text))
                else:
                    chunks.append(str(item))

            structured = _get_field(result, "structuredContent", "structured_content")
            if structured is not None:
                chunks.append(json.dumps(structured, ensure_ascii=False, default=str))

            output = "\n".join(chunks) or "(инструмент вернул пустой результат)"
            if _get_field(result, "isError", "is_error", default=False):
                output = "Ошибка MCP: " + output
            return output[:self.result_limit]
        except Exception as exc:
            log.exception("Ошибка вызова MCP-инструмента %s", exposed_name)
            return f"Ошибка MCP-инструмента {exposed_name}: {exc}"


def _message_dict(message: Any) -> dict[str, Any]:
    if hasattr(message, "model_dump"):
        return message.model_dump(exclude_none=True)
    if hasattr(message, "dict"):
        return message.dict(exclude_none=True)
    return {"role": "assistant", "content": getattr(message, "content", "") or ""}


def _tool_arguments(call: Any) -> tuple[str, dict[str, Any]]:
    """Extract a tool name and JSON arguments from an Ollama tool-call object."""
    function = _get_field(call, "function")
    if function is None:
        return "", {}
    name = str(_get_field(function, "name", default="") or "")
    arguments = _get_field(function, "arguments", default={}) or {}
    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments)
        except json.JSONDecodeError:
            arguments = {}
    if not isinstance(arguments, dict):
        arguments = {}
    return name, arguments


def _tool_call_key(name: str, arguments: dict[str, Any]) -> str:
    """Build a stable key so identical tool calls are not executed repeatedly."""
    return name + ":" + json.dumps(
        arguments, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str
    )


def _response_text(response: Any) -> str:
    message = _get_field(response, "message")
    content = _get_field(message, "content", default="")
    return str(content or "").strip()


def _tool_results_fallback(messages: list[dict[str, Any]], result_limit: int) -> str:
    """Return useful MCP outputs if Ollama still produces an empty final answer."""
    results = [
        str(item.get("content", "")).strip()
        for item in messages
        if item.get("role") == "tool" and str(item.get("content", "")).strip()
    ]
    if not results:
        return "Модель Ollama вернула пустой ответ после выполнения запроса."
    joined = "\n\n".join(results[-6:])
    limit = max(1000, int(result_limit))
    if len(joined) > limit:
        joined = joined[:limit].rstrip() + "\n\n[Результаты MCP сокращены]"
    return (
        "Ollama не сформировала итоговый текстовый ответ. Ниже приведены "
        "полученные результаты MCP, чтобы данные не потерялись:\n\n" + joined
    )


async def _request_final_answer(
    ollama_client: Any,
    model: str,
    messages: list[dict[str, Any]],
    temperature: float,
    result_limit: int,
) -> str:
    """Ask Ollama for a plain-text conclusion without offering more tools."""
    messages.append({
        "role": "user",
        "content": (
            "Используй уже полученные результаты инструментов и ответь на исходный вопрос. "
            "Больше не вызывай инструменты. Сформируй содержательный текстовый ответ "
            "на русском языке; не возвращай пустое сообщение."
        ),
    })
    response = await asyncio.to_thread(
        ollama_client.chat,
        model=model,
        messages=messages,
        options={"temperature": float(temperature)},
        stream=False,
    )
    answer = _response_text(response)
    if answer:
        return answer

    messages.append({
        "role": "user",
        "content": (
            "Предыдущий ответ оказался пустым. Сейчас верни только обычный текстовый "
            "ответ по исходному запросу и результатам MCP. Вызовы инструментов запрещены."
        ),
    })
    retry = await asyncio.to_thread(
        ollama_client.chat,
        model=model,
        messages=messages,
        options={"temperature": float(temperature)},
        stream=False,
    )
    answer = _response_text(retry)
    return answer or _tool_results_fallback(messages, result_limit)


async def chat_with_mcp(
    ollama_client: Any,
    model: str,
    messages: list[dict[str, Any]],
    temperature: float,
    config_path: str,
    max_rounds: int = 6,
    result_limit: int = 20000,
) -> str:
    """Run Ollama ↔ MCP tool calls, deduplicate repeats and always try to finalize."""
    config = load_mcp_config(config_path)
    async with MCPToolRegistry(config, result_limit) as registry:
        if not registry.ollama_tools:
            log.warning("Нет доступных MCP-инструментов; выполняется обычный запрос Ollama.")
            response = await asyncio.to_thread(
                ollama_client.chat,
                model=model,
                messages=messages,
                options={"temperature": float(temperature)},
                stream=False,
            )
            return _response_text(response)

        executed_calls: dict[str, str] = {}
        round_limit = max(1, int(max_rounds))
        for round_index in range(round_limit):
            response = await asyncio.to_thread(
                ollama_client.chat,
                model=model,
                messages=messages,
                tools=registry.ollama_tools,
                options={"temperature": float(temperature)},
                stream=False,
            )
            assistant_message = _get_field(response, "message")
            calls = _get_field(assistant_message, "tool_calls", default=[]) or []
            if not calls:
                answer = str(_get_field(assistant_message, "content", default="") or "").strip()
                if answer:
                    return answer
                log.warning("Ollama вернула пустое сообщение; запрашиваю итоговый ответ.")
                return await _request_final_answer(
                    ollama_client, model, messages, temperature, result_limit
                )

            messages.append(_message_dict(assistant_message))
            new_calls = 0
            for call in calls:
                name, arguments = _tool_arguments(call)
                if not name:
                    output = "Ошибка: модель вернула вызов инструмента без имени."
                else:
                    key = _tool_call_key(name, arguments)
                    if key in executed_calls:
                        output = (
                            "Повторный идентичный вызов не выполнялся. Используй результат "
                            "предыдущего выполнения и перейди к ответу:\n"
                            + executed_calls[key]
                        )
                        log.warning(
                            "Повторный вызов MCP %s пропущен (round %d).",
                            name,
                            round_index + 1,
                        )
                    else:
                        print(f"[MCP] {name}({json.dumps(arguments, ensure_ascii=False)})")
                        output = await registry.call(name, arguments)
                        executed_calls[key] = output
                        new_calls += 1
                messages.append({
                    "role": "tool",
                    "tool_name": name or "unknown",
                    "content": output,
                })

            if new_calls == 0:
                log.warning(
                    "Ollama повторила уже выполненные MCP-вызовы; "
                    "завершаю цикл и запрашиваю итоговый ответ."
                )
                break

        log.warning(
            "Цикл MCP завершён после %d раундов; запрашиваю финальный ответ без инструментов.",
            round_limit,
        )
        return await _request_final_answer(
            ollama_client, model, messages, temperature, result_limit
        )
