import streamlit as st
import pandas as pd

from database.connection import SessionLocal

from database.operations import (
    get_inventory_transfers,
    get_inventory_transfer_history,
    create_inventory_transfer,
    approve_inventory_transfer,
    reject_inventory_transfer,
    dispatch_inventory_transfer,
    receive_inventory_transfer
)

from database.models import Product, Warehouse

from utils.authorization import require_permission


# ============================================================
# DATA RETRIEVAL
# ============================================================

def load_transfer_data():

    db = SessionLocal()

    try:

        transfers = get_inventory_transfers(db)

        transfer_data = []

        for transfer in transfers:

            transfer_data.append({
                "id": transfer.id,
                "transfer_number": transfer.transfer_number,
                "product": transfer.product.name,
                "sku": transfer.product.sku,
                "source": transfer.source_warehouse.name,
                "destination": transfer.destination_warehouse.name,
                "quantity": transfer.quantity,
                "status": transfer.status,
                "requester": (
                    transfer.requester.full_name
                    if transfer.requester else "System"
                ),
                "approver": (
                    transfer.approver.full_name
                    if transfer.approver else "-"
                ),
                "created_at": transfer.created_at,
                "approved_at": transfer.approved_at,
                "dispatched_at": transfer.dispatched_at,
                "received_at": transfer.received_at
            })

        products = db.query(Product).filter(
            Product.status == "active"
        ).order_by(Product.name).all()

        warehouses = db.query(Warehouse).filter(
            Warehouse.status == "active"
        ).order_by(Warehouse.name).all()

        return {
            "transfers": transfer_data,
            "products": [
                {
                    "id": p.id,
                    "name": p.name,
                    "sku": p.sku
                }
                for p in products
            ],
            "warehouses": [
                {
                    "id": w.id,
                    "name": w.name
                }
                for w in warehouses
            ]
        }

    finally:

        db.close()


# ============================================================
# TRANSFER ACTIONS
# ============================================================

def request_transfer(
    employee_id,
    product_id,
    source_id,
    destination_id,
    quantity,
    remarks
):

    db = SessionLocal()

    try:

        # Verify that the logged-in employee can request transfers.
        require_permission(
            db,
            employee_id,
            "request_inventory_transfer"
        )

        transfer = create_inventory_transfer(
            db=db,
            product_id=product_id,
            source_warehouse_id=source_id,
            destination_warehouse_id=destination_id,
            quantity=quantity,
            requested_by=employee_id,
            remarks=remarks
        )

        return transfer.transfer_number

    finally:

        db.close()


def approve_transfer(employee_id, transfer_id):

    db = SessionLocal()

    try:

        transfer = approve_inventory_transfer(
            db=db,
            transfer_id=transfer_id,
            approved_by=employee_id
        )

        return transfer.transfer_number

    finally:

        db.close()


def reject_transfer(employee_id, transfer_id, reason):

    db = SessionLocal()

    try:

        transfer = reject_inventory_transfer(
            db=db,
            transfer_id=transfer_id,
            rejected_by=employee_id,
            rejection_reason=reason
        )

        return transfer.transfer_number

    finally:

        db.close()


def dispatch_transfer(employee_id, transfer_id):

    db = SessionLocal()

    try:

        transfer = dispatch_inventory_transfer(
            db=db,
            transfer_id=transfer_id,
            dispatched_by=employee_id
        )

        return transfer.transfer_number

    finally:

        db.close()


def receive_transfer(employee_id, transfer_id):

    db = SessionLocal()

    try:

        transfer = receive_inventory_transfer(
            db=db,
            transfer_id=transfer_id,
            received_by=employee_id
        )

        return transfer.transfer_number

    finally:

        db.close()


# ============================================================
# TRANSFER OVERVIEW
# ============================================================

def render_transfer_overview(transfers):

    st.subheader("Inventory Transfer Overview")

    statuses = [
        "pending_approval",
        "approved",
        "in_transit",
        "completed",
        "rejected"
    ]

    counts = {
        status: sum(
            1 for transfer in transfers
            if transfer["status"] == status
        )
        for status in statuses
    }

    columns = st.columns(5)

    labels = [
        ("Pending Approval", "pending_approval"),
        ("Approved", "approved"),
        ("In Transit", "in_transit"),
        ("Completed", "completed"),
        ("Rejected", "rejected")
    ]

    for column, (label, status) in zip(columns, labels):

        column.metric(
            label,
            counts[status]
        )

    st.divider()

    if not transfers:

        st.info("No inventory transfers have been created.")

        return

    transfer_df = pd.DataFrame(transfers)

    display_columns = [
        "transfer_number",
        "product",
        "source",
        "destination",
        "quantity",
        "status",
        "requester",
        "created_at"
    ]

    st.dataframe(
        transfer_df[display_columns],
        use_container_width=True,
        hide_index=True
    )


