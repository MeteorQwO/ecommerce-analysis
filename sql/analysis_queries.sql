-- ============================================================================
-- 电商平台用户数据分析 — SQL 查询集
-- 数据集: Olist Brazilian E-Commerce (2016-2018)
-- 技术栈: MySQL / SQLite 兼容语法
-- ============================================================================

-- ============================================================================
-- 1. 用户复购率计算
-- 业务问题: 有多少用户进行了多次购买？复购率的变化趋势如何？
-- ============================================================================

-- 1.1 整体复购率
use olist;
WITH user_order_counts AS (
    SELECT
        c.customer_unique_id,
        COUNT(DISTINCT o.order_id) AS order_count
    FROM customers c
    INNER JOIN orders o ON c.customer_id = o.customer_id
    WHERE o.order_status = 'delivered'
    GROUP BY c.customer_unique_id
)
SELECT
    CASE
        WHEN order_count = 1 THEN '1次(新客)'
        WHEN order_count = 2 THEN '2次'
        WHEN order_count >= 3 THEN '3次及以上'
    END AS purchase_frequency,
    COUNT(*) AS user_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER(), 1) AS percentage
FROM user_order_counts
GROUP BY
    CASE
        WHEN order_count = 1 THEN '1次(新客)'
        WHEN order_count = 2 THEN '2次'
        WHEN order_count >= 3 THEN '3次及以上'
    END
ORDER BY MIN(order_count);

-- 1.2 月度复购率趋势（当月购买 >1 次的用户占比）
WITH monthly_user_orders AS (
    SELECT
        c.customer_unique_id,
        date_format(o.order_purchase_timestamp,'%Y-%m') AS order_month,
        COUNT(DISTINCT o.order_id) AS monthly_order_count
    FROM customers c
    INNER JOIN orders o ON c.customer_id = o.customer_id
    WHERE o.order_status = 'delivered'
    GROUP BY c.customer_unique_id, date_format(o.order_purchase_timestamp, '%Y-%m')
)
SELECT
    order_month,
    COUNT(*) AS total_users,
    SUM(CASE WHEN monthly_order_count > 1 THEN 1 ELSE 0 END) AS repeat_users,
    ROUND(
        SUM(CASE WHEN monthly_order_count > 1 THEN 1 ELSE 0 END) * 100.0 / COUNT(*),
        1
    ) AS repeat_rate_pct
FROM monthly_user_orders
GROUP BY order_month
ORDER BY order_month;

-- ============================================================================
-- 2. 用户留存同期群分析 (Cohort Analysis)
-- 业务问题: 用户首次购买后，第 N 个月的回购留存率是多少？
-- ============================================================================

WITH user_first_purchase AS (
    SELECT
        c.customer_unique_id,
        DATE(MIN(o.order_purchase_timestamp)) AS first_purchase_date,
        date_format(MIN(o.order_purchase_timestamp), '%Y-%m') AS cohort_month
    FROM customers c
    INNER JOIN orders o ON c.customer_id = o.customer_id
    WHERE o.order_status = 'delivered'
    GROUP BY c.customer_unique_id
),
user_retention AS (
    SELECT
        ufp.customer_unique_id,
        ufp.cohort_month,
        date_format(o.order_purchase_timestamp, '%Y-%m') AS purchase_month,
        -- 计算月份差: (year_diff * 12 + month_diff)
        (CAST(date_format(o.order_purchase_timestamp, '%Y') AS SIGNED)
         - CAST(date_format(ufp.first_purchase_date, '%Y') AS SIGNED)) * 12
        + (CAST(date_format(o.order_purchase_timestamp, '%m') AS SIGNED)
           - CAST(date_format(ufp.first_purchase_date, '%m') AS SIGNED)) AS month_number
    FROM user_first_purchase ufp
    INNER JOIN orders o ON o.customer_id IN (
        SELECT customer_id FROM customers WHERE customer_unique_id = ufp.customer_unique_id
    )
    WHERE o.order_status = 'delivered'
)
SELECT
    cohort_month,
    COUNT(DISTINCT customer_unique_id) AS cohort_size,
    COUNT(DISTINCT CASE WHEN month_number = 0 THEN customer_unique_id END) AS month_0,
    ROUND(COUNT(DISTINCT CASE WHEN month_number = 1 THEN customer_unique_id END) * 100.0
          / COUNT(DISTINCT customer_unique_id), 1) AS retention_m1_pct,
    ROUND(COUNT(DISTINCT CASE WHEN month_number = 2 THEN customer_unique_id END) * 100.0
          / COUNT(DISTINCT customer_unique_id), 1) AS retention_m2_pct,
    ROUND(COUNT(DISTINCT CASE WHEN month_number = 3 THEN customer_unique_id END) * 100.0
          / COUNT(DISTINCT customer_unique_id), 1) AS retention_m3_pct,
    ROUND(COUNT(DISTINCT CASE WHEN month_number = 6 THEN customer_unique_id END) * 100.0
          / COUNT(DISTINCT customer_unique_id), 1) AS retention_m6_pct
