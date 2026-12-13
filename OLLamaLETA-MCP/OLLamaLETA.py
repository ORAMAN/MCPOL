"""OLLamaLETA with optional configurable MCP tools; Android/Pydroid 3 friendly."""
from __future__ import annotations

import asyncio
import logging
import os
import platform
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

import ollama

# ---------------------------------------------------------------------------
# Основные настройки. PathABS оставлен относительно текущей рабочей папки,
# как в прежней версии программы.
# ---------------------------------------------------------------------------
PathABS = "Default.txt"
Index_MODEL = 2
Models = [
    "qwen3.5:9b",
    "deepseek-r1:14b",
    "mimo-v2.6:latest",
    "gemma3:12b",
    "gemma4:12b",
]
OLLAMA_DEFAULT_HOST = "192.168.1.140"
One_Uno_File = True

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

Path_DIR = Path.cwd()
Path_open_FILE = Path(PathABS) if PathABS else Path("Default.txt")


def _resolve_path(path: str | Path, base_dir: Path | None = None) -> Path:
    result = Path(path).expanduser()
    if not result.is_absolute():
        result = (base_dir or Path.cwd()) / result
    return result.resolve()


def scan_dirs() -> None:
    """Выбирает рабочую папку; при заданном PathABS использует его папку."""
    global Path_DIR

    if PathABS:
        Path_DIR = _resolve_path(PathABS).parent
        return

    current = Path.cwd()
    while True:
        directories = sorted(
            item for item in current.iterdir()
            if item.is_dir() and not item.name.startswith(".")
        )
        directories.append(current)

        print("\nДоступные директории:")
        for index, directory in enumerate(directories):
            print(f"{index}: {directory}")

        selected = input("\nВведите индекс директории (Enter — текущая): ").strip()
        if not selected:
            Path_DIR = current
            return
        try:
            index = int(selected)
            if 0 <= index < len(directories):
                Path_DIR = directories[index].resolve()
                return
        except ValueError:
            pass
        print("Ошибка выбора директории.")


def _is_ai_text_file(path: Path) -> bool:
    try:
        with path.open("r", encoding="utf-8-sig") as stream:
            return stream.readline().strip().upper() == "||AITEXTFORMAT"
    except (OSError, UnicodeError):
        return False


def scan_fils() -> None:
    """Определяет файл диалога, сохраняя прежнюю логику выбора файла."""
    global Path_open_FILE

    if PathABS:
        Path_open_FILE = _resolve_path(PathABS)
        return

    if not One_Uno_File:
        Path_open_FILE = (Path_DIR / "Default.txt").resolve()
        print(f"Выбранный файл: {Path_open_FILE}")
        return

    files = sorted(
        path for path in Path_DIR.iterdir()
        if path.is_file() and path.suffix.lower() == ".txt" and _is_ai_text_file(path)
    )

    if len(files) == 1:
        Path_open_FILE = files[0].resolve()
        print(f"Выбранный файл: {Path_open_FILE}")
        return

    if not files:
        Path_open_FILE = (Path_DIR / "Default.txt").resolve()
        print(f"AI-текстовые файлы не найдены. Будет создан: {Path_open_FILE}")
        return

    print("\nФайлы AITEXTFORMAT:")
    for index, path in enumerate(files):
        print(f"{index}: {path.name}")

    while True:
        try:
            index = int(input("\nВведите индекс файла: "))
            if 0 <= index < len(files):
                Path_open_FILE = files[index].resolve()
                print(f"Выбранный файл: {Path_open_FILE}")
                return
        except ValueError:
            pass
        print("Ошибка выбора файла.")


def create_default_txt() -> None:
    """Создаёт Default.txt с настройками, не включая MCP без явного согласия."""
    default_path = Path_DIR / "Default.txt"
    if default_path.exists():
        return

    default_path.write_text(
        "||AITEXTFORMAT\n"
        "TEMPERATURE = 1\n"
        "THINK = True\n"
        "SEARCH = False\n"
        "MCP = False\n"
        "MCP_CONFIG = MCP.json\n"
        "MCP_MAX_ROUNDS = 6\n"
        "MCP_MAX_RESULT_CHARS = 40000\n"
        "MCP_FORCE_SEARCH = True\n"
        f"OLLAMA_HOST = {OLLAMA_DEFAULT_HOST}\n"
        "LOAD_URL = True\n"
        "TXT_SYSTEM_INSTRUCTION =\n"
        "========================\n"
        "||\n",
        encoding="utf-8",
    )
    print(f"Создан файл настроек: {default_path}")


