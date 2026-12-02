import streamlit as st
import pandas as pd
from datetime import datetime, timezone

from database.connection import SessionLocal
from database.models import (
    Shipment,
    Vehicle,
    Driver,
    Employee,
    VehicleAssignment
)

from database.shipment_operations import (
    assign_shipment_vehicle
)

from database.vehicle_capacity import (
    analyze_vehicle_capacity
)


# ============================================================
# DATABASE READ FUNCTIONS
# ============================================================

def load_assignment_data():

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

        vehicles = db.query(Vehicle).order_by(
            Vehicle.id.desc()
        ).all()

        drivers = (
            db.query(Driver)
            .join(Employee, Driver.employee_id == Employee.id)
            .filter(
                Driver.status == "available",
                Employee.status == "active"
            )
            .order_by(Driver.id.desc())
            .all()
        )

        return {
            "shipments": [
                {
                    "id": s.id,
                    "number": s.shipment_number,
                    "origin": s.origin,
                    "destination": s.destination,
                    "weight": s.total_weight,
                    "volume": s.total_volume
                }
                for s in shipments
            ],
            "vehicles": [
                {
                    "id": v.id,
                    "number": v.vehicle_number,
                    "type": v.vehicle_type,
                    "weight_capacity": v.capacity_weight,
                    "volume_capacity": v.capacity_volume,
                    "status": v.status,
                    "maintenance": v.maintenance_status
                }
                for v in vehicles
            ],
            "drivers": [
                {
                    "id": d.id,
                    "employee_id": d.employee_id,
                    "name": d.employee.full_name,
                    "license": d.license_number,
                    "expiry": d.license_expiry,
                    "category": d.license_category,
                    "experience": d.experience_years,
                    "status": d.status
                }
                for d in drivers
            ]
        }

    finally:
        db.close()


def load_assignment_history():

    db = SessionLocal()

    try:

        assignments = (
            db.query(VehicleAssignment)
            .order_by(
                VehicleAssignment.assignment_start.desc(),
                VehicleAssignment.id.desc()
            )
            .limit(500)
            .all()
        )

        records = []

        for assignment in assignments:

            vehicle = assignment.vehicle
            driver = (
                db.query(Driver)
                .filter(
                    Driver.id == assignment.driver_id
                )
                .first()
            )

            employee = None

            if driver:
                employee = (
                    db.query(Employee)
                    .filter(
                        Employee.id == driver.employee_id
                    )
                    .first()
                )

            shipment = (
                db.query(Shipment)
                .filter(
                    Shipment.id == assignment.shipment_id
                )
                .first()
            )

            records.append({
                "Assignment ID": assignment.id,
                "Shipment": (
                    shipment.shipment_number
                    if shipment else "Unlinked"
                ),
                "Vehicle": (
                    vehicle.vehicle_number
                    if vehicle else "Unknown"
                ),
                "Driver": (
                    employee.full_name
                    if employee else "Unknown"
                ),
                "Start": assignment.assignment_start,
                "End": assignment.assignment_end,
                "Status": assignment.status
            })

        return records

    finally:
        db.close()


# ============================================================
# ASSIGNMENT OVERVIEW
# ============================================================

def render_assignment_overview(data):

    shipments = data["shipments"]
    vehicles = data["vehicles"]
    drivers = data["drivers"]

    db = SessionLocal()

    try:

        active_assignments = (
            db.query(VehicleAssignment)
            .filter(
                VehicleAssignment.status.in_(
                    ["assigned", "in_progress"]
                )
            )
            .count()
        )

    finally:
        db.close()

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Unassigned Shipments",
        len(shipments)
    )

    c2.metric(
        "Registered Vehicles",
        len(vehicles)
    )

    c3.metric(
        "Available Drivers",
        len(drivers)
    )

    c4.metric(
        "Active Assignments",
        active_assignments
    )


# ============================================================
# VEHICLE MATCHING
# ============================================================