FROM user_retention
GROUP BY cohort_month
ORDER BY cohort_month;


-- ============================================================================
-- 3. 商品销售漏斗分析
-- 业务问题: 订单从创建到最终签收，各环节的转化率如何？
-- ============================================================================

SELECT
    COUNT(DISTINCT order_id) AS total_orders,
    COUNT(DISTINCT CASE WHEN order_status IN ('approved', 'invoiced', 'processing',
                                               'shipped', 'delivered')
                        THEN order_id END) AS approved,
    COUNT(DISTINCT CASE WHEN order_status IN ('shipped', 'delivered')
                        THEN order_id END) AS shipped,
    COUNT(DISTINCT CASE WHEN order_status = 'delivered'
                        THEN order_id END) AS delivered,
    ROUND(COUNT(DISTINCT CASE WHEN order_status IN ('approved', 'invoiced',
                        'processing', 'shipped', 'delivered') THEN order_id END)
          * 100.0 / COUNT(DISTINCT order_id), 1) AS approval_rate_pct,
    ROUND(COUNT(DISTINCT CASE WHEN order_status IN ('shipped', 'delivered')
                        THEN order_id END) * 100.0
          / COUNT(DISTINCT order_id), 1) AS shipping_rate_pct,
    ROUND(COUNT(DISTINCT CASE WHEN order_status = 'delivered' THEN order_id END)
          * 100.0 / COUNT(DISTINCT order_id), 1) AS delivery_rate_pct
FROM orders;

-- 按月查看漏斗各环节转化率趋势
WITH monthly_funnel AS (
    SELECT
        date_format(order_purchase_timestamp, '%Y-%m') AS order_month,
        COUNT(DISTINCT order_id) AS created,
        COUNT(DISTINCT CASE WHEN order_status IN ('approved', 'invoiced',
                        'processing', 'shipped', 'delivered')
                        THEN order_id END) AS approved,
        COUNT(DISTINCT CASE WHEN order_status = 'delivered'
                        THEN order_id END) AS delivered
    FROM orders
    GROUP BY date_format(order_purchase_timestamp, '%Y-%m')
)
SELECT
    order_month,
    created,
    approved,
    delivered,
    ROUND(approved * 100.0 / created, 1) AS approve_rate_pct,
    ROUND(delivered * 100.0 / NULLIF(approved, 0), 1) AS deliver_rate_pct
FROM monthly_funnel
ORDER BY order_month;


-- ============================================================================
-- 4. RFM 用户分层（纯 SQL 实现）
-- 业务问题: 不使用 Python，如何用 SQL 快速完成 RFM 分层？
-- R = Recency（最近一次购买距今天数）
-- F = Frequency（购买次数）
-- M = Monetary（消费总金额）
-- ============================================================================

WITH rfm_base AS (
    SELECT
        c.customer_unique_id,
        -- R: 距离分析截止日的天数（以数据集中最后日期 2018-10-17 为基准）
        datediff('2018-10-17', MAX(o.order_purchase_timestamp)) AS recency_days,
        -- F: 购买次数
        COUNT(DISTINCT o.order_id) AS frequency,
        -- M: 消费总金额
        SUM(COALESCE(p.payment_value, 0)) AS monetary
    FROM customers c
    INNER JOIN orders o ON c.customer_id = o.customer_id
    LEFT JOIN order_payments p ON o.order_id = p.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY c.customer_unique_id
),
rfm_scored AS (
    SELECT
        customer_unique_id,
        recency_days,
        frequency,
        monetary,
        -- R 分值: 越低越好（越近越高分），NTILE(5) 分成 5 组
        NTILE(5) OVER (ORDER BY recency_days ASC) AS r_score,
        -- F 分值: 越高越好
        NTILE(5) OVER (ORDER BY frequency DESC) AS f_score,
        -- M 分值: 越高越好
        NTILE(5) OVER (ORDER BY monetary DESC) AS m_score
    FROM rfm_base
    WHERE monetary > 0
)
SELECT
    customer_unique_id,
    r_score,
    f_score,
    m_score,
    (r_score + f_score + m_score) AS rfm_total,
    ROUND(monetary, 2) AS monetary,
    frequency,
    recency_days,
    -- 用户分层标签
    CASE
        WHEN (r_score + f_score + m_score) >= 13 THEN '高价值用户'
        WHEN r_score >= 4 AND f_score >= 4 THEN '忠诚用户'
        WHEN r_score >= 4 AND f_score <= 2 THEN '新用户/潜在流失'
        WHEN r_score <= 2 AND f_score >= 4 THEN '沉睡高价值用户'
        WHEN r_score <= 2 AND f_score <= 2 AND m_score >= 3 THEN '流失高消费用户'
        ELSE '一般用户'
    END AS user_segment
