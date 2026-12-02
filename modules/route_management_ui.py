import streamlit as st
import pandas as pd

from database.connection import SessionLocal

from database.route_operations import (
    create_route,
    get_routes,
    get_route_by_id,
    update_route,
    update_route_status
)

from database.models import Shipment


# ============================================================
# LOAD ROUTE DATA
# ============================================================

def load_route_data():

    db = SessionLocal()

    try:

        routes = get_routes(db)

        records = []

        for route in routes:

            shipment_count = (
                db.query(Shipment)
                .filter(Shipment.route_id == route.id)
                .count()
            )

            active_shipment_count = (
                db.query(Shipment)
                .filter(
                    Shipment.route_id == route.id,
                    Shipment.status.in_([
                        "planned",
                        "assigned",
                        "in_transit"
                    ])
                )
                .count()
            )

            records.append({
                "ID": route.id,
                "Route Code": route.route_code,
                "Origin": route.origin,
                "Destination": route.destination,
                "Distance (km)": route.distance_km,
                "Duration (hours)": route.estimated_duration_hours,
                "Route Type": route.route_type,
                "Status": route.status,
                "Total Shipments": shipment_count,
                "Active Shipments": active_shipment_count
            })

        return records

    finally:

        db.close()


# ============================================================
# OVERVIEW
# ============================================================

def render_route_overview(records):

    st.subheader("Route Network Overview")

    total_routes = len(records)

    active_routes = sum(
        1 for route in records
        if route["Status"] == "active"
    )

    inactive_routes = total_routes - active_routes

    total_shipments = sum(
        route["Total Shipments"]
        for route in records
    )

    active_shipments = sum(
        route["Active Shipments"]
        for route in records
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total Routes",
        total_routes
    )

    col2.metric(
        "Active Routes",
        active_routes
    )

    col3.metric(
        "Inactive Routes",
        inactive_routes
    )

    col4.metric(
        "Active Shipments",
        active_shipments
    )

    st.divider()

    if records:

        df = pd.DataFrame(records)

        st.markdown("### Route Status Distribution")

        status_counts = (
            df["Status"]
            .value_counts()
            .reset_index()
        )

        status_counts.columns = [
            "Status",
            "Routes"
        ]

        st.bar_chart(
            status_counts.set_index("Status")
        )

        st.markdown("### Route Network")

        st.dataframe(
            df[[
                "Route Code",
                "Origin",
                "Destination",
                "Distance (km)",
                "Duration (hours)",
                "Status"
            ]],
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info(
            "No routes have been registered yet."
        )


# ============================================================
# REGISTER ROUTE
# ============================================================

def render_register_route():

    st.subheader("Register New Route")

    with st.form("register_route_form"):

        route_code = st.text_input(
            "Route Code",
            placeholder="RTE001"
        )

        col1, col2 = st.columns(2)

        with col1:

            origin = st.text_input(
                "Origin",
                placeholder="Pune"
            )

        with col2:

            destination = st.text_input(
                "Destination",
                placeholder="Mumbai"
            )

        col1, col2 = st.columns(2)

        with col1:

            distance = st.number_input(
                "Distance (km)",
                min_value=0.1,
                value=150.0,
                step=10.0
            )

        with col2:

            duration = st.number_input(
                "Estimated Duration (hours)",
                min_value=0.1,
                value=3.0,
                step=0.5
            )

        route_type = st.selectbox(
            "Route Type",
            [
                "standard",
                "highway",
                "express",
                "regional",
                "urban",
                "custom"
            ]
        )

        submitted = st.form_submit_button(
            "Register Route",
            use_container_width=True
        )

        if submitted:

            db = SessionLocal()

            try:

                route = create_route(
                    db=db,
                    route_code=route_code,
                    origin=origin,
                    destination=destination,
                    distance_km=distance,
                    estimated_duration_hours=duration,
                    route_type=route_type
                )

                st.success(
                    f"Route {route.route_code} registered successfully."
                )

                st.rerun()

            except Exception as error:

                st.error(str(error))

            finally:

                db.close()


# ============================================================
# ROUTE DIRECTORY
# ============================================================

def render_route_directory(records):

    st.subheader("Route Directory")

    if not records:

        st.info("No routes available.")

        return

    df = pd.DataFrame(records)

    col1, col2 = st.columns(2)

    with col1:

        search = st.text_input(
            "Search by route code, origin or destination"
        )

    with col2:

        status_filter = st.selectbox(
            "Filter by Status",
            [
                "All",
                "active",
                "inactive"
            ]
        )

    filtered = df.copy()

    if search:

        mask = (
            filtered["Route Code"].str.contains(
                search,
                case=False,
                na=False
            )
            |
            filtered["Origin"].str.contains(
                search,
                case=False,
                na=False
            )
            |
            filtered["Destination"].str.contains(
                search,
                case=False,
                na=False
            )
        )

        filtered = filtered[mask]

    if status_filter != "All":

        filtered = filtered[
            filtered["Status"] == status_filter
        ]

    st.write(
        f"Showing {len(filtered)} routes"
    )

    st.dataframe(
        filtered,
        use_container_width=True,
        hide_index=True
    )

    csv = filtered.to_csv(index=False).encode("utf-8")

    st.download_button(
        "Download Route Directory CSV",
        data=csv,
        file_name="omnix_route_directory.csv",
        mime="text/csv"
    )


# ============================================================
# ROUTE DETAILS
# ============================================================

def render_route_details(records):

    st.subheader("Route Details")

    if not records:

        st.info("No routes registered.")

        return

    route_options = {
        f'{r["Route Code"]} | {r["Origin"]} → {r["Destination"]}':
        r["ID"]
        for r in records
    }

    selected = st.selectbox(
        "Select Route",
        list(route_options.keys())
    )

    route_id = route_options[selected]

    db = SessionLocal()

    try:

        route = get_route_by_id(
            db,
            route_id
        )

        if not route:

            st.error("Route not found.")

            return

        st.markdown(
            f"### {route.route_code}"
        )

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Distance",
            f"{route.distance_km:,.2f} km"
        )

        col2.metric(
            "Estimated Duration",
            f"{route.estimated_duration_hours:,.2f} hours"
        )

        col3.metric(
            "Status",
            route.status.upper()
        )

        st.divider()

        st.markdown("### Route Information")

        details = {
            "Route ID": route.id,
            "Route Code": route.route_code,
            "Origin": route.origin,
            "Destination": route.destination,
            "Route Type": route.route_type,
            "Distance (km)": route.distance_km,
            "Duration (hours)": route.estimated_duration_hours,
            "Status": route.status
        }

        st.json(details)

        st.markdown("### Associated Shipments")

        shipments = (
            db.query(Shipment)
            .filter(Shipment.route_id == route.id)
            .order_by(Shipment.id.desc())
            .all()
        )

        if shipments:

            shipment_records = []

            for shipment in shipments:

                shipment_records.append({
                    "Shipment Number": shipment.shipment_number,
                    "Origin": shipment.origin,
                    "Destination": shipment.destination,
                    "Status": shipment.status,
                    "Dispatch Date": shipment.dispatch_date,
                    "Expected Delivery": shipment.expected_delivery_date
                })

            st.dataframe(
                pd.DataFrame(shipment_records),
                use_container_width=True,
                hide_index=True
            )

        else:

            st.info(
                "No shipments are currently associated with this route."
            )

    finally:

        db.close()


