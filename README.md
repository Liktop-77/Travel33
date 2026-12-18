![В пути — маршрут и бюджет поездки для Windows](docs/images/cover.jpg)

<p align="center">
  <a href="https://github.com/Liktop-77/Travel33/releases/latest"><img alt="Последний релиз" src="https://img.shields.io/github/v/release/Liktop-77/Travel33?label=Travel33&color=087560"></a>
  <img alt="Python 3.14" src="https://img.shields.io/badge/Python-3.14-31658c">
  <img alt="Flask 3.1" src="https://img.shields.io/badge/Flask-3.1-22465c">
  <img alt="SQLite" src="https://img.shields.io/badge/SQLite-local-126282">
</p>

<h1 align="center">В пути</h1>
<p align="center">Сравните маршруты до выезда. В поездке записывайте покупки и следите за остатком.</p>
<p align="center">
  <a href="https://github.com/Liktop-77/Travel33/releases/latest/download/Travel33-Windows.zip"><img src="docs/images/download.png" width="344" alt="Скачать для Windows x64 в формате ZIP"></a>
</p>

<p align="center">
  <a href="docs/gallery.md">Галерея</a> ·
  <a href="docs/architecture.md">Как всё устроено</a> ·
  <a href="docs/build.md">Собрать из исходников</a>
</p>

Распакуйте [архив для Windows](https://github.com/Liktop-77/Travel33/releases/latest/download/Travel33-Windows.zip) и запустите **В пути.exe**. Программа откроет вкладку в браузере. Python уже в комплекте. Оставьте окно приложения открытым до конца работы.

## Что выгоднее в Италии

На неделю в Италии отложено **100 000 ₽**. Перелёт, отель и питание обойдутся в 85 000 ₽ при любом маршруте. Остаётся выбрать, как ездить между городами.

![Запись работы приложения. Выбор поездов вместо машины и просмотр пересчитанной сметы](docs/images/demo.gif)

| Учебный расчёт | А · Аренда авто | Б · Поезда |
| --- | ---: | ---: |
| Транспорт между городами | 16 450 ₽ | 11 050 ₽ |
| Вся поездка по плану | 101 450 ₽ | 96 050 ₽ |
| Сравнение с лимитом | Перерасход 1 450 ₽ | Запас 3 950 ₽ |

**Поезда экономят 5 400 ₽.** Переключение варианта меняет смету и её выгрузку в CSV. На счёте поездки по-прежнему 100 000 ₽, пока вы не внесли фактические расходы. 
## Как проходит поездка

| До выезда | В поездке |
| --- | --- |
| [![Завершённые поездки](docs/images/trips.jpg)](docs/gallery.md) | [![Расходы в Сочи](static/expenses.png)](docs/gallery.md) |
| Выберите даты, соберите маршрут из рекомендаций гида и сравните варианты. | Записывайте покупки. Диаграммы покажут, на что ушли деньги и в какие дни потратили больше. |

План, маршрут, расходы и CSV доступны без сети. Справочные цены, фото, прогноз и курсы зависят от [внешних сервисов](docs/architecture.md#источники). Билеты и номера оформляются у поставщиков.

## Хранение данных

Записи хранятся на компьютере в `%LOCALAPPDATA%\Travel33\travel.sqlite`. Для резервной копии закройте окно приложения и скопируйте этот файл. При первом запуске появятся две учебные поездки — Сочи и Казань.

[Техническое задание № 33](tech_spec.md) · [История версий](https://github.com/Liktop-77/Travel33/releases)

Автор проекта · [Liktop-77](https://github.com/Liktop-77)
