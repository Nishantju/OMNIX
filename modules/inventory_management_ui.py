import streamlit as st
import pandas as pd

from sqlalchemy import desc

from database.connection import SessionLocal

from database.models import (
    Product,
    Warehouse,
    Inventory,
    InventoryMovement
)

from database.operations import (
    get_products,
    get_warehouses,
    get_inventory,
    get_low_stock_inventory,
    get_total_available_stock,
    calculate_replenishment_quantity,
    adjust_inventory
)


# ============================================================
# DATA RETRIEVAL
# ============================================================

def load_inventory_data():

    db = SessionLocal()

    try:

        products = get_products(db)
        warehouses = get_warehouses(db)
        inventory_records = get_inventory(db)
        low_stock_records = get_low_stock_inventory(db)

        inventory_data = []

        for item in inventory_records:

            inventory_data.append({
                "Product": item.product.name,
                "SKU": item.product.sku,
                "Warehouse": item.warehouse.name,
                "Available": item.quantity_available or 0,
                "Reserved": item.quantity_reserved or 0,
                "Damaged": item.quantity_damaged or 0,
                "Total": (
                    (item.quantity_available or 0)
                    + (item.quantity_reserved or 0)
                    + (item.quantity_damaged or 0)
                )
            })

        movement_records = (
            db.query(
                InventoryMovement,
                Product.name,
                Product.sku,
                Warehouse.name
            )
            .join(Product, InventoryMovement.product_id == Product.id)
            .join(Warehouse, InventoryMovement.warehouse_id == Warehouse.id)
            .order_by(desc(InventoryMovement.created_at))
            .limit(300)
            .all()
        )

        movement_data = []

        for movement, product_name, sku, warehouse_name in movement_records:

            movement_data.append({
                "Date": movement.created_at,
                "Product": product_name,
                "SKU": sku,
                "Warehouse": warehouse_name,
                "Movement": movement.movement_type,
                "Quantity": movement.quantity,
                "Remarks": movement.remarks
            })

        low_stock_data = []

        for item in low_stock_records:

            low_stock_data.append({
                "Product": item.product.name,
                "SKU": item.product.sku,
                "Warehouse": item.warehouse.name,
                "Available Stock": item.quantity_available,
                "Minimum Stock": item.product.minimum_stock_level,
                "Suggested Replenishment": calculate_replenishment_quantity(
                    current_stock=item.quantity_available,
                    minimum_stock=item.product.minimum_stock_level
                )
            })

        total_available = sum(
            item["Available"] for item in inventory_data
        )

        total_reserved = sum(
            item["Reserved"] for item in inventory_data
        )

        total_damaged = sum(
            item["Damaged"] for item in inventory_data
        )

        return {
            "products": [
                {
                    "id": p.id,
                    "name": p.name,
                    "sku": p.sku,
                    "status": p.status
                }
                for p in products
            ],
            "warehouses": [
                {
                    "id": w.id,
                    "name": w.name,
                    "status": w.status
                }
                for w in warehouses
            ],
            "inventory": inventory_data,
            "low_stock": low_stock_data,
            "movements": movement_data,
            "total_available": total_available,
            "total_reserved": total_reserved,
            "total_damaged": total_damaged
        }

    finally:

        db.close()


# ============================================================
# STOCK ADJUSTMENT
# ============================================================

def submit_stock_adjustment(
    product_id,
    warehouse_id,
    quantity,
    movement_type,
    remarks
):

    db = SessionLocal()

    try:

        if quantity <= 0:
            raise ValueError("Quantity must be greater than zero.")

        if movement_type == "Stock In":
            quantity_change = quantity
            database_movement_type = "stock_in"

        elif movement_type == "Stock Out":
            quantity_change = -quantity
            database_movement_type = "stock_out"

        else:
            raise ValueError("Invalid stock movement type.")

        inventory = adjust_inventory(
            db=db,
            product_id=product_id,
            warehouse_id=warehouse_id,
            quantity_change=quantity_change,
            movement_type=database_movement_type,
            remarks=remarks.strip() or None
        )

        return inventory

    finally:

        db.close()


