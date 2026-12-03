import streamlit as st
from config.settings import OMNIX_DEMO_MODE
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta

from modules.authentication_ui import (
    render_login,
    get_current_employee,
    render_logout
)

from services.demo_bootstrap import provision_demo_employee



# ============================================================
# 1. PAGE CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="OMNIX | Supply Chain Intelligence",
    page_icon="🌐",
    layout="wide",
    initial_sidebar_state="expanded"
)


# ============================================================
# 2. CUSTOM CSS
# ============================================================

st.markdown("""
<style>

@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
}

.stApp {
    background-color: #0B1120;
    color: #E5E7EB;
}

/* Sidebar */

[data-testid="stSidebar"] {
    background-color: #111827;
    border-right: 1px solid #263244;
}

[data-testid="stSidebar"] h1 {
    color: #38BDF8;
    font-weight: 800;
}

[data-testid="stSidebar"] p {
    color: #9CA3AF;
}

/* Main heading */

.main-title {
    font-size: 34px;
    font-weight: 800;
    color: #F8FAFC;
    margin-bottom: 0;
}

.main-subtitle {
    color: #94A3B8;
    font-size: 14px;
    margin-top: 5px;
}

/* KPI Cards */

.kpi-card {
    background: linear-gradient(145deg, #172338, #111827);
    border: 1px solid #26364D;
    border-radius: 12px;
    padding: 20px;
    min-height: 125px;
}

.kpi-label {
    color: #94A3B8;
    font-size: 13px;
    font-weight: 500;
}

.kpi-value {
    color: #F8FAFC;
    font-size: 29px;
    font-weight: 800;
    margin-top: 8px;
}

.kpi-change {
    color: #38BDF8;
    font-size: 12px;
    margin-top: 5px;
}

/* Section headings */

.section-title {
    font-size: 18px;
    font-weight: 700;
    color: #F8FAFC;
    margin-top: 15px;
    margin-bottom: 10px;
}

/* Status */

.status-online {
    color: #4ADE80;
    font-weight: 600;
}

div[data-testid="stMetric"] {
    background-color: #172338;
    border: 1px solid #26364D;
    padding: 15px;
    border-radius: 10px;
}

</style>
""", unsafe_allow_html=True)


# ============================================================
# 3. EMPLOYEE AUTHENTICATION / DEMO MODE
# ============================================================

# PUBLIC DEMO MODE:
# Uses a dedicated demo viewer account, never an administrator account.

DEMO_MODE = OMNIX_DEMO_MODE

if DEMO_MODE:

    @st.cache_resource
    def get_demo_employee_id():
        return provision_demo_employee()

    try:
        demo_employee_id = get_demo_employee_id()
        st.session_state["omnix_employee_id"] = demo_employee_id

    except Exception as error:
        print(f"OMNIX demo initialization failed: {error}")
        st.error(
            "OMNIX demo database could not be initialized. "
            "Please check the application logs."
        )
        st.stop()

current_employee = get_current_employee()

if current_employee is None:

    if DEMO_MODE:
        st.error("The OMNIX demo account could not be loaded.")
        st.stop()

    render_login()
    st.stop()


# ============================================================
# AUTHENTICATED EMPLOYEE INFORMATION
# ============================================================

employee_role = current_employee["role"]


# ============================================================
# 4. SAMPLE SIMULATED DATA
# ============================================================

inventory_data = pd.DataFrame({
    "Day": pd.date_range(
        end=datetime.today(),
        periods=7
    ),
    "Warehouse A": [820, 790, 850, 810, 780, 860, 900],
    "Warehouse B": [650, 680, 630, 700, 720, 690, 750],
    "Warehouse C": [480, 510, 500, 530, 550, 520, 570]
})


demand_data = pd.DataFrame({
    "Day": ["Monday", "Tuesday", "Wednesday",
            "Thursday", "Friday", "Saturday", "Sunday"],
    "Demand": [420, 460, 510, 480, 550, 620, 580],
    "Fulfilled": [400, 440, 490, 470, 520, 590, 560]
})


shipment_data = pd.DataFrame({
    "Status": ["Delivered", "In Transit", "Pending", "Delayed"],
    "Count": [128, 42, 25, 8]
})


