# E-Commerce Data Analysis Portfolio Project

基于 Olist Brazilian E-Commerce 公开数据集（~10 万订单，2016-2018）的端到端数据分析项目，涵盖 SQL 数据提取、指标体系与归因、A/B 测试、交互看板。

## 项目结构

```
ecommerce-analysis/
├── data/                   # 数据集 (CSV)
├── sql/                    # SQL 查询脚本
│   └── analysis_queries.sql
├── notebooks/              # Jupyter Notebooks
│   ├── 01_eda_overview.ipynb
│   ├── 02_metrics_attribution.ipynb
│   └── 03_ab_testing.ipynb
├── dashboard/              # Streamlit 交互看板
│   └── app.py
├── reports/                # 分析报告
│   └── attribution_report.md
└── README.md
```

## 技术栈

- **SQL**: MySQL / SQLite — 数据提取、多表关联、窗口函数
- **Python**: Pandas, NumPy, Matplotlib, Seaborn, SciPy, Statsmodels
- **看板**: Streamlit + Plotly
- **版本管理**: Git / GitHub

## 数据集说明

Olist Brazilian E-Commerce 数据集包含 9 张表：

| 表名 | 说明 | 行数 |
|------|------|------|
| orders | 订单主表 | ~99K |
| customers | 客户信息 | ~99K |
| order_items | 订单商品明细 | ~112K |
| order_payments | 支付记录 | ~104K |
| order_reviews | 用户评价 | ~99K |
| products | 商品信息 | ~33K |
| sellers | 卖家信息 | ~3K |
| geolocation | 地理位置 | ~1M |
| product_category_translation | 品类翻译 | 71 |

## 模块概览

1. **SQL 数据提取与分析** — 复购率、留存同期群、商品漏斗、RFM 分层、物流分析
2. **指标体系与归因分析** — GMV 拆解框架、异动归因、分析报告
3. **A/B 测试分析** — 实验设计、假设检验、效应量计算
4. **Streamlit 交互看板** — 概览/用户分析/实验分析三页看板

## 快速开始

```bash
pip install pandas numpy matplotlib seaborn scipy statsmodels streamlit plotly
streamlit run dashboard/app.py
```
