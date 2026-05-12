# Olist Brazilian E-Commerce 数据集内容报告

> 生成日期: 2026-05-11 | 数据时间范围: 2016-09 ~ 2018-10

---

## 总览

| # | 表名 | 文件 | 行数 | 列数 | 说明 |
|---|------|------|------|------|------|
| 1 | orders | olist_orders_dataset.csv | 99,441 | 8 | 订单主表 |
| 2 | customers | olist_customers_dataset.csv | 99,441 | 5 | 客户信息 |
| 3 | order_items | olist_order_items_dataset.csv | 112,650 | 7 | 订单商品明细 |
| 4 | order_payments | olist_order_payments_dataset.csv | 103,886 | 5 | 支付记录 |
| 5 | order_reviews | olist_order_reviews_dataset.csv | 99,224 | 7 | 用户评价 |
| 6 | products | olist_products_dataset.csv | 32,951 | 9 | 商品信息 |
| 7 | sellers | olist_sellers_dataset.csv | 3,095 | 4 | 卖家信息 |
| 8 | geolocation | olist_geolocation_dataset.csv | 1,000,163 | 5 | 巴西地理邮编经纬度 |
| 9 | category_translation | product_category_name_translation.csv | 71 | 2 | 品类名称英译 |

**数据关系**:
- 1 个客户 → 多个订单 (orders.customer_id → customers.customer_id)
- 1 个订单 → 多个商品 (orders.order_id → order_items.order_id)
- 1 个订单 → 多笔支付 (orders.order_id → order_payments.order_id)
- 1 个订单 → 多条评价 (orders.order_id → order_reviews.order_id)
- 1 个商品属于 1 个品类 (products.product_category_name → category_translation.product_category_name)
- 商品 / 客户 / 卖家通过 zip_code_prefix 关联地理位置

---

## 1. orders — 订单主表

**文件**: `olist_orders_dataset.csv` | **行数**: 99,441 | **列数**: 8

### 字段说明

| 字段 | 类型 | 非空数 | 缺失率 | 说明 |
|------|------|--------|--------|------|
| order_id | string | 99,441 | 0% | 订单ID (主键) |
| customer_id | string | 99,441 | 0% | 客户ID |
| order_status | string | 99,441 | 0% | 订单状态 |
| order_purchase_timestamp | datetime | 99,441 | 0% | 下单时间 |
| order_approved_at | datetime | 99,281 | 0.16% | 审核通过时间 |
| order_delivered_carrier_date | datetime | 97,658 | 1.79% | 交付承运商时间 |
| order_delivered_customer_date | datetime | 96,476 | 2.98% | 客户签收时间 |
| order_estimated_delivery_date | datetime | 99,441 | 0% | 预计送达日期 |

### 订单状态分布

| 状态 | 数量 | 占比 |
|------|------|------|
| delivered | 96,478 | 97.0% |
| shipped | 1,107 | 1.1% |
| canceled | 625 | 0.6% |
| unavailable | 609 | 0.6% |
| invoiced | 314 | 0.3% |
| processing / approved / created | — | 极少 |

### 时间范围

- 下单时间: **2016-09-04 ~ 2018-10-17** (约25个月)
- 预计送达: **2016-09-30 ~ 2018-11-12**

### 关键发现
- 约 97% 订单处于 delivered 状态，可用于完整漏斗分析
- order_delivered_customer_date 有 2.98% 缺失（未妥投的订单），需在下游分析中处理
- 可计算指标：实际物流时效 = delivered_customer_date - purchase_timestamp

---

## 2. customers — 客户信息

**文件**: `olist_customers_dataset.csv` | **行数**: 99,441 | **列数**: 5

### 字段说明

| 字段 | 类型 | 非空数 | 缺失率 | 说明 |
|------|------|--------|--------|------|
| customer_id | string | 99,441 | 0% | 客户ID (主键) |
| customer_unique_id | string | 99,441 | 0% | 客户唯一ID (去重后) |
| customer_zip_code_prefix | int | 99,441 | 0% | 邮编前缀 (关联地理表) |
| customer_city | string | 99,441 | 0% | 城市 |
| customer_state | string | 99,441 | 0% | 州 (巴西27个州) |

