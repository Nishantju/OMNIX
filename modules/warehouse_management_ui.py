import streamlit as st
import pandas as pd

from database.connection import SessionLocal

from database.models import (
    Warehouse,
    Factory,
    Inventory,
    Product
)

from database.operations import (
    create_warehouse,
    get_warehouses,
    get_warehouse_by_id,
    update_warehouse,
    set_warehouse_status
)


# ============================================================
# LOAD WAREHOUSE DATA
# ============================================================

def load_warehouse_data():

    db = SessionLocal()

    try:

        warehouses = get_warehouses(db)

        factories = db.query(Factory).all()

        total_warehouses = len(warehouses)

        active_warehouses = sum(
            1 for warehouse in warehouses
            if warehouse.status == "active"
        )

        inactive_warehouses = (
            total_warehouses - active_warehouses
        )

        total_capacity = sum(
            warehouse.storage_capacity or 0
            for warehouse in warehouses
        )

        inventory_rows = db.query(Inventory).all()

        total_available = sum(
            inventory.quantity_available or 0
            for inventory in inventory_rows
        )

        total_reserved = sum(
            inventory.quantity_reserved or 0
            for inventory in inventory_rows
        )

        warehouse_data = []

        for warehouse in warehouses:

            factory_name = (
                warehouse.factory.name
                if warehouse.factory
                else "Unassigned"
            )

            warehouse_inventory = [
                item for item in inventory_rows
                if item.warehouse_id == warehouse.id
            ]

            available_stock = sum(
                item.quantity_available or 0
                for item in warehouse_inventory
            )

            reserved_stock = sum(
                item.quantity_reserved or 0
                for item in warehouse_inventory
            )

            warehouse_data.append({

                "ID": warehouse.id,
                "Warehouse Code": warehouse.warehouse_code,
                "Warehouse Name": warehouse.name,
                "Factory": factory_name,
                "City": warehouse.city or "",
                "State": warehouse.state or "",
                "Country": warehouse.country or "",
                "Storage Capacity": warehouse.storage_capacity or 0,
                "Available Stock": available_stock,
                "Reserved Stock": reserved_stock,
                "Status": warehouse.status

            })

        return {

            "warehouses": warehouses,
            "factories": factories,

            "warehouse_data": warehouse_data,

            "total_warehouses": total_warehouses,
            "active_warehouses": active_warehouses,
            "inactive_warehouses": inactive_warehouses,

            "total_capacity": total_capacity,

            "total_available": total_available,
            "total_reserved": total_reserved

        }

    finally:

        db.close()


# ============================================================
# WAREHOUSE OPTIONS
# ============================================================

def get_warehouse_options(warehouses):

    return {

        f"{warehouse.warehouse_code} - {warehouse.name}":
        warehouse.id

        for warehouse in warehouses

    }


# ============================================================
# WAREHOUSE OVERVIEW
# ============================================================

def render_warehouse_overview(data):

    st.subheader("Warehouse Network Overview")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total Warehouses",
        data["total_warehouses"]
    )

    col2.metric(
        "Active Warehouses",
        data["active_warehouses"]
    )

    col3.metric(
        "Inactive Warehouses",
        data["inactive_warehouses"]
    )

    col4.metric(
        "Total Storage Capacity",
        f'{data["total_capacity"]:,.2f}'
    )

    st.divider()

    col1, col2 = st.columns(2)

    col1.metric(
        "Available Inventory",
        f'{data["total_available"]:,.2f}'
    )

    col2.metric(
        "Reserved Inventory",
        f'{data["total_reserved"]:,.2f}'
    )

    st.divider()

    if data["warehouse_data"]:

        df = pd.DataFrame(data["warehouse_data"])

        st.markdown("### Warehouse Network")

        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )

        st.markdown("### Warehouse Status Distribution")

        status_counts = df["Status"].value_counts()

        st.bar_chart(status_counts)

        st.markdown("### Storage Capacity by Warehouse")

        capacity_chart = df.set_index(
            "Warehouse Name"
        )[["Storage Capacity"]]

        st.bar_chart(capacity_chart)

    else:

        st.info("No warehouses have been registered yet.")


