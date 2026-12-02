import streamlit as st
import pandas as pd

from database.connection import SessionLocal

from database.models import (
    Employee,
    Vehicle,
    Route,
    Product
)

from database.contingency_operations import (
    create_incident,
    get_incidents,
    create_recovery_plan,
    decide_recovery_plan,
    record_cargo_recovery,
    update_incident,
    resolve_incident,
    get_recovery_plans,
    get_cargo_recoveries,
    get_contingency_summary,
    get_incident_audit_history
)

from utils.authorization import get_employee_permissions


# ============================================================
# CONSTANTS
# ============================================================

MANAGEMENT_ROLES = {"admin", "manager"}

INCIDENT_TYPES = [
    "vehicle_breakdown",
    "road_accident",
    "route_disruption",
    "cargo_damage",
    "cargo_loss",
    "delivery_delay",
    "theft",
    "weather_disruption",
    "other"
]

SEVERITIES = [
    "low",
    "medium",
    "high",
    "critical"
]

INCIDENT_STATUSES = [
    "reported",
    "under_investigation",
    "recovery_in_progress"
]


# ============================================================
# DATA LOADING
# ============================================================

def load_incident_records(db, employee_id):

    incidents = get_incidents(
        db,
        employee_id=employee_id
    )

    return incidents


def load_active_vehicles(db):

    return db.query(Vehicle).filter(
        Vehicle.status == "available",
        Vehicle.maintenance_status == "operational"
    ).order_by(
        Vehicle.vehicle_number
    ).all()


def load_active_routes(db):

    return db.query(Route).filter(
        Route.status == "active"
    ).order_by(
        Route.route_code
    ).all()


def load_active_products(db):

    return db.query(Product).filter(
        Product.status == "active"
    ).order_by(
        Product.name
    ).all()


def incident_label(incident):

    return (
        f"{incident.incident_number} | "
        f"{incident.incident_type.replace('_', ' ').title()} | "
        f"{incident.status.upper()}"
    )


# ============================================================
# COMMON DISPLAY FUNCTIONS
# ============================================================

def display_incident_details(incident):

    st.markdown("### Incident Details")

    col1, col2 = st.columns(2)

    with col1:

        st.write("**Incident Number:**", incident.incident_number)

        st.write("**Incident Type:**", incident.incident_type.replace("_", " ").title())

        st.write("**Severity:**", incident.severity.upper())

        st.write("**Status:**", incident.status.upper())

    with col2:

        st.write("**Location:**", incident.location or "Not specified")

        st.write("**Shipment ID:**", incident.shipment_id or "Not linked")

        st.write("**Vehicle ID:**", incident.vehicle_id or "Not linked")

        st.write("**Reported At:**", incident.reported_at)

    st.write("**Description:**", incident.description or "No description")

    if incident.resolved_at:

        st.success(f"Resolved at: {incident.resolved_at}")


def display_incident_table(incidents):

    if not incidents:

        st.info("No incident records found.")

        return

    records = []

    for incident in incidents:

        records.append({
            "ID": incident.id,
            "Incident Number": incident.incident_number,
            "Type": incident.incident_type.replace("_", " ").title(),
            "Severity": incident.severity.upper(),
            "Status": incident.status.upper(),
            "Location": incident.location,
            "Reported": incident.reported_at
        })

    st.dataframe(
        pd.DataFrame(records),
        use_container_width=True,
        hide_index=True
    )


# ============================================================
# TAB 1: OVERVIEW
# ============================================================

