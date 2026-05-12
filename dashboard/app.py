"""
E-Commerce Data Analysis Dashboard
Olist Brazilian E-Commerce Dataset
Streamlit + Plotly Interactive Dashboard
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
    page_title="E-Commerce Analytics",
    page_icon="📊",
    layout="wide",
)

DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'data', 'olist.db')


@st.cache_resource
def load_data():
    conn = sqlite3.connect(DB_PATH)
    orders = pd.read_sql("SELECT * FROM orders", conn)
    order_items = pd.read_sql("SELECT * FROM order_items", conn)
    customers = pd.read_sql("SELECT * FROM customers", conn)
    reviews = pd.read_sql("SELECT * FROM order_reviews", conn)
    payments = pd.read_sql("SELECT * FROM order_payments", conn)
    products = pd.read_sql("SELECT * FROM products", conn)
    category_trans = pd.read_sql("SELECT * FROM product_category_translation", conn)
    conn.close()

    date_cols = ['order_purchase_timestamp', 'order_approved_at',
                 'order_delivered_carrier_date', 'order_delivered_customer_date',
                 'order_estimated_delivery_date']
    for col in date_cols:
        orders[col] = pd.to_datetime(orders[col])

    orders['purchase_month'] = orders['order_purchase_timestamp'].dt.to_period('M')
    return orders, order_items, customers, reviews, payments, products, category_trans


@st.cache_data
def compute_monthly_metrics(orders, order_items):
    delivered = orders[orders['order_status'] == 'delivered'].copy()
    delivered['month'] = delivered['order_purchase_timestamp'].dt.to_period('M')

    merged = delivered.merge(order_items, on='order_id', how='inner')

    monthly = merged.groupby('month').agg(
        gmv=('price', 'sum'),
        orders=('order_id', 'nunique'),
        items=('order_item_id', 'count'),
        avg_price=('price', 'mean')
    ).reset_index()
    monthly['month'] = monthly['month'].astype(str)
    monthly['aov'] = monthly['gmv'] / monthly['orders']
    monthly['gmv_M'] = monthly['gmv'] / 1e6
    return monthly


@st.cache_data
def compute_rfm(orders, customers, payments):
    delivered = orders[orders['order_status'] == 'delivered'].copy()
    ref_date = pd.Timestamp('2018-10-17')

    user_orders = delivered.merge(customers, on='customer_id')

    rfm = user_orders.groupby('customer_unique_id').agg(
        recency=('order_purchase_timestamp', lambda x: (ref_date - x.max()).days),
        frequency=('order_id', 'nunique'),
    ).reset_index()

    user_payments = delivered.merge(payments, on='order_id')
    monetary_df = user_payments.merge(
        customers[['customer_id', 'customer_unique_id']], on='customer_id'
    ).groupby('customer_unique_id')['payment_value'].sum().reset_index()
    monetary_df.columns = ['customer_unique_id', 'monetary']

    rfm = rfm.merge(monetary_df, on='customer_unique_id', how='left')
    rfm['monetary'] = rfm['monetary'].fillna(0)
    rfm = rfm[rfm['monetary'] > 0]

    rfm['r_score'] = pd.qcut(rfm['recency'], q=5, labels=[5, 4, 3, 2, 1]).astype(int)

    try:
        rfm['f_score'] = pd.qcut(rfm['frequency'], q=5, labels=[1, 2, 3, 4, 5]).astype(int)
    except ValueError:
        rfm['f_score'] = pd.cut(rfm['frequency'], bins=5, labels=[1, 2, 3, 4, 5]).astype(int)

    try:
        rfm['m_score'] = pd.qcut(rfm['monetary'], q=5, labels=[1, 2, 3, 4, 5]).astype(int)
    except ValueError:
        rfm['m_score'] = pd.cut(rfm['monetary'], bins=5, labels=[1, 2, 3, 4, 5]).astype(int)

    rfm['rfm_total'] = rfm['r_score'] + rfm['f_score'] + rfm['m_score']

    def segment(row):
        total = row['rfm_total']
        r, f = row['r_score'], row['f_score']
        if total >= 13:
            return 'High Value'
        elif r >= 4 and f >= 4:
            return 'Loyal'
        elif r >= 4 and f <= 2:
            return 'New / At Risk'
        elif r <= 2 and f >= 4:
            return 'Dormant High Value'
        elif r <= 2 and f <= 2 and row['m_score'] >= 3:
            return 'Lost Big Spender'
        return 'Average'

    rfm['segment'] = rfm.apply(segment, axis=1)
    return rfm


@st.cache_data
def compute_cohort_retention(orders, customers):
    delivered = orders[orders['order_status'] == 'delivered'].copy()
    first_purchase = delivered.merge(
        customers[['customer_id', 'customer_unique_id']], on='customer_id'
    ).groupby('customer_unique_id')['order_purchase_timestamp'].min().reset_index()
    first_purchase.columns = ['customer_unique_id', 'first_date']

    all_purchases = delivered.merge(
        customers[['customer_id', 'customer_unique_id']], on='customer_id'
    )[['customer_unique_id', 'order_purchase_timestamp', 'order_id']]

    merged = all_purchases.merge(first_purchase, on='customer_unique_id')
    merged['cohort_month'] = merged['first_date'].dt.to_period('M')
    merged['purchase_month'] = merged['order_purchase_timestamp'].dt.to_period('M')
    merged['month_number'] = (
        (merged['purchase_month'] - merged['cohort_month']).apply(
            lambda x: x.n if hasattr(x, 'n') else 0)
    )

    cohort_size = merged.groupby('cohort_month')['customer_unique_id'].nunique()

    retention = merged.groupby(['cohort_month', 'month_number']
                               )['customer_unique_id'].nunique().unstack(fill_value=0)

    for col in retention.columns:
        retention[col] = (retention[col] / cohort_size * 100).round(1)

    return retention


def main():
    st.title("E-Commerce Data Analytics Dashboard")
    st.markdown("**Olist Brazilian E-Commerce** | 2016-09 ~ 2018-10 | ~100K Orders")

    orders, order_items, customers, reviews, payments, products, category_trans = load_data()
    monthly = compute_monthly_metrics(orders, order_items)

    # ---- SIDEBAR ----
    st.sidebar.title("Navigation")
    page = st.sidebar.radio("Select Page", ["Overview", "User Analysis", "A/B Testing"])

    months = sorted(monthly['month'].unique())
    selected_months = st.sidebar.selectbox(
        "Time Range", ["All"] + list(months),
        index=0
    )

    if selected_months != "All":
        monthly_filtered = monthly[monthly['month'] >= selected_months]
    else:
        monthly_filtered = monthly

    # ================================================================
    # PAGE 1: OVERVIEW
    # ================================================================
    if page == "Overview":
        st.header("Key Metrics Overview")

        total_gmv = monthly_filtered['gmv'].sum()
        total_orders = monthly_filtered['orders'].sum()
        avg_aov = monthly_filtered['aov'].mean()
        gmv_growth = (
            (monthly_filtered['gmv'].iloc[-1] / monthly_filtered['gmv'].iloc[-2] - 1) * 100
            if len(monthly_filtered) >= 2 else 0
        )

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Total GMV", f"R${total_gmv:,.0f}",
                      delta=f"{gmv_growth:+.1f}% MoM")
        with col2:
            st.metric("Total Orders", f"{total_orders:,}")
        with col3:
            st.metric("Avg Order Value", f"R${avg_aov:,.2f}")
        with col4:
            st.metric("Months Analyzed", str(len(monthly_filtered)))

        st.markdown("---")

        # GMV & Orders trend
        fig = make_subplots(rows=1, cols=2, subplot_titles=("Monthly GMV", "Monthly Orders"))

        fig.add_trace(
            go.Scatter(x=monthly_filtered['month'], y=monthly_filtered['gmv_M'],
                       mode='lines+markers', name='GMV (M BRL)',
                       fill='tozeroy', fillcolor='rgba(70,130,180,0.2)',
                       line=dict(color='steelblue', width=2)),
            row=1, col=1
        )
        fig.add_trace(
            go.Bar(x=monthly_filtered['month'], y=monthly_filtered['orders'],
                   name='Orders', marker_color='coral', opacity=0.8),
            row=1, col=2
        )
        fig.update_layout(height=400, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)

        # AOV & Items per Order
        fig2 = make_subplots(rows=1, cols=2, subplot_titles=("Average Order Value", "Items per Order"))
        fig2.add_trace(
            go.Scatter(x=monthly_filtered['month'], y=monthly_filtered['aov'],
                       mode='lines+markers', name='AOV (BRL)',
                       line=dict(color='green', width=2)),
            row=1, col=1
        )
        fig2.add_trace(
            go.Scatter(x=monthly_filtered['month'], y=monthly_filtered['items'] / monthly_filtered['orders'],
                       mode='lines+markers', name='Items/Order',
                       line=dict(color='purple', width=2)),
            row=1, col=2
        )
        fig2.update_layout(height=400, showlegend=False)
        st.plotly_chart(fig2, use_container_width=True)

        # Category sales
        st.markdown("---")
        st.subheader("Top 10 Categories by GMV")

        delivered = orders[orders['order_status'] == 'delivered']
        cat_sales = (delivered.merge(order_items, on='order_id')
                     .merge(products[['product_id', 'product_category_name']], on='product_id')
                     .merge(category_trans, on='product_category_name', how='left'))
        cat_sales['category_en'] = cat_sales['product_category_name_english'].fillna(
            cat_sales['product_category_name'])

        cat_gmv = cat_sales.groupby('category_en')['price'].sum().sort_values(
            ascending=False).head(10).reset_index()

        fig3 = px.bar(cat_gmv, x='price', y='category_en', orientation='h',
                       color='price', color_continuous_scale='Blues',
                       labels={'price': 'GMV (BRL)', 'category_en': 'Category'})
        fig3.update_layout(height=400, yaxis={'categoryorder': 'total ascending'})
        st.plotly_chart(fig3, use_container_width=True)

    # ================================================================
    # PAGE 2: USER ANALYSIS
    # ================================================================
    elif page == "User Analysis":
        st.header("User Behavior Analysis")

        # 2.1 Retention Cohort Heatmap
        st.subheader("Monthly Retention Cohort")
        st.markdown("*Row = first purchase month, Column = Nth month retention rate (%)*")

        retention = compute_cohort_retention(orders, customers)
        retention = retention.loc['2016-09':'2018-08']
        # retention = retention[retention.index.astype(str).between('2016-09', '2018-08')]

        max_months = 12
        retention_display = retention.iloc[:, :max_months]
        retention_display.index = retention_display.index.astype(str)
        retention_display.columns = [f'M{i+1}' for i in range(max_months)]

        fig_heat = px.imshow(
            retention_display.values,
            x=retention_display.columns,
            y=retention_display.index,
            color_continuous_scale='RdYlGn',
            text_auto='.1f',
            aspect='auto',
            labels={'x': 'Month Number', 'y': 'Cohort Month'},
            zmin=0, zmax=100,
            height=500,
            color_continuous_midpoint=50,
        )
        fig_heat.update_layout(
            xaxis_title='Month Since First Purchase',
            yaxis_title='Cohort (First Purchase Month)',
        )
        fig_heat.update_traces(textfont=dict(size=9))
        st.plotly_chart(fig_heat, use_container_width=True)

        # 2.2 RFM Segmentation
        st.markdown("---")
        st.subheader("RFM User Segmentation")

        rfm = compute_rfm(orders, customers, payments)

        col1, col2 = st.columns(2)

        with col1:
            segment_counts = rfm['segment'].value_counts()
            fig_pie = px.pie(
                values=segment_counts.values,
                names=segment_counts.index,
                hole=0.4,
                color_discrete_sequence=px.colors.qualitative.Set2,
            )
            fig_pie.update_layout(height=400)
            fig_pie.update_traces(textinfo='percent+label')
            st.plotly_chart(fig_pie, use_container_width=True)

        with col2:
            segment_metrics = rfm.groupby('segment').agg(
                users=('customer_unique_id', 'count'),
                avg_monetary=('monetary', 'mean'),
                avg_frequency=('frequency', 'mean'),
            ).round(2)
            segment_metrics['pct'] = (segment_metrics['users'] / len(rfm) * 100).round(1)
            st.dataframe(segment_metrics, use_container_width=True)

        # 2.3 RFM 3D Scatter
        st.markdown("---")
        st.subheader("RFM Customer Distribution")

        sample_rfm = rfm.sample(min(3000, len(rfm)), random_state=42)

        fig_scatter = px.scatter_3d(
            sample_rfm,
            x='recency', y='frequency', z='monetary',
            color='segment',
            size='monetary',
            size_max=10,
            opacity=0.6,
            color_discrete_sequence=px.colors.qualitative.Set2,
            labels={'recency': 'Recency (days)', 'frequency': 'Frequency',
                    'monetary': 'Monetary (BRL)'},
            height=600,
        )
        st.plotly_chart(fig_scatter, use_container_width=True)

        # 2.4 State distribution
        st.markdown("---")
        st.subheader("GMV by State")

        delivered = orders[orders['order_status'] == 'delivered']
        state_gmv = (delivered.merge(order_items, on='order_id')
                     .merge(customers[['customer_id', 'customer_state']], on='customer_id')
                     .groupby('customer_state')['price'].sum().sort_values(
                         ascending=False).reset_index())
        state_gmv['pct'] = state_gmv['price'] / state_gmv['price'].sum() * 100
        state_gmv['cum_pct'] = state_gmv['pct'].cumsum()

        fig_state = make_subplots(specs=[[{"secondary_y": True}]])
        fig_state.add_trace(
            go.Bar(x=state_gmv['customer_state'], y=state_gmv['price'] / 1e6,
                   name='GMV (M BRL)', marker_color='steelblue', opacity=0.8)
        )
        fig_state.add_trace(
            go.Scatter(x=state_gmv['customer_state'], y=state_gmv['cum_pct'],
                       mode='lines+markers', name='Cumulative %',
                       line=dict(color='red', width=2)),
            secondary_y=True
        )
        fig_state.update_layout(height=400, xaxis_title='State',
                                yaxis_title='GMV (M BRL)')
        fig_state.update_yaxes(title_text='Cumulative %', secondary_y=True, range=[0, 105])
        st.plotly_chart(fig_state, use_container_width=True)

    # ================================================================
    # PAGE 3: A/B TESTING
    # ================================================================
    elif page == "A/B Testing":
        st.header("A/B Test: Button Color Experiment")
        st.markdown("**Scenario**: Product detail page 'Add to Cart' button color: Orange → Red")

        st.markdown("---")

        # Experiment parameters
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            n_users = st.number_input("Users per group", 1000, 100000, 50000, 5000)
        with col2:
            baseline_cvr = st.slider("Baseline CVR (%)", 1.0, 20.0, 8.0, 0.5) / 100
        with col3:
            expected_lift = st.slider("Expected Lift (pp)", 0.1, 3.0, 1.5, 0.1) / 100
        with col4:
            alpha = st.selectbox("Significance Level α", [0.01, 0.05, 0.10], index=1)

        treatment_cvr = baseline_cvr + expected_lift

        # Generate experiment data
        np.random.seed(42)
        control_conv = np.random.binomial(1, baseline_cvr, n_users)
        treatment_conv = np.random.binomial(1, treatment_cvr, n_users)

        # Results
        col1, col2 = st.columns(2)

        with col1:
            st.markdown("### Experiment Results")

            result_df = pd.DataFrame({
                'Metric': ['Users', 'Converted', 'CVR'],
                'Control (Orange)': [
                    f'{n_users:,}',
                    f'{control_conv.sum():,}',
                    f'{control_conv.mean()*100:.2f}%'
                ],
                'Treatment (Red)': [
                    f'{n_users:,}',
                    f'{treatment_conv.sum():,}',
                    f'{treatment_conv.mean()*100:.2f}%'
                ],
            })
            st.table(result_df)

        with col2:
            st.markdown("### Statistical Tests")

            z_stat, p_val = proportion.proportions_ztest(
                [treatment_conv.sum(), control_conv.sum()],
                [n_users, n_users],
                alternative='larger'
            )

            cohens_h = proportion_effectsize(treatment_conv.mean(), control_conv.mean())

            st.metric("Z-statistic", f"{z_stat:.4f}")
            st.metric("P-value (one-sided)", f"{p_val:.6f}")
            st.metric("Cohen's h", f"{cohens_h:.4f}")

            if p_val < alpha:
                st.success(f"Statistically significant at α={alpha} → Recommend launch")
            else:
                st.warning(f"Not significant at α={alpha} → Continue observation")

        # Conversion rate bar chart
        st.markdown("---")
        st.subheader("Conversion Rate Comparison")

        # Wilson CI
        def wilson_ci(success, n, alpha_ci=0.05):
            p = success / n
            z = stats.norm.ppf(1 - alpha_ci / 2)
            denom = 1 + z**2 / n
            center = (p + z**2 / (2 * n)) / denom
            margin = z * np.sqrt((p * (1 - p) + z**2 / (4 * n)) / n) / denom
            return center - margin, center + margin

        ci_c_l, ci_c_u = wilson_ci(control_conv.sum(), n_users)
        ci_t_l, ci_t_u = wilson_ci(treatment_conv.sum(), n_users)

        fig_bar = go.Figure()

        cvr_control = control_conv.mean() * 100
        cvr_treatment = treatment_conv.mean() * 100

        fig_bar.add_trace(go.Bar(
            x=['Control (Orange)'], y=[cvr_control],
            name='Control',
            marker_color='#FF8C00',
            error_y=dict(
                type='data',
                symmetric=False,
                array=[ci_c_u * 100 - cvr_control],
                arrayminus=[cvr_control - ci_c_l * 100],
            )
        ))
        fig_bar.add_trace(go.Bar(
            x=['Treatment (Red)'], y=[cvr_treatment],
            name='Treatment',
            marker_color='#DC143C',
            error_y=dict(
                type='data',
                symmetric=False,
                array=[ci_t_u * 100 - cvr_treatment],
                arrayminus=[cvr_treatment - ci_t_l * 100],
            )
        ))

        fig_bar.update_layout(
            yaxis_title='Conversion Rate (%)',
            height=450,
            yaxis_range=[0, max(cvr_control, cvr_treatment) * 1.3],
        )
        st.plotly_chart(fig_bar, use_container_width=True)

        # Daily simulated trend
        st.markdown("---")
        st.subheader("Daily CVR Trend (Simulated)")

        n_days = 14
        daily_control = []
        daily_treatment = []

        for day in range(n_days):
            day_n = n_users // n_days
            dc = np.random.binomial(1, baseline_cvr + np.random.normal(0, 0.002), day_n)
            dt = np.random.binomial(1, treatment_cvr + np.random.normal(0, 0.002), day_n)
            daily_control.append(dc.mean() * 100)
            daily_treatment.append(dt.mean() * 100)

        fig_daily = go.Figure()
        days = [f'Day {i+1}' for i in range(n_days)]
        fig_daily.add_trace(go.Scatter(
            x=days, y=daily_treatment,
            mode='lines+markers', name='Treatment', line=dict(color='#DC143C', width=2)
        ))
        fig_daily.add_trace(go.Scatter(
            x=days, y=daily_control,
            mode='lines+markers', name='Control', line=dict(color='#FF8C00', width=2)
        ))
        fig_daily.update_layout(
            yaxis_title='CVR (%)', height=400,
            legend=dict(orientation='h', yanchor='bottom', y=1.02)
        )
        st.plotly_chart(fig_daily, use_container_width=True)

        # Summary
        st.markdown("---")
        st.markdown("### Experiment Summary")

        summary_col1, summary_col2, summary_col3 = st.columns(3)
        with summary_col1:
            st.metric("CVR Lift (absolute)", f"{(cvr_treatment - cvr_control):.2f} pp")
        with summary_col2:
            st.metric("CVR Lift (relative)",
                      f"{((cvr_treatment / cvr_control) - 1) * 100:.1f}%")
        with summary_col3:
            st.metric("Decision",
                      "Launch" if p_val < alpha else "Hold",
                      delta="✓ Significant" if p_val < alpha else "× Not Significant")


if __name__ == "__main__":
    main()
