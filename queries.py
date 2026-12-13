"""
项目三 · 留存分析 —— 全部查询

按分析步骤编号存档，notebook 里通过 run(n) 执行第 n 步。
每个查询独立可跑，不依赖上一步的临时表。
"""

QUERIES = {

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
