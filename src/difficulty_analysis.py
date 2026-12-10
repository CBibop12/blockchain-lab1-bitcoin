"""Завдання 4. Аналіз зміни складності видобутку блоку (difficulty).

  * 12 блоків, по одному випадковому блоку з кожного місяця 2025 року;
  * 5 блоків, по одному випадковому блоку з 5 різних років (2010–2026).

Для кожного блоку випадковий момент часу генерується з фіксованим seed,
після чого через mempool.space визначається блок, видобутий у цей момент,
і завантажуються його атрибути (difficulty, bits, nonce тощо).

Результати: data/difficulty_2025.csv, data/difficulty_years.csv,
графіки у figures/.
"""

from __future__ import annotations

import calendar
import csv
import random
from datetime import datetime, timezone

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, LogLocator

import btc_api as api

SEED = 2026
YEAR = 2025
YEARS = [2010, 2014, 2018, 2022, 2026]
NOW = datetime(2026, 12, 10, tzinfo=timezone.utc)

MONTHS_UA = ["Січ", "Лют", "Бер", "Кві", "Тра", "Чер",
             "Лип", "Сер", "Вер", "Жов", "Лис", "Гру"]

# Палітра (світла тема): синій — вибрані блоки, сірий — контекст
BLUE, ORANGE = "#257de0", "#f47230"
CONTEXT = "#b4b4b4"
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"

FIG = api.ROOT / "figures"
DATA = api.ROOT / "data"


def ts(dt: datetime) -> int:
    return int(dt.timestamp())


def random_moment(rng: random.Random, start: datetime, end: datetime) -> int:
    return rng.randint(ts(start), min(ts(end), ts(NOW)) - 1)


def sample_block(moment: int) -> dict:
    ref = api.block_at_timestamp(moment)
    blk = api.block(ref["hash"])
    return {
        "height": blk["height"],
        "hash": blk["id"],
        "time_utc": datetime.fromtimestamp(blk["timestamp"], timezone.utc),
        "difficulty": blk["difficulty"],
        "bits": f"0x{blk['bits']:08x}",
        "nonce": blk["nonce"],
        "tx_count": blk["tx_count"],
        "epoch": blk["height"] // 2016,
        # оцінка хешрейту мережі: D * 2^32 / 600 с
        "hashrate_ehs": blk["difficulty"] * 2 ** 32 / 600 / 1e18,
    }


def collect():
    rng = random.Random(SEED)
    monthly = []
    for m in range(1, 13):
        start = datetime(YEAR, m, 1, tzinfo=timezone.utc)
        last = calendar.monthrange(YEAR, m)[1]
        end = datetime(YEAR, m, last, 23, 59, 59, tzinfo=timezone.utc)
        row = sample_block(random_moment(rng, start, end))
        row["label"] = MONTHS_UA[m - 1]
        monthly.append(row)

    yearly = []
    for y in YEARS:
        start = datetime(y, 1, 1, tzinfo=timezone.utc)
        end = datetime(y, 12, 31, 23, 59, 59, tzinfo=timezone.utc)
        row = sample_block(random_moment(rng, start, end))
        row["label"] = str(y)
        yearly.append(row)

    for rows in (monthly, yearly):
        prev = None
        for r in rows:
            r["change_pct"] = None if prev is None else (r["difficulty"] / prev - 1) * 100
            r["retargets_since_prev"] = None if prev is None else r["epoch"] - prev_epoch
            prev, prev_epoch = r["difficulty"], r["epoch"]
    return monthly, yearly


def write_csv(rows, path):
    cols = ["label", "height", "time_utc", "difficulty", "change_pct", "bits",
            "nonce", "tx_count", "epoch", "retargets_since_prev", "hashrate_ehs", "hash"]
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            out = {k: r[k] for k in cols}
            out["time_utc"] = r["time_utc"].strftime("%Y-%m-%d %H:%M:%S")
            w.writerow(out)


def history():
    """Повна історія коригувань як ступінчаста функція (контекст для графіків)."""
    adj = sorted(api.difficulty_adjustments(), key=lambda a: a[1])
    return ([datetime.fromtimestamp(a[0], timezone.utc) for a in adj],
            [a[2] for a in adj])


def style(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=TEXT2, labelsize=9, length=0, pad=6)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def plot_year(monthly, hx, hy):
    fig, ax = plt.subplots(figsize=(9, 4.6), dpi=200)
    style(ax)
    lo = datetime(YEAR, 1, 1, tzinfo=timezone.utc)
    hi = datetime(YEAR + 1, 1, 1, tzinfo=timezone.utc)
    # ступінчаста історія коригувань у межах року (+ сусідні для неперервності)
    sx = [x for x in hx if lo.replace(year=YEAR - 1) <= x <= hi.replace(year=YEAR + 1)]
    sy = [y for x, y in zip(hx, hy) if x in set(sx)]
    ax.step(sx, [v / 1e12 for v in sy], where="post", color=CONTEXT, linewidth=1.5,
            label="Фактична складність (коригування кожні 2016 блоків)")
    xs = [r["time_utc"] for r in monthly]
    ys = [r["difficulty"] / 1e12 for r in monthly]
    ax.plot(xs, ys, color=BLUE, linewidth=2, marker="o", markersize=7,
            markeredgecolor="white", markeredgewidth=1.5, label="Вибрані блоки (по одному на місяць)", zorder=3)
    for i in (0, ys.index(min(ys)), ys.index(max(ys)), len(ys) - 1):
        ax.annotate(f"{ys[i]:.1f} T\n#{monthly[i]['height']}", (xs[i], ys[i]),
                    textcoords="offset points", xytext=(0, 10), ha="center",
                    fontsize=8, color=TEXT)
    ax.set_xlim(lo, hi)
    ax.set_ylim(min(ys) * 0.85, max(ys) * 1.1)
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: MONTHS_UA[mdates.num2date(v).month - 1]))
    ax.set_ylabel("Складність, трлн (×10¹²)", color=TEXT2, fontsize=9)
    ax.set_title(f"Складність видобутку блоку Bitcoin протягом {YEAR} року",
                 color=TEXT, fontsize=12, loc="left")
    ax.legend(frameon=False, fontsize=8, loc="upper left", labelcolor=TEXT)
    fig.tight_layout()
    fig.savefig(FIG / "difficulty_2025.png")
    plt.close(fig)


