import streamlit as st
import pandas as pd

from database.connection import SessionLocal

from database.vehicle_operations import (
    create_vehicle,
    get_vehicles,
    get_vehicle_by_id,
    update_vehicle,
    update_vehicle_status,
    update_vehicle_maintenance_status
)


# ============================================================
# LOAD VEHICLE DATA
# ============================================================

def load_vehicle_data():

    db = SessionLocal()

    try:

        vehicles = get_vehicles(db)

        records = []

        for vehicle in vehicles:

            records.append({
                "Vehicle ID": vehicle.id,
                "Vehicle Number": vehicle.vehicle_number,
                "Vehicle Type": vehicle.vehicle_type,
                "Weight Capacity": vehicle.capacity_weight,
                "Volume Capacity": vehicle.capacity_volume,
                "Fuel Type": vehicle.fuel_type,
                "Fuel Efficiency": vehicle.fuel_efficiency,
                "Average Speed": vehicle.average_speed,
                "Status": vehicle.status,
                "Maintenance": vehicle.maintenance_status
            })

        return records

    finally:
        db.close()


# ============================================================
# OVERVIEW
# ============================================================

def render_vehicle_overview(records):

    st.subheader("Fleet Operations Overview")

    total = len(records)

    available = sum(
        1 for item in records
        if item["Status"] == "available"
    )

    assigned = sum(
        1 for item in records
        if item["Status"] == "assigned"
    )

    maintenance = sum(
        1 for item in records
        if item["Status"] == "maintenance"
    )

    unavailable = sum(
        1 for item in records
        if item["Status"] == "unavailable"
    )

    operational = sum(
        1 for item in records
        if item["Maintenance"] == "operational"
    )

    col1, col2, col3 = st.columns(3)

    col1.metric("Total Vehicles", total)
    col2.metric("Available Vehicles", available)
    col3.metric("Assigned Vehicles", assigned)

    col4, col5, col6 = st.columns(3)

    col4.metric("Under Maintenance", maintenance)
    col5.metric("Unavailable", unavailable)
    col6.metric("Operational", operational)

    st.divider()

    if not records:

        st.info(
            "No vehicles registered yet. "
            "Use Register Vehicle to add your first vehicle."
        )

        return

    st.markdown("### Fleet Availability")

    availability_df = pd.DataFrame([
        {"Status": "Available", "Vehicles": available},
        {"Status": "Assigned", "Vehicles": assigned},
        {"Status": "Maintenance", "Vehicles": maintenance},
        {"Status": "Unavailable", "Vehicles": unavailable}
    ])

    st.bar_chart(
        availability_df.set_index("Status")
    )

    st.markdown("### Maintenance Summary")

    maintenance_df = pd.DataFrame([
        {
            "Maintenance Status": "Operational",
            "Vehicles": operational
        },
        {
            "Maintenance Status": "Maintenance",
            "Vehicles": sum(
                1 for item in records
                if item["Maintenance"] == "maintenance"
            )
        }
    ])

    st.dataframe(
        maintenance_df,
        use_container_width=True,
        hide_index=True
    )

    st.markdown("### Fleet Directory Preview")

    preview_df = pd.DataFrame(records)

    st.dataframe(
        preview_df.head(10),
        use_container_width=True,
        hide_index=True
    )


# ============================================================
# REGISTER VEHICLE
# ============================================================

