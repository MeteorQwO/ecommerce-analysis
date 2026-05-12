"""
电子商务数据分析仪表盘
Olist 巴西电子商务数据集
Streamlit + Plotly 交互式仪表盘
"""
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from scipy import stats
from statsmodels.stats.proportion import proportion_effectsize
import sqlite3
import os
from statsmodels.stats import proportion

st.set_page_config(
    page_title="电子商务数据分析",
    page_icon="📊",
    layout="wide",
)

数据库路径 = os.path.join(os.path.dirname(__file__), '..', 'data', 'olist.db')


@st.cache_resource
def 加载数据():
    连接 = sqlite3.connect(数据库路径)
    订单 = pd.read_sql("SELECT * FROM orders", 连接)
    订单明细 = pd.read_sql("SELECT * FROM order_items", 连接)
    客户 = pd.read_sql("SELECT * FROM customers", 连接)
    评论 = pd.read_sql("SELECT * FROM order_reviews", 连接)
    支付 = pd.read_sql("SELECT * FROM order_payments", 连接)
    产品 = pd.read_sql("SELECT * FROM products", 连接)
    类别翻译 = pd.read_sql("SELECT * FROM product_category_translation", 连接)
    连接.close()

    日期字段 = ['order_purchase_timestamp', 'order_approved_at',
                'order_delivered_carrier_date', 'order_delivered_customer_date',
                'order_estimated_delivery_date']
    for 字段 in 日期字段:
        订单[字段] = pd.to_datetime(订单[字段])

    订单['购买月份'] = 订单['order_purchase_timestamp'].dt.to_period('M')
    return 订单, 订单明细, 客户, 评论, 支付, 产品, 类别翻译


@st.cache_data
def 计算月度指标(订单, 订单明细):
    已交付 = 订单[订单['order_status'] == 'delivered'].copy()
    已交付['月份'] = 已交付['order_purchase_timestamp'].dt.to_period('M')

    合并 = 已交付.merge(订单明细, on='order_id', how='inner')

    月度 = 合并.groupby('月份').agg(
        总交易额=('price', 'sum'),
        订单数=('order_id', 'nunique'),
        商品数=('order_item_id', 'count'),
        均价=('price', 'mean')
    ).reset_index()
    月度['月份'] = 月度['月份'].astype(str)
    月度['客单价'] = 月度['总交易额'] / 月度['订单数']
    月度['总交易额_百万'] = 月度['总交易额'] / 1e6
    return 月度


@st.cache_data
def 计算RFM(订单, 客户, 支付):
    已交付 = 订单[订单['order_status'] == 'delivered'].copy()
    参考日期 = pd.Timestamp('2018-10-17')

    用户订单 = 已交付.merge(客户, on='customer_id')

    rfm = 用户订单.groupby('customer_unique_id').agg(
        最近购买间隔=('order_purchase_timestamp', lambda x: (参考日期 - x.max()).days),
        购买频次=('order_id', 'nunique'),
    ).reset_index()

    用户支付 = 已交付.merge(支付, on='order_id')
    消费金额表 = 用户支付.merge(
        客户[['customer_id', 'customer_unique_id']], on='customer_id'
    ).groupby('customer_unique_id')['payment_value'].sum().reset_index()
    消费金额表.columns = ['customer_unique_id', '消费金额']

    rfm = rfm.merge(消费金额表, on='customer_unique_id', how='left')
    rfm['消费金额'] = rfm['消费金额'].fillna(0)
    rfm = rfm[rfm['消费金额'] > 0]

    rfm['R值'] = pd.qcut(rfm['最近购买间隔'], q=5, labels=[5, 4, 3, 2, 1]).astype(int)

    try:
        rfm['F值'] = pd.qcut(rfm['购买频次'], q=5, labels=[1, 2, 3, 4, 5]).astype(int)
    except ValueError:
        rfm['F值'] = pd.cut(rfm['购买频次'], bins=5, labels=[1, 2, 3, 4, 5]).astype(int)

    try:
        rfm['M值'] = pd.qcut(rfm['消费金额'], q=5, labels=[1, 2, 3, 4, 5]).astype(int)
    except ValueError:
        rfm['M值'] = pd.cut(rfm['消费金额'], bins=5, labels=[1, 2, 3, 4, 5]).astype(int)

    rfm['RFM总分'] = rfm['R值'] + rfm['F值'] + rfm['M值']

    def 用户分层(行):
        总分 = 行['RFM总分']
        r, f = 行['R值'], 行['F值']
        if 总分 >= 13:
            return '高价值用户'
        elif r >= 4 and f >= 4:
            return '忠诚用户'
        elif r >= 4 and f <= 2:
            return '新用户/流失风险'
        elif r <= 2 and f >= 4:
            return '沉睡高价值用户'
        elif r <= 2 and f <= 2 and 行['M值'] >= 3:
            return '流失大客户'
        return '普通用户'

    rfm['用户分层'] = rfm.apply(用户分层, axis=1)
    return rfm


