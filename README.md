# Лабораторна робота №1. Аналіз блокчейну криптовалютної платформи Bitcoin

Дисципліна: «Технології блокчейн та криптовалютні операційні платформи».

Звіт: [`report/Звіт_ЛР1_Bitcoin.docx`](report/Звіт_ЛР1_Bitcoin.docx)

## Що зроблено

| Завдання | Реалізація |
|---|---|
| 1. Архітектура блокчейну, PoW | теоретична частина звіту |
| 2. Огляд blockchain explorers | btcscan.org, live.blockcypher.com, explorer.bitquery.io, mempool.space, blockstream.info — порівняння у звіті, знімки екрана у `figures/` |
| 3. Структура блоку | `src/block_structure.py`: блок №900 000 з трьох експлорерів, розбір 80-байтного заголовка, перевірка SHA256d(header) ≤ target, перерахунок Merkle root з 1 562 txid, перевірка hashPrevBlock, аналіз coinbase |
| 4. Динаміка складності | `src/difficulty_analysis.py`: 12 випадкових блоків (по одному на кожен місяць 2025 р.) і 5 випадкових блоків (2010, 2014, 2018, 2022, 2026), таблиці CSV і графіки |

## Основні результати

* Блок №900 000: хеш має 79 провідних нульових бітів при target з 78; обчислені хеш, Merkle root і difficulty збігаються з даними mempool.space, btcscan.org і BlockCypher.
* 2025 рік: складність зросла з 109,78 T до 148,26 T (+35 %), 26 коригувань від −7,48 % до +7,96 %.
* 2010 → 2026: складність зросла з 6 866,9 до 133,87 T, тобто приблизно в 1,95·10¹⁰ разів; темп зростання сповільнюється.

![Складність у 2025 році](figures/difficulty_2025.png)
![Складність у 2010–2026 роках](figures/difficulty_years.png)

## Запуск

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python src/block_structure.py      # завдання 3 → data/block_structure.json
.venv/bin/python src/difficulty_analysis.py  # завдання 4 → data/*.csv, figures/*.png
.venv/bin/python src/build_report.py         # звіт → report/Звіт_ЛР1_Bitcoin.docx
```

Відповіді API кешуються в `data/cache/`, тому повторний запуск дає ті самі результати без звернень до мережі. Щоб отримати свіжі дані, видаліть цей каталог.

## Джерела даних

* [mempool.space REST API](https://mempool.space/docs/api/rest) — блоки, заголовки, txid, блок за часовою міткою, історія коригувань складності;
* [btcscan.org API](https://btcscan.org/) (Esplora) — перехресна перевірка;
* [BlockCypher API](https://www.blockcypher.com/dev/bitcoin/) — перехресна перевірка, комісії.
