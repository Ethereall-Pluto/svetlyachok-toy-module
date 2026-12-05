# «Світлячок» — модуль електроніки для дерев'яної іграшки

![MCU: CH32V003J4M6 · RISC-V](https://img.shields.io/badge/MCU-CH32V003J4M6_%C2%B7_RISC--V-2b6cb0)
![KiCad: 7](https://img.shields.io/badge/KiCad-7-314CB0?logo=kicad&logoColor=white)
![PCB: 30×30 мм · 2 шари](https://img.shields.io/badge/PCB-30%C3%9730_%D0%BC%D0%BC_%C2%B7_2_%D1%88%D0%B0%D1%80%D0%B8-1e7a3c)
![DRC: 0 помилок](https://img.shields.io/badge/DRC-0_%D0%BF%D0%BE%D0%BC%D0%B8%D0%BB%D0%BE%D0%BA-2ea44f)
![standby: ≈ 9 мкА](https://img.shields.io/badge/standby-%E2%89%88_9_%D0%BC%D0%BA%D0%90-e0a100)
![живлення: 3×AAA](https://img.shields.io/badge/%D0%B6%D0%B8%D0%B2%D0%BB%D0%B5%D0%BD%D0%BD%D1%8F-3%C3%97AAA-6f42c1)
![статус: прототип rev A](https://img.shields.io/badge/%D1%81%D1%82%D0%B0%D1%82%D1%83%D1%81-%D0%BF%D1%80%D0%BE%D1%82%D0%BE%D1%82%D0%B8%D0%BF_rev_A-8a8f98)

Тестовий NPI/DFM-кейс: від сценарію гри до файлів для заводу.
Дитина натискає кнопку, три жовті світлодіоди «світлячки» мерехтять під коротку мелодію, потім модуль засинає й чекає наступного натискання.

![Світлячок: сценарій за логікою прошивки](docs/svetlyachok_demo.gif)

<sub>Анімація зібрана з рендерів Blender. Яскравість LED і ноти взяті з того самого таймлайну, який виконує прошивка (`play_show()`). Версія зі звуком: [docs/svetlyachok_demo.mp4](docs/svetlyachok_demo.mp4).</sub>

## Як це виглядає

| Плата в 3D | Концепт корпусу в розібраному вигляді |
|---|---|
| ![3D-рендер плати](docs/img/board_3d.jpg) | ![Корпус у розібраному вигляді](docs/img/exploded.jpg) |

![Концепт корпусу: дерев'яний світлячок з матовим «ліхтариком»](docs/img/hero.jpg)

Корпус поки що концепт: бук, горіхова голова, матовий акриловий «ліхтарик» над рядом LED, дерев'яна кнопка над SW1. Під платою стоїть відсік на 3×AAA, кришка якого кріпиться гвинтом. Розміри й кріплення треба погодити з виробником дерев'яних деталей.

## Блок-схема

```mermaid
flowchart LR
    BAT["3×AAA, 4,5 В<br/>відсік під гвинт"] --> J1["JST PH<br/>роз'єм"]
    J1 --> D1["SS14<br/>захист від переполюсовки"]
    D1 --> U1["CH32V003J4M6<br/>SOP-8, 24 МГц"]
    SW1["Кнопка"] -- "PC1 · EXTI, пробудження" --> U1
    U1 -- "PA2 · PC2 · PD6" --> LED["3 × жовтий LED<br/>+ 470 Ом"]
    U1 -- "PC4 · TIM1_CH4 ШІМ" --> Q1["2N7002"]
    Q1 --> BZ["П'єзопищалка"]
    TP["Пади SWIO / VDD / GND<br/>під pogo-pin"] -.-> U1
```

```mermaid
stateDiagram-v2
    direction LR
    state "Самотест" as T
    state "Вікно прошивки" as W
    state "Сон ≈ 9 мкА" as S
    state "Шоу" as P
    [*] --> T: подача живлення
    T --> W: LED по черзі + біп
    W --> S: 3 с, SWIO доступний
    S --> P: натискання кнопки
    P --> S: мелодія 2,7 с + згасання 1 с
```

## Ключові цифри

| Параметр | Значення |
|---|---|
| MCU | WCH CH32V003J4M6, RISC-V, SOP-8 |
| Струм у сні | ≈ 9 мкА (типове значення за даташитом) |
| Час роботи від 3×AAA | ≈ 22 місяці при 100 натисканнях на день (розрахунок у презентації) |
| Плата | 30 × 30 мм, 2 шари, усі SMD з одного боку, 12 позицій BOM |
| Прошивка | ≈ 1,6 КБ: сценарій, програмний ШІМ, сон і заводський самотест |
| Перевірка плати | DRC: 0 помилок, 0 нерозведених з'єднань |

## Структура

```
docs/          презентація (PDF), анімація (GIF, MP4 зі звуком), рендери
firmware/
  ch32v003/    серійна прошивка на ch32fun (C) + готові .hex/.bin
  arduino-nano/ та сама логіка для макета на Arduino Nano
wokwi/         симуляція макета в Wokwi (sketch.ino + diagram.json)
bom/           BOM серійного виробу та макета (CSV, вставляється в Google Sheets)
kicad/         схема, плата, DRC-звіт (KiCad 7)
  fab/         Gerber-архів, BOM і CPL у форматі JLCPCB, схема в PDF, вигляд шарів
  scripts/     Python-генератори схеми та плати; design.py — єдине джерело правди
render/        сцена Blender і скрипт анімації (як відтворити рендери)
```

## Збірка прошивки

Потрібні `riscv64-unknown-elf-gcc` і [ch32fun](https://github.com/cnlohr/ch32fun).

```sh
cd firmware/ch32v003
make build CH32FUN=/шлях/до/ch32fun/ch32fun
make flash            # через WCH-LinkE
```

Після подачі живлення прошивка 3 с не засинає, щоб SWIO лишався доступним для перепрошивки (у standby SWIO не відповідає).

## Симуляція в Wokwi

Відкрий [wokwi.com](https://wokwi.com), створи проєкт Arduino Nano і встав `wokwi/sketch.ino` та `wokwi/diagram.json`. Схема: 3 LED, кнопка й пищалка, логіка така сама, як у серійній прошивці.

## Плата

- `kicad/svetlyachok.kicad_sch` і `kicad/svetlyachok.kicad_pcb` відкриваються в KiCad 7 і новіших версіях.
- Для замовлення на JLCPCB потрібні `kicad/fab/svetlyachok_gerber_jlcpcb.zip`, `svetlyachok_bom_jlcpcb.csv` і `svetlyachok_cpl_jlcpcb.csv`.

| Верхній шар | Нижній шар |
|---|---|
| ![Верхній шар](kicad/fab/pcb_top.png) | ![Нижній шар](kicad/fab/pcb_bottom.png) |

## Рендери

`render/scene.py` будує сцену в Blender 4 з VRML-експорту плати (3D-моделі бібліотеки KiCad). `render/anim.py` збирає кадри анімації та синтезує звук. Порядок запуску описано в `render/README.md`.

## Застереження

Це прототип rev A: плата ще не виготовлена й не перевірена в залізі. Корпус існує лише як концепт.
Ціни в BOM орієнтовні. Наявність і статус Basic/Extended на JLCPCB/LCSC треба звірити перед замовленням (позиції з позначкою «перевірити»).
Сертифікація іграшки (EN 71, EN 62115, ТР України) описана в презентації як план, а не як пройдені випробування.
