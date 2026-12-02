import streamlit as st
import pandas as pd

from database.connection import SessionLocal

from database.models import Shipment, Route

from database.shipment_operations import (
    get_shipments,
    get_shipment_by_id
)

from database.route_operations import (
    get_routes,
    assign_route_to_shipment
)


# ============================================================
# LOAD SHIPMENT AND ROUTE DATA
# ============================================================

def load_assignment_data():

    db = SessionLocal()

    try:

        shipments = get_shipments(db)

        routes = get_routes(
            db,
            status="active"
        )

        shipment_records = []

        for shipment in shipments:

            shipment_records.append({
                "ID": shipment.id,
                "Shipment Number": shipment.shipment_number,
                "Origin": shipment.origin,
                "Destination": shipment.destination,
                "Status": shipment.status,
                "Route ID": shipment.route_id,
                "Vehicle ID": shipment.vehicle_id
            })

        route_records = []

        for route in routes:

            route_records.append({
                "ID": route.id,
                "Route Code": route.route_code,
                "Origin": route.origin,
                "Destination": route.destination,
                "Distance (km)": route.distance_km,
                "Duration (hours)": route.estimated_duration_hours,
                "Status": route.status,
                "Route Type": route.route_type
            })

        return shipment_records, route_records

    finally:

        db.close()


# ============================================================
# OVERVIEW
# ============================================================

