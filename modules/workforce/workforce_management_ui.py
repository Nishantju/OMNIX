import streamlit as st
import pandas as pd

from datetime import date

from database.connection import SessionLocal

from database.models import Employee, Shift, EmployeeShift

from database.workforce_operations import (
    create_shift,
    get_shifts,
    deactivate_shift,
    schedule_employee_shift,
    get_employee_shifts,
    clock_in_employee,
    clock_out_employee,
    cancel_employee_shift,
    get_workforce_summary
)


# ============================================================
# DATA LOADING
# ============================================================

def load_employee_records(db):

    employees = db.query(Employee).order_by(
        Employee.id.desc()
    ).all()

    records = []

    for employee in employees:

        records.append({
            "Employee ID": employee.id,
            "Employee Code": employee.employee_code,
            "Full Name": employee.full_name,
            "Email": employee.email or "-",
            "Phone": employee.phone or "-",
            "Department": employee.department or "-",
            "Designation": employee.designation or "-",
            "Role": employee.role,
            "Employment Type": employee.employment_type or "-",
            "Joining Date": employee.joining_date,
            "Status": employee.status
        })

    return records


def load_shift_records(db):

    shifts = get_shifts(db)

    records = []

    for shift in shifts:

        records.append({
            "Shift ID": shift.id,
            "Shift Name": shift.shift_name,
            "Start Time": shift.start_time,
            "End Time": shift.end_time,
            "Shift Type": shift.shift_type,
            "Night Allowance": shift.night_allowance,
            "Status": shift.status
        })

    return records


def load_attendance_records(db):

    assignments = get_employee_shifts(db)

    records = []

    for assignment in assignments:

        employee = assignment.employee
        shift = assignment.shift

        records.append({
            "Assignment ID": assignment.id,
            "Employee Code": (
                employee.employee_code if employee else "-"
            ),
            "Employee Name": (
                employee.full_name if employee else "-"
            ),
            "Shift": (
                shift.shift_name if shift else "-"
            ),
            "Shift Date": assignment.shift_date,
            "Actual Start": assignment.actual_start,
            "Actual End": assignment.actual_end,
            "Status": assignment.status
        })

    return records


# ============================================================
# WORKFORCE OVERVIEW
# ============================================================

