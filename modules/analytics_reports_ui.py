import streamlit as st
import pandas as pd

from database.connection import SessionLocal

from database.analytics_operations import (
    get_executive_overview
)

from database.report_exports import (
    generate_executive_report,
    generate_inventory_report,
    generate_low_stock_report,
    generate_order_report,
    generate_shipment_report,
    generate_fleet_report,
    generate_fleet_alert_report,
    generate_workforce_report,
    generate_incident_report,
    generate_recovery_plan_report,
    generate_all_reports_zip,
    dataframe_to_csv_bytes
)


# ============================================================
# PAGE HEADER
# ============================================================

def render_analytics_reports_page():

    st.title("📊 Analytics & Reports")

    st.caption(
        "Operational intelligence, performance reporting "
        "and downloadable business reports."
    )

    employee_id = st.session_state.get(
        "omnix_employee_id"
    )

    if not employee_id:
        st.error("Unable to identify the authenticated employee.")
        return

    db = SessionLocal()

    try:

        # ----------------------------------------------------
        # LOAD EXECUTIVE SUMMARY
        # ----------------------------------------------------

        overview = get_executive_overview(db)

        # ----------------------------------------------------
        # REPORT TABS
        # ----------------------------------------------------

        tabs = st.tabs([
            "📊 Report Overview",
            "📁 Individual Reports",
            "📦 Complete Export",
            "ℹ️ Export Information"
        ])

        # ====================================================
        # TAB 1: REPORT OVERVIEW
        # ====================================================

        with tabs[0]:

            st.subheader("Operational Snapshot")

            col1, col2, col3, col4 = st.columns(4)

            col1.metric(
                "Factories",
                overview["factories"]
            )

            col2.metric(
                "Warehouses",
                overview["warehouses"]
            )

            col3.metric(
                "Markets",
                overview["markets"]
            )

            col4.metric(
                "Products",
                overview["products"]
            )

            col5, col6, col7, col8 = st.columns(4)

            col5.metric(
                "Orders",
                overview["orders"]
            )

            col6.metric(
                "Shipments",
                overview["shipments"]
            )

            col7.metric(
                "Vehicles",
                overview["vehicles"]
            )

            col8.metric(
                "Employees",
                overview["employees"]
            )

            st.divider()

            st.subheader("Inventory Position")

            col1, col2, col3 = st.columns(3)

            col1.metric(
                "Available Stock",
                f'{overview["total_available_stock"]:,.2f}'
            )

            col2.metric(
                "Reserved Stock",
                f'{overview["total_reserved_stock"]:,.2f}'
            )

            col3.metric(
                "Damaged Stock",
                f'{overview["total_damaged_stock"]:,.2f}'
            )

            st.divider()

            st.subheader("Operational Activities")

            col1, col2, col3, col4 = st.columns(4)

            col1.metric(
                "Tasks",
                overview["tasks"]
            )

            col2.metric(
                "Open Incidents",
                overview["open_incidents"]
            )

            col3.metric(
                "Recovery Plans",
                overview["recovery_plans"]
            )

            col4.metric(
                "Inventory Transfers",
                overview["inventory_transfers"]
            )

            st.divider()

            st.subheader("Available Reports")

            report_names = [
                "Executive Summary",
                "Inventory Report",
                "Low Stock Report",
                "Orders Report",
                "Shipments Report",
                "Fleet Report",
                "Fleet Alerts",
                "Workforce Report",
                "Incident Report",
                "Recovery Plans Report"
            ]

            for index in range(0, len(report_names), 2):

                col1, col2 = st.columns(2)

                col1.write(
                    f"📄 {report_names[index]}"
                )

                if index + 1 < len(report_names):

                    col2.write(
                        f"📄 {report_names[index + 1]}"
                    )

        # ====================================================
        # TAB 2: INDIVIDUAL REPORTS
        # ====================================================

        with tabs[1]:

            st.subheader("Individual Report Downloads")

            report_options = {

                "Executive Summary":
                    lambda: generate_executive_report(db),

                "Inventory Report":
                    lambda: generate_inventory_report(db),

                "Low Stock Report":
                    lambda: generate_low_stock_report(db),

                "Orders Report":
                    lambda: generate_order_report(db),

                "Shipments Report":
                    lambda: generate_shipment_report(db),

                "Fleet Report":
                    lambda: generate_fleet_report(db),

                "Fleet Alerts":
                    lambda: generate_fleet_alert_report(db),

                "Workforce Report":
                    lambda: generate_workforce_report(db),

                "Incident Report":
                    lambda: generate_incident_report(
                        db,
                        employee_id
                    ),

                "Recovery Plans Report":
                    lambda: generate_recovery_plan_report(
                        db,
                        employee_id
                    )
            }

            selected_report = st.selectbox(
                "Select Report",
                list(report_options.keys())
            )

            if st.button(
                "Generate Selected Report",
                use_container_width=True
            ):

                try:

                    dataframe = report_options[
                        selected_report
                    ]()

                    st.session_state[
                        "omnix_generated_report"
                    ] = dataframe

                    st.session_state[
                        "omnix_generated_report_name"
                    ] = selected_report

                    st.success(
                        f"{selected_report} generated successfully."
                    )

                except Exception as error:

                    st.error(
                        f"Report generation failed: {error}"
                    )

            if "omnix_generated_report" in st.session_state:

                dataframe = st.session_state[
                    "omnix_generated_report"
                ]

                report_name = st.session_state[
                    "omnix_generated_report_name"
                ]

                st.divider()

                st.subheader(
                    f"{report_name} Preview"
                )

                st.caption(
                    f"Records: {len(dataframe)}"
                )

                st.dataframe(
                    dataframe,
                    use_container_width=True,
                    hide_index=True
                )

                filename = (
                    report_name.lower()
                    .replace(" ", "_")
                    + ".csv"
                )

                csv_data = dataframe_to_csv_bytes(
                    dataframe
                )

                st.download_button(
                    label="⬇️ Download CSV",
                    data=csv_data,
                    file_name=filename,
                    mime="text/csv",
                    use_container_width=True
                )

        # ====================================================
        # TAB 3: COMPLETE EXPORT
        # ====================================================

        with tabs[2]:

            st.subheader(
                "Complete Operational Report Package"
            )

            st.write(
                "Generate a ZIP archive containing all "
                "10 operational CSV reports."
            )

            st.info(
                "The export uses current database records. "
                "No operational records are modified."
            )

            if st.button(
                "Generate Complete Report Package",
                use_container_width=True
            ):

                try:

                    with st.spinner(
                        "Generating operational reports..."
                    ):

                        zip_data = generate_all_reports_zip(
                            db,
                            employee_id
                        )

                    st.session_state[
                        "omnix_complete_report_zip"
                    ] = zip_data

                    st.success(
                        "Complete report package generated successfully."
                    )

                except Exception as error:

                    st.error(
                        f"ZIP generation failed: {error}"
                    )

            if "omnix_complete_report_zip" in st.session_state:

                zip_data = st.session_state[
                    "omnix_complete_report_zip"
                ]

                st.download_button(
                    label="⬇️ Download All Reports (ZIP)",
                    data=zip_data,
                    file_name="OMNIX_Operational_Reports.zip",
                    mime="application/zip",
                    use_container_width=True
                )

                st.caption(
                    f"Package size: {len(zip_data):,} bytes"
                )

        # ====================================================
        # TAB 4: EXPORT INFORMATION
        # ====================================================

        with tabs[3]:

            st.subheader("Report Definitions")

            information = {

                "Executive Summary":
                    "Overall operational KPIs and business counts.",

                "Inventory Report":
                    "Product-level stock across warehouses.",

                "Low Stock Report":
                    "Inventory records below configured minimum stock levels.",

                "Orders Report":
                    "Order details, market, status and order value.",

                "Shipments Report":
                    "Shipment status, route, vehicle and delivery information.",

                "Fleet Report":
                    "Vehicle availability, capacity and utilization.",

                "Fleet Alerts":
                    "Operational fleet capacity and assignment warnings.",

                "Workforce Report":
                    "Employee details and task completion statistics.",

                "Incident Report":
                    "Incident type, severity, location and resolution status.",

                "Recovery Plans Report":
                    "Recovery plan approval status and estimated costs."
            }

            for name, description in information.items():

                with st.expander(name):

                    st.write(description)

            st.divider()

            st.subheader("Data Limitations")

            st.warning(
                "Reports reflect currently recorded database data. "
                "They do not represent independently verified "
                "real-world operational performance."
            )

            st.info(
                "Estimated transportation and recovery costs "
                "must not be interpreted as actual expenditure."
            )

            st.info(
                "Insufficient historical data may prevent "
                "reliable demand forecasting."
            )

            st.info(
                "Cargo recovery records do not automatically "
                "update warehouse inventory."
            )

    except Exception as error:

        st.error(
            f"Unable to load Analytics & Reports: {error}"
        )

    finally:

        db.close()