@st.cache_data
def 计算同期留存(订单, 客户):
    已交付 = 订单[订单['order_status'] == 'delivered'].copy()
    首购时间 = 已交付.merge(
        客户[['customer_id', 'customer_unique_id']], on='customer_id'
    ).groupby('customer_unique_id')['order_purchase_timestamp'].min().reset_index()
    首购时间.columns = ['customer_unique_id', '首次购买日期']

    所有购买 = 已交付.merge(
        客户[['customer_id', 'customer_unique_id']], on='customer_id'
    )[['customer_unique_id', 'order_purchase_timestamp', 'order_id']]

    合并 = 所有购买.merge(首购时间, on='customer_unique_id')
    合并['同期月份'] = 合并['首次购买日期'].dt.to_period('M')
    合并['购买月份'] = 合并['order_purchase_timestamp'].dt.to_period('M')
    合并['月份序号'] = (
        (合并['购买月份'] - 合并['同期月份']).apply(
            lambda x: x.n if hasattr(x, 'n') else 0)
    )

    同期规模 = 合并.groupby('同期月份')['customer_unique_id'].nunique()

    留存 = 合并.groupby(['同期月份', '月份序号']
                       )['customer_unique_id'].nunique().unstack(fill_value=0)

    for 列 in 留存.columns:
        留存[列] = (留存[列] / 同期规模 * 100).round(1)

    return 留存