### 客户地理分布 (Top 5 州)

| 州 | 客户数 | 占比 |
|----|--------|------|
| SP (圣保罗) | 41,746 | 42.0% |
| RJ (里约热内卢) | 12,852 | 12.9% |
| MG (米纳斯吉拉斯) | 11,635 | 11.7% |
| RS (南里奥格兰德) | 5,466 | 5.5% |
| PR (巴拉那) | 5,045 | 5.1% |

### 关键发现
- **99,441 个订单对应 96,096 个唯一客户**，复购率约 3.4% (部分客户多次购买)
- 客户高度集中于巴西东南部 (SP + RJ + MG 占 66.6%)
- customer_unique_id 出现次数最多的达 17 次，说明存在忠实用户

---

## 3. order_items — 订单商品明细

**文件**: `olist_order_items_dataset.csv` | **行数**: 112,650 | **列数**: 7

### 字段说明

| 字段 | 类型 | 非空数 | 缺失率 | 说明 |
|------|------|--------|--------|------|
| order_id | string | 112,650 | 0% | 订单ID |
| order_item_id | int | 112,650 | 0% | 商品序号 (1~21) |
| product_id | string | 112,650 | 0% | 商品ID |
| seller_id | string | 112,650 | 0% | 卖家ID |
| shipping_limit_date | datetime | 112,650 | 0% | 发货截止日期 |
| price | float | 112,650 | 0% | 商品单价 (BRL) |
| freight_value | float | 112,650 | 0% | 运费 (BRL) |

### 数值统计

| 指标 | price (BRL) | freight_value (BRL) | order_item_id |
|------|-------------|---------------------|---------------|
| 均值 | 120.65 | 19.99 | 1.20 |
| 中位数 | 74.99 | 16.26 | 1 |
| 最小值 | 0.85 | 0.00 | 1 |
| 最大值 | 6,735.00 | 409.68 | 21 |
| P75 | 134.90 | 21.15 | 1 |

### 关键发现
- **98,666 个订单包含 112,650 件商品**，平均每单 1.14 件，多数为单商品订单
- 单订单最多包含 21 件商品 (批发型购买)
- 商品价格右偏严重 (均值 120.65 vs 中位数 74.99)，存在高价值商品拉高均值
- 运费占商品价格的比例均值约为 16.6%

---

## 4. order_payments — 支付记录

**文件**: `olist_order_payments_dataset.csv` | **行数**: 103,886 | **列数**: 5

### 字段说明

| 字段 | 类型 | 非空数 | 缺失率 | 说明 |
|------|------|--------|--------|------|
| order_id | string | 103,886 | 0% | 订单ID |
| payment_sequential | int | 103,886 | 0% | 支付序号 (1~29) |
| payment_type | string | 103,886 | 0% | 支付方式 |
| payment_installments | int | 103,886 | 0% | 分期数 |
| payment_value | float | 103,886 | 0% | 支付金额 (BRL) |

### 支付方式分布

| 支付方式 | 笔数 | 占比 |
|----------|------|------|
| credit_card | 76,795 | 73.9% |
| boleto (巴西本地支付) | 19,784 | 19.0% |
| voucher | 5,775 | 5.6% |
| debit_card | 1,529 | 1.5% |
| not_defined | 3 | <0.01% |

### 数值统计

| 指标 | payment_value | payment_installments |
|------|---------------|---------------------|
| 均值 | 154.10 | 2.85 |
| 中位数 | 100.00 | 1 |
| 最大值 | 13,664.08 | 24 |

### 关键发现
- **信用卡为绝对主力支付方式** (73.9%)，Boleto (巴西特有的银行票据支付) 排第二 (19.0%)
- 平均每单支付 1.09 次，绝大多数为一笔付清
- 同一订单最多拆分 29 次支付 (payment_sequential 最大值 29)
- 分期数最高 24 期，平均 2.85 期

---