def get_vehicle_recommendations(
    shipment,
    vehicles
):

    records = []

    if shipment["weight"] is None or shipment["volume"] is None:
        return records

    try:

        shipment_weight = float(shipment["weight"])
        shipment_volume = float(shipment["volume"])

    except (TypeError, ValueError):
        return records

    if shipment_weight < 0 or shipment_volume < 0:
        return records

    for vehicle in vehicles:

        try:

            weight_capacity = float(
                vehicle["weight_capacity"]
            )

            volume_capacity = float(
                vehicle["volume_capacity"]
            )

        except (TypeError, ValueError):
            continue

        if (
            weight_capacity <= 0
            or volume_capacity <= 0
        ):
            continue

        weight_utilization = (
            shipment_weight / weight_capacity
        ) * 100

        volume_utilization = (
            shipment_volume / volume_capacity
        ) * 100

        operational = (
            vehicle["status"] == "available"
            and vehicle["maintenance"] == "operational"
        )

        suitable = (
            operational
            and weight_utilization <= 100
            and volume_utilization <= 100
        )

        records.append({

            "Vehicle": vehicle["number"],

            "Vehicle ID": vehicle["id"],

            "Type": vehicle["type"],

            "Weight Capacity (kg)": weight_capacity,

            "Volume Capacity (m3)": volume_capacity,

            "Weight Utilization (%)": round(
                weight_utilization, 2
            ),

            "Volume Utilization (%)": round(
                volume_utilization, 2
            ),

            "Weight Remaining (kg)": round(
                weight_capacity - shipment_weight, 2
            ),

            "Volume Remaining (m3)": round(
                volume_capacity - shipment_volume, 3
            ),

            "Operational": operational,

            "Suitable": suitable
        })

    return sorted(
        records,
        key=lambda x: (
            not x["Suitable"],
            max(
                x["Weight Utilization (%)"],
                x["Volume Utilization (%)"]
            )
        )
    )


# ============================================================
# MAIN ASSIGNMENT PAGE
# ============================================================