alerts_data = pd.DataFrame({
    "Alert": [
        "Low inventory detected",
        "Shipment delivery delayed",
        "Warehouse capacity warning",
        "Vehicle maintenance required"
    ],
    "Location": [
        "Market 04",
        "Warehouse B",
        "Warehouse C",
        "Vehicle OMN-102"
    ],
    "Priority": [
        "High",
        "Medium",
        "Medium",
        "High"
    ],
    "Status": [
        "Requires Attention",
        "Under Monitoring",
        "Under Monitoring",
        "Requires Attention"
    ]
})


# ============================================================
# 4. SIDEBAR NAVIGATION
# ============================================================

with st.sidebar:

    st.markdown("# OMNIX")

    st.caption("SUPPLY CHAIN INTELLIGENCE")

    st.markdown("---")

    st.markdown("### MAIN NAVIGATION")

    menu = [
        "Dashboard",
        "Notification Center",
        "Inventory Management",
        "Product Management",
        "Orders Management",
        "Shipment Control Tower",
        "Shipment Route Assignment",
        "Vehicle-Shipment Assignment",
        "Factories",
        "Warehouses",
        "Markets",
        "Transportation",
        "Workforce Management",
        "Demand Forecasting",
        "Optimization Engine",
        "Digital Twin Simulation",
        "Contingency Management",
        "Task Management",
        "Analytics & Reports",
        "Administration"
    ]

    # Keep Administration hidden until its module is implemented.
    if employee_role != "admin" or DEMO_MODE:
        menu.remove("Administration")

    selected_page = st.radio(
        "Navigation",
        menu,
        label_visibility="collapsed"
    )

    st.markdown("---")

    st.markdown("### SYSTEM STATUS")

    st.markdown(
        '<p class="status-online">● System Operational</p>',
        unsafe_allow_html=True
    )

    st.caption("OMNIX Development Version 0.1")

    st.markdown("---")

    st.caption("Predict. Optimize. Simulate. Execute.")

    # Logout is disabled during the local HR demonstration.
    if not DEMO_MODE:
        render_logout()


# ============================================================
# 5. SERVER-SIDE PAGE ACCESS CONTROL
# ============================================================

# Hiding Administration from the navigation is not sufficient.
# Enforce its access restriction before page routing.

if selected_page == "Administration" and (
    employee_role != "admin" or DEMO_MODE
):

    st.error("You are not authorized to access Administration.")

    st.stop()


if selected_page == "Product Management":

    from modules.product_management_ui import (
        render_product_management_page
    )

    render_product_management_page()


elif selected_page == "Inventory Management":

    from modules.inventory_management_ui import (
        render_inventory_management
    )

    render_inventory_management(
        employee_id=current_employee["id"]
    )


# ============================================================
# 6. PAGE ROUTING
# ============================================================

if selected_page == "Inventory Management":

    from modules.inventory_management_ui import (
        render_inventory_management
    )

    render_inventory_management(
        employee_id=current_employee["id"]
    )

elif selected_page == "Notification Center":

    from modules.notification_center_ui import (
        render_notification_center
    )

    render_notification_center(
        employee_id=current_employee["id"]
    )


elif selected_page == "Factories":

    from modules.factory_management_ui import (
        render_factory_management_page
    )

    render_factory_management_page()

elif selected_page == "Warehouses":

    from modules.warehouse_management_ui import (
        render_warehouse_management_page
    )

    render_warehouse_management_page()


elif selected_page == "Markets":

    from modules.market_management_ui import (
        render_market_management_page
    )

    render_market_management_page()



elif selected_page == "Orders Management":

    from modules.distribution.orders_management_ui import (
        render_orders_management
    )

    render_orders_management()



elif selected_page == "Shipment Control Tower":

    from modules.shipment_control_tower_ui import (
        render_shipment_control_tower
    )

    render_shipment_control_tower()



elif selected_page == "Shipment Route Assignment":

    from modules.shipment_route_assignment_ui import (
        render_shipment_route_assignment_page
    )

    render_shipment_route_assignment_page()



