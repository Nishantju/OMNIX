import streamlit as st
import pandas as pd

from database.connection import SessionLocal
from database.fleet_analytics import get_fleet_capacity_dashboard


# ============================================================
# LOAD FLEET ANALYTICS
# ============================================================

def load_fleet_dashboard_data():

    db = SessionLocal()

    try:

        return get_fleet_capacity_dashboard(db)

    finally:
        db.close()


# ============================================================
# FLEET CAPACITY DASHBOARD
# ============================================================

def render_fleet_capacity_dashboard():

    st.title("🚛 Fleet Capacity Dashboard")

    st.caption(
        "OMNIX | Fleet intelligence, capacity analytics "
        "and operational readiness"
    )

    st.info(
        "This dashboard is read-only. It analyses existing "
        "vehicle and shipment records without modifying them."
    )

    if st.button("Refresh Fleet Analytics"):

        st.rerun()

    try:

        result = load_fleet_dashboard_data()

    except Exception as error:

        st.error(f"Unable to load fleet analytics: {error}")

        return

    # --------------------------------------------------------
    # FLEET OVERVIEW
    # --------------------------------------------------------

    st.header("Fleet Overview")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Total Vehicles",
        result["total_vehicles"]
    )

    col2.metric(
        "Available Vehicles",
        result["available_vehicles"]
    )

    col3.metric(
        "Fleet Ready",
        result["ready_vehicles"]
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Assigned Vehicles",
        result["assigned_vehicles"]
    )

    col2.metric(
        "Maintenance Vehicles",
        result["maintenance_vehicles"]
    )

    col3.metric(
        "Unavailable Vehicles",
        result["unavailable_vehicles"]
    )

    st.divider()

    # --------------------------------------------------------
    # FLEET CAPACITY
    # --------------------------------------------------------

    st.header("Fleet Capacity")

    col1, col2 = st.columns(2)

    col1.metric(
        "Total Weight Capacity",
        f"{result['total_weight_capacity']:,.2f} kg"
    )

    col2.metric(
        "Total Volume Capacity",
        f"{result['total_volume_capacity']:,.3f} m³"
    )

    col1, col2 = st.columns(2)

    col1.metric(
        "Available Weight Capacity",
        f"{result['available_weight_capacity']:,.2f} kg"
    )

    col2.metric(
        "Available Volume Capacity",
        f"{result['available_volume_capacity']:,.3f} m³"
    )

    st.divider()

    # --------------------------------------------------------
    # FLEET STATUS DISTRIBUTION
    # --------------------------------------------------------

    st.header("Fleet Status Distribution")

    status_df = pd.DataFrame({

        "Status": [
            "Available",
            "Assigned",
            "Maintenance",
            "Unavailable"
        ],

        "Vehicles": [
            result["available_vehicles"],
            result["assigned_vehicles"],
            result["maintenance_vehicles"],
            result["unavailable_vehicles"]
        ]
    })

    if result["total_vehicles"] > 0:

        st.bar_chart(
            status_df.set_index("Status")
        )

    else:

        st.warning(
            "No vehicles are registered in the fleet."
        )

    st.divider()

    # --------------------------------------------------------
    # VEHICLE CAPACITY DETAILS
    # --------------------------------------------------------

    st.header("Vehicle Capacity Details")

    if result["fleet_records"]:

        fleet_df = pd.DataFrame(
            result["fleet_records"]
        )

        st.dataframe(
            fleet_df,
            use_container_width=True,
            hide_index=True
        )

        st.download_button(
            "Download Fleet Analytics CSV",
            data=fleet_df.to_csv(
                index=False
            ).encode("utf-8"),
            file_name="omnix_fleet_analytics.csv",
            mime="text/csv"
        )

    else:

        st.info(
            "Register vehicles to view detailed fleet analytics."
        )

    st.divider()

    # --------------------------------------------------------
    # OVERLOADING AND OPERATIONAL ALERTS
    # --------------------------------------------------------

    st.header("Fleet Alerts")

    if result["alerts"]:

        alerts_df = pd.DataFrame(
            result["alerts"]
        )

        st.dataframe(
            alerts_df,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.success(
            "No fleet capacity or assignment alerts detected."
        )

    st.caption(
        "Capacity figures represent registered vehicle ratings. "
        "Current load figures are based on active assignments "
        "with linked shipments. This dashboard does not authorize "
        "or execute vehicle assignments."
    )