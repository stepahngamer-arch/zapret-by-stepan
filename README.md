# My Zapret & Proxy Launcher

Компактная графическая оболочка на **C++17 (WinAPI)** для запуска и контроля **Zapret** (`winws.exe`), системного прокси Windows и **TgWsProxy** из одного окна. Все нужные компоненты уже лежат в архиве, а интерфейс выполнен на английском языке в тёмной теме.

## Загрузка и запуск

1. Скачайте архив со страницы [Releases репозитория zapret-by-stepan на GitHub](https://github.com "zapret-by-stepan releases github").
2. Распакуйте архив в удобную папку и добавьте её в исключения антивируса, чтобы защитник не заблокировал `winws.exe` или драйвер `WinDivert.sys`.
3. Запустите `zapret_launcher.exe` — при отсутствии прав администратора программа автоматически перезапустится с запросом UAC.
4. При старте автоматически запускается последний сохранённый режим; переключить его или перезапустить обход можно кнопками `START ZAPRET` и `STOP ZAPRET`.

## Режимы работы

* `Mode 1: Standard (YouTube + Sites)` — базовый профиль для YouTube и доменов из `my-list.txt`.
* `Mode 2: Boosted (Twitter / X / Cloudflare)` — усиленный профиль с `disorder2` и `md5sig,badseq`.
* `Mode 3: Aggressive` — профиль с `multisplit` (`seqovl=652`) и повышенным числом повторов QUIC.
* `Mode 4: Telegram (Bypass + Calls)` — обход Telegram (включая порты звонков и `ipset-telegram.txt`) вместе со списком сайтов.
* `Mode 5: YouTube + Shorts (Fast)` — профиль по умолчанию (`multisplit`, `seqovl=681`, `sniext+1`).

## Возможности

* **Всё готово из коробки**: архив уже включает `winws.exe`, нужные `.bin`-файлы, `ipset-telegram.txt` и `TgWsProxy.exe`, а сам лаунчер собран со статической линковкой без Python и внешних `.dll`.
* **Управление списком доменов**: нормализация вставленных ссылок (убираются `http://`, `https://`, `www.` и путь), добавление кнопкой `+ Add`, удаление через `Delete` и открытие `my-list.txt` кнопкой `File`.
* **Системный прокси и Telegram**: ввод адреса `IP:PORT` с сохранением в `proxy.txt` и отдельный запуск/остановка `TgWsProxy.exe`.
* **Поведение окна и трея**: кнопка сворачивания (`_`) убирает окно в системный трей, а закрытие крестиком (`X`) или выбор `Exit` в меню трея завершают лаунчер, останавливают `winws.exe` и `TgWsProxy.exe` и отключают системный прокси.
* **Встроенный журнал**: вывод `stdout` и `stderr` процесса `winws.exe` обновляется в окне в реальном времени.
* **Хранение состояния**: индекс стратегии записывается в `mode.txt`, прокси — в `proxy.txt`, список сайтов — в `my-list.txt`, автозапуск (`Start with Windows`) — в ветку реестра `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` (`MyZapretLauncher`).

## Сборка из исходного кода (MinGW-w64)

```powershell
g++ -std=c++17 -O2 -municode -mwindows main.cpp -o zapret_launcher.exe -lwininet -lshell32 -luser32 -lgdi32 -ladvapi32 -static-libgcc -static-libstdc++
