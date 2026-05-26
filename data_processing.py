from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd

import config as cfg


# ---------------------------------------------------------------------------
# Валидация схемы входных данных
# ---------------------------------------------------------------------------


@dataclass
class SchemaWarning:

    level: str  # warning | error | info
    code: str
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {"level": self.level, "code": self.code, "message": self.message}


EXPECTED_SALES_COLS = [
    "дата",
    "sku",
    "название_товара",
    "категория",
    "продано_штук",
    "выручка",
    "сессии",
]
EXPECTED_RETURNS_COLS = ["дата", "sku", "количество_возвратов", "причина_возврата"]
EXPECTED_STOCK_COLS = ["sku", "остаток", "склад"]

NUMERIC_SALES_COLS = ["продано_штук", "выручка", "сессии"]
NUMERIC_RETURNS_COLS = ["количество_возвратов"]
NUMERIC_STOCK_COLS = ["остаток"]


def _require_columns(df: pd.DataFrame, required: list[str], df_name: str) -> None:
    missing = [c for c in required if c not in df.columns]
    if missing:
        # Это критичная несовместимость: дальше расчёты невозможны.
        raise ValueError(
            f"Несовместимая схема {df_name}. "
            f"Ожидались колонки: {required}. Не найдены: {missing}. "
            f"Код проекта заточен под конкретный вид данных."
        )


def _to_datetime_with_warning(
    s: pd.Series, *, context: str, warnings: list[SchemaWarning]
) -> pd.Series:
    parsed = pd.to_datetime(s, errors="coerce")
    # Считаем, сколько значений «потерялись» при парсинге.
    bad_mask = s.notna() & parsed.isna()
    bad_cnt = int(bad_mask.sum())
    if bad_cnt > 0:
        warnings.append(
            SchemaWarning(
                level="warning",
                code="datetime_parse",
                message=(
                    f"В {context} часть дат не распарсилась в формат даты "
                    f"(потеряно значений: {bad_cnt}). "
                    f"Код заточен под схему данных и рассчитывает по корректным датам."
                ),
            )
        )
    # Критично, если дат не осталось.
    if parsed.notna().sum() == 0:
        raise ValueError(
            f"Не удалось распарсить даты в {context} (все значения стали NaT). "
            f"Код заточен под конкретную схему и требует корректных дат."
        )
    return parsed


def _to_numeric_with_warning(
    df: pd.DataFrame, cols: list[str], *, context: str, warnings: list[SchemaWarning]
) -> pd.DataFrame:
    out = df.copy()
    for col in cols:
        if col not in out.columns:
            continue
        orig = out[col]
        parsed = pd.to_numeric(orig, errors="coerce")
        bad_mask = orig.notna() & parsed.isna()
        bad_cnt = int(bad_mask.sum())
        if bad_cnt > 0:
            warnings.append(
                SchemaWarning(
                    level="warning",
                    code="numeric_parse",
                    message=(
                        f"В {context}: колонка `{col}` частично не распарсилась как число "
                        f"(потеряно значений: {bad_cnt}). "
                        f"Код заточен под конкретную схему данных."
                    ),
                )
            )
        out[col] = parsed
    return out