elif selected_page == "Vehicle-Shipment Assignment":

    from modules.vehicle_shipment_assignment_ui import (
        render_vehicle_shipment_assignment_page
    )

    render_vehicle_shipment_assignment_page(
        employee_id=current_employee["id"]
    )





elif selected_page == "Transportation":

    st.title("🚚 Transportation Management")

    transportation_tabs = st.tabs([
        "Driver Management",
        "Vehicle Management",
        "Route Management",
        "Fleet Capacity Dashboard"
    ])

    # --------------------------------------------------------
    # DRIVER MANAGEMENT
    # --------------------------------------------------------

    with transportation_tabs[0]:

        from modules.driver_management_ui import (
            render_driver_management_page
        )

        render_driver_management_page(
            employee_id=current_employee["id"]
        )

    # --------------------------------------------------------
    # VEHICLE MANAGEMENT
    # --------------------------------------------------------

    with transportation_tabs[1]:

        from modules.vehicle_management_ui import (
            render_vehicle_management_page
        )

        render_vehicle_management_page()

    # --------------------------------------------------------
    # ROUTE MANAGEMENT
    # --------------------------------------------------------

    with transportation_tabs[2]:

        from modules.route_management_ui import (
            render_route_management_page
        )

        render_route_management_page()

    # --------------------------------------------------------
    # FLEET CAPACITY DASHBOARD
    # --------------------------------------------------------

    with transportation_tabs[3]:

        from modules.fleet_capacity_dashboard_ui import (
            render_fleet_capacity_dashboard
        )

        render_fleet_capacity_dashboard()


# ============================================================
# WORKFORCE MANAGEMENT
# ============================================================

elif selected_page == "Workforce Management":

    from modules.workforce.workforce_management_ui import (
        render_workforce_management_page
    )

    render_workforce_management_page()



# ============================================================
# DEMAND FORECASTING
# ============================================================

elif selected_page == "Demand Forecasting":

    from modules.forecasting.demand_forecasting_ui import (
        render_demand_forecasting_page
    )

    render_demand_forecasting_page()




# ============================================================
# TASK MANAGEMENT
# ============================================================

elif selected_page == "Task Management":

    from modules.task_management_ui import (
        render_task_management_page
    )

    render_task_management_page()



# ============================================================
# CONTINGENCY MANAGEMENT
# ============================================================

elif selected_page == "Contingency Management":

    from modules.contingency_management_ui import (
        render_contingency_management_page
    )

    render_contingency_management_page()


# ============================================================
# OPTIMIZATION ENGINE
# ============================================================

elif selected_page == "Optimization Engine":

    from modules.optimization_engine_ui import (
        render_optimization_engine_page
    )

    render_optimization_engine_page()



# ============================================================
# ANALYTICS & REPORTS
# ============================================================

elif selected_page == "Analytics & Reports":

    from modules.analytics_reports_ui import (
        render_analytics_reports_page
    )

    render_analytics_reports_page()