def render_register_vehicle():

    st.subheader("Register New Vehicle")

    st.info(
        "Register a vehicle with its carrying capacity, "
        "fuel efficiency and average operating speed."
    )

    with st.form("register_vehicle_form"):

        st.markdown("### Vehicle Identification")

        col1, col2 = st.columns(2)

        with col1:

            vehicle_number = st.text_input(
                "Vehicle Registration Number *"
            )

            vehicle_type = st.selectbox(
                "Vehicle Type",
                [
                    "Mini Truck",
                    "Light Commercial Vehicle",
                    "Medium Truck",
                    "Heavy Truck",
                    "Container Truck",
                    "Refrigerated Truck",
                    "Other"
                ]
            )

        with col2:

            fuel_type = st.selectbox(
                "Fuel Type",
                [
                    "Diesel",
                    "Petrol",
                    "CNG",
                    "Electric",
                    "Hybrid",
                    "Other"
                ]
            )

        st.markdown("### Vehicle Specifications")

        col3, col4 = st.columns(2)

        with col3:

            capacity_weight = st.number_input(
                "Weight Capacity (kg)",
                min_value=0.1,
                value=5000.0,
                step=100.0
            )

            fuel_efficiency = st.number_input(
                "Fuel Efficiency (km/litre or km/unit)",
                min_value=0.1,
                value=8.0,
                step=0.5
            )

        with col4:

            capacity_volume = st.number_input(
                "Volume Capacity (m³)",
                min_value=0.1,
                value=20.0,
                step=1.0
            )

            average_speed = st.number_input(
                "Average Speed (km/hour)",
                min_value=0.1,
                value=50.0,
                step=5.0
            )

        submitted = st.form_submit_button(
            "Register Vehicle",
            use_container_width=True
        )

        if submitted:

            if not vehicle_number.strip():

                st.error(
                    "Vehicle registration number is required."
                )

            else:

                db = SessionLocal()

                try:

                    vehicle = create_vehicle(
                        db=db,
                        vehicle_number=vehicle_number,
                        vehicle_type=vehicle_type,
                        capacity_weight=capacity_weight,
                        capacity_volume=capacity_volume,
                        fuel_type=fuel_type,
                        fuel_efficiency=fuel_efficiency,
                        average_speed=average_speed
                    )

                    st.success(
                        f"Vehicle {vehicle.vehicle_number} "
                        f"registered successfully. "
                        f"Vehicle ID: {vehicle.id}"
                    )

                    st.rerun()

                except Exception as error:

                    st.error(str(error))

                finally:
                    db.close()


# ============================================================
# VEHICLE DIRECTORY
# ============================================================

def render_vehicle_directory(records):

    st.subheader("Vehicle Directory")

    if not records:

        st.info("No vehicles registered.")

        return

    search = st.text_input(
        "Search by vehicle number or vehicle type"
    )

    col1, col2 = st.columns(2)

    with col1:

        status_filter = st.selectbox(
            "Vehicle Status",
            [
                "All",
                "available",
                "assigned",
                "maintenance",
                "unavailable"
            ]
        )

    with col2:

        maintenance_filter = st.selectbox(
            "Maintenance Status",
            [
                "All",
                "operational",
                "maintenance"
            ]
        )

    filtered = records.copy()

    if search:

        search = search.lower()

        filtered = [
            item for item in filtered
            if search in item["Vehicle Number"].lower()
            or search in item["Vehicle Type"].lower()
        ]

    if status_filter != "All":

        filtered = [
            item for item in filtered
            if item["Status"] == status_filter
        ]

    if maintenance_filter != "All":

        filtered = [
            item for item in filtered
            if item["Maintenance"] == maintenance_filter
        ]

    st.caption(
        f"Showing {len(filtered)} of {len(records)} vehicles"
    )

    if filtered:

        df = pd.DataFrame(filtered)

        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )

        st.download_button(
            "Download Vehicle Directory CSV",
            data=df.to_csv(index=False).encode("utf-8"),
            file_name="omnix_vehicle_directory.csv",
            mime="text/csv"
        )

    else:

        st.warning("No matching vehicles found.")


# ============================================================
# VEHICLE DETAILS
# ============================================================

