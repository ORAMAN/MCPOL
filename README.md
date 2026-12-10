# MCPOL

Единый репозиторий двух связанных MCP-проектов. Исходные приложения сохранены в отдельных каталогах и устанавливаются независимо.

## Структура

- [`OLLamaLETA-MCP/`](OLLamaLETA-MCP/) — клиент Ollama с мониторингом TXT-диалогов и вызовом MCP-инструментов.
- [`UnivOl_MCP/`](UnivOl_MCP/) — MCP-сервер интернет-поиска, чтения веб-страниц, новостей, погоды и локального времени.

## Быстрый запуск на Windows

1. Установи зависимости сервера: запусти `UnivOl_MCP\install.bat`.
2. Разреши LAN-доступ командой `UnivOl_MCP\firewall_add_rule.bat` от имени администратора.
3. Запусти `UnivOl_MCP\start_http.bat`. По умолчанию MCP endpoint — `http://192.168.1.140:8765/mcp`.
4. В `OLLamaLETA-MCP\Default.txt` укажи адрес Ollama и включи `SEARCH = True`, `MCP = True`.
5. Проверь `OLLamaLETA-MCP\MCP.json`: URL должен указывать на компьютер с UnivOl_MCP.
6. Установи клиентские зависимости командой `OLLamaLETA-MCP\install.bat` и запусти `OLLamaLETA-MCP\OLLamaLETA.py`.

Оба приложения работают независимо: сервер UnivOl_MCP запускается на компьютере, доступном по LAN, а OLLamaLETA может работать на другом устройстве, включая Android/Pydroid.

## Погода и местное время

UnivOl_MCP предоставляет:
- `get_weather(location, forecast_days)` — текущие погодные условия и прогноз через Open-Meteo.
- `get_current_time(timezone_name)` — локальные дату и время в IANA-часовом поясе, например `Europe/Samara`.

Для часовых поясов установлена зависимость `tzdata`, необходимая в том числе на Windows.

## Разработка и тесты

GitHub Actions запускает тесты обоих проектов независимо. Запуск локально:

```powershell
cd OLLamaLETA-MCP
python -m pip install -r requirements.txt pytest
python -m pytest tests

cd ..\UnivOl_MCP
python -m pip install -e ".[dev]"
python -m pytest tests
python -m ruff check web_search_mcp tests
```

## Обновление

Репозиторий обновляется целиком из корня через `update.bat`. Скрипты `update.bat` внутри каталогов проектов вызывают корневой обновлятор. Не выполняй независимый Git pull из вложенных каталогов.

## Безопасность

Не коммить локальные `.env`, токены, виртуальные окружения, журналы, базы данных и пользовательские файлы. Не публикуй MCP-сервер в недоверенной сети без аутентификации и TLS.