def Open_txt_FILE(path: str | Path) -> None:
    """Открывает TXT в редакторе, если среда предоставляет такой механизм."""
    file_path = str(Path(path).resolve())
    print(f"Файл диалога: {file_path}")

    try:
        if os.name == "nt":
            os.startfile(file_path)  # type: ignore[attr-defined]
        elif "ANDROID_ARGUMENT" not in os.environ and shutil.which("xdg-open"):
            subprocess.Popen(
                ["xdg-open", file_path],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        else:
            print("Автооткрытие редактора недоступно в этой среде.")
    except Exception as exc:
        logging.warning("Не удалось открыть TXT в редакторе: %s", exc)


def Scan_DIR(path_dir: str | Path) -> list[Path]:
    """Рекурсивно находит TXT-файлы."""
    root = Path(path_dir)
    return sorted(
        path for path in root.rglob("*.txt")
        if path.is_file()
    )


def read_settings(raw_text: str) -> dict[str, str]:
    """Читает настройки из заголовка AITEXTFORMAT."""
    sections = raw_text.lstrip("\ufeff").split("||", 2)
    if len(sections) < 2:
        return {}

    settings: dict[str, str] = {}
    for line in sections[1].splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            settings[key.strip().upper()] = value.strip()
    return settings


def as_bool(settings: dict[str, str], key: str, default: bool = False) -> bool:
    return settings.get(key, str(default)).strip().upper() not in {
        "FALSE", "0", "NO", "OFF", ""
    }


IMAGE_EXTENSIONS = frozenset({
    ".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tiff", ".webp"
})
MAX_IMAGE_PATH_LENGTH = 4096
MAX_TEXT_FILE_BYTES = 2 * 1024 * 1024


def _resolve_file_reference(candidate_text: str, base_dir: Path) -> Path | None:
    """Ищет существующий файл по строке, не проверяя обычный длинный текст."""
    if not candidate_text or len(candidate_text) > MAX_IMAGE_PATH_LENGTH:
        return None
    if chr(0) in candidate_text:
        return None

    try:
        candidate = Path(candidate_text).expanduser()
        candidates = [candidate] if candidate.is_absolute() else [
            base_dir / candidate,
            Path.cwd() / candidate,
        ]
        for item in candidates:
            try:
                if item.is_file():
                    return item.resolve()
            except (OSError, RuntimeError, ValueError):
                continue
    except (OSError, RuntimeError, ValueError):
        return None
    return None


def _find_image_reference(candidate_text: str, base_dir: Path) -> str | None:
    """Возвращает путь к существующему изображению или None."""
    if not candidate_text or len(candidate_text) > MAX_IMAGE_PATH_LENGTH:
        return None
    if chr(0) in candidate_text:
        return None

    try:
        if Path(candidate_text).suffix.lower() not in IMAGE_EXTENSIONS:
            return None
    except (OSError, RuntimeError, ValueError):
        return None

    image_path = _resolve_file_reference(candidate_text, base_dir)
    return str(image_path) if image_path else None


def _read_text_file_reference(candidate_text: str, base_dir: Path) -> tuple[str, str] | None:
    """Читает текстовый файл, указанный отдельной строкой пользовательского ввода."""
    try:
        if Path(candidate_text).suffix.lower() in IMAGE_EXTENSIONS:
            return None
    except (OSError, RuntimeError, ValueError):
        return None

    file_path = _resolve_file_reference(candidate_text, base_dir)
    if not file_path:
        return None

    try:
        if file_path.stat().st_size > MAX_TEXT_FILE_BYTES:
            logging.warning("Текстовый файл слишком большой, пропускаю: %s", file_path)
            return None
        content = file_path.read_text(encoding="utf-8-sig")
        # Защита от случайного чтения бинарного файла как текста.
        if chr(0) in content:
            return None
        return str(file_path), content
    except (OSError, UnicodeError, RuntimeError, ValueError):
        return None


def parse_dialogue(
    raw_text: str,
    file_path: str | Path,
) -> tuple[dict[str, str], list[dict[str, Any]]] | None:
    """
    Разбирает диалог только тогда, когда последняя секция является новым
    сообщением пользователя. Поведение разделителей || соответствует старому
    формату: последнее сообщение пользователя ещё не закрыто разделителем.
    """
    if not raw_text.lstrip("\ufeff").startswith("||AITEXTFORMAT"):
        return None

    sections = raw_text.lstrip("\ufeff").split("||")
    if len(sections) < 3:
        return None

    dialogue = sections[2:]
    # Чётное число секций означает, что последняя закрытая секция — ответ
    # ассистента. Нечётное — что ожидается сообщение пользователя.
    if not dialogue or len(dialogue) % 2 == 0:
        return None
    if not dialogue[-1].strip():
        return None

    base_dir = Path(file_path).resolve().parent
    messages: list[dict[str, Any]] = []

    for index, section in enumerate(dialogue):
        body = section.strip("\r\n")
        role = "user" if index % 2 == 0 else "assistant"

        images: list[str] = []
        processed_lines: list[str] = []

        # Старый сценарий ввода сохраняется: отдельная строка-путь к файлу
        # автоматически подставляет содержимое текстового файла или прикрепляет
        # изображение к сообщению пользователя.
        for line in body.splitlines():
            candidate_text = line.strip().strip('"')
            if role == "user":
                image_reference = _find_image_reference(candidate_text, base_dir)
                if image_reference:
                    if image_reference not in images:
                        images.append(image_reference)
                    processed_lines.append(line)
                    continue

                text_reference = _read_text_file_reference(candidate_text, base_dir)
                if text_reference:
                    referenced_path, file_content = text_reference
                    processed_lines.append(
                        f"[Содержимое файла: {referenced_path}]\n{file_content}\n"
                        "[Конец содержимого файла]"
                    )
                    continue

            processed_lines.append(line)

        message: dict[str, Any] = {
            "role": role,
            "content": "\n".join(processed_lines),
        }
        if images:
            message["images"] = images
        messages.append(message)

    if not messages or messages[-1]["role"] != "user":
        return None

    settings = read_settings(raw_text)
    instruction = settings.get("TXT_SYSTEM_INSTRUCTION", "")
    if instruction:
        messages.insert(0, {"role": "system", "content": instruction})

    return settings, messages


def _normalise_ollama_host(value: str) -> str:
    host = value.strip() or OLLAMA_DEFAULT_HOST
    if not host.startswith(("http://", "https://")):
        host = "http://" + host
    if ":" not in host.rsplit("/", 1)[-1]:
        host += ":11434"
    return host


def _append_answer(file_path: Path, answer: str) -> None:
    with file_path.open("a", encoding="utf-8") as stream:
        stream.write(f"\n||\n{answer.strip()}\n||\n")


def _call_ollama(
    client: Any,
    model: str,
    messages: list[dict[str, Any]],
    temperature: float,
    think: bool = False,
) -> Any:
    """Call Ollama and pass THINK when enabled, with compatibility fallback."""
    kwargs: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "options": {"temperature": temperature},
        "stream": False,
    }
    if think:
        kwargs["think"] = True

    started = time.monotonic()
    logging.info(
        "[Ollama] запрос начат: модель=%s, сообщений=%d, THINK=%s",
        model, len(messages), think,
    )
    try:
        response = client.chat(**kwargs)
    except Exception as exc:
        message = str(exc).lower()
        unsupported_think = (
            think
            and "think" in message
            and any(token in message for token in (
                "unknown", "unexpected", "unsupported", "not supported",
                "invalid", "extra", "unrecognized",
            ))
        )
        if not unsupported_think:
            raise
        logging.warning(
            "[Ollama] сервер не поддерживает THINK; повторяю запрос без параметра."
        )
        kwargs.pop("think", None)
        response = client.chat(**kwargs)

    logging.info(
        "[Ollama] ответ получен: модель=%s, время=%.2f сек., текст=%d символов",
        model, time.monotonic() - started,
        len(getattr(getattr(response, "message", None), "content", "") or ""),
    )
    return response