# ============================================================
# REGISTER WAREHOUSE
# ============================================================

def render_warehouse_registration(data):

    st.subheader("Register New Warehouse")

    factories = data["factories"]

    factory_options = {
        "Unassigned": None
    }

    for factory in factories:

        if factory.status == "active":

            factory_options[
                f"{factory.factory_code} - {factory.name}"
            ] = factory.id

    with st.form("warehouse_registration_form"):

        col1, col2 = st.columns(2)

        with col1:

            warehouse_code = st.text_input(
                "Warehouse Code *"
            )

            warehouse_name = st.text_input(
                "Warehouse Name *"
            )

            factory_label = st.selectbox(
                "Associated Factory",
                list(factory_options.keys())
            )

            city = st.text_input("City")

            state = st.text_input("State")

        with col2:

            country = st.text_input(
                "Country",
                value="India"
            )

            storage_capacity = st.number_input(
                "Storage Capacity",
                min_value=0.0,
                value=1000.0,
                step=100.0
            )

            latitude = st.number_input(
                "Latitude",
                min_value=-90.0,
                max_value=90.0,
                value=0.0
            )

            longitude = st.number_input(
                "Longitude",
                min_value=-180.0,
                max_value=180.0,
                value=0.0
            )

        location = st.text_area(
            "Full Address"
        )

        submitted = st.form_submit_button(
            "Register Warehouse",
            use_container_width=True
        )

        if submitted:

            if not warehouse_code.strip():

                st.error("Warehouse code is required.")

            elif not warehouse_name.strip():

                st.error("Warehouse name is required.")

            elif storage_capacity <= 0:

                st.error("Storage capacity must be greater than zero.")

            else:

                db = SessionLocal()

                try:

                    existing = db.query(Warehouse).filter(
                        Warehouse.warehouse_code ==
                        warehouse_code.strip()
                    ).first()

                    if existing:

                        st.error(
                            "This warehouse code already exists."
                        )

                    else:

                        warehouse_data = {

                            "warehouse_code":
                                warehouse_code.strip(),

                            "name":
                                warehouse_name.strip(),

                            "factory_id":
                                factory_options[factory_label],

                            "location":
                                location.strip(),

                            "city":
                                city.strip(),

                            "state":
                                state.strip(),

                            "country":
                                country.strip(),

                            "storage_capacity":
                                storage_capacity,

                            "latitude":
                                latitude,

                            "longitude":
                                longitude,

                            "status":
                                "active"

                        }

                        create_warehouse(
                            db,
                            warehouse_data
                        )

                        st.success(
                            "Warehouse registered successfully."
                        )

                        st.rerun()

                except Exception as error:

                    st.error(
                        f"Warehouse registration failed: {error}"
                    )

                finally:

                    db.close()


# ============================================================
# WAREHOUSE DIRECTORY
# ============================================================

def render_warehouse_directory(data):

    st.subheader("Warehouse Directory")

    warehouse_data = data["warehouse_data"]

    if not warehouse_data:

        st.info("No warehouses available.")

        return

    df = pd.DataFrame(warehouse_data)

    col1, col2 = st.columns(2)

    with col1:

        search = st.text_input(
            "Search Warehouse",
            placeholder="Enter code, name or city"
        )

    with col2:

        status_filter = st.selectbox(
            "Filter by Status",
            ["All", "active", "inactive"]
        )

    if search:

        search = search.lower()

        df = df[
            df.apply(
                lambda row: search in " ".join(
                    row.astype(str)
                ).lower(),
                axis=1
            )
        ]

    if status_filter != "All":

        df = df[
            df["Status"] == status_filter
        ]

    st.dataframe(
        df,
        use_container_width=True,
        hide_index=True
    )

    st.caption(
        f"Displaying {len(df)} warehouse records."
    )