FROM rfm_scored
ORDER BY rfm_total DESC;

-- RFM 各分层用户数统计
WITH rfm_base AS (
    SELECT
        c.customer_unique_id,
        -- R: 距离分析截止日的天数（以数据集中最后日期 2018-10-17 为基准）
        datediff('2018-10-17', MAX(o.order_purchase_timestamp)) AS recency_days,
        -- F: 购买次数
        COUNT(DISTINCT o.order_id) AS frequency,
        -- M: 消费总金额
        SUM(COALESCE(p.payment_value, 0)) AS monetary
    FROM customers c
    INNER JOIN orders o ON c.customer_id = o.customer_id
    LEFT JOIN order_payments p ON o.order_id = p.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY c.customer_unique_id
),
rfm_scored AS (
    SELECT
        customer_unique_id,
        recency_days,
        frequency,
        monetary,
        -- R 分值: 越低越好（越近越高分），NTILE(5) 分成 5 组
        NTILE(5) OVER (ORDER BY recency_days ASC) AS r_score,
        -- F 分值: 越高越好
        NTILE(5) OVER (ORDER BY frequency DESC) AS f_score,
        -- M 分值: 越高越好
        NTILE(5) OVER (ORDER BY monetary DESC) AS m_score
    FROM rfm_base
    WHERE monetary > 0
),
rfm_segments AS (
    -- ... (同上子查询, 此处省略, 实际文件中包含完整查询)
    SELECT
        CASE
            WHEN (r_score + f_score + m_score) >= 13 THEN '高价值用户'
            WHEN r_score >= 4 AND f_score >= 4 THEN '忠诚用户'
            WHEN r_score >= 4 AND f_score <= 2 THEN '新用户/潜在流失'
            WHEN r_score <= 2 AND f_score >= 4 THEN '沉睡高价值用户'
            WHEN r_score <= 2 AND f_score <= 2 AND m_score >= 3 THEN '流失高消费用户'
            ELSE '一般用户'
        END AS user_segment
    FROM rfm_scored
)
SELECT
    user_segment,
    COUNT(*) AS user_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER(), 1) AS percentage
FROM rfm_segments
GROUP BY user_segment
ORDER BY user_count DESC;


-- ============================================================================
-- 5. 物流时效对评分的影响
-- 业务问题: 物流延迟是否显著影响用户的评价评分？
-- ============================================================================

