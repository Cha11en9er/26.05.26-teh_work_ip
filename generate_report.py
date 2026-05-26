from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd

import config as cfg
from data_processing import AnalysisResult, analyze_data

_SKU_COL_RU = {
    "sku": "SKU",
    "название_товара": "Название товара",
    "категория": "Категория",
    "продано_штук": "Продано, шт.",
    "выручка": "Выручка, ₽",
    "возвраты": "Возвраты, шт.",
    "return_rate": "Доля возвратов",
    "конверсия": "Конверсия",
    "выручка_за_штуку": "Выручка за шт., ₽",
    "остаток": "Остаток",
    "склад": "Склад",
    "дней_запаса": "Дней запаса",
    "изменение_продаж_%": "Изменение продаж, %",
}

_SEVERITY_RU = {"high": "Высокая", "medium": "Средняя", "low": "Низкая"}


def _summary_sheet(result: AnalysisResult) -> pd.DataFrame:
    rows: list[tuple[str, object]] = [
        ("Период с", result.period_start),
        ("Период по", result.period_end),
        ("Общая выручка, ₽", result.total_revenue),
        ("Продано, шт.", result.total_units),
        ("Возвраты, шт.", result.total_returns),
        ("Средняя доля возвратов", result.overall_return_rate),
        ("Проблемные позиции (SKU)", ", ".join(result.problematic_skus) or "—"),
        ("", ""),
        ("Контекст акции", result.campaign.replace("\n", " / ")),
    ]

    if result.top_by_revenue:
        t = result.top_by_revenue[0]
        rows.append(
            (
                "Топ по выручке",
                f"{t['название_товара']} ({t['sku']}) — {t['выручка']:,.0f} ₽",
            )
        )
    if result.top_by_units:
        t = result.top_by_units[0]
        rows.append(
            (
                "Топ по продажам (шт.)",
                f"{t['название_товара']} ({t['sku']}) — {t['продано_штук']:,} шт.",
            )
        )

    rows.append(("", ""))
    rows.append((f"Топ-{cfg.TOP_N} по выручке", ""))
    for i, row in enumerate(result.top_by_revenue, 1):
        rows.append(
            (
                f"  {i}. {row['название_товара']}",
                f"{row['выручка']:,.0f} ₽ ({row['продано_штук']} шт.)",
            )
        )

    rows.append(("", ""))
    rows.append((f"Топ-{cfg.TOP_N} по продажам (шт.)", ""))
    for i, row in enumerate(result.top_by_units, 1):
        rows.append((f"  {i}. {row['название_товара']}", f"{row['продано_штук']:,} шт."))

    rows.append(("", ""))
    rows.append(("Выручка по категориям", ""))
    for row in result.category_summary:
        share = row["выручка"] / result.total_revenue * 100 if result.total_revenue else 0
        rows.append(
            (
                f"  {row['категория']}",
                f"{row['выручка']:,.0f} ₽ ({share:.1f}%), {int(row['продано_штук']):,} шт.",
            )
        )

    rows.append(("", ""))
    rows.append(("Топ причин возвратов", ""))
    for row in result.top_return_reasons:
        rows.append(
            (f"  {row['причина_возврата']}", f"{int(row['количество_возвратов'])} шт.")
        )

    rows.append(("", ""))
    rows.append(("Сформировано", datetime.now().strftime("%Y-%m-%d %H:%M")))

    return pd.DataFrame(rows, columns=["Показатель", "Значение"])


def _alerts_sheet(result: AnalysisResult) -> pd.DataFrame:
    if not result.alerts:
        return pd.DataFrame(columns=["SKU", "Тип", "Важность", "Сообщение"])
    return pd.DataFrame(
        [
            {
                "SKU": a.sku,
                "Тип": a.тип,
                "Важность": _SEVERITY_RU.get(a.severity, a.severity),
                "Сообщение": a.сообщение,
            }
            for a in sorted(result.alerts, key=lambda x: (x.severity != "high", x.sku, x.тип))
        ]
    )


def _sku_metrics_sheet(result: AnalysisResult) -> pd.DataFrame:
    cols = list(_SKU_COL_RU.keys())
    df = result.sku_metrics.copy()
    if all(c in df.columns for c in cols):
        df = df[cols]
    return df.rename(columns=_SKU_COL_RU)


def _schema_warnings_sheet(result: AnalysisResult) -> pd.DataFrame:
    if not result.schema_warnings:
        return pd.DataFrame(columns=["Уровень", "Код", "Сообщение"])
    return pd.DataFrame(
        [
            {
                "Уровень": w.level,
                "Код": w.code,
                "Сообщение": w.message,
            }
            for w in result.schema_warnings
        ]
    )


def save_excel_report(result: AnalysisResult, out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
        _summary_sheet(result).to_excel(writer, sheet_name="Сводка", index=False)
        _alerts_sheet(result).to_excel(writer, sheet_name="Алерты", index=False)
        _sku_metrics_sheet(result).to_excel(writer, sheet_name="Метрики по SKU", index=False)
        _schema_warnings_sheet(result).to_excel(writer, sheet_name="Предупреждения", index=False)

    return out_path


def main() -> None:
    print("Loading data and calculating...")
    result = analyze_data()
    out_file = save_excel_report(result, cfg.OUTPUT_EXCEL)

    print(f"Done: {out_file}")
    print(f"  Alerts: {len(result.alerts)}, problematic SKUs: {len(result.problematic_skus)}")
    if result.schema_warnings:
        print(f"  Schema warnings: {len(result.schema_warnings)}")


if __name__ == "__main__":
    main()