# ============================================================
# WAREHOUSE DETAILS
# ============================================================

def render_warehouse_details(data):

    st.subheader("Warehouse Details")

    warehouses = data["warehouses"]

    if not warehouses:

        st.info("No warehouses available.")

        return

    options = get_warehouse_options(warehouses)

    selected_label = st.selectbox(
        "Select Warehouse",
        list(options.keys())
    )

    warehouse_id = options[selected_label]

    db = SessionLocal()

    try:

        warehouse = get_warehouse_by_id(
            db,
            warehouse_id
        )

        if not warehouse:

            st.error("Warehouse not found.")

            return

        col1, col2 = st.columns(2)

        with col1:

            st.markdown("### General Information")

            st.write(
                "**Warehouse Code:**",
                warehouse.warehouse_code
            )

            st.write(
                "**Name:**",
                warehouse.name
            )

            st.write(
                "**Status:**",
                warehouse.status
            )

            st.write(
                "**Factory:**",
                warehouse.factory.name
                if warehouse.factory
                else "Unassigned"
            )

            st.write(
                "**Storage Capacity:**",
                warehouse.storage_capacity
            )

        with col2:

            st.markdown("### Location Information")

            st.write(
                "**Address:**",
                warehouse.location or "Not provided"
            )

            st.write(
                "**City:**",
                warehouse.city or "Not provided"
            )

            st.write(
                "**State:**",
                warehouse.state or "Not provided"
            )

            st.write(
                "**Country:**",
                warehouse.country or "Not provided"
            )

            st.write(
                "**Coordinates:**",
                f"{warehouse.latitude}, {warehouse.longitude}"
                if warehouse.latitude is not None
                and warehouse.longitude is not None
                else "Not provided"
            )

        st.divider()

        st.markdown("### Associated Inventory")

        inventory_items = (
            db.query(Inventory, Product)
            .join(
                Product,
                Inventory.product_id == Product.id
            )
            .filter(
                Inventory.warehouse_id == warehouse.id
            )
            .all()
        )

        if inventory_items:

            inventory_data = []

            for inventory, product in inventory_items:

                inventory_data.append({

                    "Product": product.name,
                    "SKU": product.sku,
                    "Available": inventory.quantity_available,
                    "Reserved": inventory.quantity_reserved,
                    "Damaged": inventory.quantity_damaged

                })

            st.dataframe(
                pd.DataFrame(inventory_data),
                use_container_width=True,
                hide_index=True
            )

        else:

            st.info(
                "No inventory records found for this warehouse."
            )

    finally:

        db.close()


# ============================================================
# MANAGE WAREHOUSES
# ============================================================

