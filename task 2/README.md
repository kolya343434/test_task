# Учебный проект: полнотекстовый поиск по офисным документам

Проект генерирует тестовое файловое хранилище разных форматов, запускает краулер (извлечение текста), сохраняет данные в `data.csv`, затем импортирует их в SQLite (FTS5) и позволяет искать по содержимому через `search.py`.

## Структура

```
task 2/
├── storage/                # тестовые файлы (генерируются)
├── generate_test_files.py  # генератор тестовых файлов
├── crawler.py              # сканирование + извлечение текста -> data.csv
├── extractor.py            # извлечение текста из документов
├── database.py             # создание SQLite FTS5 + импорт data.csv
├── search.py               # интерактивный поиск через input()
├── requirements.txt
└── README.md
```

## Установка зависимостей

В PowerShell:

```powershell
cd "task 2"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Примечание про RAR:
- `rarfile` для распаковки `.rar` обычно требует внешнюю утилиту `unrar`/WinRAR (зависит от системы).
- `generate_test_files.py` попробует создать реальный `.rar`, только если доступен `rar.exe`. Если нет — создаст тестовый архив с расширением `.rar` (внутри ZIP), чтобы краулер всё равно мог извлечь вложения и не падал.

Примечание про `.doc`/`.xls`:
- В генераторе `.doc` и `.xls` создаются как “упрощённые” файлы (по сути это переименованные `.docx`/`.xlsx`), чтобы их можно было извлечь без дополнительных библиотек/утилит. Для учебного проекта этого обычно достаточно.

## Генерация тестовых файлов

```powershell
python generate_test_files.py
```

Будут созданы файлы форматов: `doc/docx/xls/xlsx/pdf/txt` и архивы `zip/rar/7z`, включая вложенные документы (и пара “битых” файлов для проверки обработки ошибок).

## Запуск краулера (создание data.csv)

```powershell
python crawler.py
```

Результат: файл `data.csv` в папке `task 2/`.

Колонки:
- `filename`
- `full_path` (для файлов из архивов используется виртуальный путь вида `archive.zip::inner/file.txt`)
- `file_type`
- `file_size`
- `extracted_text`

## Создание базы SQLite (FTS5) и импорт

```powershell
python database.py --csv data.csv --db documents.db --recreate
```

Результат: файл `documents.db`.

## Поиск

```powershell
python search.py --db documents.db
```

Дальше вводи запросы в консоли, например:
- `budget`
- `Москва`
- `университет`
- `fts5`

Пустой ввод завершает программу.