def plot_change(monthly):
    fig, ax = plt.subplots(figsize=(9, 3.4), dpi=200)
    style(ax)
    rows = monthly[1:]
    vals = [r["change_pct"] for r in rows]
    colors = [BLUE if v >= 0 else ORANGE for v in vals]
    bars = ax.bar([r["label"] for r in rows], vals, color=colors, width=0.6)
    for b, v in zip(bars, vals):
        ax.annotate(f"{v:+.1f}%", (b.get_x() + b.get_width() / 2, v),
                    textcoords="offset points", xytext=(0, 4 if v >= 0 else -12),
                    ha="center", fontsize=8, color=TEXT)
    ax.axhline(0, color=TEXT2, linewidth=0.8)
    ax.set_ylabel("Зміна до попереднього, %", color=TEXT2, fontsize=9)
    ax.set_title(f"Зміна складності між вибраними блоками сусідніх місяців, {YEAR}",
                 color=TEXT, fontsize=12, loc="left")
    ax.set_ylim(min(vals + [0]) - 4, max(vals) + 4)
    fig.tight_layout()
    fig.savefig(FIG / "difficulty_2025_change.png")
    plt.close(fig)


def plot_years(yearly, hx, hy):
    fig, ax = plt.subplots(figsize=(9, 4.6), dpi=200)
    style(ax)
    ax.step(hx, hy, where="post", color=CONTEXT, linewidth=1.5,
            label="Фактична складність, вся історія мережі")
    xs = [r["time_utc"] for r in yearly]
    ys = [r["difficulty"] for r in yearly]
    ax.plot(xs, ys, color=BLUE, linewidth=2, marker="o", markersize=7,
            markeredgecolor="white", markeredgewidth=1.5,
            label="Вибрані блоки (по одному на рік)", zorder=3)
    for i, r in enumerate(yearly):
        first = i == 0
        ax.annotate(f"{r['label']}: {human(r['difficulty'])}\n#{r['height']}",
                    (r["time_utc"], r["difficulty"]), textcoords="offset points",
                    xytext=(10, -6) if first else (-8, 10), ha="left" if first else "right",
                    va="top" if first else "baseline", fontsize=8, color=TEXT)
    ax.set_yscale("log")
    ax.yaxis.set_major_locator(LogLocator(base=10, numticks=20))
    ax.yaxis.set_minor_locator(LogLocator(base=10, subs=(), numticks=20))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"10$^{{{int(round(__import__('math').log10(v)))}}}$"))
    ax.set_xlim(datetime(2009, 6, 1, tzinfo=timezone.utc), NOW)
    ax.set_ylim(0.3, ys[-1] * 20)
    ax.set_ylabel("Складність (логарифмічна шкала)", color=TEXT2, fontsize=9)
    ax.set_title("Складність видобутку блоку Bitcoin у 2010–2026 роках",
                 color=TEXT, fontsize=12, loc="left")
    ax.legend(frameon=False, fontsize=8, loc="upper left", labelcolor=TEXT)
    fig.tight_layout()
    fig.savefig(FIG / "difficulty_years.png")
    plt.close(fig)


def human(d: float) -> str:
    for unit, div in (("T", 1e12), ("G", 1e9), ("M", 1e6), ("K", 1e3)):
        if d >= div:
            return f"{d / div:.2f} {unit}"
    return f"{d:.2f}"


def main():
    FIG.mkdir(exist_ok=True)
    monthly, yearly = collect()
    write_csv(monthly, DATA / "difficulty_2025.csv")
    write_csv(yearly, DATA / "difficulty_years.csv")
    hx, hy = history()
    plt.rcParams["font.family"] = "DejaVu Sans"
    plot_year(monthly, hx, hy)
    plot_change(monthly)
    plot_years(yearly, hx, hy)

    for title, rows in ((f"{YEAR}, по місяцях", monthly), ("По роках", yearly)):
        print(f"\n{title}")
        for r in rows:
            ch = "" if r["change_pct"] is None else f"{r['change_pct']:+8.2f}%"
            print(f"  {r['label']:5s} #{r['height']:<7d} {r['time_utc']:%Y-%m-%d %H:%M}  "
                  f"D={r['difficulty']:>24,.2f}  {ch}  epochs+{r['retargets_since_prev']}  "
                  f"~{r['hashrate_ehs']:.3g} EH/s")
    first, last = monthly[0]["difficulty"], monthly[-1]["difficulty"]
    print(f"\nЗміна за {YEAR}: {(last / first - 1) * 100:+.1f}%")
    f, l = yearly[0], yearly[-1]
    print(f"Зміна {f['label']}→{l['label']}: у {l['difficulty'] / f['difficulty']:.3g} разів")
    return monthly, yearly


if __name__ == "__main__":
    main()