def render_warehouse_management(data):

    st.subheader("Manage Warehouses")

    warehouses = data["warehouses"]

    if not warehouses:

        st.info("No warehouses available.")

        return

    options = get_warehouse_options(warehouses)

    selected_label = st.selectbox(
        "Select Warehouse to Manage",
        list(options.keys()),
        key="manage_warehouse_selection"
    )

    warehouse_id = options[selected_label]

    db = SessionLocal()

    try:

        warehouse = get_warehouse_by_id(
            db,
            warehouse_id
        )

        if not warehouse:

            st.error("Warehouse not found.")

            return

        st.markdown("### Edit Warehouse Information")

        factory_options = {
            "Unassigned": None
        }

        for factory in db.query(Factory).all():

            if factory.status == "active":

                factory_options[
                    f"{factory.factory_code} - {factory.name}"
                ] = factory.id

        current_factory_label = "Unassigned"

        for label, factory_id in factory_options.items():

            if factory_id == warehouse.factory_id:

                current_factory_label = label

                break

        with st.form("edit_warehouse_form"):

            col1, col2 = st.columns(2)

            with col1:

                code = st.text_input(
                    "Warehouse Code",
                    value=warehouse.warehouse_code
                )

                name = st.text_input(
                    "Warehouse Name",
                    value=warehouse.name
                )

                factory_label = st.selectbox(
                    "Associated Factory",
                    list(factory_options.keys()),
                    index=list(factory_options.keys()).index(
                        current_factory_label
                    )
                )

                city = st.text_input(
                    "City",
                    value=warehouse.city or ""
                )

                state = st.text_input(
                    "State",
                    value=warehouse.state or ""
                )

            with col2:

                country = st.text_input(
                    "Country",
                    value=warehouse.country or ""
                )

                capacity = st.number_input(
                    "Storage Capacity",
                    min_value=0.0,
                    value=float(
                        warehouse.storage_capacity or 0
                    )
                )

                latitude = st.number_input(
                    "Latitude",
                    min_value=-90.0,
                    max_value=90.0,
                    value=float(warehouse.latitude or 0)
                )

                longitude = st.number_input(
                    "Longitude",
                    min_value=-180.0,
                    max_value=180.0,
                    value=float(warehouse.longitude or 0)
                )

            location = st.text_area(
                "Full Address",
                value=warehouse.location or ""
            )

            submitted = st.form_submit_button(
                "Save Warehouse Changes",
                use_container_width=True
            )

            if submitted:

                if not code.strip() or not name.strip():

                    st.error(
                        "Warehouse code and name are required."
                    )

                elif capacity <= 0:

                    st.error(
                        "Storage capacity must be greater than zero."
                    )

                else:

                    duplicate = db.query(Warehouse).filter(
                        Warehouse.warehouse_code == code.strip(),
                        Warehouse.id != warehouse.id
                    ).first()

                    if duplicate:

                        st.error(
                            "Another warehouse already uses this code."
                        )

                    else:

                        warehouse_data = {

                            "warehouse_code": code.strip(),

                            "name": name.strip(),

                            "factory_id":
                                factory_options[factory_label],

                            "city": city.strip(),

                            "state": state.strip(),

                            "country": country.strip(),

                            "storage_capacity": capacity,

                            "latitude": latitude,

                            "longitude": longitude,

                            "location": location.strip()

                        }

                        update_warehouse(
                            db,
                            warehouse.id,
                            warehouse_data
                        )

                        st.success(
                            "Warehouse updated successfully."
                        )

                        st.rerun()

        st.divider()

        st.markdown("### Warehouse Status")

        st.write(
            f"Current status: **{warehouse.status}**"
        )

        if warehouse.status == "active":

            if st.button(
                "Deactivate Warehouse",
                type="secondary"
            ):

                set_warehouse_status(
                    db,
                    warehouse.id,
                    "inactive"
                )

                st.success(
                    "Warehouse deactivated successfully."
                )

                st.rerun()

        else:

            if st.button(
                "Activate Warehouse",
                type="primary"
            ):

                set_warehouse_status(
                    db,
                    warehouse.id,
                    "active"
                )

                st.success(
                    "Warehouse activated successfully."
                )

                st.rerun()

    finally:

        db.close()


# ============================================================
# MAIN WAREHOUSE MANAGEMENT PAGE
# ============================================================

def render_warehouse_management_page():

    st.title("🏭 Warehouse Management")

    st.caption(
        "Manage warehouse registration, factory associations, "
        "storage capacity, inventory and operational status."
    )

    data = load_warehouse_data()

    tabs = st.tabs([

        "Overview",
        "Register Warehouse",
        "Warehouse Directory",
        "Warehouse Details",
        "Manage Warehouses"

    ])

    with tabs[0]:

        render_warehouse_overview(data)

    with tabs[1]:

        render_warehouse_registration(data)

    with tabs[2]:

        render_warehouse_directory(data)

    with tabs[3]:

        render_warehouse_details(data)

    with tabs[4]:

        render_warehouse_management(data)