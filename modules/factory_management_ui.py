import streamlit as st
import pandas as pd

from database.connection import SessionLocal

from database.models import Factory, Warehouse

from database.operations import (
    create_factory,
    get_factories,
    get_factory_by_id,
    update_factory,
    set_factory_status
)


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def load_factory_data():

    db = SessionLocal()

    try:

        factories = get_factories(db)

        total_factories = len(factories)

        active_factories = sum(
            1 for factory in factories
            if factory.status == "active"
        )

        inactive_factories = sum(
            1 for factory in factories
            if factory.status != "active"
        )

        total_capacity = sum(
            float(factory.production_capacity or 0)
            for factory in factories
        )

        total_warehouses = db.query(Warehouse).count()

        factory_data = []

        for factory in factories:

            factory_data.append({

                "Factory Code": factory.factory_code,
                "Factory Name": factory.name,
                "City": factory.city or "-",
                "State": factory.state or "-",
                "Country": factory.country or "-",
                "Production Capacity": factory.production_capacity or 0,
                "Status": factory.status

            })

        return {

            "total_factories": total_factories,
            "active_factories": active_factories,
            "inactive_factories": inactive_factories,
            "total_capacity": total_capacity,
            "total_warehouses": total_warehouses,
            "factory_data": factory_data

        }

    finally:

        db.close()


def get_factory_options():

    db = SessionLocal()

    try:

        factories = db.query(Factory).order_by(
            Factory.name
        ).all()

        return {

            f"{factory.name} ({factory.factory_code})": factory.id

            for factory in factories

        }

    finally:

        db.close()


# ============================================================
# FACTORY OVERVIEW
# ============================================================

def render_factory_overview():

    st.subheader("Factory Operations Overview")

    data = load_factory_data()

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total Factories",
        data["total_factories"]
    )

    col2.metric(
        "Active Factories",
        data["active_factories"]
    )

    col3.metric(
        "Inactive Factories",
        data["inactive_factories"]
    )

    col4.metric(
        "Production Capacity",
        f'{data["total_capacity"]:,.0f}'
    )

    st.divider()

    col1, col2 = st.columns(2)

    col1.metric(
        "Associated Warehouses",
        data["total_warehouses"]
    )

    utilization = (
        data["active_factories"] / data["total_factories"] * 100
        if data["total_factories"] else 0
    )

    col2.metric(
        "Active Factory Percentage",
        f"{utilization:.1f}%"
    )

    st.subheader("Factory Status Distribution")

    if data["factory_data"]:

        status_data = pd.DataFrame({

            "Status": ["Active", "Inactive"],

            "Factories": [
                data["active_factories"],
                data["inactive_factories"]
            ]

        })

        st.bar_chart(
            status_data.set_index("Status")
        )

    else:

        st.info("No factory records are available.")

    st.subheader("Registered Factories")

    if data["factory_data"]:

        st.dataframe(
            pd.DataFrame(data["factory_data"]),
            use_container_width=True,
            hide_index=True
        )


# ============================================================
# REGISTER FACTORY
# ============================================================

def render_factory_registration():

    st.subheader("Register New Factory")

    st.caption(
        "Add a manufacturing facility to the OMNIX supply chain."
    )

    with st.form("factory_registration_form"):

        col1, col2 = st.columns(2)

        with col1:

            factory_code = st.text_input(
                "Factory Code *",
                placeholder="FAC002"
            )

            factory_name = st.text_input(
                "Factory Name *"
            )

            city = st.text_input("City")

            state = st.text_input("State")

        with col2:

            country = st.text_input(
                "Country",
                value="India"
            )

            production_capacity = st.number_input(
                "Production Capacity *",
                min_value=0.0,
                value=1000.0,
                step=100.0
            )

            latitude = st.number_input(
                "Latitude",
                min_value=-90.0,
                max_value=90.0,
                value=0.0,
                format="%.6f"
            )

            longitude = st.number_input(
                "Longitude",
                min_value=-180.0,
                max_value=180.0,
                value=0.0,
                format="%.6f"
            )

        location = st.text_area(
            "Full Factory Address"
        )

        submitted = st.form_submit_button(
            "Register Factory",
            use_container_width=True
        )

        if submitted:

            if not factory_code.strip():

                st.error("Factory code is required.")

            elif not factory_name.strip():

                st.error("Factory name is required.")

            elif production_capacity <= 0:

                st.error(
                    "Production capacity must be greater than zero."
                )

            else:

                factory_data = {

                    "factory_code": factory_code.strip().upper(),

                    "name": factory_name.strip(),

                    "location": location.strip() or None,

                    "city": city.strip() or None,

                    "state": state.strip() or None,

                    "country": country.strip() or None,

                    "latitude": latitude,

                    "longitude": longitude,

                    "production_capacity": production_capacity,

                    "status": "active"

                }

                db = SessionLocal()

                try:

                    factory = create_factory(
                        db,
                        factory_data
                    )

                    st.success(
                        f"Factory registered successfully: "
                        f"{factory.name}"
                    )

                    st.write(
                        f"Factory ID: {factory.id}"
                    )

                    st.write(
                        f"Factory Code: {factory.factory_code}"
                    )

                    st.info(
                        "The new factory is now available "
                        "in the Factory Directory."
                    )

                except Exception as error:

                    st.error(
                        f"Factory registration failed: {error}"
                    )

                finally:

                    db.close()