## 5. order_reviews — 用户评价

**文件**: `olist_order_reviews_dataset.csv` | **行数**: 99,224 | **列数**: 7

### 字段说明

| 字段 | 类型 | 非空数 | 缺失率 | 说明 |
|------|------|--------|--------|------|
| review_id | string | 99,224 | 0% | 评价ID |
| order_id | string | 99,224 | 0% | 订单ID |
| review_score | int | 99,224 | 0% | 评分 (1~5) |
| review_comment_title | string | 11,568 | **88.34%** | 评价标题 |
| review_comment_message | string | 40,977 | **58.70%** | 评价正文 |
| review_creation_date | datetime | 99,224 | 0% | 评价创建日期 |
| review_answer_timestamp | datetime | 99,224 | 0% | 商家回复时间 |

### 评分分布

| 评分 | 含义 | 特点 |
|------|------|------|
| 5 | 非常满意 | 最多 (均值 4.09，中位数 5) |
| 4 | 满意 | — |
| 3 | 一般 | — |
| 2 | 不满意 | — |
| 1 | 非常不满意 | 最少 |

### 关键发现
- **整体评分偏高**，均值 4.09 / 中位数 5，可能存在幸存者偏差
- 评论标题缺失率高达 **88.34%**，正文缺失 **58.70%**——多数用户仅给分不写内容
- 评价时间范围: 2016-10-02 ~ 2018-08-31
- 热门评价词: "Recomendo" (推荐)、"Bom" (好)、"Muito bom" (非常好)

---

## 6. products — 商品信息

**文件**: `olist_products_dataset.csv` | **行数**: 32,951 | **列数**: 9

### 字段说明

| 字段 | 类型 | 非空数 | 缺失率 | 说明 |
|------|------|--------|--------|------|
| product_id | string | 32,951 | 0% | 商品ID (主键) |
| product_category_name | string | 32,341 | 1.85% | 品类名称 (葡萄牙语) |
| product_name_lenght | float | 32,341 | 1.85% | 商品名称字符数 |
| product_description_lenght | float | 32,341 | 1.85% | 描述字符数 |
| product_photos_qty | float | 32,341 | 1.85% | 照片数量 |
| product_weight_g | float | 32,949 | 0.01% | 重量 (g) |
| product_length_cm | float | 32,949 | 0.01% | 长度 (cm) |
| product_height_cm | float | 32,949 | 0.01% | 高度 (cm) |
| product_width_cm | float | 32,949 | 0.01% | 宽度 (cm) |

### 数值统计

| 指标 | 重量(g) | 长(cm) | 高(cm) | 宽(cm) | 照片数 |
|------|---------|--------|--------|--------|--------|
| 均值 | 2,276 | 30.8 | 16.9 | 23.2 | 2.2 |
| 中位数 | 700 | 25.0 | 13.0 | 20.0 | 1 |
| 最大值 | 40,425 | 105 | 105 | 118 | 20 |

### Top 5 品类 (葡萄牙语 → 英语)

| 品类 | 商品数 | 英语翻译 |
|------|--------|----------|
| cama_mesa_banho | 3,029 | bed_bath_table |
| esporte_lazer | 2,867 | sports_leisure |
| moveis_decoracao | 2,657 | furniture_decor |
| beleza_saude | 2,444 | health_beauty |
| informatica_acessorios | 2,239 | computers_accessories |

### 关键发现
- **610 个商品缺失品类信息** (1.85%)，这 610 个商品同时也缺失名称长度、描述长度、照片数
- 商品重量和尺寸存在极端值 (最大 40kg)，需注意大件商品的物流分析
- 73 个品类，品类翻译表提供完整英译

---

## 7. sellers — 卖家信息

**文件**: `olist_sellers_dataset.csv` | **行数**: 3,095 | **列数**: 4

### 字段说明

| 字段 | 类型 | 非空数 | 缺失率 | 说明 |
|------|------|--------|--------|------|
| seller_id | string | 3,095 | 0% | 卖家ID (主键) |
| seller_zip_code_prefix | int | 3,095 | 0% | 邮编前缀 |
| seller_city | string | 3,095 | 0% | 城市 |
| seller_state | string | 3,095 | 0% | 州 |