def render_overview(db, employee_id, is_manager):

    st.subheader("Contingency Overview")

    if not is_manager:

        incidents = get_incidents(
            db,
            employee_id=employee_id
        )

        st.metric("Incidents Reported By You", len(incidents))

        st.info(
            "Detailed contingency analytics are available to managers "
            "and administrators."
        )

        display_incident_table(incidents)

        return

    summary = get_contingency_summary(
        db,
        employee_id=employee_id
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total Incidents",
        summary["total_incidents"]
    )

    col2.metric(
        "Recovery Plans",
        summary["total_recovery_plans"]
    )

    col3.metric(
        "Cargo Affected",
        f'{summary["total_cargo_affected"]:.2f}'
    )

    col4.metric(
        "Cargo Recovery Rate",
        f'{summary["cargo_recovery_percentage"]:.2f}%'
    )

    st.divider()

    left, right = st.columns(2)

    with left:

        st.markdown("### Incidents by Status")

        status_data = summary["incidents_by_status"]

        st.bar_chart(
            pd.Series(status_data, name="Incidents")
        )

    with right:

        st.markdown("### Incidents by Severity")

        severity_data = summary["incidents_by_severity"]

        st.bar_chart(
            pd.Series(severity_data, name="Incidents")
        )

    st.divider()

    st.markdown("### Recovery Plan Status")

    st.bar_chart(
        pd.Series(
            summary["recovery_plans_by_status"],
            name="Recovery Plans"
        )
    )

    st.divider()

    st.markdown("### Cargo Recovery Performance")

    cargo_data = {
        "Recovered": summary["total_cargo_recovered"],
        "Damaged": summary["total_cargo_damaged"],
        "Lost": summary["total_cargo_lost"],
        "Unclassified": summary["total_cargo_unclassified"]
    }

    st.bar_chart(
        pd.Series(cargo_data, name="Quantity")
    )


# ============================================================
# TAB 2: INCIDENT REPORTING
# ============================================================

def render_incident_reporting(db, employee_id, permissions):

    st.subheader("Report New Incident")

    if "report_incident" not in permissions:

        st.warning("You do not have permission to report incidents.")

        return

    with st.form("contingency_incident_form"):

        incident_type = st.selectbox(
            "Incident Type",
            INCIDENT_TYPES
        )

        severity = st.selectbox(
            "Severity",
            SEVERITIES,
            index=1
        )

        location = st.text_input(
            "Incident Location"
        )

        col1, col2 = st.columns(2)

        with col1:

            shipment_id = st.number_input(
                "Shipment ID (Optional, 0 = None)",
                min_value=0,
                step=1
            )

        with col2:

            vehicle_id = st.number_input(
                "Vehicle ID (Optional, 0 = None)",
                min_value=0,
                step=1
            )

        description = st.text_area(
            "Incident Description",
            height=120
        )

        submitted = st.form_submit_button(
            "Report Incident",
            use_container_width=True
        )

    if submitted:

        try:

            incident = create_incident(
                db=db,
                reported_by=employee_id,
                incident_type=incident_type,
                severity=severity,
                shipment_id=int(shipment_id) or None,
                vehicle_id=int(vehicle_id) or None,
                location=location.strip() or None,
                description=description.strip() or None
            )

            st.success(
                f"Incident reported successfully: {incident.incident_number}"
            )

            st.info(
                "Incident status: REPORTED"
            )

        except (ValueError, PermissionError) as exc:

            st.error(str(exc))

        except Exception as exc:

            st.error(f"Incident reporting failed: {exc}")


# ============================================================
# TAB 3: INCIDENT DIRECTORY
# ============================================================