# ============================================================
# FACTORY DIRECTORY
# ============================================================

def render_factory_directory():

    st.subheader("Factory Directory")

    db = SessionLocal()

    try:

        factories = db.query(Factory).order_by(
            Factory.name
        ).all()

        if not factories:

            st.info("No factories have been registered.")

            return

        search = st.text_input(
            "Search Factory",
            placeholder="Search by name, code or city..."
        )

        status_filter = st.selectbox(
            "Filter by Status",
            ["All", "active", "inactive"]
        )

        filtered_factories = []

        for factory in factories:

            search_text = (
                f"{factory.name} "
                f"{factory.factory_code} "
                f"{factory.city or ''}"
            ).lower()

            if search.lower() not in search_text:
                continue

            if (
                status_filter != "All"
                and factory.status != status_filter
            ):
                continue

            filtered_factories.append(factory)

        rows = []

        for factory in filtered_factories:

            rows.append({

                "ID": factory.id,

                "Factory Code": factory.factory_code,

                "Factory Name": factory.name,

                "Location": factory.location or "-",

                "City": factory.city or "-",

                "State": factory.state or "-",

                "Production Capacity": (
                    factory.production_capacity or 0
                ),

                "Status": factory.status

            })

        st.metric(
            "Matching Factories",
            len(rows)
        )

        if rows:

            st.dataframe(
                pd.DataFrame(rows),
                use_container_width=True,
                hide_index=True
            )

        else:

            st.warning("No matching factories found.")

    finally:

        db.close()


# ============================================================
# FACTORY DETAILS
# ============================================================

def render_factory_details():

    st.subheader("Factory Details")

    options = get_factory_options()

    if not options:

        st.info("No factory records available.")

        return

    selected_factory = st.selectbox(
        "Select Factory",
        list(options.keys()),
        key="factory_details_selection"
    )

    factory_id = options[selected_factory]

    db = SessionLocal()

    try:

        factory = get_factory_by_id(
            db,
            factory_id
        )

        if not factory:

            st.error("Factory not found.")

            return

        col1, col2 = st.columns(2)

        with col1:

            st.markdown("### Factory Information")

            st.write("**Factory ID:**", factory.id)

            st.write("**Factory Code:**", factory.factory_code)

            st.write("**Name:**", factory.name)

            st.write("**Location:**", factory.location or "-")

            st.write("**City:**", factory.city or "-")

            st.write("**State:**", factory.state or "-")

            st.write("**Country:**", factory.country or "-")

        with col2:

            st.markdown("### Operational Information")

            st.metric(
                "Production Capacity",
                f"{float(factory.production_capacity or 0):,.2f}"
            )

            st.write("**Status:**", factory.status)

            st.write("**Latitude:**", factory.latitude)

            st.write("**Longitude:**", factory.longitude)

            st.write("**Created At:**", factory.created_at)

        st.divider()

        st.markdown("### Associated Warehouses")

        warehouses = db.query(Warehouse).filter(
            Warehouse.factory_id == factory.id
        ).all()

        if warehouses:

            warehouse_rows = []

            for warehouse in warehouses:

                warehouse_rows.append({

                    "Warehouse Code": warehouse.warehouse_code,

                    "Warehouse Name": warehouse.name,

                    "City": warehouse.city or "-",

                    "Storage Capacity": (
                        warehouse.storage_capacity or 0
                    ),

                    "Status": warehouse.status

                })

            st.dataframe(
                pd.DataFrame(warehouse_rows),
                use_container_width=True,
                hide_index=True
            )

        else:

            st.info(
                "No warehouses are currently associated "
                "with this factory."
            )

    finally:

        db.close()