def main():
    st.title("电子商务数据分析仪表盘")
    st.markdown("**Olist 巴西电子商务** | 2016-09 ~ 2018-10 | 约10万订单")

    订单, 订单明细, 客户, 评论, 支付, 产品, 类别翻译 = 加载数据()
    月度 = 计算月度指标(订单, 订单明细)

    # ---- 侧边栏 ----
    st.sidebar.title("导航")
    页面 = st.sidebar.radio("选择页面", ["概览", "用户分析", "A/B测试"])

    月份列表 = sorted(月度['月份'].unique())
    选中月份 = st.sidebar.selectbox(
        "时间范围", ["全部"] + list(月份列表),
        index=0
    )

    if 选中月份 != "全部":
        月度筛选 = 月度[月度['月份'] >= 选中月份]
    else:
        月度筛选 = 月度

    # ================================================================
    # 页面1: 概览
    # ================================================================
    if 页面 == "概览":
        st.header("核心指标概览")

        总交易额 = 月度筛选['总交易额'].sum()
        总订单数 = 月度筛选['订单数'].sum()
        平均客单价 = 月度筛选['客单价'].mean()
        交易额环比 = (
            (月度筛选['总交易额'].iloc[-1] / 月度筛选['总交易额'].iloc[-2] - 1) * 100
            if len(月度筛选) >= 2 else 0
        )

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("总交易额 (GMV)", f"R${总交易额:,.0f}",
                      delta=f"{交易额环比:+.1f}% 环比")
        with col2:
            st.metric("总订单数", f"{总订单数:,}")
        with col3:
            st.metric("平均客单价", f"R${平均客单价:,.2f}")
        with col4:
            st.metric("分析月份数", str(len(月度筛选)))

        st.markdown("---")

        # 交易额 & 订单趋势
        图表1 = make_subplots(rows=1, cols=2, subplot_titles=("月度交易额 (GMV)", "月度订单数"))

        图表1.add_trace(
            go.Scatter(x=月度筛选['月份'], y=月度筛选['总交易额_百万'],
                       mode='lines+markers', name='交易额 (百万BRL)',
                       fill='tozeroy', fillcolor='rgba(70,130,180,0.2)',
                       line=dict(color='steelblue', width=2)),
            row=1, col=1
        )
        图表1.add_trace(
            go.Bar(x=月度筛选['月份'], y=月度筛选['订单数'],
                   name='订单数', marker_color='coral', opacity=0.8),
            row=1, col=2
        )
        图表1.update_layout(height=400, showlegend=False)
        st.plotly_chart(图表1, use_container_width=True)

        # 客单价 & 每单商品数
        图表2 = make_subplots(rows=1, cols=2, subplot_titles=("平均客单价", "每单商品数"))
        图表2.add_trace(
            go.Scatter(x=月度筛选['月份'], y=月度筛选['客单价'],
                       mode='lines+markers', name='客单价 (BRL)',
                       line=dict(color='green', width=2)),
            row=1, col=1
        )
        图表2.add_trace(
            go.Scatter(x=月度筛选['月份'], y=月度筛选['商品数'] / 月度筛选['订单数'],
                       mode='lines+markers', name='每单商品数',
                       line=dict(color='purple', width=2)),
            row=1, col=2
        )
        图表2.update_layout(height=400, showlegend=False)
        st.plotly_chart(图表2, use_container_width=True)

        # 类别销售
        st.markdown("---")
        st.subheader("交易额 Top 10 商品类别")

        已交付 = 订单[订单['order_status'] == 'delivered']
        类别销售额 = (已交付.merge(订单明细, on='order_id')
                    .merge(产品[['product_id', 'product_category_name']], on='product_id')
                    .merge(类别翻译, on='product_category_name', how='left'))
        类别销售额['英文类别'] = 类别销售额['product_category_name_english'].fillna(
            类别销售额['product_category_name'])

        类别交易额 = 类别销售额.groupby('英文类别')['price'].sum().sort_values(
            ascending=False).head(10).reset_index()

        图表3 = px.bar(类别交易额, x='price', y='英文类别', orientation='h',
                      color='price', color_continuous_scale='Blues',
                      labels={'price': '交易额 (BRL)', '英文类别': '类别'})
        图表3.update_layout(height=400, yaxis={'categoryorder': 'total ascending'})
        st.plotly_chart(图表3, use_container_width=True)

    # ================================================================
    # 页面2: 用户分析
    # ================================================================
    elif 页面 == "用户分析":
        st.header("用户行为分析")

        # 2.1 留存同期群热力图
        st.subheader("月度留存同期群")
        st.markdown("*行 = 首次购买月份，列 = 第N个月留存率 (%)*")

        留存 = 计算同期留存(订单, 客户)
        留存 = 留存.loc['2016-09':'2018-08']

        最大月份数 = 12
        留存展示 = 留存.iloc[:, :最大月份数]
        留存展示.index = 留存展示.index.astype(str)
        留存展示.columns = [f'第{i+1}月' for i in range(最大月份数)]

        热力图 = px.imshow(
            留存展示.values,
            x=留存展示.columns,
            y=留存展示.index,
            color_continuous_scale='RdYlGn',
            text_auto='.1f',
            aspect='auto',
            labels={'x': '月份序号', 'y': '同期群月份'},
            zmin=0, zmax=100,
            height=500,
            color_continuous_midpoint=50,
        )
        热力图.update_layout(
            xaxis_title='首次购买后第N个月',
            yaxis_title='同期群（首次购买月份）',
        )
        热力图.update_traces(textfont=dict(size=9))
        st.plotly_chart(热力图, use_container_width=True)

        # 2.2 RFM用户分层
        st.markdown("---")
        st.subheader("RFM 用户分层")

        rfm = 计算RFM(订单, 客户, 支付)

        col1, col2 = st.columns(2)

        with col1:
            分层数量 = rfm['用户分层'].value_counts()
            饼图 = px.pie(
                values=分层数量.values,
                names=分层数量.index,
                hole=0.4,
                color_discrete_sequence=px.colors.qualitative.Set2,
            )
            饼图.update_layout(height=400)
            饼图.update_traces(textinfo='percent+label')
            st.plotly_chart(饼图, use_container_width=True)

        with col2:
            分层指标 = rfm.groupby('用户分层').agg(
                用户数=('customer_unique_id', 'count'),
                平均消费=('消费金额', 'mean'),
                平均频次=('购买频次', 'mean'),
            ).round(2)
            分层指标['占比%'] = (分层指标['用户数'] / len(rfm) * 100).round(1)
            st.dataframe(分层指标, use_container_width=True)

        # 2.3 RFM 3D散点图
        st.markdown("---")
        st.subheader("RFM 客户分布")

        采样数据 = rfm.sample(min(3000, len(rfm)), random_state=42)

        散点图 = px.scatter_3d(
            采样数据,
            x='最近购买间隔', y='购买频次', z='消费金额',
            color='用户分层',
            size='消费金额',
            size_max=10,
            opacity=0.6,
            color_discrete_sequence=px.colors.qualitative.Set2,
            labels={'最近购买间隔': '最近购买间隔 (天)', '购买频次': '购买频次',
                    '消费金额': '消费金额 (BRL)'},
            height=600,
        )
        st.plotly_chart(散点图, use_container_width=True)

        # 2.4 各州分布
        st.markdown("---")
        st.subheader("各州交易额分布")

        已交付 = 订单[订单['order_status'] == 'delivered']
        各州交易额 = (已交付.merge(订单明细, on='order_id')
                    .merge(客户[['customer_id', 'customer_state']], on='customer_id')
                    .groupby('customer_state')['price'].sum().sort_values(
                        ascending=False).reset_index())
        各州交易额['占比'] = 各州交易额['price'] / 各州交易额['price'].sum() * 100
        各州交易额['累计占比'] = 各州交易额['占比'].cumsum()

        州图表 = make_subplots(specs=[[{"secondary_y": True}]])
        州图表.add_trace(
            go.Bar(x=各州交易额['customer_state'], y=各州交易额['price'] / 1e6,
                   name='交易额 (百万BRL)', marker_color='steelblue', opacity=0.8)
        )
        州图表.add_trace(
            go.Scatter(x=各州交易额['customer_state'], y=各州交易额['累计占比'],
                       mode='lines+markers', name='累计占比 %',
                       line=dict(color='red', width=2)),
            secondary_y=True
        )
        州图表.update_layout(height=400, xaxis_title='州',
                             yaxis_title='交易额 (百万BRL)')
        州图表.update_yaxes(title_text='累计占比 %', secondary_y=True, range=[0, 105])
        st.plotly_chart(州图表, use_container_width=True)

    # ================================================================
    # 页面3: A/B测试
    # ================================================================
    elif 页面 == "A/B测试":
        st.header("A/B 测试: 按钮颜色实验")
        st.markdown("**场景**: 商品详情页「加入购物车」按钮颜色：橙色 → 红色")

        st.markdown("---")

        # 实验参数
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            每组用户数 = st.number_input("每组用户数", 1000, 100000, 50000, 5000)
        with col2:
            基准转化率 = st.slider("基准转化率 (%)", 1.0, 20.0, 8.0, 0.5) / 100
        with col3:
            预期提升 = st.slider("预期提升 (百分点)", 0.1, 3.0, 1.5, 0.1) / 100
        with col4:
            显著性水平 = st.selectbox("显著性水平 α", [0.01, 0.05, 0.10], index=1)

        实验组转化率 = 基准转化率 + 预期提升

        # 生成实验数据
        np.random.seed(42)
        对照组转化 = np.random.binomial(1, 基准转化率, 每组用户数)
        实验组转化 = np.random.binomial(1, 实验组转化率, 每组用户数)

        # 结果展示
        col1, col2 = st.columns(2)

        with col1:
            st.markdown("### 实验结果")

            结果表 = pd.DataFrame({
                '指标': ['用户数', '转化人数', '转化率'],
                '对照组 (橙色)': [
                    f'{每组用户数:,}',
                    f'{对照组转化.sum():,}',
                    f'{对照组转化.mean()*100:.2f}%'
                ],
                '实验组 (红色)': [
                    f'{每组用户数:,}',
                    f'{实验组转化.sum():,}',
                    f'{实验组转化.mean()*100:.2f}%'
                ],
            })
            st.table(结果表)

        with col2:
            st.markdown("### 统计检验")

            z统计量, p值 = proportion.proportions_ztest(
                [实验组转化.sum(), 对照组转化.sum()],
                [每组用户数, 每组用户数],
                alternative='larger'
            )

            科恩h值 = proportion_effectsize(实验组转化.mean(), 对照组转化.mean())

            st.metric("Z 统计量", f"{z统计量:.4f}")
            st.metric("P 值 (单侧)", f"{p值:.6f}")
            st.metric("Cohen's h", f"{科恩h值:.4f}")

            if p值 < 显著性水平:
                st.success(f"统计学显著 (α={显著性水平}) → 建议上线")
            else:
                st.warning(f"不显著 (α={显著性水平}) → 继续观察")

        # 转化率对比柱状图
        st.markdown("---")
        st.subheader("转化率对比")

        def 威尔逊置信区间(成功数, 样本量, 置信度=0.05):
            p = 成功数 / 样本量
            z = stats.norm.ppf(1 - 置信度 / 2)
            分母 = 1 + z**2 / 样本量
            中心 = (p + z**2 / (2 * 样本量)) / 分母
            误差 = z * np.sqrt((p * (1 - p) + z**2 / (4 * 样本量)) / 样本量) / 分母
            return 中心 - 误差, 中心 + 误差

        对照下限, 对照上限 = 威尔逊置信区间(对照组转化.sum(), 每组用户数)
        实验下限, 实验上限 = 威尔逊置信区间(实验组转化.sum(), 每组用户数)

        柱状图 = go.Figure()

        对照组转化率值 = 对照组转化.mean() * 100
        实验组转化率值 = 实验组转化.mean() * 100

        柱状图.add_trace(go.Bar(
            x=['对照组 (橙色)'], y=[对照组转化率值],
            name='对照组',
            marker_color='#FF8C00',
            error_y=dict(
                type='data',
                symmetric=False,
                array=[对照上限 * 100 - 对照组转化率值],
                arrayminus=[对照组转化率值 - 对照下限 * 100],
            )
        ))
        柱状图.add_trace(go.Bar(
            x=['实验组 (红色)'], y=[实验组转化率值],
            name='实验组',
            marker_color='#DC143C',
            error_y=dict(
                type='data',
                symmetric=False,
                array=[实验上限 * 100 - 实验组转化率值],
                arrayminus=[实验组转化率值 - 实验下限 * 100],
            )
        ))

        柱状图.update_layout(
            yaxis_title='转化率 (%)',
            height=450,
            yaxis_range=[0, max(对照组转化率值, 实验组转化率值) * 1.3],
        )
        st.plotly_chart(柱状图, use_container_width=True)

        # 每日转化率趋势（模拟）
        st.markdown("---")
        st.subheader("每日转化率趋势（模拟）")

        天数 = 14
        每日对照组 = []
        每日实验组 = []

        for 天 in range(天数):
            每日样本量 = 每组用户数 // 天数
            对照日 = np.random.binomial(1, 基准转化率 + np.random.normal(0, 0.002), 每日样本量)
            实验日 = np.random.binomial(1, 实验组转化率 + np.random.normal(0, 0.002), 每日样本量)
            每日对照组.append(对照日.mean() * 100)
            每日实验组.append(实验日.mean() * 100)

        趋势图 = go.Figure()
        日期标签 = [f'第{i+1}天' for i in range(天数)]
        趋势图.add_trace(go.Scatter(
            x=日期标签, y=每日实验组,
            mode='lines+markers', name='实验组', line=dict(color='#DC143C', width=2)
        ))
        趋势图.add_trace(go.Scatter(
            x=日期标签, y=每日对照组,
            mode='lines+markers', name='对照组', line=dict(color='#FF8C00', width=2)
        ))
        趋势图.update_layout(
            yaxis_title='转化率 (%)', height=400,
            legend=dict(orientation='h', yanchor='bottom', y=1.02)
        )
        st.plotly_chart(趋势图, use_container_width=True)

        # 实验总结
        st.markdown("---")
        st.markdown("### 实验总结")

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("转化率提升 (绝对值)", f"{(实验组转化率值 - 对照组转化率值):.2f} pp")
        with col2:
            st.metric("转化率提升 (相对值)",
                      f"{((实验组转化率值 / 对照组转化率值) - 1) * 100:.1f}%")
        with col3:
            st.metric("决策",
                      "上线" if p值 < 显著性水平 else "暂缓",
                      delta="✓ 显著" if p值 < 显著性水平 else "× 不显著")


if __name__ == "__main__":
    main()
