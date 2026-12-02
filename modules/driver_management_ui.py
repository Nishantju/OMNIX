import streamlit as st
import pandas as pd

from datetime import datetime, time, timezone, timedelta

from database.connection import SessionLocal

from database.models import (
    Employee,
    Driver
)

from database.driver_operations import (
    register_driver,
    get_drivers,
    get_driver_by_id,
    update_driver,
    update_driver_status
)


# ============================================================
# LOAD DRIVER DATA
# ============================================================

def load_driver_data():

    db = SessionLocal()

    try:

        drivers = get_drivers(db)

        driver_records = []

        today = datetime.now(timezone.utc).date()

        for driver in drivers:

            employee = (
                db.query(Employee)
                .filter(
                    Employee.id == driver.employee_id
                )
                .first()
            )

            if not employee:
                continue

            expiry_date = driver.license_expiry.date()

            days_remaining = (expiry_date - today).days

            if days_remaining < 0:
                licence_status = "Expired"

            elif days_remaining <= 30:
                licence_status = "Expiring Soon"

            else:
                licence_status = "Valid"

            driver_records.append({
                "Driver ID": driver.id,
                "Employee Code": employee.employee_code,
                "Driver Name": employee.full_name,
                "Phone": employee.phone or "-",
                "Licence Number": driver.license_number,
                "Licence Category": driver.license_category,
                "Experience (Years)": driver.experience_years,
                "Daily Hours": driver.maximum_daily_hours,
                "Licence Expiry": expiry_date,
                "Days Remaining": days_remaining,
                "Licence Status": licence_status,
                "Availability": driver.status
            })

        return driver_records

    finally:
        db.close()


# ============================================================
# OVERVIEW
# ============================================================

def render_driver_overview(records):

    st.subheader("Driver Operations Overview")

    total = len(records)

    available = sum(
        1 for item in records
        if item["Availability"] == "available"
    )

    unavailable = sum(
        1 for item in records
        if item["Availability"] == "unavailable"
    )

    assigned = sum(
        1 for item in records
        if item["Availability"] == "assigned"
    )

    expired = sum(
        1 for item in records
        if item["Licence Status"] == "Expired"
    )

    expiring = sum(
        1 for item in records
        if item["Licence Status"] == "Expiring Soon"
    )

    col1, col2, col3 = st.columns(3)

    col1.metric("Total Drivers", total)
    col2.metric("Available Drivers", available)
    col3.metric("Assigned Drivers", assigned)

    col4, col5, col6 = st.columns(3)

    col4.metric("Unavailable Drivers", unavailable)
    col5.metric("Expired Licences", expired)
    col6.metric("Expiring Soon", expiring)

    st.divider()

    if not records:

        st.info(
            "No drivers registered yet. "
            "Use Register Driver to add your first driver."
        )

        return

    st.markdown("### Driver Availability")

    availability_df = pd.DataFrame([
        {
            "Availability": "Available",
            "Drivers": available
        },
        {
            "Availability": "Assigned",
            "Drivers": assigned
        },
        {
            "Availability": "Unavailable",
            "Drivers": unavailable
        }
    ])

    st.bar_chart(
        availability_df.set_index("Availability")
    )

    st.markdown("### Licence Monitoring")

    alerts = [
        item for item in records
        if item["Licence Status"] in [
            "Expired",
            "Expiring Soon"
        ]
    ]

    if alerts:

        alert_df = pd.DataFrame(alerts)

        st.dataframe(
            alert_df[[
                "Driver Name",
                "Licence Number",
                "Licence Expiry",
                "Days Remaining",
                "Licence Status"
            ]],
            use_container_width=True,
            hide_index=True
        )

    else:

        st.success(
            "All registered driver licences are currently valid."
        )


# ============================================================
# REGISTER DRIVER
# ============================================================

