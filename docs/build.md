# Установка и сборка для Windows

Все команды выполняются в корневой папке проекта.

## Запуск из исходников

В Windows с Python 3.14 запустите «Запустить.bat». При первом запуске нужен интернет для установки зависимостей. Для ручной установки в PowerShell выполните команды ниже.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe desktop.py
```

Команда `python app.py` в активированном окружении запускает сервер разработки на порту 5000 с отдельной базой в папке проекта. Учебные данные для него добавляет `python -m flask --app app demo`.

## Сборка

Для сборки в Windows выполните команды ниже.

```powershell
python -m pip install pyinstaller
python -m PyInstaller --noconfirm --onefile --windowed --name "В пути" --icon static/logo.ico --add-data "templates:templates" --add-data "static:static" --add-data "*.json:." --add-data "schema.sql:." --collect-all playwright desktop.py
```

Автор проекта · [Liktop-77](https://github.com/Liktop-77)