# ============================================================
# REQUEST TRANSFER
# ============================================================

def render_request_transfer(
    employee_id,
    products,
    warehouses
):

    st.subheader("Create Inventory Transfer")

    st.caption(
        "Request stock movement between two active warehouses. "
        "The request must be approved before dispatch."
    )

    if not products:

        st.warning("No active products are available.")

        return

    if len(warehouses) < 2:

        st.warning(
            "At least two active warehouses are required."
        )

        return

    product_options = {
        f"{p['name']} ({p['sku']})": p["id"]
        for p in products
    }

    warehouse_options = {
        w["name"]: w["id"]
        for w in warehouses
    }

    form_version = st.session_state.get(
        "transfer_request_form_version",
        0
    )

    with st.form(
        f"inventory_transfer_request_{form_version}"
    ):

        selected_product = st.selectbox(
            "Product",
            list(product_options.keys())
        )

        col1, col2 = st.columns(2)

        with col1:

            source_name = st.selectbox(
                "Source Warehouse",
                list(warehouse_options.keys())
            )

        with col2:

            destination_name = st.selectbox(
                "Destination Warehouse",
                list(warehouse_options.keys()),
                index=1
            )

        quantity = st.number_input(
            "Transfer Quantity",
            min_value=0.01,
            value=1.0,
            step=1.0
        )

        remarks = st.text_area(
            "Transfer Remarks",
            placeholder="Reason for this stock transfer"
        )

        submitted = st.form_submit_button(
            "Submit Transfer Request",
            use_container_width=True
        )

        if submitted:

            source_id = warehouse_options[source_name]
            destination_id = warehouse_options[destination_name]

            if source_id == destination_id:

                st.error(
                    "Source and destination warehouses must be different."
                )

            else:

                try:

                    transfer_number = request_transfer(
                        employee_id=employee_id,
                        product_id=product_options[selected_product],
                        source_id=source_id,
                        destination_id=destination_id,
                        quantity=quantity,
                        remarks=remarks
                    )

                    st.session_state[
                        "transfer_request_success"
                    ] = (
                        f"Transfer request {transfer_number} "
                        "created successfully."
                    )

                    st.session_state[
                        "transfer_request_form_version"
                    ] = form_version + 1

                    st.rerun()

                except Exception as error:

                    st.error(
                        f"Unable to create transfer: {error}"
                    )


# ============================================================
# APPROVAL MANAGEMENT
# ============================================================

def render_transfer_approvals(
    employee_id,
    transfers
):

    st.subheader("Transfer Approval Management")

    pending = [
        transfer for transfer in transfers
        if transfer["status"] == "pending_approval"
    ]

    if not pending:

        st.success("There are no pending transfer requests.")

        return

    st.write(
        f"Pending requests: **{len(pending)}**"
    )

    for transfer in pending:

        with st.container(border=True):

            st.markdown(
                f"### {transfer['transfer_number']}"
            )

            col1, col2 = st.columns(2)

            col1.write(
                f"**Product:** {transfer['product']}"
            )

            col2.write(
                f"**Quantity:** {transfer['quantity']:,.2f}"
            )

            col1.write(
                f"**Source:** {transfer['source']}"
            )

            col2.write(
                f"**Destination:** {transfer['destination']}"
            )

            st.caption(
                f"Requested by: {transfer['requester']}"
            )

            rejection_reason = st.text_input(
                "Rejection Reason",
                key=f"reject_reason_{transfer['id']}"
            )

            approve_col, reject_col = st.columns(2)

            if approve_col.button(
                "Approve",
                key=f"approve_transfer_{transfer['id']}",
                use_container_width=True
            ):

                try:

                    number = approve_transfer(
                        employee_id,
                        transfer["id"]
                    )

                    st.success(
                        f"Transfer {number} approved."
                    )

                    st.rerun()

                except Exception as error:

                    st.error(
                        f"Approval failed: {error}"
                    )

            if reject_col.button(
                "Reject",
                key=f"reject_transfer_{transfer['id']}",
                use_container_width=True
            ):

                if not rejection_reason.strip():

                    st.warning(
                        "Enter a rejection reason before rejecting."
                    )

                else:

                    try:

                        number = reject_transfer(
                            employee_id,
                            transfer["id"],
                            rejection_reason
                        )

                        st.success(
                            f"Transfer {number} rejected."
                        )

                        st.rerun()

                    except Exception as error:

                        st.error(
                            f"Rejection failed: {error}"
                        )


# ============================================================
# DISPATCH AND RECEIPT
# ============================================================