def Text_PROCESS(file_path: str | Path) -> bool:
    """Обрабатывает один файл. Возвращает True, если запрос был обработан."""
    path = Path(file_path)

    try:
        raw_text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        logging.warning("Не удалось прочитать %s: %s", path, exc)
        return False

    if not raw_text.lstrip("\ufeff").startswith("||AITEXTFORMAT"):
        return False

    parsed = parse_dialogue(raw_text, path)
    if parsed is None:
        return False

    settings, messages = parsed

    try:
        temperature = float(settings.get("TEMPERATURE", "1").replace(",", "."))
    except ValueError:
        temperature = 0.9

    model = Models[Index_MODEL]
    host = _normalise_ollama_host(
        settings.get("OLLAMA_HOST", OLLAMA_DEFAULT_HOST)
    )

    print()
    print("=" * 64)
    print(f"Время: {time.strftime('%H:%M:%S')}")
    print(f"Папка: {path.parent}")
    print(f"Файл: {path.name}")
    print(f"Модель: {model}")
    print(f"Ollama: {host}")
    print(f"Температура: {temperature}")
    print(f"Сообщений в запросе: {sum(1 for item in messages if item['role'] != 'system')}")
    print("Запрос отправлен!")
    print("=" * 64)

    client = ollama.Client(host=host)
    think_enabled = as_bool(settings, "THINK", False)
    use_mcp = as_bool(settings, "SEARCH", False) and as_bool(settings, "MCP", False)
    logging.info(
        "Настройки запроса: SEARCH=%s, MCP=%s, THINK=%s",
        as_bool(settings, "SEARCH", False),
        as_bool(settings, "MCP", False),
        think_enabled,
    )

    if use_mcp:
        config_name = settings.get("MCP_CONFIG", "MCP.json")
        config_path = Path(config_name).expanduser()
        if not config_path.is_absolute():
            local_config = path.resolve().parent / config_path
            script_config = Path(__file__).resolve().with_name(config_name)
            config_path = local_config if local_config.is_file() else script_config

        try:
            # Важно: MCP импортируется только при реальном MCP-запросе.
            # Если MCP отключён, отсутствие SDK не мешает запуску OllamaLETA.
            from mcp_runtime import chat_with_mcp

            answer = asyncio.run(
                chat_with_mcp(
                    client,
                    model,
                    messages,
                    temperature,
                    str(config_path),
                    int(settings.get("MCP_MAX_ROUNDS", "6")),
                    int(settings.get("MCP_MAX_RESULT_CHARS", "20000")),
                    think=think_enabled,
                    force_explicit_search=as_bool(settings, "MCP_FORCE_SEARCH", True),
                    mcp_think=as_bool(settings, "MCP_THINK", False),
                    direct_search_only=as_bool(settings, "MCP_DIRECT_SEARCH", True),
                )
            )
        except Exception as exc:
            # Ошибка MCP не должна блокировать обычную работу с Ollama.
            logging.exception("MCP недоступен; выполняется запрос без MCP")
            print(f"Предупреждение MCP: {exc}")
            print("Продолжаю обработку через Ollama без MCP-инструментов.")
            response = _call_ollama(
                client, model, messages, temperature, think=think_enabled
            )
            answer = response.message.content or ""
    else:
        response = _call_ollama(
            client, model, messages, temperature, think=think_enabled
        )
        answer = response.message.content or ""

    answer = answer.strip()
    if not answer:
        print("Модель вернула пустой ответ. TXT не изменён.")
        return False

    _append_answer(path, answer)
    print()
    print("Ответ получен!")
    print("Файл сохранён.")
    print("=" * 64)

    # Как и в прежней версии, повторно открываем TXT после записи ответа.
    Open_txt_FILE(path)
    return True