# ============================================================
# MANAGE FACTORIES
# ============================================================

def render_factory_management():

    st.subheader("Manage Factories")

    options = get_factory_options()

    if not options:

        st.info("No factory records available.")

        return

    selected_factory = st.selectbox(
        "Select Factory to Manage",
        list(options.keys()),
        key="factory_management_selection"
    )

    factory_id = options[selected_factory]

    db = SessionLocal()

    try:

        factory = get_factory_by_id(
            db,
            factory_id
        )

        if not factory:

            st.error("Factory not found.")

            return

        st.write(
            f"Current Status: **{factory.status.upper()}**"
        )

        st.markdown("### Update Factory Information")

        with st.form("update_factory_form"):

            col1, col2 = st.columns(2)

            with col1:

                code = st.text_input(
                    "Factory Code",
                    value=factory.factory_code
                )

                name = st.text_input(
                    "Factory Name",
                    value=factory.name
                )

                city = st.text_input(
                    "City",
                    value=factory.city or ""
                )

                state = st.text_input(
                    "State",
                    value=factory.state or ""
                )

            with col2:

                country = st.text_input(
                    "Country",
                    value=factory.country or ""
                )

                capacity = st.number_input(
                    "Production Capacity",
                    min_value=0.0,
                    value=float(factory.production_capacity or 0),
                    step=100.0
                )

                latitude = st.number_input(
                    "Latitude",
                    min_value=-90.0,
                    max_value=90.0,
                    value=float(factory.latitude or 0),
                    format="%.6f"
                )

                longitude = st.number_input(
                    "Longitude",
                    min_value=-180.0,
                    max_value=180.0,
                    value=float(factory.longitude or 0),
                    format="%.6f"
                )

            location = st.text_area(
                "Full Address",
                value=factory.location or ""
            )

            submitted = st.form_submit_button(
                "Save Factory Changes",
                use_container_width=True
            )

            if submitted:

                if not code.strip() or not name.strip():

                    st.error(
                        "Factory code and name are required."
                    )

                elif capacity <= 0:

                    st.error(
                        "Production capacity must be greater than zero."
                    )

                else:

                    try:

                        update_factory(
                            db,
                            factory_id,
                            {

                                "factory_code": code.strip().upper(),

                                "name": name.strip(),

                                "location": location.strip() or None,

                                "city": city.strip() or None,

                                "state": state.strip() or None,

                                "country": country.strip() or None,

                                "latitude": latitude,

                                "longitude": longitude,

                                "production_capacity": capacity

                            }
                        )

                        st.success(
                            "Factory information updated successfully."
                        )

                        st.rerun()

                    except Exception as error:

                        st.error(
                            f"Factory update failed: {error}"
                        )

        st.divider()

        st.markdown("### Factory Operational Status")

        if factory.status == "active":

            st.warning(
                "Deactivating this factory will change its "
                "operational status. It will not delete the factory "
                "or its associated warehouses."
            )

            if st.button(
                "Deactivate Factory",
                use_container_width=True
            ):

                try:

                    set_factory_status(
                        db,
                        factory_id,
                        "inactive"
                    )

                    st.success(
                        "Factory deactivated successfully."
                    )

                    st.rerun()

                except Exception as error:

                    st.error(str(error))

        else:

            if st.button(
                "Activate Factory",
                use_container_width=True
            ):

                try:

                    set_factory_status(
                        db,
                        factory_id,
                        "active"
                    )

                    st.success(
                        "Factory activated successfully."
                    )

                    st.rerun()

                except Exception as error:

                    st.error(str(error))

    finally:

        db.close()


# ============================================================
# MAIN FACTORY MANAGEMENT PAGE
# ============================================================

def render_factory_management_page():

    st.title("🏭 Factories Management")

    st.caption(
        "Manage manufacturing facilities, production capacity "
        "and factory-to-warehouse relationships."
    )

    tab1, tab2, tab3, tab4, tab5 = st.tabs([

        "Overview",

        "Register Factory",

        "Factory Directory",

        "Factory Details",

        "Manage Factories"

    ])

    with tab1:

        render_factory_overview()

    with tab2:

        render_factory_registration()

    with tab3:

        render_factory_directory()

    with tab4:

        render_factory_details()

    with tab5:

        render_factory_management()