### 卖家地理分布 (Top 5 州)

| 州 | 卖家数 | 占比 |
|----|--------|------|
| SP (圣保罗) | 1,849 | 59.7% |
| PR (巴拉那) | 349 | 11.3% |
| MG (米纳斯吉拉斯) | 244 | 7.9% |
| SC (圣卡塔琳娜) | 190 | 6.1% |
| RJ (里约热内卢) | 171 | 5.5% |

### 关键发现
- 3,095 个卖家覆盖 611 个城市、23 个州
- 卖家比客户更集中于 SP 州 (59.7% vs 42.0%)
- 头部卖家 (seller 6560211a...) 卖出 2,033 件商品，存在明显头部集中

---

## 8. geolocation — 地理位置经纬度

**文件**: `olist_geolocation_dataset.csv` | **行数**: 1,000,163 | **列数**: 5

### 字段说明

| 字段 | 类型 | 非空数 | 缺失率 | 说明 |
|------|------|--------|--------|------|
| geolocation_zip_code_prefix | int | 1,000,163 | 0% | 邮编前缀 |
| geolocation_lat | float | 1,000,163 | 0% | 纬度 |
| geolocation_lng | float | 1,000,163 | 0% | 经度 |
| geolocation_city | string | 1,000,163 | 0% | 城市 |
| geolocation_state | string | 1,000,163 | 0% | 州 |

### 坐标范围

| 指标 | 纬度 | 经度 |
|------|------|------|
| 范围 | -36.6 ~ +4.5 | -101.5 ~ -12.1 |
| 中心 | 约 -23°S | 约 -46°W |

### 关键发现
- **100 万+ 条邮编-坐标映射**，覆盖 8,011 个城市
- 通过 zip_code_prefix 可与 customers、sellers 表关联，用于地图可视化
- 坐标范围符合巴西国土范围 (南纬为主，西经)

---

## 9. category_translation — 品类翻译

**文件**: `product_category_name_translation.csv` | **行数**: 71 | **列数**: 2

### 字段说明

| 字段 | 类型 | 说明 |
|------|------|------|
| product_category_name | string | 葡萄牙语品类名 |
| product_category_name_english | string | 英语品类名 |

### 示例映射

| 葡萄牙语 | 英语 |
|----------|------|
| beleza_saude | health_beauty |
| informatica_acessorios | computers_accessories |
| automotivo | auto |
| cama_mesa_banho | bed_bath_table |
| esporte_lazer | sports_leisure |
| moveis_decoracao | furniture_decor |
| brinquedos | toys |

---

## 数据质量总结

| 问题 | 影响表 | 严重程度 | 建议 |
|------|--------|----------|------|
| 评论内容大面积缺失 | order_reviews | 中 | 仅评分可用，文本分析受限 |
| 物流日期部分缺失 (1.8%~3%) | orders | 低 | 剔除未妥投订单即可，97% 完整 |
| 610 个商品缺品类信息 | products | 低 | 1.85% 缺失，可标记为 "unknown" |
| 部分订单未完成 | orders | 低 | 约 3% 非 delivered，分析 GMV 时需筛选 |
| 支付类型有 3 条未定义 | order_payments | 极低 | 可忽略 |

## 核心分析场景建议

1. **GMV 拆解与异动归因** — 使用 orders + order_items + order_payments 构建 GMV = 订单量 × 客单价 × 转化率框架
2. **用户价值分层 (RFM)** — 使用 orders 的 purchase_timestamp 计算 Recency/Frequency/Monetary
3. **物流时效分析** — 使用 orders 各日期字段计算各环节耗时
4. **地域分析** — 关联 geolocation 实现地图可视化
5. **品类分析** — products + category_translation 分析不同品类的价格、销量、评分差异
6. **A/B 测试** — 利用时间跨度设计对照实验
7. **卖家绩效** — 结合 order_items + reviews 评估卖家表现
