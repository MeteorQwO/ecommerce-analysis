# 电商数据分析综合项目总结报告

## 项目概述

本项目基于 **Olist Brazilian E-Commerce** 公开数据集（2016-09 ~ 2018-10，约 10 万订单），完成从数据提取、指标体系、归因分析到 A/B 测试与可视化看板的完整分析链路。

**GitHub 仓库**: [ecommerce-analysis](https://github.com/MeteorQwO/ecommerce-analysis)

---

## 项目结构

```
ecommerce-analysis/
├── data/                            # 数据集 (9 张 CSV + SQLite 库)
├── sql/
│   └── analysis_queries.sql         # 8 组核心查询
├── notebooks/
│   ├── 01_eda_overview.ipynb        # 探索性数据分析
│   ├── 02_metrics_attribution.ipynb # 指标体系与归因分析
│   └── 03_ab_testing.ipynb          # A/B 实验设计与分析
├── dashboard/
│   |── app.py                       # Streamlit 三页交互看板
│   └── app_cn.py                    # Streamlit 三页交互看板中文版
├── reports/
│   ├── attribution_report.md        # GMV 异动归因报告
|   |—— dataset_content_report.md    # Olist Brazilian E-Commerce 数据集内容报告
│   └── project_summary.md           # 本文件
├── requirements.txt
└── README.md
```

---

## 模块一：SQL 数据提取与分析

**文件**: `sql/analysis_queries.sql`

编写了 8 组代表性 SQL 查询，覆盖数据分析师日常高频场景：

| 序号 | 查询名称 | 涉及技术 |
|------|---------|---------|
| 1 | 用户复购率计算 | CTE, CASE WHEN, 窗口函数 |
| 2 | 月度留存同期群分析 | CTE, 日期函数, 自连接 |
| 3 | 商品销售漏斗 | GROUP BY, 条件聚合 |
| 4 | RFM 用户分层 (纯 SQL) | NTILE, JULIANDAY, CTE |
| 5 | 物流时效 vs 评分 | 日期计算, 分段聚合 |
| 6 | 各州 GMV 与客单价排名 | RANK, 子查询, 窗口函数 |
| 7 | 支付方式偏好分析 | GROUP BY, 占比计算 |
| 8 | 品类销售帕累托分析 | 累计占比, RANK |

**核心发现**：
- 复购率仅 ~3%，平台为低频消费品电商
- 物流延迟与评分呈强负相关：>7 天延迟差评率达 78%
- SP 州贡献最大 GMV，TOP 5 州集中度显著
- 信用卡支付占 75% 以上，分期付款普遍

---

## 模块二：指标体系搭建与异动归因

**文件**: `notebooks/02_metrics_attribution.ipynb`

**分析流程**：

1. **搭建指标体系**：以 GMV 为北极星指标，拆解为「访客数 × 转化率 × 客单价」
2. **因子拆解（连环替代法）**：模拟某月 GMV 下跌 15% 场景
   - 订单量贡献 86.7%（主因）
   - 客单价贡献 13.3%（次因）
3. **多维下钻**：按品类、州、新老客三个维度定位异动源
4. **输出分析报告**：`reports/attribution_report.md`

**技术要点**：
- 连环替代法（Stepwise Substitution）进行因子拆解
- Pandas 多维度 groupby + 条件聚合
- 模拟数据 + 可视化展示归因结果

---

## 模块三：A/B 测试实验设计与分析

**文件**: `notebooks/03_ab_testing.ipynb`

**实验场景**：商品详情页「加入购物车」按钮从橙色改为红色，验证转化率提升效果。

**完整分析流程**：

| 步骤 | 方法 | 结论 |
|------|------|------|
| 1. 实验设计 | 14 天 × 100K 用户 (1:1) | 基线 CVR 8%, 预期提升 1.5pp |
| 2. AA 检验 | 双比例 Z 检验 (前 3 天) | 分流均匀 (p > 0.05) |
| 3. 功效分析 | NormalIndPower | 每组需 5,561 人，实际 50K 充足 |
| 4. 主检验 | 单侧 Z 检验 + Wilson CI | p < 0.05, CVR +1.5pp 显著 |
| 5. 效应量 | Cohen's h | 效应量中等偏小但可检测 |
| 6. 辅助指标 | 独立样本 t 检验 (客单价) | p > 0.05, 无显著差异 |
| 7. 趋势检验 | 日趋势折线 + CI | 效果稳定，无辛普森悖论 |

**技术要点**：
- `statsmodels.proportions_ztest` + `proportion_effectsize`
- Wilson Score Interval 置信区间
- Cohen's h / Cohen's d 效应量计算
- Power Analysis 样本量论证
- SciPy t 检验 + 正态性讨论

---

## 模块四：Streamlit 交互看板

**文件**: `dashboard/app.py`

使用 Streamlit + Plotly 搭建三页交互看板：

| 页面 | 内容 | 图表类型 |
|------|------|----------|
| **Overview** | GMV/订单/AOV KPI 卡片、月度趋势、TOP 品类柱状图 | 折线 + 面积 + 柱状图 |
| **User Analysis** | 留存同期群热力图、RFM 饼图与 3D 散点图、各州 GMV | 热力图 + 饼图 + 3D 散点 |
| **A/B Testing** | 实验参数调节、主检验结果、日 CVR 趋势 | 柱状图(误差棒) + 折线图 |

**技术要点**：
- `@st.cache_data` / `@st.cache_resource` 提升加载性能
- Plotly Express + Graph Objects 混合使用
- SQLite 数据源直接连接
- Sidebar 交互控件（时间范围、实验参数调节）

**启动方式**：

```bash
cd ecommerce-analysis
streamlit run dashboard/app.py
```

浏览器访问 `http://localhost:8501`，可部署至 Streamlit Community Cloud。

---

## 技术栈总览

| 层次 | 技术 |
|------|------|
| 数据提取 | SQL (MySQL/SQLite), 窗口函数, 多表 JOIN |
| 数据处理 | Python, Pandas, NumPy |
| 统计分析 | SciPy, Statsmodels, 假设检验, 效应量, 置信区间 |
| 可视化 | Matplotlib, Seaborn, Plotly Express/Graph Objects |
| 看板 | Streamlit |
| 版本管理 | Git, GitHub |