def render_vehicle_details(records):

    st.subheader("Vehicle Details")

    if not records:

        st.info("No registered vehicles.")

        return

    vehicle_options = {
        f"{item['Vehicle Number']} | {item['Vehicle Type']}": item["Vehicle ID"]
        for item in records
    }

    selected = st.selectbox(
        "Select Vehicle",
        list(vehicle_options.keys())
    )

    vehicle_id = vehicle_options[selected]

    db = SessionLocal()

    try:

        vehicle = get_vehicle_by_id(db, vehicle_id)

        if not vehicle:

            st.error("Vehicle not found.")

            return

        st.divider()

        st.markdown("### Vehicle Identification")

        col1, col2 = st.columns(2)

        col1.write("**Vehicle ID:**")
        col1.write(vehicle.id)

        col2.write("**Registration Number:**")
        col2.write(vehicle.vehicle_number)

        col1.write("**Vehicle Type:**")
        col1.write(vehicle.vehicle_type)

        col2.write("**Fuel Type:**")
        col2.write(vehicle.fuel_type)

        st.divider()

        st.markdown("### Carrying Capacity")

        col3, col4 = st.columns(2)

        col3.metric(
            "Weight Capacity",
            f"{vehicle.capacity_weight:,.2f} kg"
        )

        col4.metric(
            "Volume Capacity",
            f"{vehicle.capacity_volume:,.2f} m³"
        )

        st.divider()

        st.markdown("### Performance Specifications")

        col5, col6 = st.columns(2)

        col5.metric(
            "Fuel Efficiency",
            f"{vehicle.fuel_efficiency} km/litre or km/unit"
        )

        col6.metric(
            "Average Speed",
            f"{vehicle.average_speed} km/hour"
        )

        st.divider()

        st.markdown("### Operational Status")

        col7, col8 = st.columns(2)

        col7.write("**Vehicle Status:**")
        col7.write(vehicle.status)

        col8.write("**Maintenance Status:**")
        col8.write(vehicle.maintenance_status)

        if vehicle.status == "available":

            st.success("Vehicle is available for assignment.")

        elif vehicle.status == "assigned":

            st.info(
                "Vehicle is assigned through a shipment operation."
            )

        elif vehicle.status == "maintenance":

            st.warning("Vehicle is currently under maintenance.")

        else:

            st.warning("Vehicle is currently unavailable.")

    finally:
        db.close()


# ============================================================
# MANAGE VEHICLES
# ============================================================

