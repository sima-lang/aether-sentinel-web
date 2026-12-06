# 🛡️ Aether Sentinel Web v6.0

**Веб-сканер локальной сети с дашбордом в реальном времени.**

Backend — Python 3.12 + FastAPI + WebSocket, frontend — один HTML-файл без сборки.
Сканирование портов — на чистых сокетах, без Nmap.

![License](https://img.shields.io/badge/license-MIT-blue.svg)
![Python](https://img.shields.io/badge/python-3.12+-green.svg)
![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-teal.svg)

> ⚠️ **Текущий статус: рабочая бета.** Ядро и API работают и проверены, но у веб-приложения
> **нет аутентификации**, а сканер требует прав root. Не выставляйте порт 8000 в интернет —
> подробнее в разделе «Безопасность».

## ✨ Возможности

**Ядро сканирования**
- Сканирование подсети (ping-sweep) и портов устройств — многопоточное, без Nmap.
- Определение MAC (ARP), производителя по OUI-базе, ОС по открытым портам.
- Анализ уязвимостей по открытым портам (`data/vulnerabilities.json`) + оценка риска.

**Дашборд (WebSocket, live)**
- Прогресс скана, таблица устройств, список уязвимостей, живой поиск.
- Экспорт отчётов: **JSON, HTML, TXT, XLSX, PDF** — формируются на backend и скачиваются как файлы.

**Мониторинг и автоматизация**
- История сканов и diff «что появилось / что пропало» (`/api/history`, `/api/history/diff`).
- Отслеживание новых устройств в сети + уведомления в Telegram.
- Белый список IP (исключаются из уведомлений).
- Авто-сканирование по расписанию (ежедневно/еженедельно).
- Дополнительно: скан UDP-портов, баннеры сервисов, проверка CVE (локальная база + опционально NVD), порты роутера.

**Настройки**
- Telegram-токен и chat id, расписание — сохраняются в `data/config.json` через `/api/settings`.
- Токен не отдаётся в браузер целиком (только маска).

## 📸 Как это выглядит

**Дашборд после сканирования** — устройства, производитель по MAC, открытые порты и оценка риска.
IP и MAC устройства на скриншоте скрыты.

![Дашборд Aether Sentinel](docs/screenshots/1-dashboard.png)

**Настройки** — Telegram-бот, chat id и расписание авто-сканирования (пишутся в `data/config.json`).

![Настройки](docs/screenshots/2-settings.png)

**Отчёты** — список сформированных файлов со скачиванием.

![Отчёты](docs/screenshots/3-reports.png)

**Экран запуска**

![Сплэш](docs/screenshots/4-splash.png)

## 🚀 Установка

Требуется Python 3.12+ и `policykit-1` (для `pkexec`).

```bash
git clone https://github.com/sima-lang/aether-sentinel-web.git
cd aether-sentinel-web
pip install -r requirements.txt

# Опционально: база производителей по MAC (иначе вендор = «Неизвестно»)
python scripts/update_vendors.py    # официальные реестры IEEE: ~55 000 записей, ~2 МБ
```

Запуск (запросит права администратора через GUI-диалог PolicyKit):

```bash
python launcher.py
```

Дашборд: http://localhost:8000

## 🏗️ Сборка в один исполняемый файл

```bash
pip install pyinstaller
python build.py --clean          # полная сборка: dist/aether-sentinel (~80 МБ)
python build.py --slim --clean   # только ядро/API, без отчётов и расписания
./dist/aether-sentinel           # запуск (при необходимости — через sudo)
```

`frontend/` и `logo.png` вшиваются в бинарник, а `data/` и `reports/` создаются рядом с исполняемым файлом.
Сборка исключает пакеты из общего окружения (torch, scipy, jedi и т.п.), иначе onefile-архив раздувается до гигабайтов.

## 🔌 API
| Метод | Эндпоинт | Назначение |
|---|---|---|
| GET | `/api/status` | Состояние ядра, число устройств, настройки расписания |
| GET/POST | `/api/settings` | Чтение/запись `data/config.json` (Telegram, расписание) |
| POST | `/api/scan` | Скан без WebSocket (результат — в `/api/devices`) |
| GET | `/api/devices` | Устройства последнего скана |
| GET | `/api/history`, `/api/history/diff` | История сканов и изменения состава сети |
| GET | `/api/reports`, `/api/reports/{name}` | Список и скачивание сохранённых отчётов |
| GET | `/api/export?format=json\|html\|txt\|xlsx\|pdf` | Сформировать и скачать отчёт |
| GET | `/api/recommendations` | Рекомендации по найденным уязвимостям |
| GET/POST/DELETE | `/api/whitelist` | Белый список IP |
| GET | `/api/router` | Шлюз и открытые порты роутера |
| POST | `/api/scan/udp` | Скан UDP-портов |
| GET | `/api/banner?ip=&port=` | Баннер сервиса |
| GET | `/api/cve?service=&version=&online=` | Проверка CVE (локальная база / NVD) |
| GET/POST | `/api/scheduler` | Авто-сканирование по расписанию |
| WS | `/ws/scan` | Потоковый скан для дашборда |

Форматы `xlsx`, `pdf` и расписание требуют пакетов `pandas`+`openpyxl`, `reportlab` и `schedule`
(они в `requirements.txt`). Если пакета нет, соответствующий эндпоинт вернёт `501` с подсказкой, остальное работает.

## ⚠️ Безопасность

Что нужно знать перед использованием:

- **Нет аутентификации.** Любой, кто дотянется до порта 8000, может запускать сканы. WebSocket
  `/ws/scan` не проверяет `Origin`, поэтому скан может инициировать и сторонняя открытая в браузере страница.
  Для локального использования закройте порт: `uvicorn.run(app, host="127.0.0.1", port=8000)`.
- **Права root.** `launcher.py` запускает весь backend через `pkexec`. Для сканирования в сырых сокетах
  права нужны, но их стоит выдавать только узкому хелперу, а не веб-серверу целиком.
- **`/static` отдаёт корень проекта**, включая исходники backend. Для продакшена смонтируйте только `frontend/`.
- **`data/` и `reports/` не коммитятся** (в `.gitignore`): в `data/config.json` лежит токен Telegram,
  в отчётах — карта вашей сети.

Кроссплатформенность: Linux и macOS проверены; команда `ping` собирается с учётом различий флагов
(`core/utils.ping_command`), но сканер в сырых сокетах и `pkexec` ориентированы на Unix.

## 🗂️ Структура

```
aether-sentinel-web/
├── launcher.py               # запуск backend через pkexec + открытие браузера
├── build.py                  # сборка onefile через PyInstaller (есть режим --slim)
├── scripts/update_vendors.py # генерация data/vendors.json из реестров IEEE
├── backend/
│   ├── main.py               # FastAPI: WebSocket + REST API
│   └── core/                 # сканер, детектор устройств, порты, ОС, уязвимости,
│                             # история, монитор, whitelist, уведомления, отчёты, CVE, UDP
├── docs/screenshots/         # скриншоты для README
├── assets/logo-mark.png      # логотип без прозрачных полей — для шапки дашборда
├── frontend/main.html        # дашборд (vanilla JS, без сборки)
└── requirements.txt
```

## 🧭 Что дальше

- Аутентификация и токен для API/WebSocket, bind на `127.0.0.1` по умолчанию.
- Разделение привилегий: root-хелпер только для ARP/сырых сокетов.
- Тесты (pytest) для ядра и API.
- Поставка `data/vulnerabilities.json` / `data/cve.json` или их генератор.

## 📄 Лицензия

MIT — см. [LICENSE](LICENSE).
