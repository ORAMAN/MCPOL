from pathlib import Path

from OLLamaLETA import _find_image_reference, parse_dialogue


def test_plain_long_russian_text_is_not_checked_as_a_path(tmp_path: Path):
    text = "Живём мы в городе — миллионнике. " * 20

    assert len(text.encode("utf-8")) > 255
    assert _find_image_reference(text, tmp_path) is None


def test_too_long_image_reference_is_ignored(tmp_path: Path):
    reference = ("a" * 5000) + ".jpg"

    assert _find_image_reference(reference, tmp_path) is None


def test_existing_image_reference_is_resolved(tmp_path: Path):
    image = tmp_path / "photo.jpg"
    image.write_bytes(b"test image")

    assert _find_image_reference("photo.jpg", tmp_path) == str(image.resolve())


def test_parse_dialogue_accepts_long_russian_message(tmp_path: Path):
    user_text = "Живём мы в городе — миллионнике. " * 20
    raw_text = (
        "||AITEXTFORMAT\n"
        "TEMPERATURE = 0.7\n"
        "========================\n"
        "||\n"
        + user_text
    )

    result = parse_dialogue(raw_text, tmp_path / "Default.txt")

    assert result is not None
    _, messages = result
    assert messages[-1]["role"] == "user"
    assert messages[-1]["content"].strip() == user_text.strip()



def test_text_file_reference_is_included_in_user_message(tmp_path: Path):
    source = tmp_path / "prompt.txt"
    source.write_text("Текст из файла для модели.", encoding="utf-8")
    raw_text = (
        "||AITEXTFORMAT\n"
        "TEMPERATURE = 0.7\n"
        "========================\n"
        "||\n"
        "Изучи файл:\n"
        "prompt.txt"
    )

    result = parse_dialogue(raw_text, tmp_path / "Default.txt")

    assert result is not None
    _, messages = result
    assert messages[-1]["role"] == "user"
    assert "Изучи файл:" in messages[-1]["content"]
    assert str(source.resolve()) in messages[-1]["content"]
    assert "Текст из файла для модели." in messages[-1]["content"]


def test_image_file_reference_is_attached_to_user_message(tmp_path: Path):
    image = tmp_path / "photo.jpg"
    image.write_bytes(b"test image")
    raw_text = (
        "||AITEXTFORMAT\n"
        "TEMPERATURE = 0.7\n"
        "========================\n"
        "||\n"
        "Опиши изображение:\n"
        "photo.jpg"
    )

    result = parse_dialogue(raw_text, tmp_path / "Default.txt")

    assert result is not None
    _, messages = result
    assert messages[-1]["images"] == [str(image.resolve())]
    assert "photo.jpg" in messages[-1]["content"]