def render_incident_directory(db, employee_id, permissions, is_manager):

    st.subheader("Incident Directory")

    col1, col2, col3 = st.columns(3)

    with col1:

        severity_filter = st.selectbox(
            "Severity Filter",
            ["All"] + SEVERITIES
        )

    with col2:

        status_filter = st.selectbox(
            "Status Filter",
            ["All"] + [
                "reported",
                "under_investigation",
                "recovery_in_progress",
                "resolved"
            ]
        )

    with col3:

        type_filter = st.selectbox(
            "Incident Type",
            ["All"] + INCIDENT_TYPES
        )

    incidents = get_incidents(
        db,
        employee_id=employee_id,
        severity=None if severity_filter == "All" else severity_filter,
        status=None if status_filter == "All" else status_filter,
        incident_type=None if type_filter == "All" else type_filter
    )

    display_incident_table(incidents)

    if not incidents:

        return

    st.divider()

    st.markdown("### View Incident")

    selected = st.selectbox(
        "Select Incident",
        incidents,
        format_func=incident_label,
        key="contingency_directory_selection"
    )

    display_incident_details(selected)

    if is_manager and "update_incident" in permissions:

        st.divider()

        st.markdown("### Update Incident")

        if selected.status != "resolved":

            with st.form("update_incident_form"):

                new_severity = st.selectbox(
                    "New Severity",
                    SEVERITIES,
                    index=SEVERITIES.index(selected.severity)
                )

                new_status = st.selectbox(
                    "New Status",
                    INCIDENT_STATUSES,
                    index=(
                        INCIDENT_STATUSES.index(selected.status)
                        if selected.status in INCIDENT_STATUSES
                        else 0
                    )
                )

                new_location = st.text_input(
                    "Location",
                    value=selected.location or ""
                )

                new_description = st.text_area(
                    "Description",
                    value=selected.description or ""
                )

                update_button = st.form_submit_button(
                    "Update Incident"
                )

            if update_button:

                try:

                    update_incident(
                        db=db,
                        incident_id=selected.id,
                        updated_by=employee_id,
                        severity=new_severity,
                        status=new_status,
                        location=new_location,
                        description=new_description
                    )

                    st.success("Incident updated successfully.")

                except Exception as exc:

                    st.error(str(exc))

            st.markdown("### Resolve Incident")

            with st.form("resolve_incident_form"):

                resolution_notes = st.text_area(
                    "Resolution Notes"
                )

                resolve_button = st.form_submit_button(
                    "Resolve Incident"
                )

            if resolve_button:

                try:

                    resolve_incident(
                        db=db,
                        incident_id=selected.id,
                        resolved_by=employee_id,
                        resolution_notes=resolution_notes
                    )

                    st.success("Incident resolved successfully.")

                except Exception as exc:

                    st.error(str(exc))

        else:

            st.success("This incident has already been resolved.")


# ============================================================
# TAB 4: RECOVERY PLANNING
# ============================================================

def render_recovery_planning(
    db,
    employee_id,
    permissions,
    is_manager
):

    st.subheader("Recovery Planning")

    if not is_manager or "create_recovery_plan" not in permissions:

        st.warning(
            "Recovery plan creation is restricted to managers "
            "and administrators."
        )

        return

    incidents = get_incidents(
        db,
        employee_id=employee_id
    )

    active_incidents = [
        item for item in incidents
        if item.status != "resolved"
    ]

    if not active_incidents:

        st.info("No active incidents are available for recovery planning.")

        return

    vehicles = load_active_vehicles(db)

    routes = load_active_routes(db)

    with st.form("recovery_plan_form"):

        selected_incident = st.selectbox(
            "Select Incident",
            active_incidents,
            format_func=incident_label
        )

        proposed_action = st.text_area(
            "Proposed Recovery Action"
        )

        vehicle_options = [None] + vehicles

        alternative_vehicle = st.selectbox(
            "Alternative Vehicle",
            vehicle_options,
            format_func=lambda v: (
                "No alternative vehicle"
                if v is None
                else v.vehicle_number
            )
        )

        route_options = [None] + routes

        alternative_route = st.selectbox(
            "Alternative Route",
            route_options,
            format_func=lambda r: (
                "No alternative route"
                if r is None
                else r.route_code
            )
        )

        col1, col2 = st.columns(2)

        with col1:

            estimated_cost = st.number_input(
                "Estimated Recovery Cost",
                min_value=0.0,
                step=100.0
            )

        with col2:

            estimated_hours = st.number_input(
                "Estimated Recovery Hours",
                min_value=0.0,
                step=0.5
            )

        submitted = st.form_submit_button(
            "Create Recovery Plan",
            use_container_width=True
        )

    if submitted:

        try:

            plan = create_recovery_plan(
                db=db,
                created_by=employee_id,
                incident_id=selected_incident.id,
                proposed_action=proposed_action,
                alternative_vehicle_id=(
                    alternative_vehicle.id
                    if alternative_vehicle else None
                ),
                alternative_route_id=(
                    alternative_route.id
                    if alternative_route else None
                ),
                estimated_recovery_cost=estimated_cost,
                estimated_recovery_hours=estimated_hours
            )

            st.success(
                f"Recovery plan created: {plan.plan_number}"
            )

            st.info(
                "The recovery plan is awaiting approval. "
                "Creating a plan does not automatically reassign a shipment."
            )

        except Exception as exc:

            st.error(str(exc))


