"""
项目三 · 第 4 步：流失预警（RFM 三特征 + 逻辑回归）

前 8 步做的是「描述」：留存率多少、曲线长什么样、流失线该定在第几天。
这一步做「预测」：在客户流失之前把他挑出来，交给运营优先触达。

做法（时间切分，不使用未来信息）：
    历史窗口  2010-12-01 ~ 2011-09-09   只用这段时间算特征
    观察窗口  2011-09-10 ~ 2011-12-09   只用这段时间定标签（90 天内是否再下单）
    特征      R 距上次购买天数 / F 历史订单数 / M 历史金额（取对数）
    标签      1 = 观察窗口内再下单（留存），0 = 流失

对照对象：现有「30 天没下单 = 流失」的经验规则。

运行：python 03_churn_model.py
输出：控制台报告 + out/churn_risk_list.csv
"""
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

BASE = Path(__file__).resolve().parent
CUTOFF = pd.Timestamp("2011-09-10")     # 切分点：之前算特征，之后定标签
END = pd.Timestamp("2011-12-09")        # 数据截止日 → 观察窗口 90 天

con = duckdb.connect(str(BASE / "retail.duckdb"), read_only=True)
df = con.execute("SELECT 客户ID, 订单号, 日期, 金额 FROM transactions").fetchall()
df = pd.DataFrame(df, columns=["客户ID", "订单号", "日期", "金额"])
df["日期"] = pd.to_datetime(df["日期"])

hist = df[df["日期"] < CUTOFF]
future = df[df["日期"] >= CUTOFF]

# ── 特征：R / F / M ──
feat = hist.groupby("客户ID").agg(
    最近购买=("日期", "max"),
    订单数=("订单号", "nunique"),
    金额合计=("金额", "sum"),
)
feat["R"] = (CUTOFF - feat["最近购买"]).dt.days      # 距上次购买天数，越大越久没来
feat["F"] = feat["订单数"]
feat["M"] = np.log1p(feat["金额合计"])                # 金额跨 4 个数量级，取对数

# ── 标签：观察窗口内是否再下单 ──
feat["留存"] = feat.index.isin(future["客户ID"].unique()).astype(int)
X, y = feat[["R", "F", "M"]], feat["留存"]

print("=" * 78)
print(f" 切分点 {CUTOFF.date()}   历史 {hist['日期'].min().date()} ~ {(CUTOFF - pd.Timedelta(days=1)).date()}"
      f"   观察 {(END - CUTOFF).days} 天")
print("=" * 78)
print(f"\n  历史窗口内有购买记录的客户 {len(feat):,} 人")
print(f"  观察窗口内再下单（留存）  {y.sum():,} 人（{y.mean():.1%}）")
print(f"               未再下单（流失） {(1 - y).sum():,} 人（{1 - y.mean():.1%}）")
print(f"  中位数：R {feat['R'].median():.0f} 天 ｜ F {feat['F'].median():.0f} 单 ｜ M {feat['金额合计'].median():,.0f} 元")

# ── 单变量先看一遍：哪个特征真的有用 ──
print(f"\n{'─' * 78}")
print("  单变量 AUC（正类 = 流失；0.5 = 无区分力，越接近 1 越好）")
print(f"{'─' * 78}")
for 名, 列 in [("R 距上次购买天数", X["R"]), ("F 历史订单数", -X["F"]), ("M 历史金额(log)", -X["M"])]:
    print(f"  {名:<18} {roc_auc_score(1 - y, 列):.3f}")

# R 与 F 高度纠缠：越久没来的，多半是只买过一次的客户
一次 = (feat["F"] == 1)
print("\n  交叉自查：按「是否只买过一单」拆开 ——")
print(f"    只买过 1 单 {一次.sum():,} 人 ｜ R 中位 {feat.loc[一次, 'R'].median():.0f} 天 ｜ 90 天留存 {y[一次].mean():.1%}")
print(f"    买过 2 单以上 {(~一次).sum():,} 人 ｜ R 中位 {feat.loc[~一次, 'R'].median():.0f} 天 ｜ 90 天留存 {y[~一次].mean():.1%}")
print("    → R 和 F 说的是同一件事：久未出现的人，多半本来就只来过一次。所以模型里 F 的权重最大。")

# ── 训练 ──
X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.3, random_state=42, stratify=y)
模型 = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
模型.fit(X_tr, y_tr)
p_te = 模型.predict_proba(X_te)[:, 1]        # 1 = 留存概率
auc = roc_auc_score(y_te, p_te)

print(f"\n{'─' * 78}")
print(f"  逻辑回归（训练 {len(X_tr):,} / 测试 {len(X_te):,} 人）")
print(f"{'─' * 78}")
print(f"  测试集 AUC = {auc:.3f}")
for 名, c in zip(["R 距上次购买天数", "F 历史订单数   ", "M 历史金额(log)"],
                 模型.named_steps["logisticregression"].coef_[0]):
    print(f"  {名} 系数 {c:+.3f}   （正 = 提高留存概率）")

# ── 与现有规则对比 ──
真_流失 = (1 - y_te).astype(int)              # 1 = 真的流失
规则_判流失 = (X_te["R"] > 30).astype(int)    # 现有规则
模型_判流失 = (p_te < 0.5).astype(int)        # 留存概率 < 0.5 判流失

print(f"\n{'─' * 78}")
print("  同一批测试客户，两种判法的效果（都判「会不会流失」）")
print(f"{'─' * 78}")
print(f"  {'判法':<24}{'准确率':>9}{'召回率':>9}{'F1':>9}{'AUC':>9}")
print(f"  {'现有规则（R > 30 天）':<20}{precision_score(真_流失, 规则_判流失):>10.3f}"
      f"{recall_score(真_流失, 规则_判流失):>9.3f}{f1_score(真_流失, 规则_判流失):>9.3f}"
      f"{roc_auc_score(真_流失, X_te['R']):>9.3f}")
print(f"  {'模型（留存概率 < 0.5）':<18}{precision_score(真_流失, 模型_判流失):>10.3f}"
      f"{recall_score(真_流失, 模型_判流失):>9.3f}{f1_score(真_流失, 模型_判流失):>9.3f}{auc:>9.3f}")
print("\n  准确率 = 被判流失的人里真的流失的比例；召回率 = 真会流失的人里被提前揪出来的比例。")
print("  规则召回高但准确率低：R > 30 天的人很多，其中一半还会回来 —— 触达成本被浪费在这一半人身上。")

# ── 业务用法：只触达风险最高的 20% ──
全量流失概率 = 1 - 模型.predict_proba(X)[:, 1]
feat["流失概率"] = 全量流失概率
门槛 = feat["流失概率"].quantile(0.8)
高 = feat[feat["流失概率"] >= 门槛]
基率, 命中率 = 1 - y.mean(), 1 - y.loc[高.index].mean()
print(f"\n{'─' * 78}")
print(f"  按概率排序，只触达风险最高的 20%（{len(高):,} 人）")
print(f"{'─' * 78}")
print(f"  这批人实际流失率 {命中率:.1%}，全量 {基率:.1%} → 提升 {命中率 / 基率:.1f} 倍")
print(f"  同样的触达预算，盲发命中 {基率:.1%}，按模型筛命中 {命中率:.1%}。")

out = BASE / "out"
out.mkdir(exist_ok=True)
高.sort_values("流失概率", ascending=False)[["R", "F", "金额合计", "流失概率"]].to_csv(
    out / "churn_risk_list.csv", index_label="客户ID", encoding="utf-8-sig")
print(f"\n  高风险名单已写入 out/churn_risk_list.csv（{len(高):,} 行）")