WITH delivery_analysis AS (
    SELECT
        o.order_id,
        o.order_status,
        -- 实际送达时间 vs 预估送达时间
        datediff(o.order_delivered_customer_date, o.order_estimated_delivery_date) AS delivery_delay_days,
        -- 实际物流耗时
        datediff(o.order_delivered_customer_date, o.order_purchase_timestamp) AS delivery_duration_days,
        r.review_score
    FROM orders o
    INNER JOIN order_reviews r ON o.order_id = r.order_id
    WHERE o.order_status = 'delivered'
        AND o.order_delivered_customer_date IS NOT NULL
        AND o.order_estimated_delivery_date IS NOT NULL
)
SELECT
    CASE
        WHEN delivery_delay_days <= -5 THEN '提前5天以上'
        WHEN delivery_delay_days <= -1 THEN '提前1-5天'
        WHEN delivery_delay_days <= 0 THEN '准时'
        WHEN delivery_delay_days <= 3 THEN '延迟1-3天'
        WHEN delivery_delay_days <= 7 THEN '延迟4-7天'
        ELSE '延迟7天以上'
    END AS delivery_performance,
    COUNT(*) AS order_count,
    ROUND(AVG(review_score), 2) AS avg_review_score,
    ROUND(SUM(CASE WHEN review_score <= 2 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) AS negative_rate_pct,
    ROUND(AVG(delivery_duration_days), 1) AS avg_delivery_days
FROM delivery_analysis
GROUP BY
    CASE
        WHEN delivery_delay_days <= -5 THEN '提前5天以上'
        WHEN delivery_delay_days <= -1 THEN '提前1-5天'
        WHEN delivery_delay_days <= 0 THEN '准时'
        WHEN delivery_delay_days <= 3 THEN '延迟1-3天'
        WHEN delivery_delay_days <= 7 THEN '延迟4-7天'
        ELSE '延迟7天以上'
    END
ORDER BY MIN(delivery_delay_days);


-- ============================================================================
-- 6. 各州 GMV 与客单价排名
-- 业务问题: 巴西各州的 GMV 表现如何？客单价有何差异？
-- ============================================================================

WITH state_gmv AS (
    SELECT
        c.customer_state,
        COUNT(DISTINCT o.order_id) AS order_count,
        COUNT(DISTINCT c.customer_unique_id) AS customer_count,
        SUM(oi.price) AS total_gmv,
        ROUND(SUM(oi.price) / COUNT(DISTINCT o.order_id), 2) AS avg_order_value,
        ROUND(SUM(oi.price) / COUNT(DISTINCT c.customer_unique_id), 2) AS avg_revenue_per_user,
        ROUND(AVG(oi.price), 2) AS avg_item_price
    FROM customers c
    INNER JOIN orders o ON c.customer_id = o.customer_id
    INNER JOIN order_items oi ON o.order_id = oi.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY c.customer_state
)
SELECT
    customer_state,
    order_count,
    customer_count,
    ROUND(total_gmv, 2) AS total_gmv,
    avg_order_value,
    avg_revenue_per_user,
    avg_item_price,
    RANK() OVER (ORDER BY total_gmv DESC) AS gmv_rank,
    RANK() OVER (ORDER BY avg_order_value DESC) AS aov_rank,
    ROUND(total_gmv * 100.0 / SUM(total_gmv) OVER(), 1) AS gmv_share_pct
FROM state_gmv
ORDER BY total_gmv DESC;


-- ============================================================================
-- 7. 支付方式偏好分析
-- 业务问题: 不同支付方式的使用频率和金额分布？
-- ============================================================================

SELECT
    payment_type,
    COUNT(DISTINCT order_id) AS order_count,
    COUNT(*) AS transaction_count,
    COUNT(*) * 1.0 / COUNT(DISTINCT order_id) AS avg_installments_per_order,
    ROUND(AVG(payment_installments), 1) AS avg_installments,
    ROUND(SUM(payment_value), 2) AS total_payment_value,
    ROUND(AVG(payment_value), 2) AS avg_payment_value,
    ROUND(SUM(payment_value) * 100.0 / SUM(SUM(payment_value)) OVER(), 1) AS value_share_pct
FROM order_payments
GROUP BY payment_type
ORDER BY total_payment_value DESC;


-- ============================================================================
-- 8. 品类销售分析
-- 业务问题: 哪些品类的 GMV 最高？TOP 品类贡献了多少份额？
-- ============================================================================

WITH category_sales AS (
    SELECT
        t.product_category_name_english AS category,
        COUNT(DISTINCT o.order_id) AS order_count,
        SUM(oi.price) AS gmv,
        COUNT(DISTINCT oi.product_id) AS product_count,
        ROUND(AVG(oi.price), 2) AS avg_price
    FROM order_items oi
    INNER JOIN orders o ON oi.order_id = o.order_id
    INNER JOIN products p ON oi.product_id = p.product_id
    LEFT JOIN product_category_name_translation t
        ON p.product_category_name = t.product_category_name
    WHERE o.order_status = 'delivered'
    GROUP BY t.product_category_name_english
),
category_with_total AS (
    SELECT
        *,
        SUM(gmv) OVER() AS total_gmv   -- 计算所有品类的总GMV
    FROM category_sales
)
SELECT
    category,
    order_count,
    ROUND(gmv, 2) AS gmv,
    avg_price,
    -- 单个品类的GMV占比
    ROUND(gmv * 100.0 / total_gmv, 1) AS gmv_share_pct,
    -- 按GMV降序累计占比（不再嵌套窗口函数）
    ROUND(SUM(gmv * 100.0 / total_gmv) OVER (ORDER BY gmv DESC), 1) AS cumulative_share_pct,
    RANK() OVER (ORDER BY gmv DESC) AS rk
FROM category_with_total
ORDER BY gmv DESC;