# ============================================================
# TAB 5: RECOVERY APPROVALS
# ============================================================

def render_recovery_approvals(
    db,
    employee_id,
    permissions,
    is_manager
):

    st.subheader("Recovery Plan Approvals")

    if not is_manager or "approve_recovery_plan" not in permissions:

        st.warning(
            "Recovery approvals are restricted to managers "
            "and administrators."
        )

        return

    plans = get_recovery_plans(
        db,
        employee_id=employee_id,
        status="proposed"
    )

    if not plans:

        st.info("There are no pending recovery plan approvals.")

        return

    records = []

    for plan in plans:

        records.append({
            "Plan ID": plan.id,
            "Plan Number": plan.plan_number,
            "Incident ID": plan.incident_id,
            "Estimated Cost": plan.estimated_recovery_cost,
            "Estimated Hours": plan.estimated_recovery_hours,
            "Status": plan.status
        })

    st.dataframe(
        pd.DataFrame(records),
        use_container_width=True,
        hide_index=True
    )

    st.divider()

    selected_plan = st.selectbox(
        "Select Recovery Plan",
        plans,
        format_func=lambda p: p.plan_number
    )

    st.write("**Proposed Action:**", selected_plan.proposed_action)

    st.write(
        "**Estimated Cost:**",
        selected_plan.estimated_recovery_cost
    )

    st.write(
        "**Estimated Recovery Hours:**",
        selected_plan.estimated_recovery_hours
    )

    with st.form("recovery_approval_form"):

        decision = st.radio(
            "Decision",
            ["approved", "rejected"]
        )

        comments = st.text_area(
            "Approval Comments"
        )

        submitted = st.form_submit_button(
            "Submit Decision",
            use_container_width=True
        )

    if submitted:

        try:

            decide_recovery_plan(
                db=db,
                plan_id=selected_plan.id,
                reviewed_by=employee_id,
                decision=decision,
                comments=comments
            )

            st.success(
                f"Recovery plan {decision.upper()} successfully."
            )

        except Exception as exc:

            st.error(str(exc))


# ============================================================
# TAB 6: CARGO RECOVERY
# ============================================================

