"""
项目三 · 留存分析 —— 参考答案

每题一个 SQL 字符串。judge 时会把你的结果和这里的结果逐格比对，
所以是「比结果」不是「比写法」，写法等价就能过。
"""

ANSWERS = {

1: """
SELECT COUNT(*)                                AS 记录数,
       COUNT(DISTINCT 客户ID)                  AS 客户数,
       COUNT(DISTINCT 订单号)                  AS 订单数,
       MIN(日期)                               AS 最早日期,
       MAX(日期)                               AS 最晚日期,
       ROUND(SUM(金额), 2)                     AS 总金额
FROM transactions
""",

2: """
SELECT DISTINCT 客户ID AS user_id, 日期 AS dt
FROM transactions
ORDER BY user_id, dt
""",

3: """
WITH f AS (
    SELECT 客户ID, MIN(日期) AS first_dt
    FROM transactions GROUP BY 客户ID
),
j AS (
    SELECT f.客户ID, f.first_dt,
           MAX(CASE WHEN t.日期 = f.first_dt + 1 THEN 1 ELSE 0 END) AS d1
    FROM f LEFT JOIN transactions t ON t.客户ID = f.客户ID
    GROUP BY f.客户ID, f.first_dt
)
SELECT COUNT(*)                        AS 客户数,
       SUM(d1)                         AS 次日留存人数,
       ROUND(SUM(d1) * 100.0 / COUNT(*), 2) AS 次日留存率
FROM j
""",

4: """
WITH f AS (
    SELECT 客户ID, MIN(日期) AS first_dt
    FROM transactions GROUP BY 客户ID
),
j AS (
    SELECT f.客户ID, f.first_dt,
           MAX(CASE WHEN t.日期 = f.first_dt + 1  THEN 1 ELSE 0 END) AS d1,
           MAX(CASE WHEN t.日期 = f.first_dt + 7  THEN 1 ELSE 0 END) AS d7,
           MAX(CASE WHEN t.日期 = f.first_dt + 30 THEN 1 ELSE 0 END) AS d30
    FROM f LEFT JOIN transactions t ON t.客户ID = f.客户ID
    GROUP BY f.客户ID, f.first_dt
)
SELECT COUNT(*)                                AS 客户数,
       SUM(d1)                                 AS d1人数,
       ROUND(SUM(d1)  * 100.0 / COUNT(*), 2)   AS "D1留存率",
       SUM(d7)                                 AS d7人数,
       ROUND(SUM(d7)  * 100.0 / COUNT(*), 2)   AS "D7留存率",
       SUM(d30)                                AS d30人数,
       ROUND(SUM(d30) * 100.0 / COUNT(*), 2)   AS "D30留存率"
FROM j
""",

5: """
WITH f AS (
    SELECT 客户ID, MIN(日期) AS first_dt
    FROM transactions GROUP BY 客户ID
),
m AS (
    SELECT f.客户ID, date_diff('month', f.first_dt, t.日期) AS n
    FROM f JOIN transactions t ON t.客户ID = f.客户ID
)
SELECT n                                            AS 第N月,
       COUNT(DISTINCT 客户ID)                       AS 活跃客户数,
       ROUND(COUNT(DISTINCT 客户ID) * 100.0
             / (SELECT COUNT(*) FROM f), 1)         AS 留存率
FROM m
WHERE n BETWEEN 0 AND 6
GROUP BY n
ORDER BY n
""",

6: """
WITH f AS (
    SELECT 客户ID, MIN(日期) AS first_dt
    FROM transactions GROUP BY 客户ID
),
m AS (
    SELECT f.客户ID,
           strftime(f.first_dt, '%Y-%m')                     AS cohort,
           date_diff('month', f.first_dt, t.日期)             AS n
    FROM f JOIN transactions t ON t.客户ID = f.客户ID
)
SELECT cohort,
       COUNT(DISTINCT 客户ID) AS 规模,
       ROUND(COUNT(DISTINCT CASE WHEN n = 1 THEN 客户ID END) * 100.0
             / COUNT(DISTINCT 客户ID), 1) AS "M1留存率",
       ROUND(COUNT(DISTINCT CASE WHEN n = 2 THEN 客户ID END) * 100.0
             / COUNT(DISTINCT 客户ID), 1) AS "M2留存率",
       ROUND(COUNT(DISTINCT CASE WHEN n = 3 THEN 客户ID END) * 100.0
             / COUNT(DISTINCT 客户ID), 1) AS "M3留存率"
FROM m
GROUP BY cohort
ORDER BY cohort
""",

7: """
WITH s AS (
    SELECT date_diff('day',
                     LAG(dt) OVER (PARTITION BY user_id ORDER BY dt),
                     dt) AS gap
    FROM daily_active
)
SELECT gap        AS 间隔天数,
       COUNT(*)   AS 人次
FROM s
WHERE gap IS NOT NULL
GROUP BY gap
ORDER BY gap
LIMIT 15
""",

8: """
WITH f AS (
    SELECT 客户ID, MIN(日期) AS first_dt
    FROM transactions GROUP BY 客户ID
),
s AS (
    SELECT strftime(first_dt, '%Y-%m') AS cohort,
           COUNT(*)                    AS 规模,
           date_diff('month',
                     date_trunc('month', MIN(first_dt)),
                     (SELECT MAX(日期) FROM transactions)) AS 可观察月数
    FROM f
    GROUP BY 1
)
SELECT cohort, 规模, 可观察月数
FROM s
ORDER BY cohort
""",

}