def render_vehicle_shipment_assignment_page(
    employee_id
):

    st.title("🚚 Vehicle–Shipment Assignment Intelligence")

    st.caption(
        "Match shipments with suitable vehicles and available drivers."
    )

    st.info(
        "Vehicle recommendations are advisory. "
        "Final assignments are validated by the existing "
        "shipment assignment service."
    )

    data = load_assignment_data()

    tab1, tab2, tab3, tab4 = st.tabs([
        "Assignment Overview",
        "Create Assignment",
        "Vehicle Matching",
        "Assignment History"
    ])

    # ========================================================
    # TAB 1 — OVERVIEW
    # ========================================================

    with tab1:

        render_assignment_overview(data)

        st.subheader("Pending Shipments")

        if data["shipments"]:

            df = pd.DataFrame(data["shipments"])

            df.columns = [
                "Shipment ID",
                "Shipment Number",
                "Origin",
                "Destination",
                "Weight (kg)",
                "Volume (m3)"
            ]

            st.dataframe(
                df,
                use_container_width=True,
                hide_index=True
            )

        else:

            st.success(
                "No planned unassigned shipments currently exist."
            )

    # ========================================================
    # TAB 2 — CREATE ASSIGNMENT
    # ========================================================

    with tab2:

        st.subheader("Create Shipment Assignment")

        shipments = data["shipments"]

        if not shipments:

            st.warning(
                "There are no planned unassigned shipments."
            )

        elif not data["vehicles"]:

            st.warning(
                "Register vehicles before creating assignments."
            )

        elif not data["drivers"]:

            st.warning(
                "Register available drivers before creating assignments."
            )

        else:

            shipment_options = {
                (
                    f'{s["number"]} | '
                    f'{s["origin"]} → {s["destination"]}'
                ): s
                for s in shipments
            }

            selected_shipment_label = st.selectbox(
                "Select Shipment",
                list(shipment_options.keys()),
                key="assignment_shipment"
            )

            shipment = shipment_options[
                selected_shipment_label
            ]

            st.markdown("### Shipment Requirements")

            c1, c2, c3 = st.columns(3)

            c1.metric(
                "Weight",
                f'{shipment["weight"]} kg'
                if shipment["weight"] is not None
                else "Unknown"
            )

            c2.metric(
                "Volume",
                f'{shipment["volume"]} m³'
                if shipment["volume"] is not None
                else "Unknown"
            )

            c3.metric(
                "Shipment ID",
                shipment["id"]
            )

            recommendations = get_vehicle_recommendations(
                shipment,
                data["vehicles"]
            )

            if not recommendations:

                st.error(
                    "Vehicle matching cannot be performed. "
                    "Check shipment dimensions and vehicle capacities."
                )

            else:

                st.markdown("### Vehicle Recommendations")

                recommendation_df = pd.DataFrame(
                    recommendations
                )

                st.dataframe(
                    recommendation_df,
                    use_container_width=True,
                    hide_index=True
                )

                suitable_vehicles = [
                    r for r in recommendations
                    if r["Suitable"]
                ]

                if not suitable_vehicles:

                    st.error(
                        "No suitable operational vehicle is available."
                    )

                else:

                    vehicle_options = {
                        (
                            f'{v["Vehicle"]} | '
                            f'{v["Weight Utilization (%)"]}% weight | '
                            f'{v["Volume Utilization (%)"]}% volume'
                        ): v
                        for v in suitable_vehicles
                    }

                    selected_vehicle_label = st.selectbox(
                        "Select Suitable Vehicle",
                        list(vehicle_options.keys()),
                        key="assignment_vehicle"
                    )

                    selected_vehicle = vehicle_options[
                        selected_vehicle_label
                    ]

                    st.markdown("### Available Drivers")

                    valid_drivers = []

                    today = datetime.now(
                        timezone.utc
                    ).date()

                    for driver in data["drivers"]:

                        expiry = driver["expiry"]

                        if expiry is None:
                            continue

                        if expiry.date() < today:
                            continue

                        valid_drivers.append(driver)

                    if not valid_drivers:

                        st.error(
                            "No available drivers with valid licence expiry."
                        )

                    else:

                        driver_options = {
                            (
                                f'{d["name"]} | '
                                f'{d["category"]} | '
                                f'{d["experience"]} years experience'
                            ): d
                            for d in valid_drivers
                        }

                        selected_driver_label = st.selectbox(
                            "Select Driver",
                            list(driver_options.keys()),
                            key="assignment_driver"
                        )

                        selected_driver = driver_options[
                            selected_driver_label
                        ]

                        st.markdown("### Final Assignment Review")

                        st.write(
                            "Shipment:",
                            shipment["number"]
                        )

                        st.write(
                            "Vehicle:",
                            selected_vehicle["Vehicle"]
                        )

                        st.write(
                            "Driver:",
                            selected_driver["name"]
                        )

                        st.warning(
                            "Confirming will permanently create the "
                            "assignment and update shipment, vehicle "
                            "and driver statuses."
                        )

                        confirmation = st.checkbox(
                            "I confirm this vehicle and driver selection.",
                            key="assignment_confirmation"
                        )

                        if st.button(
                            "Confirm Vehicle Assignment",
                            type="primary",
                            disabled=not confirmation,
                            use_container_width=True
                        ):

                            db = SessionLocal()

                            try:

                                result = assign_shipment_vehicle(
                                    db=db,
                                    shipment_id=shipment["id"],
                                    vehicle_id=selected_vehicle["Vehicle ID"],
                                    driver_id=selected_driver["id"],
                                    assigned_by=employee_id
                                )

                                st.session_state[
                                    "assignment_success"
                                ] = (
                                    result["shipment_number"],
                                    result["vehicle_number"],
                                    result["driver_employee"],
                                    result["assignment_id"]
                                )

                                st.session_state.pop(
                                    "assignment_shipment",
                                    None
                                )

                                st.session_state.pop(
                                    "assignment_vehicle",
                                    None
                                )

                                st.session_state.pop(
                                    "assignment_driver",
                                    None
                                )

                                st.session_state[
                                    "assignment_confirmation"
                                ] = False

                                st.rerun()

                            except Exception as error:

                                st.error(
                                    f"Assignment failed: {error}"
                                )

                            finally:

                                db.close()

    # ========================================================
    # TAB 3 — VEHICLE MATCHING
    # ========================================================

    with tab3:

        st.subheader("Vehicle Matching Analysis")

        if not data["shipments"]:

            st.info("No pending shipments to analyse.")

        else:

            shipment_options = {
                s["number"]: s
                for s in data["shipments"]
            }

            selected_number = st.selectbox(
                "Select Shipment for Analysis",
                list(shipment_options.keys()),
                key="matching_shipment"
            )

            selected_shipment = shipment_options[
                selected_number
            ]

            matches = get_vehicle_recommendations(
                selected_shipment,
                data["vehicles"]
            )

            if matches:

                st.dataframe(
                    pd.DataFrame(matches),
                    use_container_width=True,
                    hide_index=True
                )

            else:

                st.warning(
                    "Unable to calculate vehicle matching. "
                    "Check shipment measurements."
                )

    # ========================================================
    # TAB 4 — ASSIGNMENT HISTORY
    # ========================================================

    with tab4:

        st.subheader("Vehicle Assignment History")

        history = load_assignment_history()

        if history:

            history_df = pd.DataFrame(history)

            st.dataframe(
                history_df,
                use_container_width=True,
                hide_index=True
            )

            st.download_button(
                "Download Assignment History CSV",
                data=history_df.to_csv(
                    index=False
                ).encode("utf-8"),
                file_name="omnix_assignment_history.csv",
                mime="text/csv"
            )

        else:

            st.info(
                "No vehicle assignment history is available."
            )

    # ========================================================
    # SUCCESS MESSAGE
    # ========================================================

    if "assignment_success" in st.session_state:

        (
            shipment_number,
            vehicle_number,
            driver_name,
            assignment_id
        ) = st.session_state["assignment_success"]

        st.success(
            f"Assignment successful! "
            f"Shipment {shipment_number}, "
            f"Vehicle {vehicle_number}, "
            f"Driver {driver_name}, "
            f"Assignment ID {assignment_id}."
        )

        if st.button(
            "Dismiss Assignment Confirmation"
        ):

            del st.session_state[
                "assignment_success"
            ]

            st.rerun()