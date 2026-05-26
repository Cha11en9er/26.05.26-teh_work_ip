from pathlib import Path

# Корневая папка задания (где лежат sales.csv, returns.csv и т.д.)
BASE_DIR = Path(__file__).resolve().parent

# Папка с входными файлами (была вынесена при рефакторинге файловой системы)
INPUT_DIR = BASE_DIR / "data"

# Входные файлы
SALES_FILE = INPUT_DIR / "sales.csv"
RETURNS_FILE = INPUT_DIR / "returns.csv"
STOCK_FILE = INPUT_DIR / "stock.csv"
CAMPAIGN_FILE = INPUT_DIR / "campaign_info.txt"

# Папка с результатами (создаётся автоматически)
OUTPUT_DIR = BASE_DIR / "output"

# Единственный итоговый файл отчёта (structured report в Excel)
OUTPUT_EXCEL = OUTPUT_DIR / "отчет.xlsx"

# Высокий % возвратов: выше 3-го квартиля + 0.5 * IQR по всем SKU
# (статистический выброс, а не фиксированные 15% — у всех SKU возвраты ~14–26%)
RETURN_RATE_IQR_MULTIPLIER = 0.5

# Низкие продажи: суммарные штуки за период ниже 1-го квартиля по каталогу
LOW_SALES_USE_QUANTILE = True

# Низкий остаток: запаса хватит менее чем на N дней при текущем темпе продаж (продажи/30)
LOW_STOCK_DAYS_THRESHOLD = 7

# Резкое падение: сравниваем среднесуточные продажи за последние 7 дней
# с предыдущими 7 днями; алерт если падение больше этого % (и база > 0)
SALES_DROP_PCT_THRESHOLD = 35

# Аномально низкая конверсия (штуки / сессии): ниже Q1 - 1.5*IQR
CONVERSION_IQR_MULTIPLIER = 1.5

# Аномальная выручка за единицу: выше Q3 + 1.5*IQR (дорогие единичные продажи)
REVENUE_PER_UNIT_IQR_MULTIPLIER = 1.5

# Топ-N товаров в отчёте
TOP_N = 5