def render_manage_vehicles(records):

    st.subheader("Manage Vehicle Information")

    if not records:

        st.info("No vehicles available to manage.")

        return

    vehicle_options = {
        f"{item['Vehicle Number']} | {item['Vehicle Type']}": item["Vehicle ID"]
        for item in records
    }

    selected = st.selectbox(
        "Select Vehicle",
        list(vehicle_options.keys()),
        key="manage_vehicle_select"
    )

    vehicle_id = vehicle_options[selected]

    db = SessionLocal()

    try:

        vehicle = get_vehicle_by_id(db, vehicle_id)

        if not vehicle:

            st.error("Vehicle not found.")

            return

        st.markdown("### Update Vehicle Specifications")

        if vehicle.status == "assigned":

            st.warning(
                "This vehicle is assigned to an active shipment. "
                "Its specifications cannot be edited through this interface."
            )

        else:

            with st.form("update_vehicle_form"):

                vehicle_type = st.text_input(
                    "Vehicle Type",
                    value=vehicle.vehicle_type
                )

                fuel_type = st.text_input(
                    "Fuel Type",
                    value=vehicle.fuel_type
                )

                col1, col2 = st.columns(2)

                with col1:

                    capacity_weight = st.number_input(
                        "Weight Capacity (kg)",
                        min_value=0.1,
                        value=float(vehicle.capacity_weight),
                        step=100.0
                    )

                    fuel_efficiency = st.number_input(
                        "Fuel Efficiency",
                        min_value=0.1,
                        value=float(vehicle.fuel_efficiency),
                        step=0.5
                    )

                with col2:

                    capacity_volume = st.number_input(
                        "Volume Capacity (m³)",
                        min_value=0.1,
                        value=float(vehicle.capacity_volume),
                        step=1.0
                    )

                    average_speed = st.number_input(
                        "Average Speed (km/hour)",
                        min_value=0.1,
                        value=float(vehicle.average_speed),
                        step=5.0
                    )

                update_submitted = st.form_submit_button(
                    "Update Specifications"
                )

                if update_submitted:

                    try:

                        update_vehicle(
                            db=db,
                            vehicle_id=vehicle.id,
                            vehicle_type=vehicle_type,
                            fuel_type=fuel_type,
                            capacity_weight=capacity_weight,
                            capacity_volume=capacity_volume,
                            fuel_efficiency=fuel_efficiency,
                            average_speed=average_speed
                        )

                        st.success(
                            "Vehicle specifications updated."
                        )

                        st.rerun()

                    except Exception as error:

                        st.error(str(error))

        st.divider()

        st.markdown("### Vehicle Availability")

        st.write(
            f"Current Status: **{vehicle.status}**"
        )

        if vehicle.status == "assigned":

            st.warning(
                "Assigned vehicles cannot be manually released. "
                "Shipment operations control their availability."
            )

        else:

            new_status = st.selectbox(
                "New Vehicle Status",
                [
                    "available",
                    "unavailable",
                    "maintenance"
                ],
                index=[
                    "available",
                    "unavailable",
                    "maintenance"
                ].index(
                    vehicle.status
                    if vehicle.status in [
                        "available",
                        "unavailable",
                        "maintenance"
                    ]
                    else "unavailable"
                )
            )

            if st.button(
                "Update Vehicle Status",
                use_container_width=True
            ):

                try:

                    update_vehicle_status(
                        db,
                        vehicle.id,
                        new_status
                    )

                    st.success(
                        "Vehicle status updated successfully."
                    )

                    st.rerun()

                except Exception as error:

                    st.error(str(error))

        st.divider()

        st.markdown("### Maintenance Management")

        st.write(
            f"Current Maintenance Status: "
            f"**{vehicle.maintenance_status}**"
        )

        if vehicle.status == "assigned":

            st.warning(
                "Assigned vehicles cannot undergo maintenance status changes."
            )

        else:

            maintenance_options = [
                "operational",
                "maintenance"
            ]

            new_maintenance = st.selectbox(
                "Maintenance Status",
                maintenance_options,
                index=maintenance_options.index(
                    vehicle.maintenance_status
                )
            )

            if st.button(
                "Update Maintenance Status",
                use_container_width=True
            ):

                try:

                    update_vehicle_maintenance_status(
                        db,
                        vehicle.id,
                        new_maintenance
                    )

                    st.success(
                        "Maintenance status updated successfully."
                    )

                    st.rerun()

                except Exception as error:

                    st.error(str(error))

    finally:
        db.close()


# ============================================================
# MAIN VEHICLE MANAGEMENT PAGE
# ============================================================
def render_vehicle_management_page():

    st.title("🚛 Vehicle Management")

    st.caption(
        "OMNIX | Fleet registration, vehicle specifications "
        "and maintenance management"
    )

    if st.button("Refresh Vehicle Data"):
        st.rerun()

    records = load_vehicle_data()

    tabs = st.tabs([
        "Overview",
        "Register Vehicle",
        "Vehicle Directory",
        "Vehicle Details",
        "Manage Vehicles",
        "Vehicle Capacity Analysis"
    ])

    with tabs[0]:
        render_vehicle_overview(records)

    with tabs[1]:
        render_register_vehicle()

    with tabs[2]:
        render_vehicle_directory(records)

    with tabs[3]:
        render_vehicle_details(records)

    with tabs[4]:
        render_manage_vehicles(records)

    with tabs[5]:

        from modules.vehicle_capacity_ui import (
            render_vehicle_capacity_analysis
        )

        render_vehicle_capacity_analysis()