考点 = {
1: dict(
    标题="认识你的数据",
    技能="COUNT / COUNT(DISTINCT) / MIN / MAX / SUM",
    要点="三种 COUNT 的区别在这里一次用全：`COUNT(*)` 数行，"
         "`COUNT(DISTINCT 客户ID)` 数人，`COUNT(DISTINCT 订单号)` 数单。"
         "392,692 行明细只对应 18,532 张订单、4,338 个客户——"
         "**做分析前先确认「一行到底是什么」**，否则后面所有比率都会算错。",
),
2: dict(
    标题="从交易明细到「人 × 天」",
    技能="DISTINCT（去重的本质是改变粒度）",
    要点="留存分析的全部前提就是这张表：一行 = 某人在某天出现过。"
         "注意 `ORDER BY user_id, dt` 不只是为了好看——"
         "后面 `LAG` 算间隔时，顺序决定结果对错。",
),
3: dict(
    标题="次日留存率（教科书口径）",
    技能="MIN + 自连接 + CASE WHEN + 留存率公式",
    要点="留存的通用套路只有三步：① `MIN` 找出每个人的起点 ② 判断起点之后第 N 天有没有动静 "
         "③ 分子 ÷ 分母。`LEFT JOIN` 不能写成 `JOIN`，否则「从没回来」的人会被直接剔除，"
         "分母变小、留存率虚高。",
),
4: dict(
    标题="7 日 / 30 日留存（先别急着往下走）",
    技能="多指标一次聚合",
    要点="先记住一个容易搞混的点：**只有「累计留存」必须单调，"
         "「精确第 N 天」不必单调。**"
         "「第 1 天当天正好回来」和「第 7 天当天正好回来」是两拨不同的人，"
         "所以 D1=0.78% 小于 D7=1.5% 本身不矛盾。\n\n"
         "但这两个数都在 1% 上下，说明**日粒度对这个业务没有意义**——"
         "零售客户的购买周期是月级，没有人隔天再下单。"
         "真正的判断依据不是「数字大小好不好看」，而是「这个粒度符合业务节奏吗」。",
),
5: dict(
    标题="换成月粒度，曲线才正常",
    技能="date_diff('month', ...) + 分组聚合",
    要点="把粒度从「天」换成「月」，曲线立刻变成 100 → 22.5 → 21.7 → 21.4 → 20.9 → 20.2 → 18.5，"
         "单调、平滑、可解释。**同一个指标，粒度选错就全是噪声。**\n\n"
         "顺带补一个累计口径作对照（不需要你写，但要知道）："
         "「首购后 N 日内曾再购」= 1 日 0.78% → 7 日 5.35% → 30 日 18.72% → 90 日 42.21% → 全期 64.32%，"
         "这条才是严格单调递增的。两种口径差 20 倍，报告里必须写清用的是哪个。",
),
6: dict(
    标题="同期群（Cohort）留存矩阵",
    技能="CASE WHEN 条件聚合 + 分组",
    要点="横向看是「某一批人随时间衰减」，纵向看是「不同批次谁更健康」。"
         "2010-12 那批 36.6% 明显高于后面各月的 20% 上下，"
         "两个原因叠在一起：它落在**圣诞旺季**，而且它是数据窗口的第一个月（左截断）。"
         "细节见 Q8。",
),
7: dict(
    标题="复购间隔（第一个窗口函数）",
    技能="LAG() OVER (PARTITION BY ... ORDER BY ...) + 外层 GROUP BY",
    要点="`LAG(dt)` 取「按时间排序后的上一行」，`PARTITION BY user_id` 保证只在同一个人内部取。"
         "这一句就是全部窗口函数的心法：**分组 + 排序 + 取邻行**。\n\n"
         "重点看结果：间隔 7 天有 411 人次、14 天有 358 人次，明显高于相邻的 6 天(306)和 8 天(286)。"
         "**这是周度采购习惯直接印在数据上。**"
         "窗口函数算出来的不只是数字，是业务的形状——这句话面试时可以直接用。",
),
8: dict(
    标题="找出「不可信」的那些 cohort",
    技能="date_diff + 子查询 + 分组",
    要点="数据截止 2011-12-09，所以 2011-12 那批只有 9 天可观察，M1 必然是 0；"
         "2011-11 那批看不到 M2；2011-10 看不到 M3。这叫**右删失**。"
         "把「可观察月数」算出来贴在矩阵旁边，才知道哪几个格子能信、哪几个必须留空。"
         "**报告里留空比填 0 诚实。**",
),
}
