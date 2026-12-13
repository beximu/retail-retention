"""
项目三 · 留存分析 —— 01 建库
================================================
把 UCI Online Retail 原始 xlsx 清洗后写入 DuckDB，供 notebook 里的 SQL 题目使用。

数据集来源
----------
UCI Machine Learning Repository
  "Online Retail"  (Dataset ID 352)
  https://archive.ics.uci.edu/ml/datasets/online+retail
  英国某在线零售商 2010-12-01 ~ 2011-12-09 的全部交易明细，541,909 行

为什么用这个数据集
------------------
1. 真实交易数据（不是模拟生成），可公开引用、面试可查证
2. 有 客户ID + 精确到分钟的 交易时间 → 能算出「某客户某天是否活跃」
3. 4,000+ 客户、1 年跨度 → 够做同期群(cohort)分析
4. 自带脏数据（退货、缺客户ID、负数量、重复行）→ 天然包含清洗环节

运行
----
    cd 项目三_留存分析
    python 01_build_db.py
"""
import sys
from pathlib import Path

import duckdb
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
pd.set_option("display.width", 200)

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
DB = HERE / "retail.duckdb"
SRC = DATA / "Online_Retail.xlsx"

if not SRC.exists():
    sys.exit(f"找不到源文件：{SRC}\n请先把 Online_Retail.xlsx 放进 data/ 目录。")

print("=" * 70)
print("读取原始文件 …（54 万行 xlsx，需要 1-2 分钟）")
raw = pd.read_excel(SRC, engine="openpyxl")
原始行数 = len(raw)
print(f"原始形状：{raw.shape[0]:,} 行 × {raw.shape[1]} 列")
print(f"列名：{raw.columns.tolist()}")
print()

# ---------------------------------------------------------------- 清洗
# 每一步都记账，最后打印出来。清洗不能「悄悄做完」，必须知道丢了多少、为什么丢。
记录 = []
当前 = len(raw)
记录.append(("原始数据", 当前, "—"))

# 1) 缺 客户ID —— 无法归属到人，留存分析用不上
raw["CustomerID"] = pd.to_numeric(raw["CustomerID"], errors="coerce")
n_before = len(raw)
raw = raw[raw["CustomerID"].notna()]
记录.append(("剔除缺 CustomerID", len(raw), f"−{n_before - len(raw):,}"))

# 2) 订单号以 C 开头 = Cancellation，是退货/取消单
n_before = len(raw)
is_cancel = raw["InvoiceNo"].astype(str).str.upper().str.startswith("C")
raw = raw[~is_cancel]
记录.append(("剔除退货单(InvoiceNo 以 C 开头)", len(raw), f"−{n_before - len(raw):,}"))

# 3) 数量 <= 0 或 单价 <= 0 —— 赠品、内部调拨、异常录入
n_before = len(raw)
raw = raw[(raw["Quantity"] > 0) & (raw["UnitPrice"] > 0)]
记录.append(("剔除数量≤0 或单价≤0", len(raw), f"−{n_before - len(raw):,}"))

# 4) 整行重复
n_before = len(raw)
raw = raw.drop_duplicates()
记录.append(("剔除整行重复", len(raw), f"−{n_before - len(raw):,}"))

# 5) 商品名缺失（不影响留存，但影响后面的品类分析，先补齐为空串）
raw["Description"] = raw["Description"].fillna("(无描述)")

print("清洗流水账")
print("-" * 70)
print(f"{'步骤':<34}{'剩余行数':>10}{'变化':>12}")
for 步骤, 剩余, 变化 in 记录:
    print(f"{步骤:<34}{剩余:>10,}{变化:>12}")
print(f"{'→ 保留率':<34}{len(raw)/原始行数*100:>9.1f}%")
print()

# ---------------------------------------------------------------- 派生字段
df = pd.DataFrame({
    "客户ID": raw["CustomerID"].astype("int64"),
    "订单号": raw["InvoiceNo"].astype(str),
    "商品编码": raw["StockCode"].astype(str),
    "商品名": raw["Description"].astype(str),
    "数量": raw["Quantity"].astype("int64"),
    "单价": raw["UnitPrice"].astype("float64"),
})
df["金额"] = (df["数量"] * df["单价"]).round(2)
df["交易时间"] = pd.to_datetime(raw["InvoiceDate"])
df["日期"] = df["交易时间"].dt.normalize()
df["国家"] = raw["Country"].astype(str)

print("清洗后数据概况")
print("-" * 70)
print(f"  交易明细      {len(df):,} 行")
print(f"  客户数        {df['客户ID'].nunique():,}")
print(f"  订单数        {df['订单号'].nunique():,}")
print(f"  日期范围      {df['日期'].min().date()} → {df['日期'].max().date()}"
      f"（{(df['日期'].max() - df['日期'].min()).days + 1} 天）")
print(f"  国家/地区数   {df['国家'].nunique()}")
print(f"  总金额        {df['金额'].sum():,.2f}")
print()

# 「人 × 天」表：留存分析的原子事实表
活跃 = (df[["客户ID", "日期"]]
        .drop_duplicates()
        .rename(columns={"客户ID": "user_id", "日期": "dt"})
        .sort_values(["user_id", "dt"])
        .reset_index(drop=True))
print(f"活跃表（人 × 天）  {len(活跃):,} 行 "
      f"→ 平均每个客户活跃 {len(活跃)/df['客户ID'].nunique():.2f} 天")
print()

# ---------------------------------------------------------------- 写库
if DB.exists():
    DB.unlink()

con = duckdb.connect(str(DB))
# 日期必须存成 DATE 而不是 TIMESTAMP，否则 `日期 + 1` 会报
# 「No function matches +(TIMESTAMP, INTEGER)」——只剩小时精度没意义
con.execute("CREATE TABLE transactions AS "
            "SELECT 客户ID, 订单号, 商品编码, 商品名, 数量, 单价, 金额, "
            "       交易时间, CAST(日期 AS DATE) AS 日期, 国家 FROM df")
con.execute("CREATE TABLE daily_active AS "
            "SELECT user_id, CAST(dt AS DATE) AS dt FROM 活跃")

# 表注释（DuckDB 支持 COMMENT ON）
con.execute("COMMENT ON TABLE transactions IS '清洗后的交易明细：一行 = 一个订单里的一件商品'")
con.execute("COMMENT ON TABLE daily_active IS '人×天去重表：一行 = 某客户在某天有过交易'")

print("=" * 70)
print(f"已写入 {DB.name}")
print()
for (t,) in con.execute("SHOW TABLES").fetchall():
    n = con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
    cols = [r[0] for r in con.execute(f'DESCRIBE "{t}"').fetchall()]
    print(f"  {t:<16}{n:>9,} 行")
    print(f"  {'':<16}{', '.join(cols)}")
    print()
con.close()

print("下一步：jupyter-lab → 打开 02_retention_analysis.ipynb")