# ============================================================
# MANAGE ROUTES
# ============================================================

def render_manage_routes(records):

    st.subheader("Manage Routes")

    if not records:

        st.info("No routes available to manage.")

        return

    route_options = {
        f'{r["Route Code"]} | {r["Origin"]} → {r["Destination"]}':
        r["ID"]
        for r in records
    }

    selected = st.selectbox(
        "Select Route to Manage",
        list(route_options.keys()),
        key="manage_route_select"
    )

    route_id = route_options[selected]

    db = SessionLocal()

    try:

        route = get_route_by_id(
            db,
            route_id
        )

        if not route:

            st.error("Route not found.")

            return

        st.markdown(
            f"### Editing {route.route_code}"
        )

        st.warning(
            "The backend prevents specification changes "
            "while planned, assigned or in-transit shipments "
            "are using this route."
        )

        with st.form("update_route_form"):

            origin = st.text_input(
                "Origin",
                value=route.origin
            )

            destination = st.text_input(
                "Destination",
                value=route.destination
            )

            col1, col2 = st.columns(2)

            with col1:

                distance = st.number_input(
                    "Distance (km)",
                    min_value=0.1,
                    value=float(route.distance_km),
                    step=10.0
                )

            with col2:

                duration = st.number_input(
                    "Duration (hours)",
                    min_value=0.1,
                    value=float(route.estimated_duration_hours),
                    step=0.5
                )

            route_type = st.text_input(
                "Route Type",
                value=route.route_type or "standard"
            )

            submitted = st.form_submit_button(
                "Update Route Specifications",
                use_container_width=True
            )

            if submitted:

                try:

                    update_route(
                        db=db,
                        route_id=route.id,
                        origin=origin,
                        destination=destination,
                        distance_km=distance,
                        estimated_duration_hours=duration,
                        route_type=route_type
                    )

                    st.success(
                        "Route specifications updated successfully."
                    )

                    st.rerun()

                except Exception as error:

                    st.error(str(error))

        st.divider()

        st.markdown("### Route Availability")

        st.write(
            f"Current status: **{route.status.upper()}**"
        )

        if route.status == "active":

            if st.button(
                "Deactivate Route",
                type="secondary",
                use_container_width=True
            ):

                try:

                    update_route_status(
                        db,
                        route.id,
                        "inactive"
                    )

                    st.success(
                        "Route deactivated successfully."
                    )

                    st.rerun()

                except Exception as error:

                    st.error(str(error))

        else:

            if st.button(
                "Activate Route",
                type="primary",
                use_container_width=True
            ):

                try:

                    update_route_status(
                        db,
                        route.id,
                        "active"
                    )

                    st.success(
                        "Route activated successfully."
                    )

                    st.rerun()

                except Exception as error:

                    st.error(str(error))

    finally:

        db.close()


# ============================================================
# MAIN ROUTE MANAGEMENT PAGE
# ============================================================

def render_route_management_page():

    st.title("🛣️ Route Management")

    st.caption(
        "Manage transportation routes, distances, "
        "estimated travel times and route availability."
    )

    records = load_route_data()

    tabs = st.tabs([
        "Overview",
        "Register Route",
        "Route Directory",
        "Route Details",
        "Manage Routes"
    ])

    with tabs[0]:

        render_route_overview(records)

    with tabs[1]:

        render_register_route()

    with tabs[2]:

        render_route_directory(records)

    with tabs[3]:

        render_route_details(records)

    with tabs[4]:

        render_manage_routes(records)