else:
    # ============================================================
    # 5. DASHBOARD HEADER
    # ============================================================

    st.markdown(
        '<div class="main-title">OMNIX Operations Center</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="main-subtitle">'
        'AI-Powered Supply Chain Intelligence & Digital Twin Platform'
        '</div>',
        unsafe_allow_html=True
    )

    st.write("")

    col1, col2 = st.columns([3, 1])

    with col1:
        st.markdown("### Operations Overview")

    with col2:
        st.markdown(
            f"**Last Updated:** {datetime.now().strftime('%d %b %Y, %H:%M')}"
        )


    # ============================================================
    # 6. KPI CARDS
    # ============================================================

    kpi1, kpi2, kpi3, kpi4 = st.columns(4)

    with kpi1:
        st.markdown("""
        <div class="kpi-card">
            <div class="kpi-label">TOTAL INVENTORY</div>
            <div class="kpi-value">24,850</div>
            <div class="kpi-change">Units across all locations</div>
        </div>
        """, unsafe_allow_html=True)

    with kpi2:
        st.markdown("""
        <div class="kpi-card">
            <div class="kpi-label">ACTIVE SHIPMENTS</div>
            <div class="kpi-value">42</div>
            <div class="kpi-change">Currently in transit</div>
        </div>
        """, unsafe_allow_html=True)

    with kpi3:
        st.markdown("""
        <div class="kpi-card">
            <div class="kpi-label">PENDING ORDERS</div>
            <div class="kpi-value">25</div>
            <div class="kpi-change">Awaiting processing</div>
        </div>
        """, unsafe_allow_html=True)

    with kpi4:
        st.markdown("""
        <div class="kpi-card">
            <div class="kpi-label">ON-TIME DELIVERY</div>
            <div class="kpi-value">94.6%</div>
            <div class="kpi-change">Simulated performance</div>
        </div>
        """, unsafe_allow_html=True)


    st.write("")
    st.write("")


    # ============================================================
    # 7. INVENTORY MONITORING
    # ============================================================

    st.markdown(
        '<div class="section-title">Inventory Monitoring</div>',
        unsafe_allow_html=True
    )

    fig_inventory = go.Figure()

    fig_inventory.add_trace(go.Scatter(
        x=inventory_data["Day"],
        y=inventory_data["Warehouse A"],
        mode="lines+markers",
        name="Warehouse A"
    ))

    fig_inventory.add_trace(go.Scatter(
        x=inventory_data["Day"],
        y=inventory_data["Warehouse B"],
        mode="lines+markers",
        name="Warehouse B"
    ))

    fig_inventory.add_trace(go.Scatter(
        x=inventory_data["Day"],
        y=inventory_data["Warehouse C"],
        mode="lines+markers",
        name="Warehouse C"
    ))

    fig_inventory.update_layout(
        template="plotly_dark",
        paper_bgcolor="#111827",
        plot_bgcolor="#111827",
        height=350,
        margin=dict(l=20, r=20, t=30, b=20),
        legend=dict(orientation="h", y=1.12),
        xaxis_title="Date",
        yaxis_title="Inventory Units"
    )

    st.plotly_chart(
        fig_inventory,
        use_container_width=True
    )


    # ============================================================
    # 8. DEMAND VS FULFILMENT
    # ============================================================

    st.markdown(
        '<div class="section-title">Demand vs Order Fulfilment</div>',
        unsafe_allow_html=True
    )

    col1, col2 = st.columns(2)

    with col1:

        fig_demand = go.Figure()

        fig_demand.add_trace(go.Bar(
            x=demand_data["Day"],
            y=demand_data["Demand"],
            name="Demand"
        ))

        fig_demand.add_trace(go.Bar(
            x=demand_data["Day"],
            y=demand_data["Fulfilled"],
            name="Fulfilled"
        ))

        fig_demand.update_layout(
            template="plotly_dark",
            paper_bgcolor="#111827",
            plot_bgcolor="#111827",
            barmode="group",
            height=350,
            margin=dict(l=20, r=20, t=30, b=20)
        )

        st.plotly_chart(
            fig_demand,
            use_container_width=True
        )


    # ============================================================
    # 9. SHIPMENT STATUS
    # ============================================================

    with col2:

        fig_shipment = px.pie(
            shipment_data,
            names="Status",
            values="Count",
            hole=0.65
        )

        fig_shipment.update_layout(
            template="plotly_dark",
            paper_bgcolor="#111827",
            plot_bgcolor="#111827",
            height=350,
            margin=dict(l=20, r=20, t=30, b=20),
            legend=dict(orientation="h", y=-0.1)
        )

        st.plotly_chart(
            fig_shipment,
            use_container_width=True
        )


    # ============================================================
    # 10. OPERATIONAL ALERTS
    # ============================================================

    st.markdown(
        '<div class="section-title">Operational Alerts & Notifications</div>',
        unsafe_allow_html=True
    )

    st.dataframe(
        alerts_data,
        use_container_width=True,
        hide_index=True
    )


    # ============================================================
    # 11. FOOTER
    # ============================================================

    st.markdown("---")

    st.markdown(
        """
        <div style="text-align:center; color:#64748B; font-size:12px;">
            OMNIX | Predict. Optimize. Simulate. Execute.<br>
            Supply Chain Intelligence & Digital Twin Platform
        </div>
        """,
        unsafe_allow_html=True
    )