def load_inputs_with_validation() -> dict[str, Any]:

    schema_warnings: list[SchemaWarning] = []

    for path in (cfg.SALES_FILE, cfg.RETURNS_FILE, cfg.STOCK_FILE, cfg.CAMPAIGN_FILE):
        if not path.exists():
            raise FileNotFoundError(f"Не найден входной файл: {path}")

    sales = pd.read_csv(cfg.SALES_FILE)
    returns = pd.read_csv(cfg.RETURNS_FILE)
    stock = pd.read_csv(cfg.STOCK_FILE)
    campaign = cfg.CAMPAIGN_FILE.read_text(encoding="utf-8").strip()

    # Колонки
    _require_columns(sales, EXPECTED_SALES_COLS, "sales.csv")
    _require_columns(returns, EXPECTED_RETURNS_COLS, "returns.csv")
    _require_columns(stock, EXPECTED_STOCK_COLS, "stock.csv")

    if sales.empty or returns.empty or stock.empty:
        raise ValueError(
            "Одна из входных таблиц пустая. "
            "Для корректной работы решения данные должны быть заполнены."
        )

    # Даты
    sales["дата"] = _to_datetime_with_warning(
        sales["дата"], context="sales.csv колонка `дата`", warnings=schema_warnings
    )
    returns["дата"] = _to_datetime_with_warning(
        returns["дата"], context="returns.csv колонка `дата`", warnings=schema_warnings
    )

    # Числа
    sales = _to_numeric_with_warning(
        sales, NUMERIC_SALES_COLS, context="sales.csv", warnings=schema_warnings
    )
    returns = _to_numeric_with_warning(
        returns, NUMERIC_RETURNS_COLS, context="returns.csv", warnings=schema_warnings
    )
    stock = _to_numeric_with_warning(
        stock, NUMERIC_STOCK_COLS, context="stock.csv", warnings=schema_warnings
    )

    # Доп. проверка: «пустые» ключевые колонки
    def _non_null_count(df: pd.DataFrame, col: str) -> int:
        return int(df[col].notna().sum()) if col in df.columns else 0

    for col in ["продано_штук", "выручка", "сессии"]:
        if _non_null_count(sales, col) == 0:
            raise ValueError(f"В sales.csv колонка `{col}` полностью пустая/невалидная.")
    for col in ["количество_возвратов"]:
        if _non_null_count(returns, col) == 0:
            raise ValueError(f"В returns.csv колонка `{col}` полностью пустая/невалидная.")
    for col in ["остаток"]:
        if _non_null_count(stock, col) == 0:
            raise ValueError(f"В stock.csv колонка `{col}` полностью пустая/невалидная.")

    # Добавим «прямое» предупреждение, если структура совпала неидеально (напр. парсинг частично упал).
    if schema_warnings:
        schema_warnings.append(
            SchemaWarning(
                level="info",
                code="schema_assumption",
                message=(
                    "Решение рассчитывает метрики по ожидаемой схеме колонок. "
                    "Если входные выгрузки отличаются, результаты могут быть некорректны."
                ),
            )
        )

    return {
        "sales": sales,
        "returns": returns,
        "stock": stock,
        "campaign": campaign,
        "schema_warnings": schema_warnings,
    }


# ---------------------------------------------------------------------------
# Расчёты KPI и алертов
# ---------------------------------------------------------------------------


def iqr_bounds(series: pd.Series, multiplier: float = 1.5) -> tuple[float, float]:
    q1, q3 = series.quantile(0.25), series.quantile(0.75)
    iqr = q3 - q1
    return float(q1 - multiplier * iqr), float(q3 + multiplier * iqr)


def build_sku_metrics(sales: pd.DataFrame, returns: pd.DataFrame, stock: pd.DataFrame) -> pd.DataFrame:
     # Агрегат продаж по SKU
    name_map = (
        sales.sort_values("дата")
        .groupby("sku")[["название_товара", "категория"]]
        .last()
    )
    agg_sales = sales.groupby("sku", as_index=False).agg(
        продано_штук=("продано_штук", "sum"),
        выручка=("выручка", "sum"),
        сессии=("сессии", "sum"),
    )
    agg_returns = returns.groupby("sku", as_index=False).agg(
        возвраты=("количество_возвратов", "sum")
    )

    metrics = agg_sales.merge(agg_returns, on="sku", how="left")
    metrics["возвраты"] = metrics["возвраты"].fillna(0).astype(int)
    metrics = metrics.merge(stock, on="sku", how="left")

    metrics["return_rate"] = metrics["возвраты"] / metrics["продано_штук"].replace(0, pd.NA)
    metrics["конверсия"] = metrics["продано_штук"] / metrics["сессии"].replace(0, pd.NA)
    metrics["выручка_за_штуку"] = metrics["выручка"] / metrics["продано_штук"].replace(0, pd.NA)

    # Запас в днях: остаток / (средние продажи в день за весь период)
    period_days = (sales["дата"].max() - sales["дата"].min()).days + 1
    if period_days <= 0:
        raise ValueError("Некорректный период данных (period_days <= 0). Проверьте колонку `дата`.")

    daily_rate = metrics["продано_штук"] / period_days
    metrics["дней_запаса"] = metrics["остаток"] / daily_rate.replace(0, pd.NA)

    # Тренд: последние 7 календарных дней vs предыдущие 7 (не ISO-недели — week 40 неполная)
    max_date = sales["дата"].max()
    last_7_start = max_date - pd.Timedelta(days=6)
    prev_7_end = last_7_start - pd.Timedelta(days=1)
    prev_7_start = prev_7_end - pd.Timedelta(days=6)

    last_7 = (
        sales[sales["дата"] >= last_7_start]
        .groupby("sku")["продано_штук"]
        .sum()
        / 7
    )
    prev_7 = (
        sales[(sales["дата"] >= prev_7_start) & (sales["дата"] <= prev_7_end)]
        .groupby("sku")["продано_штук"]
        .sum()
        / 7
    )

    metrics["ср_день_последние_7"] = metrics["sku"].map(last_7)
    metrics["ср_день_предыдущие_7"] = metrics["sku"].map(prev_7)
    metrics["изменение_продаж_%"] = (
        (metrics["ср_день_последние_7"] - metrics["ср_день_предыдущие_7"])
        / metrics["ср_день_предыдущие_7"].replace(0, pd.NA)
        * 100
    )

    metrics = metrics.set_index("sku")
    metrics["название_товара"] = name_map["название_товара"]
    metrics["категория"] = name_map["категория"]

    return metrics.reset_index()


