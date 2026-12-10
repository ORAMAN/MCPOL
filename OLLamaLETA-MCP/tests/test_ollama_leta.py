from pathlib import Path

from OLLamaLETA import parse_dialogue, read_settings


HEADER = (
    "||AITEXTFORMAT\n"
    "TEMPERATURE = 0.7\n"
    "SEARCH = False\n"
    "MCP = False\n"
    "========================\n"
    "||\n"
)


def test_pending_user_message_is_detected(tmp_path: Path):
    raw = HEADER + "Привет, проверь соединение с Ollama"
    parsed = parse_dialogue(raw, tmp_path / "Default.txt")

    assert parsed is not None
    settings, messages = parsed
    assert settings["TEMPERATURE"] == "0.7"
    assert messages == [
        {"role": "user", "content": "Привет, проверь соединение с Ollama"}
    ]


def test_closed_assistant_turn_is_not_reprocessed(tmp_path: Path):
    raw = HEADER + "Вопрос\n||\nОтвет ассистента\n||\n"
    assert parse_dialogue(raw, tmp_path / "Default.txt") is None


def test_new_user_message_after_assistant_is_detected(tmp_path: Path):
    raw = (
        HEADER
        + "Первый вопрос\n||\nПервый ответ\n||\n"
        + "Второй вопрос"
    )
    parsed = parse_dialogue(raw, tmp_path / "Default.txt")

    assert parsed is not None
    _, messages = parsed
    assert [item["role"] for item in messages] == ["user", "assistant", "user"]
    assert messages[-1]["content"] == "Второй вопрос"


def test_system_instruction_is_added(tmp_path: Path):
    raw = (
        "||AITEXTFORMAT\n"
        "TXT_SYSTEM_INSTRUCTION = Отвечай кратко\n"
        "========================\n||\n"
        "Тест"
    )
    parsed = parse_dialogue(raw, tmp_path / "Default.txt")

    assert parsed is not None
    _, messages = parsed
    assert messages[0] == {"role": "system", "content": "Отвечай кратко"}
    assert messages[1] == {"role": "user", "content": "Тест"}


def test_read_settings_is_case_insensitive_for_keys():
    settings = read_settings(HEADER + "Запрос")
    assert settings["TEMPERATURE"] == "0.7"
    assert settings["MCP"] == "False"
