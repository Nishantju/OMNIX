import streamlit as st
import pandas as pd
import plotly.express as px

from modules.shipment_dashboard import (
    get_shipment_dashboard_data,
    get_shipment_intelligence_data
)


def format_datetime(value):
    if value is None:
        return "Not available"

    return value.strftime("%d %b %Y, %I:%M %p UTC")


def render_shipment_control_tower():

    st.title("🚚 Shipment Control Tower")

    st.caption(
        "Centralized shipment monitoring, ETA prediction "
        "and delivery risk intelligence."
    )

    # --------------------------------------------------
    # REFRESH
    # --------------------------------------------------

    col1, col2 = st.columns([5, 1])

    with col2:
        if st.button("🔄 Refresh", use_container_width=True):
            st.rerun()

    # --------------------------------------------------
    # DATABASE RETRIEVAL
    # --------------------------------------------------

    try:
        data = get_shipment_dashboard_data(limit=100)
        intelligence = get_shipment_intelligence_data()

    except Exception as error:
        st.error("Unable to retrieve shipment intelligence.")
        st.exception(error)
        return

    total_shipments = data["total_shipments"]
    status_counts = data["status_counts"]

    status_map = {
        item["status"]: item["count"]
        for item in status_counts
    }

    in_transit = status_map.get("in_transit", 0)
    delivered = status_map.get("delivered", 0)

    pending = sum(
        count
        for status, count in status_map.items()
        if status in ("pending", "planned")
    )

    other = total_shipments - in_transit - delivered - pending

    # --------------------------------------------------
    # OPERATIONAL OVERVIEW
    # --------------------------------------------------

    st.subheader("Operational Overview")

    metrics = st.columns(5)

    metrics[0].metric("Total Shipments", total_shipments)
    metrics[1].metric("In Transit", in_transit)
    metrics[2].metric("Delivered", delivered)
    metrics[3].metric("Pending / Planned", pending)
    metrics[4].metric("Other Statuses", other)


        # --------------------------------------------------
    # SHIPMENT PHYSICAL SPECIFICATIONS
    # --------------------------------------------------

    st.subheader("📦 Shipment Physical Specifications")

    recent_shipments = data["recent_shipments"]

    if recent_shipments:

        physical_rows = []

        missing_dimensions = []

        for shipment in recent_shipments:

            weight = shipment["total_weight"]
            volume = shipment["total_volume"]

            if weight is None or volume is None:
                missing_dimensions.append(
                    shipment["shipment_number"]
                )

            physical_rows.append({
                "Shipment": shipment["shipment_number"],
                "Status": shipment["status"].replace(
                    "_", " "
                ).title(),
                "Origin": shipment["origin"],
                "Destination": shipment["destination"],
                "Weight (kg)": weight,
                "Volume (m³)": volume,
                "Route": shipment["route_code"] or "Unassigned",
                "Vehicle": shipment["vehicle_number"] or "Unassigned"
            })

        physical_df = pd.DataFrame(physical_rows)

        st.dataframe(
            physical_df,
            use_container_width=True,
            hide_index=True
        )

        st.caption(
            "Shipment dimensions are calculated from product "
            "unit weight and volume multiplied by shipment quantity."
        )

        if missing_dimensions:

            st.warning(
                f"{len(missing_dimensions)} shipment(s) have "
                "incomplete physical specifications."
            )

            with st.expander("View shipments requiring attention"):

                for shipment_number in missing_dimensions:
                    st.write(f"• {shipment_number}")

        else:

            st.success(
                "All displayed shipments have complete "
                "weight and volume specifications."
            )

    else:

        st.info("No shipment records available.")

    st.divider()

    # --------------------------------------------------
    # ETA INTELLIGENCE
    # --------------------------------------------------

    st.subheader("🔮 Delivery Prediction Intelligence")

    prediction_metrics = st.columns(3)

    prediction_metrics[0].metric(
        "🟢 On Time",
        intelligence["on_time_shipments"]
    )

    prediction_metrics[1].metric(
        "🟠 Projected Delays",
        intelligence["projected_delays"]
    )

    prediction_metrics[2].metric(
        "🔴 Overdue",
        intelligence["overdue_shipments"]
    )

    st.caption(
        "Predictions use route distance and vehicle average speed. "
        "They do not use live GPS, traffic or weather information."
    )

    st.divider()

    # --------------------------------------------------
    # SHIPMENT STATUS DISTRIBUTION
    # --------------------------------------------------

    st.subheader("Shipment Status Distribution")

    if status_counts:

        status_df = pd.DataFrame(status_counts)

        chart_col, summary_col = st.columns([3, 2])

        with chart_col:

            fig = px.pie(
                status_df,
                names="status",
                values="count",
                hole=0.55,
                title="Shipment Status Breakdown"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

        with summary_col:

            st.markdown("#### Status Summary")

            for item in status_counts:

                st.write(
                    f"**{item['status'].replace('_', ' ').title()}**"
                    f" — {item['count']}"
                )

    else:

        st.info("No shipment records are currently available.")

    st.divider()

    # --------------------------------------------------
    # ETA PREDICTION TABLE
    # --------------------------------------------------

    st.subheader("📍 Active Shipment ETA Monitoring")

    tracking_records = intelligence["tracking_records"]

    if tracking_records:

        eta_rows = []

        for record in tracking_records:

            eta_rows.append({
                "Shipment": record["shipment_number"],
                "Origin": record["origin"],
                "Destination": record["destination"],
                "Vehicle": record["vehicle_number"] or "Unassigned",
                "Route": record["route"] or "Unassigned",
                "Distance (km)": record["distance_km"],
                "Speed (km/h)": record["vehicle_average_speed"],
                "Travel Time (h)": record["estimated_travel_hours"],
                "Dispatch": format_datetime(record["dispatch_date"]),
                "Predicted ETA": format_datetime(
                    record["estimated_arrival"]
                ),
                "Deadline": format_datetime(
                    record["customer_delivery_deadline"]
                ),
                "Prediction": record["prediction"]
            })

        eta_df = pd.DataFrame(eta_rows)

        st.dataframe(
            eta_df,
            use_container_width=True,
            hide_index=True
        )

        st.caption(
            f"Showing {len(eta_rows)} successfully tracked active shipments."
        )

    else:

        st.info(
            "No active shipments are currently available for ETA prediction."
        )

    # --------------------------------------------------
    # DELAY ALERTS
    # --------------------------------------------------

    st.divider()

    st.subheader("⚠️ Shipment Delay Alerts")

    delayed_records = [
        record
        for record in tracking_records
        if record["prediction"] in (
            "PROJECTED_DELAY",
            "OVERDUE"
        )
    ]

    if delayed_records:

        for record in delayed_records:

            if record["prediction"] == "OVERDUE":

                st.error(
                    f"OVERDUE — {record['shipment_number']} | "
                    f"{record['origin']} → {record['destination']}"
                )

            else:

                st.warning(
                    f"PROJECTED DELAY — {record['shipment_number']} | "
                    f"{record['origin']} → {record['destination']}"
                )

    else:

        st.success(
            "No projected or overdue shipment delays detected."
        )

    # --------------------------------------------------
    # TRACKING ERRORS
    # --------------------------------------------------

    tracking_errors = intelligence["tracking_errors"]

    if tracking_errors:

        st.divider()

        st.subheader("🛠️ Tracking Configuration Issues")

        st.warning(
            f"{len(tracking_errors)} active shipment(s) "
            "could not be tracked."
        )

        error_df = pd.DataFrame(tracking_errors)

        st.dataframe(
            error_df,
            use_container_width=True,
            hide_index=True
        )

    # --------------------------------------------------
    # RECENT SHIPMENTS
    # --------------------------------------------------

    st.divider()

    st.subheader("Recent Shipments")

    recent_shipments = data["recent_shipments"]

    if recent_shipments:

        recent_df = pd.DataFrame(recent_shipments)

        display_columns = [
            "shipment_number",
            "order_id",
            "origin",
            "destination",
            "status",
            "route_code",
            "vehicle_number",
            "distance_km",
            "expected_delivery_date"
        ]

        display_df = recent_df[display_columns].copy()

        display_df.columns = [
            "Shipment Number",
            "Order ID",
            "Origin",
            "Destination",
            "Status",
            "Route",
            "Vehicle",
            "Distance (km)",
            "Expected Delivery"
        ]

        st.dataframe(
            display_df,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info("No recent shipment records to display.")

    # --------------------------------------------------
    # FOOTER
    # --------------------------------------------------

    st.divider()

    st.caption(
        "OMNIX Shipment Intelligence | "
        "ETA model: Constant average vehicle speed | "
        "Database-backed monitoring"
    )
