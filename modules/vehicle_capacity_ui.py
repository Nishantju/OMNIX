import streamlit as st
import pandas as pd

from database.connection import SessionLocal
from database.models import Shipment
from database.vehicle_capacity import analyze_vehicle_capacity


# ============================================================
# LOAD ELIGIBLE SHIPMENTS
# ============================================================

def load_capacity_shipments():

    db = SessionLocal()

    try:

        shipments = (
            db.query(Shipment)
            .filter(
                Shipment.status == "planned",
                Shipment.vehicle_id.is_(None)
            )
            .order_by(Shipment.id.desc())
            .all()
        )

        records = []

        for shipment in shipments:

            records.append({

                "ID": shipment.id,

                "Shipment Number": shipment.shipment_number,

                "Origin": shipment.origin,

                "Destination": shipment.destination,

                "Weight (kg)": shipment.total_weight,

                "Volume (m3)": shipment.total_volume,

                "Status": shipment.status
            })

        return records

    finally:
        db.close()


# ============================================================
# VEHICLE CAPACITY ANALYSIS INTERFACE
# ============================================================

def render_vehicle_capacity_analysis():

    st.subheader("Vehicle Capacity Analysis")

    st.caption(
        "Analyse shipment weight and volume requirements "
        "against the available operational fleet."
    )

    st.info(
        "This analysis is read-only. It does not assign vehicles "
        "or modify shipment and fleet records."
    )

    # --------------------------------------------------------
    # SHIPMENT SELECTION
    # --------------------------------------------------------

    shipments = load_capacity_shipments()

    if not shipments:

        st.warning(
            "No planned, unassigned shipments are currently available."
        )

        return

    shipment_options = {

        (
            f"{item['Shipment Number']} | "
            f"{item['Origin']} → {item['Destination']}"
        ): item["ID"]

        for item in shipments
    }

    selected_shipment = st.selectbox(
        "Select Shipment",
        list(shipment_options.keys()),
        key="capacity_shipment_select"
    )

    shipment_id = shipment_options[selected_shipment]

    selected_record = next(
        item for item in shipments
        if item["ID"] == shipment_id
    )

    # --------------------------------------------------------
    # SHIPMENT REQUIREMENTS
    # --------------------------------------------------------

    st.markdown("### Shipment Requirements")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Shipment Weight",
        (
            f"{selected_record['Weight (kg)']:,.2f} kg"
            if selected_record["Weight (kg)"] is not None
            else "Unknown"
        )
    )

    col2.metric(
        "Shipment Volume",
        (
            f"{selected_record['Volume (m3)']:,.3f} m³"
            if selected_record["Volume (m3)"] is not None
            else "Unknown"
        )
    )

    col3.metric(
        "Shipment Status",
        selected_record["Status"].title()
    )

    st.divider()

    # --------------------------------------------------------
    # RUN ANALYSIS
    # --------------------------------------------------------

    if st.button(
        "Analyse Vehicle Capacity",
        type="primary",
        use_container_width=True
    ):

        db = SessionLocal()

        try:

            result = analyze_vehicle_capacity(
                db=db,
                shipment_id=shipment_id
            )

            st.session_state["vehicle_capacity_result"] = result
            st.session_state["vehicle_capacity_shipment_id"] = shipment_id

        except Exception as error:

            st.session_state.pop(
                "vehicle_capacity_result",
                None
            )

            st.error(str(error))

        finally:
            db.close()

    # --------------------------------------------------------
    # DISPLAY RESULTS
    # --------------------------------------------------------

    result = st.session_state.get(
        "vehicle_capacity_result"
    )

    result_shipment_id = st.session_state.get(
        "vehicle_capacity_shipment_id"
    )

    if not result or result_shipment_id != shipment_id:
        return

    st.markdown("### Fleet Capacity Results")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Total Vehicles Analysed",
        result["total_vehicles"]
    )

    col2.metric(
        "Suitable Vehicles",
        result["suitable_vehicles"]
    )

    col3.metric(
        "Unsuitable Vehicles",
        (
            result["total_vehicles"]
            - result["suitable_vehicles"]
        )
    )

    if result["total_vehicles"] == 0:

        st.warning(
            "No registered vehicles are available for analysis. "
            "Register vehicles to generate capacity recommendations."
        )

        return

    records = result["vehicles"]

    # --------------------------------------------------------
    # SUITABLE VEHICLE RECOMMENDATIONS
    # --------------------------------------------------------

    st.markdown("### Recommended Vehicles")

    suitable_records = [
        item for item in records
        if item["Suitable"]
    ]

    if suitable_records:

        st.success(
            f"{len(suitable_records)} vehicle(s) satisfy "
            "both shipment capacity requirements."
        )

        suitable_df = pd.DataFrame(suitable_records)

        st.dataframe(
            suitable_df[
                [
                    "Vehicle Number",
                    "Vehicle Type",
                    "Weight Utilization (%)",
                    "Volume Utilization (%)",
                    "Remaining Weight (kg)",
                    "Remaining Volume (m3)"
                ]
            ],
            use_container_width=True,
            hide_index=True
        )

    else:

        st.warning(
            "No suitable vehicle was found for this shipment."
        )

    # --------------------------------------------------------
    # COMPLETE FLEET ANALYSIS
    # --------------------------------------------------------

    st.markdown("### Complete Fleet Analysis")

    display_records = []

    for item in records:

        display_records.append({

            "Vehicle Number": item["Vehicle Number"],

            "Vehicle Type": item["Vehicle Type"],

            "Weight Capacity (kg)": item["Weight Capacity (kg)"],

            "Volume Capacity (m3)": item["Volume Capacity (m3)"],

            "Weight Utilization (%)": item["Weight Utilization (%)"],

            "Volume Utilization (%)": item["Volume Utilization (%)"],

            "Remaining Weight (kg)": item["Remaining Weight (kg)"],

            "Remaining Volume (m3)": item["Remaining Volume (m3)"],

            "Vehicle Status": item["Vehicle Status"],

            "Maintenance": item["Maintenance Status"],

            "Classification": item["Classification"],

            "Reasons": "; ".join(item["Reasons"])
        })

    result_df = pd.DataFrame(display_records)

    st.dataframe(
        result_df,
        use_container_width=True,
        hide_index=True
    )

    st.download_button(
        "Download Capacity Analysis CSV",
        data=result_df.to_csv(index=False).encode("utf-8"),
        file_name=(
            f"vehicle_capacity_{result['shipment_number']}.csv"
        ),
        mime="text/csv"
    )

    # --------------------------------------------------------
    # CAPACITY UTILIZATION VISUALIZATION
    # --------------------------------------------------------

    st.markdown("### Vehicle Utilization Comparison")

    chart_records = [
        item for item in records
        if (
            item["Weight Utilization (%)"] is not None
            and item["Volume Utilization (%)"] is not None
        )
    ]

    if chart_records:

        chart_df = pd.DataFrame([
            {
                "Vehicle": item["Vehicle Number"],
                "Weight Utilization (%)": item["Weight Utilization (%)"],
                "Volume Utilization (%)": item["Volume Utilization (%)"]
            }
            for item in chart_records
        ])

        chart_df = chart_df.set_index("Vehicle")

        st.bar_chart(chart_df)

    st.caption(
        "Utilization above 100% indicates an overloaded vehicle. "
        "Final assignment must still pass the shipment assignment "
        "validation checks."
    )