def render_dispatch_receipt(
    employee_id,
    transfers
):

    st.subheader("Dispatch and Receipt Management")

    approved = [
        transfer for transfer in transfers
        if transfer["status"] == "approved"
    ]

    in_transit = [
        transfer for transfer in transfers
        if transfer["status"] == "in_transit"
    ]

    st.markdown("### Approved Transfers")

    if not approved:

        st.info("No approved transfers are awaiting dispatch.")

    for transfer in approved:

        with st.container(border=True):

            st.markdown(
                f"**{transfer['transfer_number']}**"
            )

            st.write(
                f"{transfer['product']} | "
                f"{transfer['quantity']:,.2f}"
            )

            st.write(
                f"{transfer['source']} → "
                f"{transfer['destination']}"
            )

            if st.button(
                "Dispatch Transfer",
                key=f"dispatch_{transfer['id']}",
                use_container_width=True
            ):

                try:

                    number = dispatch_transfer(
                        employee_id,
                        transfer["id"]
                    )

                    st.success(
                        f"Transfer {number} dispatched successfully."
                    )

                    st.rerun()

                except Exception as error:

                    st.error(
                        f"Dispatch failed: {error}"
                    )

    st.divider()

    st.markdown("### Transfers In Transit")

    if not in_transit:

        st.info("There are no transfers currently in transit.")

    for transfer in in_transit:

        with st.container(border=True):

            st.markdown(
                f"**{transfer['transfer_number']}**"
            )

            st.write(
                f"{transfer['product']} | "
                f"{transfer['quantity']:,.2f}"
            )

            st.write(
                f"{transfer['source']} → "
                f"{transfer['destination']}"
            )

            if st.button(
                "Confirm Receipt",
                key=f"receive_{transfer['id']}",
                use_container_width=True
            ):

                try:

                    number = receive_transfer(
                        employee_id,
                        transfer["id"]
                    )

                    st.success(
                        f"Transfer {number} received successfully."
                    )

                    st.rerun()

                except Exception as error:

                    st.error(
                        f"Receipt failed: {error}"
                    )


# ============================================================
# TRANSFER HISTORY
# ============================================================

def render_transfer_history(transfers):

    st.subheader("Inventory Transfer History")

    if not transfers:

        st.info("No transfer history is available.")

        return

    transfer_options = {
        (
            f"{t['transfer_number']} | "
            f"{t['product']} | "
            f"{t['status']}"
        ): t["id"]
        for t in transfers
    }

    selected_transfer = st.selectbox(
        "Select Transfer",
        list(transfer_options.keys())
    )

    transfer_id = transfer_options[selected_transfer]

    db = SessionLocal()

    try:

        history = get_inventory_transfer_history(
            db,
            transfer_id
        )

    except Exception as error:

        st.error(
            f"Unable to load transfer history: {error}"
        )

        return

    finally:

        db.close()

    if not history:

        st.info("No audit events are available for this transfer.")

        return

    history_data = []

    for item in history:

        history_data.append({
            "Date": item["timestamp"],
            "Action": item["action"],
            "Employee": item["employee_name"],
            "Role": item["employee_role"],
            "Previous Status": item["previous_value"],
            "New Status": item["new_value"]
        })

    st.dataframe(
        pd.DataFrame(history_data),
        use_container_width=True,
        hide_index=True
    )


# ============================================================
# MAIN TRANSFER PAGE
# ============================================================

def render_inventory_transfers(employee_id):

    st.subheader("🚚 Inventory Transfer Management")

    st.caption(
        "Manage warehouse-to-warehouse stock transfers "
        "through request, approval, dispatch and receipt."
    )

    st.divider()

    success_message = st.session_state.pop(
        "transfer_request_success",
        None
    )

    if success_message:

        st.success(success_message)

    try:

        data = load_transfer_data()

    except Exception as error:

        st.error(
            f"Unable to load transfer information: {error}"
        )

        return

    transfers = data["transfers"]

    overview_tab, request_tab, approval_tab, dispatch_tab, history_tab = (
        st.tabs([
            "📊 Transfer Overview",
            "➕ Request Transfer",
            "✅ Approvals",
            "🚛 Dispatch & Receipt",
            "📜 Transfer History"
        ])
    )

    with overview_tab:

        render_transfer_overview(transfers)

    with request_tab:

        render_request_transfer(
            employee_id,
            data["products"],
            data["warehouses"]
        )

    with approval_tab:

        render_transfer_approvals(
            employee_id,
            transfers
        )

    with dispatch_tab:

        render_dispatch_receipt(
            employee_id,
            transfers
        )

    with history_tab:

        render_transfer_history(transfers)