import streamlit as st
import pandas as pd

from datetime import date, datetime, time, timezone

from database.connection import SessionLocal

from database.models import (
    Employee,
    Task,
    AuditLog
)

from database.task_operations import (
    create_task,
    get_task_by_id,
    get_tasks,
    assign_task,
    update_task,
    start_task,
    complete_task,
    cancel_task,
    get_task_summary,
    get_employee_task_summary
)


# ============================================================
# CONSTANTS
# ============================================================

MANAGEMENT_ROLES = {"admin", "manager"}

PRIORITIES = [
    "low",
    "normal",
    "high",
    "critical"
]

TASK_STATUSES = [
    "pending",
    "in_progress",
    "completed",
    "cancelled"
]


# ============================================================
# DATA LOADING
# ============================================================

def load_active_employees(db):

    return db.query(Employee).filter(
        Employee.status == "active"
    ).order_by(
        Employee.full_name
    ).all()


def load_task_records(db, employee_id=None):

    tasks = get_tasks(
        db,
        employee_id=employee_id
    )

    records = []

    for task in tasks:

        employee = task.assigned_employee

        records.append({
            "Task ID": task.id,
            "Task Number": task.task_number,
            "Title": task.title,
            "Assigned Employee": (
                employee.full_name if employee else "Unassigned"
            ),
            "Priority": task.priority,
            "Status": task.status,
            "Due Date": task.due_date,
            "Created": task.created_at
        })

    return records


def load_task_audit_history(db, task_id):

    return db.query(AuditLog).filter(
        AuditLog.entity_type == "task",
        AuditLog.entity_id == task_id
    ).order_by(
        AuditLog.created_at.desc()
    ).all()


# ============================================================
# COMMON DISPLAY FUNCTIONS
# ============================================================