def render_cargo_recovery(db, employee_id, permissions):

    st.subheader("Cargo Recovery Management")

    if "record_cargo_recovery" not in permissions:

        st.warning(
            "You do not have permission to record cargo recovery."
        )

        return

    incidents = get_incidents(
        db,
        employee_id=employee_id
    )

    active_incidents = [
        item for item in incidents
        if item.status != "resolved"
    ]

    products = load_active_products(db)

    if not active_incidents:

        st.info("No active incidents are available for cargo recovery.")

        return

    if not products:

        st.warning("No active products are available.")

        return

    with st.form("cargo_recovery_form"):

        selected_incident = st.selectbox(
            "Incident",
            active_incidents,
            format_func=incident_label
        )

        selected_product = st.selectbox(
            "Product",
            products,
            format_func=lambda p: f"{p.sku} - {p.name}"
        )

        col1, col2 = st.columns(2)

        with col1:

            affected = st.number_input(
                "Quantity Affected",
                min_value=0.0,
                step=1.0
            )

            recovered = st.number_input(
                "Quantity Recovered",
                min_value=0.0,
                step=1.0
            )

        with col2:

            damaged = st.number_input(
                "Quantity Damaged",
                min_value=0.0,
                step=1.0
            )

            lost = st.number_input(
                "Quantity Lost",
                min_value=0.0,
                step=1.0
            )

        recovery_location = st.text_input(
            "Recovery Location"
        )

        remarks = st.text_area(
            "Remarks"
        )

        submitted = st.form_submit_button(
            "Record Cargo Recovery",
            use_container_width=True
        )

    if submitted:

        try:

            recovery = record_cargo_recovery(
                db=db,
                recorded_by=employee_id,
                incident_id=selected_incident.id,
                product_id=selected_product.id,
                quantity_affected=affected,
                quantity_recovered=recovered,
                quantity_damaged=damaged,
                quantity_lost=lost,
                recovery_location=recovery_location,
                remarks=remarks
            )

            st.success(
                f"Cargo recovery record created: ID {recovery.id}"
            )

            st.info(
                "This records cargo recovery information. "
                "It does not automatically modify warehouse inventory."
            )

        except Exception as exc:

            st.error(str(exc))

    st.divider()

    st.markdown("### Cargo Recovery Records")

    recoveries = get_cargo_recoveries(
        db,
        employee_id=employee_id
    )

    if recoveries:

        records = []

        for item in recoveries:

            records.append({
                "Recovery ID": item.id,
                "Incident ID": item.incident_id,
                "Product": item.product.name,
                "Affected": item.quantity_affected,
                "Recovered": item.quantity_recovered,
                "Damaged": item.quantity_damaged,
                "Lost": item.quantity_lost,
                "Location": item.recovery_location
            })

        st.dataframe(
            pd.DataFrame(records),
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info("No cargo recovery records found.")


# ============================================================
# TAB 7: INCIDENT HISTORY AND ANALYTICS
# ============================================================

def render_incident_history(
    db,
    employee_id,
    permissions,
    is_manager
):

    st.subheader("Incident History & Analytics")

    if not is_manager or "view_all_incidents" not in permissions:

        st.warning(
            "Complete incident history is restricted to managers "
            "and administrators."
        )

        return

    incidents = get_incidents(
        db,
        employee_id=employee_id
    )

    if not incidents:

        st.info("No incidents are available.")

        return

    selected = st.selectbox(
        "Select Incident for Audit History",
        incidents,
        format_func=incident_label
    )

    history = get_incident_audit_history(
        db,
        incident_id=selected.id,
        employee_id=employee_id
    )

    if history:

        records = []

        for item in history:

            records.append({
                "Audit ID": item.id,
                "Action": item.action,
                "Entity Type": item.entity_type,
                "Entity ID": item.entity_id,
                "Employee ID": item.employee_id,
                "Previous Value": item.previous_value,
                "New Value": item.new_value,
                "Timestamp": item.created_at
            })

        st.dataframe(
            pd.DataFrame(records),
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info("No audit history exists for this incident.")

    st.divider()

    st.markdown("### Complete Contingency Analytics")

    summary = get_contingency_summary(
        db,
        employee_id=employee_id
    )

    st.json(summary)


# ============================================================
# MAIN CONTINGENCY MANAGEMENT PAGE
# ============================================================

def render_contingency_management_page():

    st.title("Contingency Management")

    st.caption(
        "OMNIX Incident Response, Recovery Planning, "
        "Cargo Recovery and Operational Resilience"
    )

    employee_id = st.session_state.get(
        "omnix_employee_id"
    )

    if not employee_id:

        st.error(
            "Please log in to access Contingency Management."
        )

        return

    db = SessionLocal()

    try:

        current_employee = db.query(Employee).filter(
            Employee.id == employee_id
        ).first()

        if not current_employee:

            st.error("Employee account could not be found.")

            return

        if current_employee.status != "active":

            st.error("Your employee account is inactive.")

            return

        permissions = get_employee_permissions(
            db,
            employee_id
        )

        is_manager = (
            current_employee.role in MANAGEMENT_ROLES
        )

        st.markdown(
            f"**Signed in:** {current_employee.full_name} "
            f"| **Role:** {current_employee.role.upper()}"
        )

        st.divider()

        tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs([
            "Overview",
            "Incident Reporting",
            "Incident Directory",
            "Recovery Planning",
            "Recovery Approvals",
            "Cargo Recovery",
            "Incident History & Analytics"
        ])

        with tab1:

            render_overview(
                db,
                employee_id,
                is_manager
            )

        with tab2:

            render_incident_reporting(
                db,
                employee_id,
                permissions
            )

        with tab3:

            render_incident_directory(
                db,
                employee_id,
                permissions,
                is_manager
            )

        with tab4:

            render_recovery_planning(
                db,
                employee_id,
                permissions,
                is_manager
            )

        with tab5:

            render_recovery_approvals(
                db,
                employee_id,
                permissions,
                is_manager
            )

        with tab6:

            render_cargo_recovery(
                db,
                employee_id,
                permissions
            )

        with tab7:

            render_incident_history(
                db,
                employee_id,
                permissions,
                is_manager
            )

    finally:

        db.close()