def render_assignment_overview(
    shipment_records,
    route_records
):

    st.subheader("Shipment Route Assignment Overview")

    total_shipments = len(shipment_records)

    assigned_shipments = sum(
        1 for shipment in shipment_records
        if shipment["Route ID"] is not None
    )

    unassigned_shipments = sum(
        1 for shipment in shipment_records
        if shipment["Route ID"] is None
    )

    eligible_shipments = sum(
        1 for shipment in shipment_records
        if (
            shipment["Route ID"] is None
            and shipment["Status"] in ["planned", "assigned"]
        )
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total Shipments",
        total_shipments
    )

    col2.metric(
        "Assigned Routes",
        assigned_shipments
    )

    col3.metric(
        "Unassigned Routes",
        unassigned_shipments
    )

    col4.metric(
        "Eligible Shipments",
        eligible_shipments
    )

    st.divider()

    st.markdown("### Assignment Status")

    if shipment_records:

        df = pd.DataFrame(shipment_records)

        status_counts = (
            df["Status"]
            .value_counts()
            .reset_index()
        )

        status_counts.columns = [
            "Shipment Status",
            "Count"
        ]

        st.bar_chart(
            status_counts.set_index("Shipment Status")
        )

        st.markdown("### Shipment Assignment Records")

        st.dataframe(
            df[[
                "Shipment Number",
                "Origin",
                "Destination",
                "Status",
                "Route ID"
            ]],
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info("No shipment records are available.")


# ============================================================
# UNASSIGNED SHIPMENTS
# ============================================================

def render_unassigned_shipments(shipment_records):

    st.subheader("Unassigned Shipments")

    eligible = [
        shipment
        for shipment in shipment_records
        if (
            shipment["Route ID"] is None
            and shipment["Status"] in ["planned", "assigned"]
        )
    ]

    if eligible:

        st.success(
            f"{len(eligible)} shipment(s) are eligible for route assignment."
        )

        df = pd.DataFrame(eligible)

        st.dataframe(
            df[[
                "Shipment Number",
                "Origin",
                "Destination",
                "Status"
            ]],
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info(
            "There are currently no shipments awaiting route assignment."
        )


# ============================================================
# ROUTE ASSIGNMENT
# ============================================================

def render_route_assignment(
    shipment_records,
    route_records
):

    st.subheader("Assign Route to Shipment")

    eligible_shipments = [
        shipment
        for shipment in shipment_records
        if (
            shipment["Route ID"] is None
            and shipment["Status"] in ["planned", "assigned"]
        )
    ]

    if not eligible_shipments:

        st.info(
            "No eligible shipments are currently available."
        )

        return

    if not route_records:

        st.warning(
            "No active routes are registered. "
            "Register an active route before assigning shipments."
        )

        return

    shipment_options = {
        (
            f'{shipment["Shipment Number"]} | '
            f'{shipment["Origin"]} → '
            f'{shipment["Destination"]}'
        ): shipment["ID"]

        for shipment in eligible_shipments
    }

    selected_shipment = st.selectbox(
        "Select Shipment",
        list(shipment_options.keys()),
        key="route_assignment_shipment"
    )

    shipment_id = shipment_options[selected_shipment]

    shipment = next(
        item for item in eligible_shipments
        if item["ID"] == shipment_id
    )

    st.markdown("### Shipment Information")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Shipment",
        shipment["Shipment Number"]
    )

    col2.metric(
        "Origin",
        shipment["Origin"]
    )

    col3.metric(
        "Destination",
        shipment["Destination"]
    )

    # Only display routes with matching endpoints.

    compatible_routes = [
        route
        for route in route_records
        if (
            route["Origin"].strip().casefold()
            == shipment["Origin"].strip().casefold()
            and
            route["Destination"].strip().casefold()
            == shipment["Destination"].strip().casefold()
        )
    ]

    st.divider()

    st.markdown("### Compatible Active Routes")

    if not compatible_routes:

        st.warning(
            "No active routes match this shipment's origin "
            "and destination."
        )

        st.info(
            "Register a route with matching origin and destination "
            "before attempting assignment."
        )

        return

    route_options = {
        (
            f'{route["Route Code"]} | '
            f'{route["Origin"]} → '
            f'{route["Destination"]} | '
            f'{route["Distance (km)"]} km'
        ): route["ID"]

        for route in compatible_routes
    }

    selected_route = st.selectbox(
        "Select Compatible Route",
        list(route_options.keys()),
        key="route_assignment_route"
    )

    route_id = route_options[selected_route]

    selected_route_record = next(
        route for route in compatible_routes
        if route["ID"] == route_id
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Distance",
        f'{selected_route_record["Distance (km)"]} km'
    )

    col2.metric(
        "Estimated Duration",
        f'{selected_route_record["Duration (hours)"]} hours'
    )

    col3.metric(
        "Route Type",
        selected_route_record["Route Type"]
    )

    st.divider()

    st.warning(
        "Route assignment is permanent for this shipment "
        "through the current backend workflow. "
        "The existing backend prevents duplicate assignment."
    )

    if st.button(
        "Confirm Route Assignment",
        type="primary",
        use_container_width=True
    ):

        db = SessionLocal()

        try:

            result = assign_route_to_shipment(
                db=db,
                shipment_id=shipment_id,
                route_id=route_id
            )

            st.success(
                f'Route {result["route_code"]} successfully assigned '
                f'to shipment {result["shipment_number"]}.'
            )

            st.json(result)

            st.rerun()

        except Exception as error:

            st.error(
                f"Route assignment failed: {error}"
            )

        finally:

            db.close()


# ============================================================
# ASSIGNMENT HISTORY
# ============================================================

def render_assignment_history():

    st.subheader("Shipment Route Assignment History")

    db = SessionLocal()

    try:

        shipments = (
            db.query(Shipment)
            .filter(Shipment.route_id.isnot(None))
            .order_by(Shipment.id.desc())
            .all()
        )

        if not shipments:

            st.info(
                "No shipment route assignments are available."
            )

            return

        records = []

        for shipment in shipments:

            route = (
                db.query(Route)
                .filter(Route.id == shipment.route_id)
                .first()
            )

            records.append({

                "Shipment Number": shipment.shipment_number,

                "Shipment Status": shipment.status,

                "Origin": shipment.origin,

                "Destination": shipment.destination,

                "Route Code": (
                    route.route_code if route else "Route unavailable"
                ),

                "Distance (km)": (
                    route.distance_km if route else None
                ),

                "Route Status": (
                    route.status if route else "Unknown"
                ),

                "Vehicle ID": shipment.vehicle_id

            })

        df = pd.DataFrame(records)

        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )

        csv = df.to_csv(index=False).encode("utf-8")

        st.download_button(
            "Download Assignment History",
            data=csv,
            file_name="omnix_shipment_route_history.csv",
            mime="text/csv"
        )

    finally:

        db.close()


# ============================================================
# MAIN PAGE
# ============================================================

def render_shipment_route_assignment_page():

    st.title("🛣️ Shipment Route Assignment")

    st.caption(
        "Connect shipments with compatible transportation routes "
        "using database-validated route assignment."
    )

    shipment_records, route_records = load_assignment_data()

    tabs = st.tabs([
        "Overview",
        "Unassigned Shipments",
        "Assign Route",
        "Assignment History"
    ])

    with tabs[0]:

        render_assignment_overview(
            shipment_records,
            route_records
        )

    with tabs[1]:

        render_unassigned_shipments(
            shipment_records
        )

    with tabs[2]:

        render_route_assignment(
            shipment_records,
            route_records
        )

    with tabs[3]:

        render_assignment_history()