def display_task_table(records):

    if records:

        st.dataframe(
            pd.DataFrame(records),
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info("No task records found.")


def display_task_details(task):

    st.markdown("### Task Details")

    col1, col2 = st.columns(2)

    with col1:

        st.write("**Task Number:**", task.task_number)

        st.write("**Title:**", task.title)

        st.write("**Priority:**", task.priority.upper())

        st.write("**Status:**", task.status.upper())

    with col2:

        employee = task.assigned_employee

        st.write(
            "**Assigned Employee:**",
            employee.full_name if employee else "Unassigned"
        )

        st.write(
            "**Due Date:**",
            task.due_date or "Not specified"
        )

        st.write(
            "**Completed At:**",
            task.completed_at or "Not completed"
        )

    st.write("**Description:**")

    st.write(task.description or "No description provided.")


def get_task_options(tasks):

    return {
        f"{task.task_number} — {task.title}": task.id
        for task in tasks
    }


# ============================================================
# OVERVIEW
# ============================================================

def render_task_overview(db, employee_id, is_manager):

    st.subheader("Task Operations Overview")

    if is_manager:

        summary = get_task_summary(db)

    else:

        summary = get_employee_task_summary(
            db,
            employee_id
        )

    if is_manager:

        columns = st.columns(5)

        metrics = [
            ("Total Tasks", summary.get("total_tasks", 0)),
            ("Pending", summary.get("pending", 0)),
            ("In Progress", summary.get("in_progress", 0)),
            ("Completed", summary.get("completed", 0)),
            ("Overdue", summary.get("overdue", 0))
        ]

    else:

        columns = st.columns(4)

        metrics = [
            ("My Tasks", summary.get("total_tasks", 0)),
            ("Pending", summary.get("pending", 0)),
            ("In Progress", summary.get("in_progress", 0)),
            ("Overdue", summary.get("overdue", 0))
        ]

    for column, (label, value) in zip(columns, metrics):

        column.metric(label, value)

    st.divider()

    if is_manager:

        st.markdown("### Task Priority Distribution")

        priority_data = {
            "Priority": ["Critical", "High", "Normal", "Low"],
            "Tasks": [
                summary.get("critical", 0),
                summary.get("high", 0),
                summary.get("normal", 0),
                summary.get("low", 0)
            ]
        }

        st.bar_chart(
            pd.DataFrame(priority_data).set_index("Priority")
        )

    else:

        st.markdown("### My Workload")

        st.write(
            "This overview displays tasks assigned to your employee account."
        )

    st.markdown("### Current Task Records")

    records = load_task_records(
        db,
        employee_id=None if is_manager else employee_id
    )

    display_task_table(records)


# ============================================================
# TASK DIRECTORY
# ============================================================

def render_task_directory(db, employee_id, is_manager):

    st.subheader("Task Directory")

    status_filter = st.selectbox(
        "Filter by Status",
        ["All"] + TASK_STATUSES
    )

    priority_filter = st.selectbox(
        "Filter by Priority",
        ["All"] + PRIORITIES
    )

    overdue_filter = st.checkbox(
        "Show overdue tasks only"
    )

    tasks = get_tasks(
        db,
        employee_id=None if is_manager else employee_id,
        status=None if status_filter == "All" else status_filter,
        priority=None if priority_filter == "All" else priority_filter,
        overdue_only=overdue_filter
    )

    records = []

    for task in tasks:

        employee = task.assigned_employee

        records.append({
            "Task Number": task.task_number,
            "Title": task.title,
            "Assigned To": (
                employee.full_name if employee else "Unassigned"
            ),
            "Priority": task.priority,
            "Status": task.status,
            "Due Date": task.due_date
        })

    display_task_table(records)

    st.divider()

    st.markdown("### Inspect Task")

    options = get_task_options(tasks)

    if options:

        selected_label = st.selectbox(
            "Select Task",
            list(options.keys()),
            key="directory_task"
        )

        task = get_task_by_id(
            db,
            options[selected_label]
        )

        if task:

            display_task_details(task)

            if st.button(
                "Show Task Audit History",
                key="directory_audit"
            ):

                history = load_task_audit_history(
                    db,
                    task.id
                )

                if history:

                    audit_records = []

                    for item in history:

                        audit_records.append({
                            "Action": item.action,
                            "Previous Value": item.previous_value,
                            "New Value": item.new_value,
                            "Date": item.created_at
                        })

                    st.dataframe(
                        pd.DataFrame(audit_records),
                        use_container_width=True,
                        hide_index=True
                    )

                else:

                    st.info("No audit history found.")

    else:

        st.info("No tasks match the selected filters.")


# ============================================================
# CREATE TASK
# ============================================================

def render_create_task(db, employee_id, employees):

    st.subheader("Create New Task")

    employee_options = {
        f"{employee.employee_code} - {employee.full_name}": employee.id
        for employee in employees
    }

    with st.form("create_task_form"):

        title = st.text_input(
            "Task Title"
        )

        description = st.text_area(
            "Task Description"
        )

        priority = st.selectbox(
            "Priority",
            PRIORITIES,
            index=1
        )

        assign_now = st.checkbox(
            "Assign employee immediately"
        )

        selected_employee = None

        if assign_now:

            if employee_options:

                selected_employee = st.selectbox(
                    "Select Employee",
                    list(employee_options.keys())
                )

            else:

                st.warning("No active employees available.")

        set_deadline = st.checkbox(
            "Set Task Deadline"
        )

        due_date = None

        if set_deadline:

            deadline_date = st.date_input(
                "Deadline Date",
                value=date.today()
            )

            deadline_time = st.time_input(
                "Deadline Time",
                value=time(17, 0)
            )

            due_date = datetime.combine(
                deadline_date,
                deadline_time,
                tzinfo=timezone.utc
            )

        submitted = st.form_submit_button(
            "Create Task",
            type="primary"
        )

    if submitted:

        if not title.strip():

            st.error("Task title is required.")

        elif assign_now and not employee_options:

            st.error("There are no active employees to assign.")

        else:

            try:

                assigned_id = None

                if assign_now and selected_employee:

                    assigned_id = employee_options[
                        selected_employee
                    ]

                result = create_task(
                    db=db,
                    created_by=employee_id,
                    title=title,
                    description=description,
                    assigned_employee_id=assigned_id,
                    priority=priority,
                    due_date=due_date
                )

                st.success(
                    f"Task created successfully: {result.task_number}"
                )

                st.rerun()

            except Exception as error:

                st.error(f"Task creation failed: {error}")


# ============================================================
# TASK ASSIGNMENT
# ============================================================

def render_task_assignment(db, employees):

    st.subheader("Task Assignment")
        # Display assignment confirmation after page rerun
    assignment_notice = st.session_state.pop(
        "task_assignment_notice",
        None
    )

    if assignment_notice:
        st.success(assignment_notice)

    tasks = get_tasks(
        db,
        status=None
    )

    assignable_tasks = [
        task for task in tasks
        if task.status not in {"completed", "cancelled"}
    ]

    options = get_task_options(assignable_tasks)

    if not options:

        st.info("There are no assignable tasks.")

        return

    selected_label = st.selectbox(
        "Select Task",
        list(options.keys()),
        key="assignment_task"
    )

    task_id = options[selected_label]

    task = get_task_by_id(
        db,
        task_id
    )

    if task:

        display_task_details(task)

    employee_options = {
        f"{employee.employee_code} - {employee.full_name}": employee.id
        for employee in employees
    }

    if not employee_options:

        st.warning("No active employees available.")

        return

    selected_employee = st.selectbox(
        "Assign To",
        list(employee_options.keys())
    )

    if st.button(
        "Assign / Reassign Task",
        type="primary"
    ):

        try:

            result = assign_task(
                db=db,
                task_id=task_id,
                assigned_employee_id=employee_options[
                    selected_employee
                ],
                assigned_by=st.session_state[
                    "omnix_employee_id"
                ]
            )

            st.session_state["task_assignment_notice"] = (
                f"Task {result.task_number} assigned successfully!"
            )

            st.rerun()


        except Exception as error:

            st.error(f"Assignment failed: {error}")


# ============================================================
# MY TASKS
# ============================================================

def render_my_tasks(db, employee_id):

    st.subheader("My Assigned Tasks")
        # Display success confirmation after page rerun
    task_notice = st.session_state.pop(
        "my_task_notice",
        None
    )

    if task_notice:
        st.success(task_notice)

    tasks = get_tasks(
        db,
        employee_id=employee_id
    )

    if not tasks:

        st.info("No tasks are currently assigned to you.")

        return

    records = []

    for task in tasks:

        records.append({
            "Task Number": task.task_number,
            "Title": task.title,
            "Priority": task.priority,
            "Status": task.status,
            "Due Date": task.due_date
        })

    display_task_table(records)

    st.divider()

    options = get_task_options(tasks)

    selected_label = st.selectbox(
        "Select Your Task",
        list(options.keys()),
        key="my_task_selection"
    )

    task_id = options[selected_label]

    task = get_task_by_id(
        db,
        task_id
    )

    if task:

        display_task_details(task)

        col1, col2 = st.columns(2)

        with col1:

            if task.status == "pending":

                if st.button(
                    "Start Task",
                    type="primary"
                ):

                    try:

                        result = start_task(
                            db,
                            task.id,
                            employee_id
                        )

                        st.session_state["my_task_notice"] = (
                            f"Task {result.task_number} started successfully!"
                        )

                        st.rerun()



                    except Exception as error:

                        st.error(f"Unable to start task: {error}")

        with col2:

            if task.status == "in_progress":

                if st.button(
                    "Complete Task",
                    type="primary"
                ):

                    try:

                        result = complete_task(
                            db,
                            task.id,
                            employee_id
                        )

                        st.session_state["my_task_notice"] = (
                            f"Task {result.task_number} completed successfully!"
                        )

                        st.rerun()

                    except Exception as error:

                        st.error(f"Unable to complete task: {error}")


# ============================================================
# TASK ANALYTICS
# ============================================================

def render_task_analytics(db, employee_id, is_manager):

    st.subheader("Task Analytics")

    if is_manager:

        summary = get_task_summary(db)

        st.markdown("### Overall Task Statistics")

        st.json(summary)

        tasks = get_tasks(db)

    else:

        summary = get_employee_task_summary(
            db,
            employee_id
        )

        st.markdown("### My Task Statistics")

        st.json(summary)

        tasks = get_tasks(
            db,
            employee_id=employee_id
        )

    if tasks:

        status_counts = {}

        for status in TASK_STATUSES:

            status_counts[status] = sum(
                1 for task in tasks
                if task.status == status
            )

        st.markdown("### Task Status Distribution")

        st.bar_chart(
            pd.Series(
                status_counts,
                name="Tasks"
            )
        )

        if is_manager:

            employee_counts = {}

            for task in tasks:

                employee = task.assigned_employee

                name = (
                    employee.full_name
                    if employee
                    else "Unassigned"
                )

                employee_counts[name] = (
                    employee_counts.get(name, 0) + 1
                )

            st.markdown("### Employee Workload")

            st.bar_chart(
                pd.Series(
                    employee_counts,
                    name="Assigned Tasks"
                )
            )

    else:

        st.info("No task analytics are available yet.")

    if is_manager:

        st.divider()

        st.markdown("### Recent Task Audit Activity")

        audit_records = db.query(AuditLog).filter(
            AuditLog.entity_type == "task"
        ).order_by(
            AuditLog.created_at.desc()
        ).limit(50).all()

        if audit_records:

            records = []

            for item in audit_records:

                records.append({
                    "Action": item.action,
                    "Task ID": item.entity_id,
                    "Employee ID": item.employee_id,
                    "Date": item.created_at
                })

            st.dataframe(
                pd.DataFrame(records),
                use_container_width=True,
                hide_index=True
            )

        else:

            st.info("No task audit activity recorded.")


# ============================================================
# MAIN TASK MANAGEMENT PAGE
# ============================================================

def render_task_management_page():

    st.title("Task Management")

    st.caption(
        "OMNIX Workforce Task Allocation, Execution and Monitoring"
    )

    employee_id = st.session_state.get(
        "omnix_employee_id"
    )

    if not employee_id:

        st.error("Please log in to access Task Management.")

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

        is_manager = (
            current_employee.role in MANAGEMENT_ROLES
        )

        employees = load_active_employees(db)

        st.markdown(
            f"**Signed in:** {current_employee.full_name} "
            f"| **Role:** {current_employee.role.upper()}"
        )

        st.divider()

        tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
            "Overview",
            "Task Directory",
            "Create Task",
            "Task Assignment",
            "My Tasks",
            "Task Analytics"
        ])

        with tab1:

            render_task_overview(
                db,
                employee_id,
                is_manager
            )

        with tab2:

            render_task_directory(
                db,
                employee_id,
                is_manager
            )

        with tab3:

            if is_manager:

                render_create_task(
                    db,
                    employee_id,
                    employees
                )

            else:

                st.warning(
                    "Task creation is restricted to managers and administrators."
                )

        with tab4:

            if is_manager:

                render_task_assignment(
                    db,
                    employees
                )

            else:

                st.warning(
                    "Task assignment is restricted to managers and administrators."
                )

        with tab5:

            render_my_tasks(
                db,
                employee_id
            )

        with tab6:

            render_task_analytics(
                db,
                employee_id,
                is_manager
            )

    finally:

        db.close()