# ============================================================
# MAIN INVENTORY MANAGEMENT PAGE
# ============================================================

def render_inventory_management(employee_id):

    st.title("📦 Inventory Management")

    st.caption(
        "Monitor warehouse stock, manage inventory movements "
        "and identify replenishment requirements."
    )

    st.divider()

    # --------------------------------------------------------
    # LOAD DATA
    # --------------------------------------------------------

    if st.button("🔄 Refresh Inventory", key="inventory_refresh"):

        st.rerun()

    try:

        data = load_inventory_data()

    except Exception as error:

        st.error(f"Unable to load inventory data: {error}")
        return

    products = data["products"]
    warehouses = data["warehouses"]

    inventory_df = pd.DataFrame(data["inventory"])
    low_stock_df = pd.DataFrame(data["low_stock"])
    movement_df = pd.DataFrame(data["movements"])

    # --------------------------------------------------------
    # INVENTORY OVERVIEW
    # --------------------------------------------------------

    st.subheader("Inventory Overview")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total Products",
        len(products)
    )

    col2.metric(
        "Available Stock",
        f"{data['total_available']:,.2f}"
    )

    col3.metric(
        "Reserved Stock",
        f"{data['total_reserved']:,.2f}"
    )

    col4.metric(
        "Low Stock Records",
        len(low_stock_df)
    )

    col5, col6 = st.columns(2)

    col5.metric(
        "Active Warehouses",
        sum(
            1 for w in warehouses
            if str(w["status"]).lower() == "active"
        )
    )

    col6.metric(
        "Damaged Stock",
        f"{data['total_damaged']:,.2f}"
    )

    st.divider()

    # --------------------------------------------------------
    # INVENTORY TABS
    # --------------------------------------------------------

    overview_tab, explorer_tab, adjustment_tab, alerts_tab, history_tab, transfer_tab = (
        st.tabs([
            "📊 Overview",
            "🔎 Stock Explorer",
            "➕ Stock Adjustment",
            "⚠️ Low Stock",
            "📜 Movement History",
            "🚚 Inventory Transfers"
        ])
    )

    # ========================================================
    # TAB 1: OVERVIEW
    # ========================================================

    with overview_tab:

        st.subheader("Warehouse Inventory Summary")

        if inventory_df.empty:

            st.info("No inventory records are available.")

        else:

            warehouse_summary = (
                inventory_df
                .groupby("Warehouse", as_index=False)
                .agg({
                    "Available": "sum",
                    "Reserved": "sum",
                    "Damaged": "sum",
                    "Total": "sum"
                })
            )

            st.dataframe(
                warehouse_summary,
                use_container_width=True,
                hide_index=True
            )

            st.subheader("Product-wise Inventory")

            product_summary = (
                inventory_df
                .groupby(["Product", "SKU"], as_index=False)
                .agg({
                    "Available": "sum",
                    "Reserved": "sum",
                    "Damaged": "sum",
                    "Total": "sum"
                })
            )

            st.dataframe(
                product_summary,
                use_container_width=True,
                hide_index=True
            )

    # ========================================================
    # TAB 2: STOCK EXPLORER
    # ========================================================

    with explorer_tab:

        st.subheader("Explore Warehouse Stock")

        if inventory_df.empty:

            st.info("No inventory records available.")

        else:

            selected_warehouse = st.selectbox(
                "Select Warehouse",
                ["All Warehouses"] + [
                    w["name"] for w in warehouses
                ],
                key="inventory_explorer_warehouse"
            )

            filtered_inventory = inventory_df.copy()

            if selected_warehouse != "All Warehouses":

                filtered_inventory = filtered_inventory[
                    filtered_inventory["Warehouse"] == selected_warehouse
                ]

            search = st.text_input(
                "Search Product or SKU",
                key="inventory_product_search"
            )

            if search:

                filtered_inventory = filtered_inventory[
                    filtered_inventory["Product"].str.contains(
                        search,
                        case=False,
                        na=False
                    )
                    |
                    filtered_inventory["SKU"].str.contains(
                        search,
                        case=False,
                        na=False
                    )
                ]

            st.dataframe(
                filtered_inventory,
                use_container_width=True,
                hide_index=True
            )

    # ========================================================
    # TAB 3: STOCK ADJUSTMENT
    # ========================================================

    with adjustment_tab:

        st.subheader("Record Stock Movement")

        st.warning(
            "Stock adjustments immediately update available inventory "
            "and create an inventory movement record."
        )

        if not products or not warehouses:

            st.info("Products and warehouses are required.")

        else:

            product_options = {
                f"{p['name']} ({p['sku']})": p["id"]
                for p in products
            }

            warehouse_options = {
                w["name"]: w["id"]
                for w in warehouses
                if str(w["status"]).lower() == "active"
            }

            form_version = st.session_state.get(
                "inventory_adjustment_form_version", 0
            )

            success_message = st.session_state.pop(
                "inventory_adjustment_success", None
            )

            if success_message:
                st.success(success_message)

            if not warehouse_options:
                st.info("No active warehouses are available.")

            else:

                with st.form(
                    f"inventory_adjustment_form_{form_version}"
                ):

                    selected_product = st.selectbox(
                        "Product",
                        list(product_options.keys()),
                        key=f"adjustment_product_{form_version}"
                    )

                    selected_warehouse = st.selectbox(
                        "Warehouse",
                        list(warehouse_options.keys()),
                        key=f"adjustment_warehouse_{form_version}"
                    )

                    movement_type = st.selectbox(
                        "Movement Type",
                        ["Stock In", "Stock Out"],
                        key=f"adjustment_type_{form_version}"
                    )

                    quantity = st.number_input(
                        "Quantity",
                        min_value=0.01,
                        value=1.0,
                        step=1.0,
                        key=f"adjustment_quantity_{form_version}"
                    )

                    remarks = st.text_area(
                        "Remarks",
                        placeholder="Enter reason for stock adjustment",
                        key=f"adjustment_remarks_{form_version}"
                    )

                    submitted = st.form_submit_button(
                        "Submit Stock Adjustment",
                        use_container_width=True
                    )

                    if submitted:

                        try:

                            submit_stock_adjustment(
                                product_id=product_options[selected_product],
                                warehouse_id=warehouse_options[selected_warehouse],
                                quantity=quantity,
                                movement_type=movement_type,
                                remarks=remarks
                            )

                            st.session_state[
                                "inventory_adjustment_success"
                            ] = f"{movement_type} recorded successfully."

                            st.session_state[
                                "inventory_adjustment_form_version"
                            ] = form_version + 1

                            st.rerun()

                        except Exception as error:

                            st.error(
                                f"Stock adjustment failed: {error}"
                            )


    # ========================================================
    # TAB 4: LOW STOCK MONITORING
    # ========================================================

    with alerts_tab:

        st.subheader("Low Stock Monitoring")

        st.caption(
            "Products whose available quantity is below their "
            "configured minimum stock level."
        )

        if low_stock_df.empty:

            st.success("No low-stock conditions detected.")

        else:

            st.error(
                f"{len(low_stock_df)} low-stock inventory records detected."
            )

            st.dataframe(
                low_stock_df,
                use_container_width=True,
                hide_index=True
            )

    # ========================================================
    # TAB 5: MOVEMENT HISTORY
    # ========================================================

    with history_tab:

        st.subheader("Inventory Movement History")

        st.caption(
            "Showing the latest 300 inventory movements."
        )

        if movement_df.empty:

            st.info("No inventory movements recorded yet.")

        else:

            st.dataframe(
                movement_df,
                use_container_width=True,
                hide_index=True
            )

            csv_data = movement_df.to_csv(
                index=False
            ).encode("utf-8")

            st.download_button(
                "⬇️ Download Movement History",
                data=csv_data,
                file_name="omnix_inventory_movements.csv",
                mime="text/csv"
            )

        # ========================================================
    # TAB 6: INVENTORY TRANSFERS
    # ========================================================

    with transfer_tab:

        from modules.inventory_transfer_ui import (
            render_inventory_transfers
        )

        render_inventory_transfers(
            employee_id=employee_id
        )

    st.divider()

    st.caption(
        "OMNIX Inventory Management | Database-connected module"
    )