def Main_LOOP(path_dir: str | Path) -> None:
    """Главный цикл наблюдения за TXT с постоянной индикацией состояния."""
    global Path_open_FILE

    last_status = ""
    while True:
        try:
            if One_Uno_File:
                paths = [Path_open_FILE]
            else:
                paths = Scan_DIR(path_dir)

            if not paths:
                status = f"Нет TXT-файлов: {path_dir}"
                print(f"\r[{time.strftime('%H:%M:%S')}] {status}          ", end="", flush=True)
            else:
                for file_path in paths:
                    try:
                        processed = Text_PROCESS(file_path)
                        if processed:
                            last_status = ""
                    except Exception:
                        logging.exception("Ошибка обработки файла %s", file_path)

                # Строка ожидания обновляется каждую секунду, чтобы было видно,
                # что программа работает и продолжает проверять файл.
                if not last_status:
                    last_status = str(paths[0].name)
                print(
                    f"\r[{time.strftime('%H:%M:%S')}] Ожидание нового сообщения: "
                    f"{last_status}          ",
                    end="",
                    flush=True,
                )

            time.sleep(1)

        except KeyboardInterrupt:
            print("\nОстановка OLLamaLETA.")
            break
        except Exception:
            logging.exception("Ошибка главного цикла")
            time.sleep(5)


def main() -> None:
    scan_dirs()
    create_default_txt()
    scan_fils()

    print("\nOLLamaLETA-MCP запущен.")
    print(f"Рабочая папка: {Path_DIR}")
    print(f"Файл наблюдения: {Path_open_FILE}")
    print(f"Режим одного файла: {One_Uno_File}")

    # Сохраняем прежнее поведение: открыть файл для ввода диалога при старте.
    Open_txt_FILE(Path_open_FILE)
    Main_LOOP(Path_DIR)


if __name__ == "__main__":
    main()
