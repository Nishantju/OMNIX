import math

import pandas as pd
import streamlit as st

from database.connection import SessionLocal
from database.models import Product

from database.operations import (
    create_product,
    get_products,
    update_product
)


# ============================================================
# DATA RETRIEVAL
# ============================================================

def load_product_data():

    db = SessionLocal()

    try:

        products = get_products(db)

        records = []

        for product in products:

            records.append({
                "ID": product.id,
                "SKU": product.sku,
                "Product": product.name,
                "Category": product.category or "Not specified",
                "Unit": product.unit or "units",
                "Weight (kg)": product.unit_weight,
                "Volume (m³)": product.unit_volume,
                "Unit Cost": product.unit_cost,
                "Minimum Stock": product.minimum_stock_level,
                "Maximum Stock": product.maximum_stock_level,
                "Shelf Life (days)": product.shelf_life_days,
                "Status": product.status or "active"
            })

        return records

    finally:
        db.close()


# ============================================================
# VALIDATION HELPERS
# ============================================================

def validate_optional_number(value, field_name):

    if value is None:
        return

    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or value < 0
    ):
        raise ValueError(
            f"{field_name} must be a finite, non-negative number."
        )


def optional_number_input(label, key, existing_value=None):

    available = st.checkbox(
        f"Specify {label}",
        value=existing_value is not None,
        key=f"{key}_available"
    )

    if not available:
        return None

    return st.number_input(
        label,
        min_value=0.0,
        value=float(existing_value or 0),
        step=0.1,
        key=f"{key}_value"
    )


# ============================================================
# PRODUCT OVERVIEW
# ============================================================