def render_workforce_overview(db):

    st.subheader("Workforce Operations Overview")

    summary = get_workforce_summary(db)

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Active Employees",
        summary["total_active_employees"]
    )

    col2.metric(
        "Active Shifts",
        summary["total_active_shifts"]
    )

    col3.metric(
        "Scheduled Shifts",
        summary["scheduled_shifts"]
    )

    col4, col5, col6 = st.columns(3)

    col4.metric(
        "Currently Clocked In",
        summary["employees_clocked_in"]
    )

    col5.metric(
        "Completed Shifts",
        summary["completed_shifts"]
    )

    col6.metric(
        "Cancelled Shifts",
        summary["cancelled_shifts"]
    )

    st.divider()

    st.markdown("### Employee Distribution by Role")

    role_counts = summary["employees_by_role"]

    if role_counts:

        role_df = pd.DataFrame(
            list(role_counts.items()),
            columns=["Role", "Employee Count"]
        )

        st.bar_chart(
            role_df.set_index("Role")
        )

        st.dataframe(
            role_df,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info("No active employees are registered.")

    st.divider()

    st.markdown("### Recent Workforce Activity")

    assignments = get_employee_shifts(db)

    if assignments:

        recent_records = []

        for assignment in assignments[:10]:

            recent_records.append({
                "Employee": (
                    assignment.employee.full_name
                    if assignment.employee else "-"
                ),
                "Shift": (
                    assignment.shift.shift_name
                    if assignment.shift else "-"
                ),
                "Date": assignment.shift_date,
                "Status": assignment.status
            })

        st.dataframe(
            pd.DataFrame(recent_records),
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info("No workforce scheduling records available.")


# ============================================================
# EMPLOYEE DIRECTORY
# ============================================================

def render_employee_directory(db):

    st.subheader("Employee Directory")

    records = load_employee_records(db)

    if not records:

        st.info("No employees found.")

        return

    df = pd.DataFrame(records)

    search = st.text_input(
        "Search by employee name or employee code",
        key="workforce_employee_search"
    )

    if search:

        mask = (
            df["Full Name"].str.contains(
                search,
                case=False,
                na=False
            )
            |
            df["Employee Code"].str.contains(
                search,
                case=False,
                na=False
            )
        )

        df = df[mask]

    role_filter = st.selectbox(
        "Filter by role",
        ["All"] + sorted(
            pd.DataFrame(records)["Role"].dropna().unique().tolist()
        ),
        key="workforce_role_filter"
    )

    if role_filter != "All":

        df = df[df["Role"] == role_filter]

    status_filter = st.selectbox(
        "Filter by employee status",
        ["All", "active", "inactive"],
        key="workforce_status_filter"
    )

    if status_filter != "All":

        df = df[df["Status"] == status_filter]

    st.metric(
        "Matching Employees",
        len(df)
    )

    st.dataframe(
        df,
        use_container_width=True,
        hide_index=True
    )

    if not df.empty:

        selected_id = st.selectbox(
            "View employee details",
            df["Employee ID"].tolist(),
            format_func=lambda employee_id: (
                f"{employee_id} - "
                f"{df.loc[df['Employee ID'] == employee_id, 'Full Name'].iloc[0]}"
            ),
            key="workforce_employee_detail"
        )

        employee = db.query(Employee).filter(
            Employee.id == selected_id
        ).first()

        if employee:

            with st.expander("Employee Details", expanded=True):

                col1, col2 = st.columns(2)

                col1.write(
                    f"**Employee Code:** {employee.employee_code}"
                )

                col1.write(
                    f"**Name:** {employee.full_name}"
                )

                col1.write(
                    f"**Role:** {employee.role}"
                )

                col1.write(
                    f"**Department:** {employee.department or '-'}"
                )

                col2.write(
                    f"**Designation:** {employee.designation or '-'}"
                )

                col2.write(
                    f"**Email:** {employee.email or '-'}"
                )

                col2.write(
                    f"**Phone:** {employee.phone or '-'}"
                )

                col2.write(
                    f"**Status:** {employee.status}"
                )


# ============================================================
# SHIFT MANAGEMENT
# ============================================================

def render_shift_management(db):

    st.subheader("Shift Management")

    st.markdown("### Create New Shift")

    with st.form("create_workforce_shift"):

        shift_name = st.text_input(
            "Shift Name",
            placeholder="Example: Morning Shift"
        )

        col1, col2 = st.columns(2)

        with col1:

            start_time = st.time_input(
                "Shift Start Time",
                value=pd.to_datetime("09:00").time()
            )

        with col2:

            end_time = st.time_input(
                "Shift End Time",
                value=pd.to_datetime("17:00").time()
            )

        shift_type = st.selectbox(
            "Shift Type",
            ["day", "night", "general", "rotational"]
        )

        night_allowance = st.number_input(
            "Night Allowance Amount",
            min_value=0.0,
            value=0.0,
            step=50.0
        )

        submitted = st.form_submit_button(
            "Create Shift",
            use_container_width=True
        )

        if submitted:

            try:

                result = create_shift(
                    db=db,
                    shift_name=shift_name,
                    start_time=start_time.strftime("%H:%M"),
                    end_time=end_time.strftime("%H:%M"),
                    shift_type=shift_type,
                    night_allowance=night_allowance
                )

                st.success(result["message"])

                st.rerun()

            except ValueError as error:

                st.error(str(error))

            except Exception as error:

                st.error(f"Unable to create shift: {error}")

    st.divider()

    st.markdown("### Registered Shifts")

    records = load_shift_records(db)

    if records:

        st.dataframe(
            pd.DataFrame(records),
            use_container_width=True,
            hide_index=True
        )

        active_shifts = get_shifts(
            db,
            status="active"
        )

        if active_shifts:

            selected_shift = st.selectbox(
                "Select shift to deactivate",
                active_shifts,
                format_func=lambda shift: (
                    f"{shift.shift_name} "
                    f"({shift.start_time} - {shift.end_time})"
                ),
                key="deactivate_workforce_shift"
            )

            if st.button(
                "Deactivate Selected Shift",
                type="secondary"
            ):

                try:

                    result = deactivate_shift(
                        db,
                        selected_shift.id
                    )

                    st.success(result["message"])

                    st.rerun()

                except Exception as error:

                    st.error(str(error))

    else:

        st.info("No shifts have been created.")


# ============================================================
# SHIFT SCHEDULING
# ============================================================

def render_shift_scheduling(db):

    st.subheader("Employee Shift Scheduling")

    employees = db.query(Employee).filter(
        Employee.status == "active"
    ).order_by(Employee.full_name).all()

    shifts = get_shifts(
        db,
        status="active"
    )

    if not employees:

        st.warning("No active employees available.")

        return

    if not shifts:

        st.warning("Create an active shift before scheduling employees.")

        return

    st.markdown("### Assign Employee to Shift")

    with st.form("schedule_workforce_employee"):

        employee = st.selectbox(
            "Select Employee",
            employees,
            format_func=lambda item: (
                f"{item.employee_code} - {item.full_name} "
                f"({item.role})"
            )
        )

        shift = st.selectbox(
            "Select Shift",
            shifts,
            format_func=lambda item: (
                f"{item.shift_name} "
                f"({item.start_time} - {item.end_time})"
            )
        )

        shift_date = st.date_input(
            "Select Shift Date",
            value=date.today()
        )

        submitted = st.form_submit_button(
            "Schedule Employee",
            use_container_width=True
        )

        if submitted:

            try:

                result = schedule_employee_shift(
                    db=db,
                    employee_id=employee.id,
                    shift_id=shift.id,
                    shift_date=shift_date
                )

                st.success(result["message"])

                st.rerun()

            except ValueError as error:

                st.error(str(error))

            except Exception as error:

                st.error(f"Scheduling failed: {error}")

    st.divider()

    st.markdown("### Scheduled Employee Shifts")

    selected_date = st.date_input(
        "Filter by date",
        value=date.today(),
        key="workforce_schedule_date"
    )

    assignments = get_employee_shifts(
        db,
        shift_date=selected_date
    )

    if assignments:

        records = []

        for assignment in assignments:

            records.append({
                "Assignment ID": assignment.id,
                "Employee": (
                    assignment.employee.full_name
                    if assignment.employee else "-"
                ),
                "Employee Code": (
                    assignment.employee.employee_code
                    if assignment.employee else "-"
                ),
                "Shift": (
                    assignment.shift.shift_name
                    if assignment.shift else "-"
                ),
                "Date": assignment.shift_date,
                "Status": assignment.status
            })

        st.dataframe(
            pd.DataFrame(records),
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info("No employee shifts scheduled for this date.")


# ============================================================
# ATTENDANCE MANAGEMENT
# ============================================================

def render_attendance_management(db):

    st.subheader("Attendance Management")

    assignments = get_employee_shifts(db)

    st.markdown("### Attendance Actions")

    actionable = [
        assignment for assignment in assignments
        if assignment.status in ["scheduled", "in_progress"]
    ]

    if not actionable:

        st.info("No scheduled or active shifts require attendance actions.")

    else:

        selected_assignment = st.selectbox(
            "Select Employee Shift",
            actionable,
            format_func=lambda item: (
                f"{item.employee.full_name if item.employee else 'Unknown'}"
                f" | {item.shift.shift_name if item.shift else 'Unknown Shift'}"
                f" | {item.shift_date.date()}"
                f" | {item.status}"
            ),
            key="workforce_attendance_assignment"
        )

        col1, col2 = st.columns(2)

        with col1:

            if selected_assignment.status == "scheduled":

                if st.button(
                    "Clock In",
                    type="primary",
                    use_container_width=True
                ):

                    try:

                        result = clock_in_employee(
                            db,
                            selected_assignment.id
                        )

                        st.success(result["message"])

                        st.rerun()

                    except Exception as error:

                        st.error(str(error))

        with col2:

            if selected_assignment.status == "in_progress":

                if st.button(
                    "Clock Out",
                    type="primary",
                    use_container_width=True
                ):

                    try:

                        result = clock_out_employee(
                            db,
                            selected_assignment.id
                        )

                        st.success(result["message"])

                        st.metric(
                            "Worked Hours",
                            result["worked_hours"]
                        )

                        st.rerun()

                    except Exception as error:

                        st.error(str(error))

        if selected_assignment.status == "scheduled":

            if st.button(
                "Cancel Scheduled Shift",
                type="secondary"
            ):

                try:

                    result = cancel_employee_shift(
                        db,
                        selected_assignment.id
                    )

                    st.success(result["message"])

                    st.rerun()

                except Exception as error:

                    st.error(str(error))

    st.divider()

    st.markdown("### Attendance History")

    records = load_attendance_records(db)

    if records:

        df = pd.DataFrame(records)

        status_filter = st.selectbox(
            "Filter attendance status",
            [
                "All",
                "scheduled",
                "in_progress",
                "completed",
                "cancelled"
            ],
            key="workforce_attendance_filter"
        )

        if status_filter != "All":

            df = df[df["Status"] == status_filter]

        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info("No attendance records available.")


# ============================================================
# MAIN WORKFORCE MANAGEMENT PAGE
# ============================================================

def render_workforce_management_page():

    st.title("👥 Workforce Management")

    st.caption(
        "OMNIX Workforce Operations | "
        "Employee Directory, Shift Planning and Attendance"
    )

    db = SessionLocal()

    try:

        tabs = st.tabs([
            "Workforce Overview",
            "Employee Directory",
            "Shift Management",
            "Shift Scheduling",
            "Attendance Management"
        ])

        with tabs[0]:

            render_workforce_overview(db)

        with tabs[1]:

            render_employee_directory(db)

        with tabs[2]:

            render_shift_management(db)

        with tabs[3]:

            render_shift_scheduling(db)

        with tabs[4]:

            render_attendance_management(db)

    finally:

        db.close()