@dataclass
class Alert:

    sku: str
    тип: str
    severity: str  # high | medium | low
    сообщение: str


@dataclass
class AnalysisResult:

    period_start: str
    period_end: str
    campaign: str
    total_revenue: float
    total_units: int
    total_returns: int
    overall_return_rate: float
    top_by_revenue: list[dict]
    top_by_units: list[dict]
    problematic_skus: list[str]
    category_summary: list[dict]
    top_return_reasons: list[dict]
    alerts: list[Alert] = field(default_factory=list)
    sku_metrics: pd.DataFrame = field(default_factory=pd.DataFrame)

    # Новое: явные предупреждения по несовместимости данных
    schema_warnings: list[SchemaWarning] = field(default_factory=list)


def detect_alerts(metrics: pd.DataFrame, sales: pd.DataFrame) -> list[Alert]:
    alerts: list[Alert] = []

    # --- 1. Высокий % возвратов (статистический порог) ---
    rr = metrics["return_rate"].dropna()
    if not rr.empty:
        q3 = rr.quantile(0.75)
        iqr = rr.quantile(0.75) - rr.quantile(0.25)
        rr_threshold = float(q3 + cfg.RETURN_RATE_IQR_MULTIPLIER * iqr)
    else:
        rr_threshold = float("inf")

    for _, row in metrics.iterrows():
        if pd.notna(row["return_rate"]) and row["return_rate"] >= rr_threshold:
            alerts.append(
                Alert(
                    sku=str(row["sku"]),
                    тип="высокий_процент_возвратов",
                    severity="high",
                    сообщение=(
                        f"{row['название_товара']}: возврат {row['return_rate']:.1%} "
                        f"({int(row['возвраты'])}/{int(row['продано_штук'])} шт.), "
                        f"порог {rr_threshold:.1%}"
                    ),
                )
            )

    # --- 2. Низкие продажи (нижний квартиль по штукам за период) ---
    units_q1 = metrics["продано_штук"].quantile(0.25)
    for _, row in metrics.iterrows():
        if row["продано_штук"] < units_q1:
            alerts.append(
                Alert(
                    sku=str(row["sku"]),
                    тип="низкие_продажи",
                    severity="medium",
                    сообщение=(
                        f"{row['название_товара']}: {int(row['продано_штук'])} шт. "
                        f"(ниже Q1={units_q1:.1f})"
                    ),
                )
            )

    # --- 3. Низкий остаток (мало дней запаса) ---
    for _, row in metrics.iterrows():
        if pd.notna(row["дней_запаса"]) and row["дней_запаса"] < cfg.LOW_STOCK_DAYS_THRESHOLD:
            alerts.append(
                Alert(
                    sku=str(row["sku"]),
                    тип="низкий_остаток",
                    severity="high",
                    сообщение=(
                        f"{row['название_товара']}: остаток {int(row['остаток'])} на {row['склад']}, "
                        f"запаса ~{row['дней_запаса']:.1f} дн. (порог {cfg.LOW_STOCK_DAYS_THRESHOLD} дн.)"
                    ),
                )
            )

    # --- 4. Резкое снижение продаж (7д vs 7д, только если база > 0) ---
    for _, row in metrics.iterrows():
        chg = row["изменение_продаж_%"]
        if (
            pd.notna(chg)
            and row["ср_день_предыдущие_7"] > 0
            and chg <= -cfg.SALES_DROP_PCT_THRESHOLD
        ):
            alerts.append(
                Alert(
                    sku=str(row["sku"]),
                    тип="резкое_снижение_продаж",
                    severity="medium",
                    сообщение=(
                        f"{row['название_товара']}: ср. {row['ср_день_последние_7']:.1f} шт/день "
                        f"vs {row['ср_день_предыдущие_7']:.1f} ({chg:+.0f}%)"
                    ),
                )
            )

    # --- 5. Отсутствие продаж в последние 3 дня (при наличии продаж ранее в периоде) ---
    max_date = sales["дата"].max()
    recent_start = max_date - pd.Timedelta(days=2)
    recent = (
        sales[sales["дата"] >= recent_start]
        .groupby("sku")["продано_штук"]
        .sum()
    )
    all_skus = set(metrics["sku"])
    for sku in all_skus:
        recent_units = recent.get(sku, 0)
        total = metrics.loc[metrics["sku"] == sku, "продано_штук"].iloc[0]
        if total > 0 and recent_units == 0:
            name = metrics.loc[metrics["sku"] == sku, "название_товара"].iloc[0]
            alerts.append(
                Alert(
                    sku=str(sku),
                    тип="нет_продаж_3_дня",
                    severity="medium",
                    сообщение=f"{name}: 0 продаж за последние 3 дня при {int(total)} шт. за период",
                )
            )

    # --- 6. Аномалии: низкая конверсия / высокая выручка за штуку ---
    conv = metrics["конверсия"].dropna()
    if not conv.empty:
        conv_low, _ = iqr_bounds(conv, cfg.CONVERSION_IQR_MULTIPLIER)
    else:
        conv_low = float("-inf")

    rpu = metrics["выручка_за_штуку"].dropna()
    if not rpu.empty:
        _, rpu_high = iqr_bounds(rpu, cfg.REVENUE_PER_UNIT_IQR_MULTIPLIER)
    else:
        rpu_high = float("inf")

    for _, row in metrics.iterrows():
        if pd.notna(row["конверсия"]) and row["конверсия"] < conv_low:
            alerts.append(
                Alert(
                    sku=str(row["sku"]),
                    тип="аномально_низкая_конверсия",
                    severity="low",
                    сообщение=(
                        f"{row['название_товара']}: конверсия {row['конверсия']:.2%} "
                        f"(ниже порога {conv_low:.2%})"
                    ),
                )
            )
        if pd.notna(row["выручка_за_штуку"]) and row["выручка_за_штуку"] > rpu_high:
            alerts.append(
                Alert(
                    sku=str(row["sku"]),
                    тип="аномальная_выручка_за_единицу",
                    severity="low",
                    сообщение=(
                        f"{row['название_товара']}: {row['выручка_за_штуку']:,.0f} ₽/шт. "
                        f"(выше порога {rpu_high:,.0f})"
                    ),
                )
            )

    return alerts