def render_product_overview(records):

    st.subheader("Product Overview")

    total = len(records)

    complete_weight = sum(
        1 for p in records
        if p["Weight (kg)"] is not None
    )

    complete_volume = sum(
        1 for p in records
        if p["Volume (m³)"] is not None
    )

    complete_both = sum(
        1 for p in records
        if (
            p["Weight (kg)"] is not None
            and p["Volume (m³)"] is not None
        )
    )

    active = sum(
        1 for p in records
        if p["Status"] == "active"
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Total Products", total)
    col2.metric("Active Products", active)
    col3.metric("Weight Specified", complete_weight)
    col4.metric("Volume Specified", complete_volume)

    st.divider()

    st.markdown("### Physical Specification Completeness")

    if total:

        col1, col2 = st.columns(2)

        with col1:

            st.metric(
                "Weight and Volume Available",
                f"{complete_both}/{total}"
            )

            st.progress(complete_both / total)

        with col2:

            missing = total - complete_both

            st.metric(
                "Products Missing Specifications",
                missing
            )

            st.progress(missing / total)

        st.caption(
            "Products missing weight or volume specifications "
            "cannot provide fully calculated shipment dimensions."
        )

    else:

        st.info("No products have been registered yet.")

    st.divider()

    st.markdown("### Products Requiring Attention")

    incomplete = [
        p for p in records
        if (
            p["Weight (kg)"] is None
            or p["Volume (m³)"] is None
        )
    ]

    if incomplete:

        st.dataframe(
            pd.DataFrame(incomplete),
            use_container_width=True,
            hide_index=True
        )

    else:

        st.success(
            "All registered products have weight and volume specifications."
        )


# ============================================================
# REGISTER PRODUCT
# ============================================================

def render_register_product():

    st.subheader("Register New Product")

    st.caption(
        "Enter the product's physical and commercial specifications. "
        "Unknown specifications can remain blank."
    )

    with st.form("register_product_form"):

        col1, col2 = st.columns(2)

        with col1:

            sku = st.text_input("SKU *")

            name = st.text_input("Product Name *")

            category = st.text_input("Category")

            unit = st.text_input(
                "Measurement Unit",
                value="units"
            )

        with col2:

            unit_weight_enabled = st.checkbox(
                "Specify Unit Weight"
            )

            unit_weight = None

            if unit_weight_enabled:

                unit_weight = st.number_input(
                    "Unit Weight (kg)",
                    min_value=0.0,
                    value=0.0,
                    step=0.1
                )

            unit_volume_enabled = st.checkbox(
                "Specify Unit Volume"
            )

            unit_volume = None

            if unit_volume_enabled:

                unit_volume = st.number_input(
                    "Unit Volume (m³)",
                    min_value=0.0,
                    value=0.0,
                    step=0.001,
                    format="%.4f"
                )

        st.divider()

        st.markdown("### Commercial Specifications")

        col3, col4 = st.columns(2)

        with col3:

            cost_enabled = st.checkbox(
                "Specify Unit Cost"
            )

            unit_cost = None

            if cost_enabled:

                unit_cost = st.number_input(
                    "Unit Cost",
                    min_value=0.0,
                    value=0.0,
                    step=1.0
                )

            minimum_stock = st.number_input(
                "Minimum Stock Level",
                min_value=0.0,
                value=0.0,
                step=10.0
            )

        with col4:

            maximum_enabled = st.checkbox(
                "Specify Maximum Stock"
            )

            maximum_stock = None

            if maximum_enabled:

                maximum_stock = st.number_input(
                    "Maximum Stock Level",
                    min_value=0.0,
                    value=1000.0,
                    step=10.0
                )

            shelf_life_enabled = st.checkbox(
                "Specify Shelf Life"
            )

            shelf_life = None

            if shelf_life_enabled:

                shelf_life = st.number_input(
                    "Shelf Life (days)",
                    min_value=1,
                    value=365,
                    step=1
                )

        description = st.text_area(
            "Product Description"
        )

        submitted = st.form_submit_button(
            "Register Product",
            use_container_width=True
        )

        if submitted:

            if not sku.strip() or not name.strip():

                st.error(
                    "SKU and Product Name are required."
                )

            elif maximum_stock is not None and maximum_stock < minimum_stock:

                st.error(
                    "Maximum stock cannot be lower than minimum stock."
                )

            else:

                db = SessionLocal()

                try:

                    existing = (
                        db.query(Product)
                        .filter(
                            Product.sku == sku.strip().upper()
                        )
                        .first()
                    )

                    if existing:

                        st.error(
                            "A product with this SKU already exists."
                        )

                    else:

                        product_data = {
                            "sku": sku.strip().upper(),
                            "name": name.strip(),
                            "category": category.strip() or None,
                            "description": description.strip() or None,
                            "unit": unit.strip() or "units",
                            "unit_weight": unit_weight,
                            "unit_volume": unit_volume,
                            "unit_cost": unit_cost,
                            "minimum_stock_level": minimum_stock,
                            "maximum_stock_level": maximum_stock,
                            "shelf_life_days": shelf_life,
                            "status": "active"
                        }

                        create_product(
                            db,
                            product_data
                        )

                        st.success(
                            "Product registered successfully."
                        )

                        st.rerun()

                except Exception as error:

                    st.error(
                        f"Product registration failed: {error}"
                    )

                finally:

                    db.close()


# ============================================================
# PRODUCT DIRECTORY
# ============================================================

def render_product_directory(records):

    st.subheader("Product Directory")

    if not records:

        st.info("No products available.")
        return

    search = st.text_input(
        "Search by Product Name or SKU"
    )

    status_filter = st.selectbox(
        "Product Status",
        ["All", "active", "inactive"]
    )

    filtered = records

    if search:

        search_lower = search.lower()

        filtered = [
            p for p in filtered
            if (
                search_lower in p["Product"].lower()
                or search_lower in p["SKU"].lower()
            )
        ]

    if status_filter != "All":

        filtered = [
            p for p in filtered
            if p["Status"] == status_filter
        ]

    st.write(f"Products Found: {len(filtered)}")

    if filtered:

        dataframe = pd.DataFrame(filtered)

        st.dataframe(
            dataframe,
            use_container_width=True,
            hide_index=True
        )

        st.download_button(
            "Download Product Directory CSV",
            dataframe.to_csv(index=False),
            file_name="omnix_product_directory.csv",
            mime="text/csv"
        )

    else:

        st.warning("No matching products found.")


# ============================================================
# EDIT PRODUCT
# ============================================================
def render_edit_product(records):

    st.subheader("Edit Product Specifications")
        # Display success message after the form refreshes.
    if st.session_state.get("product_update_success"):
        st.success(
            st.session_state.pop("product_update_success")
        )

    if not records:
        st.info("No products available.")
        return

    product_options = {
        f"{p['SKU']} - {p['Product']}": p["ID"]
        for p in records
    }

    selected = st.selectbox(
        "Select Product",
        list(product_options.keys())
    )

    product_id = product_options[selected]

    db = SessionLocal()

    try:

        product = (
            db.query(Product)
            .filter(Product.id == product_id)
            .first()
        )

        if not product:
            st.error("Product not found.")
            return

        st.info(
            "Changing product specifications will not automatically "
            "modify existing inventory, reservations or shipment records."
        )

        # CHECKBOXES OUTSIDE THE FORM
        # This allows Streamlit to refresh when a checkbox is clicked.

        st.markdown("### Physical Specifications")

        col1, col2 = st.columns(2)

        with col1:

            specify_weight = st.checkbox(
                "Specify Unit Weight (kg)",
                value=product.unit_weight is not None,
                key=f"weight_enabled_{product_id}"
            )

        with col2:

            specify_volume = st.checkbox(
                "Specify Unit Volume (m³)",
                value=product.unit_volume is not None,
                key=f"volume_enabled_{product_id}"
            )

        col3, col4 = st.columns(2)

        with col3:

            specify_cost = st.checkbox(
                "Specify Unit Cost",
                value=product.unit_cost is not None,
                key=f"cost_enabled_{product_id}"
            )

        with col4:

            specify_maximum = st.checkbox(
                "Specify Maximum Stock",
                value=product.maximum_stock_level is not None,
                key=f"maximum_enabled_{product_id}"
            )

        specify_shelf_life = st.checkbox(
            "Specify Shelf Life",
            value=product.shelf_life_days is not None,
            key=f"shelf_life_enabled_{product_id}"
        )

        # FORM

        with st.form(f"edit_product_form_{product_id}"):

            st.markdown("### Product Information")

            col1, col2 = st.columns(2)

            with col1:

                sku = st.text_input(
                    "SKU",
                    value=product.sku
                )

                name = st.text_input(
                    "Product Name",
                    value=product.name
                )

                category = st.text_input(
                    "Category",
                    value=product.category or ""
                )

                unit = st.text_input(
                    "Measurement Unit",
                    value=product.unit or "units"
                )

            with col2:

                unit_weight = None

                if specify_weight:

                    unit_weight = st.number_input(
                        "Unit Weight (kg)",
                        min_value=0.0,
                        value=float(product.unit_weight or 0),
                        step=0.1
                    )

                unit_volume = None

                if specify_volume:

                    unit_volume = st.number_input(
                        "Unit Volume (m³)",
                        min_value=0.0,
                        value=float(product.unit_volume or 0),
                        step=0.001,
                        format="%.4f"
                    )

                unit_cost = None

                if specify_cost:

                    unit_cost = st.number_input(
                        "Unit Cost",
                        min_value=0.0,
                        value=float(product.unit_cost or 0),
                        step=1.0
                    )

            st.divider()

            st.markdown("### Stock Specifications")

            col3, col4 = st.columns(2)

            with col3:

                minimum_stock = st.number_input(
                    "Minimum Stock Level",
                    min_value=0.0,
                    value=float(product.minimum_stock_level or 0),
                    step=10.0
                )

                maximum_stock = None

                if specify_maximum:

                    maximum_stock = st.number_input(
                        "Maximum Stock Level",
                        min_value=0.0,
                        value=float(product.maximum_stock_level or 0),
                        step=10.0
                    )

            with col4:

                shelf_life = None

                if specify_shelf_life:

                    shelf_life = st.number_input(
                        "Shelf Life (days)",
                        min_value=1,
                        value=int(product.shelf_life_days or 365),
                        step=1
                    )

                status = st.selectbox(
                    "Product Status",
                    ["active", "inactive"],
                    index=(
                        0 if product.status == "active" else 1
                    )
                )

            description = st.text_area(
                "Description",
                value=product.description or ""
            )

            submitted = st.form_submit_button(
                "Save Product Changes",
                use_container_width=True
            )

            if submitted:

                if not sku.strip() or not name.strip():

                    st.error("SKU and Product Name are required.")

                elif (
                    maximum_stock is not None
                    and maximum_stock < minimum_stock
                ):

                    st.error(
                        "Maximum stock cannot be lower than minimum stock."
                    )

                else:

                    product_data = {
                        "sku": sku.strip().upper(),
                        "name": name.strip(),
                        "category": category.strip() or None,
                        "description": description.strip() or None,
                        "unit": unit.strip() or "units",
                        "unit_weight": unit_weight,
                        "unit_volume": unit_volume,
                        "unit_cost": unit_cost,
                        "minimum_stock_level": minimum_stock,
                        "maximum_stock_level": maximum_stock,
                        "shelf_life_days": shelf_life,
                        "status": status
                    }

                    try:

                        update_product(
                            db,
                            product_id,
                            product_data
                        )

                        st.session_state["product_update_success"] = (
                            f"{product_data['name']} saved successfully!"
                        )

                        st.rerun()

                    except Exception as error:

                        st.error(
                            f"Product update failed: {error}"
                        )

    finally:

        db.close()


# ============================================================
# MAIN PRODUCT MANAGEMENT PAGE
# ============================================================

def render_product_management_page():

    st.title("📦 Product Management")

    st.caption(
        "Manage product information, physical specifications "
        "and commercial details across the OMNIX network."
    )

    records = load_product_data()

    tab1, tab2, tab3, tab4 = st.tabs([
        "Overview",
        "Register Product",
        "Product Directory",
        "Edit Product"
    ])

    with tab1:

        render_product_overview(records)

    with tab2:

        render_register_product()

    with tab3:

        render_product_directory(records)

    with tab4:

        render_edit_product(records)