def render_register_driver():

    st.subheader("Register New Driver")

    st.info(
        "This form creates an Employee record with the driver role "
        "and its linked Driver profile in one database transaction."
    )

    with st.form("register_driver_form"):

        st.markdown("#### Employee Information")

        col1, col2 = st.columns(2)

        with col1:

            employee_code = st.text_input(
                "Employee Code *"
            )

            full_name = st.text_input(
                "Full Name *"
            )

            email = st.text_input(
                "Email"
            )

        with col2:

            phone = st.text_input(
                "Phone Number"
            )

            experience = st.number_input(
                "Driving Experience (Years) *",
                min_value=0.1,
                max_value=60.0,
                value=3.0,
                step=0.5
            )

            daily_hours = st.number_input(
                "Maximum Daily Driving Hours",
                min_value=0.5,
                max_value=24.0,
                value=8.0,
                step=0.5
            )

        st.markdown("#### Driving Licence Information")

        col3, col4 = st.columns(2)

        with col3:

            license_number = st.text_input(
                "Driving Licence Number *"
            )

            license_category = st.selectbox(
                "Licence Category",
                [
                    "LMV",
                    "HMV",
                    "Transport",
                    "MCWG",
                    "Other"
                ]
            )

        with col4:

            license_expiry = st.date_input(
                "Licence Expiry Date",
                value=datetime.now().date() + timedelta(days=365),
                min_value=datetime.now().date()
            )

        submitted = st.form_submit_button(
            "Register Driver",
            use_container_width=True
        )

        if submitted:

            if not employee_code.strip():
                st.error("Employee code is required.")

            elif not full_name.strip():
                st.error("Full name is required.")

            elif not license_number.strip():
                st.error("Driving licence number is required.")

            elif email.strip() and "@" not in email:
                st.error("Enter a valid email address.")

            else:

                db = SessionLocal()

                try:

                    expiry_datetime = datetime.combine(
                        license_expiry,
                        time.max,
                        tzinfo=timezone.utc
                    )

                    driver = register_driver(
                        db=db,
                        employee_code=employee_code,
                        full_name=full_name,
                        license_number=license_number,
                        license_expiry=expiry_datetime,
                        license_category=license_category,
                        experience_years=experience,
                        email=email or None,
                        phone=phone or None,
                        maximum_daily_hours=daily_hours
                    )

                    st.success(
                        f"Driver registered successfully! "
                        f"Employee ID: {driver.employee_id}, "
                        f"Driver ID: {driver.id}"
                    )

                    st.rerun()

                except Exception as error:

                    st.error(str(error))

                finally:
                    db.close()


# ============================================================
# DRIVER DIRECTORY
# ============================================================

def render_driver_directory(records):

    st.subheader("Driver Directory")

    if not records:

        st.info("No registered drivers found.")

        return

    search = st.text_input(
        "Search by driver name, employee code or licence number"
    )

    availability_filter = st.selectbox(
        "Availability",
        [
            "All",
            "available",
            "assigned",
            "unavailable"
        ]
    )

    licence_filter = st.selectbox(
        "Licence Status",
        [
            "All",
            "Valid",
            "Expiring Soon",
            "Expired"
        ]
    )

    filtered = records.copy()

    if search:

        search = search.lower()

        filtered = [
            item for item in filtered
            if search in item["Driver Name"].lower()
            or search in item["Employee Code"].lower()
            or search in item["Licence Number"].lower()
        ]

    if availability_filter != "All":

        filtered = [
            item for item in filtered
            if item["Availability"] == availability_filter
        ]

    if licence_filter != "All":

        filtered = [
            item for item in filtered
            if item["Licence Status"] == licence_filter
        ]

    st.caption(
        f"Showing {len(filtered)} of {len(records)} drivers"
    )

    if filtered:

        df = pd.DataFrame(filtered)

        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )

        csv = df.to_csv(index=False).encode("utf-8")

        st.download_button(
            "Download Driver Directory CSV",
            data=csv,
            file_name="omnix_driver_directory.csv",
            mime="text/csv"
        )

    else:

        st.warning("No matching drivers found.")


# ============================================================
# DRIVER DETAILS
# ============================================================

def render_driver_details(records):

    st.subheader("Driver Details")

    if not records:

        st.info("No drivers registered.")

        return

    driver_options = {
        f"{item['Driver Name']} | {item['Employee Code']}": item["Driver ID"]
        for item in records
    }

    selected = st.selectbox(
        "Select Driver",
        list(driver_options.keys())
    )

    driver_id = driver_options[selected]

    db = SessionLocal()

    try:

        driver = get_driver_by_id(db, driver_id)

        if not driver:
            st.error("Driver not found.")
            return

        employee = (
            db.query(Employee)
            .filter(Employee.id == driver.employee_id)
            .first()
        )

        if not employee:
            st.error("Linked employee record not found.")
            return

        st.divider()

        st.markdown("### Employee Information")

        col1, col2 = st.columns(2)

        col1.write("**Employee ID:**")
        col1.write(employee.id)

        col2.write("**Employee Code:**")
        col2.write(employee.employee_code)

        col1.write("**Full Name:**")
        col1.write(employee.full_name)

        col2.write("**Role:**")
        col2.write(employee.role)

        col1.write("**Email:**")
        col1.write(employee.email or "-")

        col2.write("**Phone:**")
        col2.write(employee.phone or "-")

        st.divider()

        st.markdown("### Driving Information")

        col3, col4 = st.columns(2)

        col3.write("**Driver ID:**")
        col3.write(driver.id)

        col4.write("**Licence Number:**")
        col4.write(driver.license_number)

        col3.write("**Licence Category:**")
        col3.write(driver.license_category)

        col4.write("**Experience:**")
        col4.write(f"{driver.experience_years} years")

        col3.write("**Maximum Daily Hours:**")
        col3.write(driver.maximum_daily_hours)

        col4.write("**Availability:**")
        col4.write(driver.status)

        expiry = driver.license_expiry.date()

        col3.write("**Licence Expiry:**")
        col3.write(str(expiry))

        days_remaining = (
            expiry - datetime.now(timezone.utc).date()
        ).days

        col4.write("**Days Remaining:**")
        col4.write(days_remaining)

        if days_remaining < 0:

            st.error("This driver's licence has expired.")

        elif days_remaining <= 30:

            st.warning("This driver's licence expires soon.")

        else:

            st.success("Driving licence is valid.")

    finally:
        db.close()