def identify_problematic(metrics: pd.DataFrame, alerts: list[Alert]) -> list[str]:
    bad_types = {
        "высокий_процент_возвратов",
        "низкий_остаток",
        "резкое_снижение_продаж",
        "нет_продаж_3_дня",
        "низкие_продажи",
    }
    skus = {a.sku for a in alerts if a.тип in bad_types and a.severity in ("high", "medium")}
    return sorted(skus)


def analyze_data() -> AnalysisResult:
    data = load_inputs_with_validation()
    sales, returns, stock, campaign = data["sales"], data["returns"], data["stock"], data["campaign"]
    schema_warnings: list[SchemaWarning] = data["schema_warnings"]

    metrics = build_sku_metrics(sales, returns, stock)
    alerts = detect_alerts(metrics, sales)
    problematic = identify_problematic(metrics, alerts)

    period_start = sales["дата"].min().strftime("%Y-%m-%d")
    period_end = sales["дата"].max().strftime("%Y-%m-%d")

    total_revenue = float(sales["выручка"].sum())
    total_units = int(sales["продано_штук"].sum())
    total_returns = int(returns["количество_возвратов"].sum())

    top_rev = (
        metrics.nlargest(cfg.TOP_N, "выручка")[["sku", "название_товара", "выручка", "продано_штук"]]
        .to_dict("records")
    )
    top_units = (
        metrics.nlargest(cfg.TOP_N, "продано_штук")[["sku", "название_товара", "продано_штук", "выручка"]]
        .to_dict("records")
    )

    # Сводка по категориям (категория в данных меняется у SKU по дням — берём режим)
    sales_cat = sales.copy()
    cat_agg = (
        sales_cat.groupby("категория", as_index=False)
        .agg(выручка=("выручка", "sum"), продано_штук=("продано_штук", "sum"))
        .sort_values("выручка", ascending=False)
    )
    category_summary = cat_agg.to_dict("records")

    ret_reasons = (
        returns.groupby("причина_возврата", as_index=False)["количество_возвратов"]
        .sum()
        .sort_values("количество_возвратов", ascending=False)
        .head(5)
        .to_dict("records")
    )

    return AnalysisResult(
        period_start=period_start,
        period_end=period_end,
        campaign=campaign,
        total_revenue=total_revenue,
        total_units=total_units,
        total_returns=total_returns,
        overall_return_rate=total_returns / total_units if total_units else 0,
        top_by_revenue=top_rev,
        top_by_units=top_units,
        problematic_skus=problematic,
        category_summary=category_summary,
        top_return_reasons=ret_reasons,
        alerts=alerts,
        sku_metrics=metrics,
        schema_warnings=schema_warnings,
    )