# ============================================================
# MANAGE DRIVER
# ============================================================

def render_manage_drivers(records):

    st.subheader("Manage Driver Information")

    if not records:

        st.info("No drivers available to manage.")

        return

    driver_options = {
        f"{item['Driver Name']} | {item['Employee Code']}": item["Driver ID"]
        for item in records
    }

    selected = st.selectbox(
        "Select Driver to Manage",
        list(driver_options.keys()),
        key="manage_driver_select"
    )

    driver_id = driver_options[selected]

    db = SessionLocal()

    try:

        driver = get_driver_by_id(db, driver_id)

        if not driver:
            st.error("Driver not found.")
            return

        st.markdown("### Update Driver Credentials")

        with st.form("update_driver_form"):

            license_number = st.text_input(
                "Licence Number",
                value=driver.license_number
            )

            license_category = st.text_input(
                "Licence Category",
                value=driver.license_category
            )

            experience = st.number_input(
                "Experience (Years)",
                min_value=0.1,
                max_value=60.0,
                value=float(driver.experience_years),
                step=0.5
            )

            daily_hours = st.number_input(
                "Maximum Daily Hours",
                min_value=0.5,
                max_value=24.0,
                value=float(driver.maximum_daily_hours),
                step=0.5
            )

            expiry = st.date_input(
                "Licence Expiry",
                value=driver.license_expiry.date()
            )

            update_submitted = st.form_submit_button(
                "Update Driver Information"
            )

            if update_submitted:

                try:

                    expiry_datetime = datetime.combine(
                        expiry,
                        time.max,
                        tzinfo=timezone.utc
                    )

                    update_driver(
                        db=db,
                        driver_id=driver.id,
                        license_number=license_number,
                        license_category=license_category,
                        experience_years=experience,
                        maximum_daily_hours=daily_hours,
                        license_expiry=expiry_datetime
                    )

                    st.success("Driver information updated.")

                    st.rerun()

                except Exception as error:

                    st.error(str(error))

        st.divider()

        st.markdown("### Driver Availability")

        st.write(
            f"Current Status: **{driver.status}**"
        )

        if driver.status == "assigned":

            st.warning(
                "This driver is assigned to an active operation. "
                "Availability cannot be changed manually."
            )

        else:

            new_status = st.selectbox(
                "New Availability",
                [
                    "available",
                    "unavailable"
                ],
                index=(
                    0 if driver.status == "available" else 1
                )
            )

            if st.button(
                "Update Availability",
                use_container_width=True
            ):

                try:

                    update_driver_status(
                        db,
                        driver.id,
                        new_status
                    )

                    st.success(
                        "Driver availability updated successfully."
                    )

                    st.rerun()

                except Exception as error:

                    st.error(str(error))

    finally:
        db.close()


# ============================================================
# MAIN DRIVER MANAGEMENT PAGE
# ============================================================

def render_driver_management_page(employee_id=None):

    st.title("🚚 Driver Management")

    st.caption(
        "OMNIX | Driver registration, licence monitoring "
        "and workforce availability"
    )

    if st.button("Refresh Driver Data"):
        st.rerun()

    records = load_driver_data()

    tabs = st.tabs([
        "Overview",
        "Register Driver",
        "Driver Directory",
        "Driver Details",
        "Manage Drivers"
    ])

    with tabs[0]:
        render_driver_overview(records)

    with tabs[1]:
        render_register_driver()

    with tabs[2]:
        render_driver_directory(records)

    with tabs[3]:
        render_driver_details(records)

    with tabs[4]:
        render_manage_drivers(records)