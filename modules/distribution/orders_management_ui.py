import streamlit as st
import pandas as pd

from database.connection import SessionLocal

from database.models import (
    Order,
    OrderItem,
    Market,
    Product,
    Shipment
)

from database.order_operations import (
    get_orders,
    get_order_items,
    create_order,
    add_order_item,
    generate_order_item_allocation_plan,
    reserve_entire_order,
    fulfil_entire_order,
    cancel_order
)

from database.shipment_operations import (
    create_shipments_from_order
)


# ============================================================
# DATABASE DATA LOADING
# ============================================================

def load_order_dashboard_data():

    db = SessionLocal()

    try:

        orders = get_orders(db)

        markets = db.query(Market).all()

        market_lookup = {
            market.id: market.name
            for market in markets
        }

        total_orders = len(orders)

        pending_orders = sum(
            1 for order in orders
            if order.status == "pending"
        )

        reserved_orders = sum(
            1 for order in orders
            if order.status == "reserved"
        )

        fulfilled_orders = sum(
            1 for order in orders
            if order.status == "fulfilled"
        )

        cancelled_orders = sum(
            1 for order in orders
            if order.status == "cancelled"
        )

        total_order_value = sum(
            float(order.total_amount or 0)
            for order in orders
        )

        total_order_items = (
            db.query(OrderItem).count()
        )

        total_shipments = (
            db.query(Shipment).count()
        )

        recent_orders = []

        for order in orders[:20]:

            recent_orders.append({

                "Order Number": order.order_number,

                "Market": market_lookup.get(
                    order.market_id,
                    "Unknown"
                ),

                "Order Date": order.order_date,

                "Required Delivery": (
                    order.required_delivery_date
                ),

                "Status": order.status,

                "Total Amount": float(
                    order.total_amount or 0
                )

            })

        return {

            "total_orders": total_orders,

            "pending_orders": pending_orders,

            "reserved_orders": reserved_orders,

            "fulfilled_orders": fulfilled_orders,

            "cancelled_orders": cancelled_orders,

            "total_order_value": total_order_value,

            "total_order_items": total_order_items,

            "total_shipments": total_shipments,

            "recent_orders": recent_orders

        }

    finally:

        db.close()


# ============================================================
# ORDER OVERVIEW DASHBOARD
# ============================================================

def render_order_overview():

    st.subheader("📊 Order Overview")

    st.caption(
        "Monitor customer orders, fulfilment progress "
        "and shipment generation."
    )

    # Refresh dashboard

    if st.button(
        "🔄 Refresh Order Data",
        key="refresh_order_dashboard"
    ):

        st.rerun()

    try:

        data = load_order_dashboard_data()

    except Exception as error:

        st.error(
            f"Unable to load order dashboard: {error}"
        )

        return

    # --------------------------------------------------------
    # ORDER METRICS
    # --------------------------------------------------------

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total Orders",
        data["total_orders"]
    )

    col2.metric(
        "Pending Orders",
        data["pending_orders"]
    )

    col3.metric(
        "Reserved Orders",
        data["reserved_orders"]
    )

    col4.metric(
        "Fulfilled Orders",
        data["fulfilled_orders"]
    )

    col5, col6, col7, col8 = st.columns(4)

    col5.metric(
        "Cancelled Orders",
        data["cancelled_orders"]
    )

    col6.metric(
        "Order Items",
        data["total_order_items"]
    )

    col7.metric(
        "Generated Shipments",
        data["total_shipments"]
    )

    col8.metric(
        "Total Order Value",
        f"₹{data['total_order_value']:,.2f}"
    )

    st.divider()

    # --------------------------------------------------------
    # ORDER STATUS SUMMARY
    # --------------------------------------------------------

    st.subheader("Order Status Distribution")

    status_data = {

        "Status": [
            "Pending",
            "Reserved",
            "Fulfilled",
            "Cancelled"
        ],

        "Orders": [
            data["pending_orders"],
            data["reserved_orders"],
            data["fulfilled_orders"],
            data["cancelled_orders"]
        ]

    }

    status_df = pd.DataFrame(status_data)

    if data["total_orders"] > 0:

        st.bar_chart(
            status_df.set_index("Status")
        )

    else:

        st.info(
            "No customer orders have been created yet."
        )

    st.divider()

    # --------------------------------------------------------
    # RECENT ORDERS
    # --------------------------------------------------------

    st.subheader("Recent Customer Orders")

    if data["recent_orders"]:

        recent_df = pd.DataFrame(
            data["recent_orders"]
        )

        st.dataframe(
            recent_df,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info(
            "Your recent orders will appear here."
        )




# ============================================================
# CREATE CUSTOMER ORDER
# ============================================================

def render_create_order():

    st.subheader("📝 Create Customer Order")

    st.caption(
        "Create a new customer order for an active market."
    )

    db = SessionLocal()

    try:

        markets = (
            db.query(Market)
            .filter(Market.status == "active")
            .order_by(Market.name)
            .all()
        )

        if not markets:

            st.warning(
                "No active markets are available."
            )

            return

        market_options = {
            f"{market.name} ({market.market_code})": market.id
            for market in markets
        }

        with st.form("create_customer_order_form"):

            selected_market = st.selectbox(
                "Select Customer Market",
                list(market_options.keys())
            )

            delivery_date = st.date_input(
                "Required Delivery Date"
            )

            remarks = st.text_area(
                "Order Remarks",
                placeholder="Enter additional order information..."
            )

            submitted = st.form_submit_button(
                "Create Customer Order",
                use_container_width=True
            )

            if submitted:

                try:

                    from datetime import datetime

                    new_order = create_order(
                        db=db,
                        market_id=market_options[
                            selected_market
                        ],
                        required_delivery_date=datetime.combine(
                            delivery_date,
                            datetime.min.time()
                        ),
                        remarks=remarks.strip() or None
                    )

                    st.success(
                        "Customer order created successfully!"
                    )

                    st.code(
                        new_order.order_number
                    )

                    st.info(
                        "You can now add products to this order."
                    )

                except Exception as error:

                    st.error(
                        f"Order creation failed: {error}"
                    )

    finally:

        db.close()


# ============================================================
# ADD PRODUCTS TO CUSTOMER ORDER
# ============================================================

def render_add_order_items():

    st.subheader("📦 Add Products to Order")

    st.caption(
        "Add products, quantities and customer selling prices."
    )

    db = SessionLocal()

    try:

        pending_orders = get_orders(
            db,
            status="pending"
        )

        if not pending_orders:

            st.info(
                "No pending orders are available. "
                "Create a customer order first."
            )

            return

        order_options = {

            f"{order.order_number} | ₹{float(order.total_amount or 0):,.2f}":
            order.id

            for order in pending_orders

        }

        selected_order = st.selectbox(
            "Select Pending Order",
            list(order_options.keys()),
            key="add_item_order_selection"
        )

        order_id = order_options[selected_order]

        selected_order_record = (
            db.query(Order)
            .filter(Order.id == order_id)
            .first()
        )

        st.write(
            f"**Order Number:** {selected_order_record.order_number}"
        )

        st.write(
            f"**Current Order Value:** "
            f"₹{float(selected_order_record.total_amount or 0):,.2f}"
        )

        products = (
            db.query(Product)
            .filter(Product.status == "active")
            .order_by(Product.name)
            .all()
        )

        if not products:

            st.warning(
                "No active products are available."
            )

            return

        product_options = {

            f"{product.name} | SKU: {product.sku}":
            product.id

            for product in products

        }

        with st.form("add_order_item_form"):

            selected_product = st.selectbox(
                "Select Product",
                list(product_options.keys())
            )

            quantity = st.number_input(
                "Order Quantity",
                min_value=0.01,
                value=1.0,
                step=1.0
            )

            unit_price = st.number_input(
                "Selling Price Per Unit (₹)",
                min_value=0.0,
                value=100.0,
                step=10.0
            )

            estimated_total = quantity * unit_price

            st.metric(
                "Order Item Total",
                f"₹{estimated_total:,.2f}"
            )

            submitted = st.form_submit_button(
                "Add Product to Order",
                use_container_width=True
            )

            if submitted:

                try:

                    order_item = add_order_item(
                        db=db,
                        order_id=order_id,
                        product_id=product_options[
                            selected_product
                        ],
                        quantity=float(quantity),
                        unit_price=float(unit_price)
                    )

                    st.success(
                        "Product added successfully!"
                    )

                    st.write(
                        f"Line Total: ₹{order_item.total_price:,.2f}"
                    )

                    st.rerun()

                except Exception as error:

                    st.error(
                        f"Unable to add product: {error}"
                    )

        # ----------------------------------------------------
        # CURRENT ORDER ITEMS
        # ----------------------------------------------------

        st.divider()

        st.subheader("Current Order Items")

        items = get_order_items(
            db,
            order_id
        )

        if items:

            item_rows = []

            for item in items:

                product = db.query(Product).filter(
                    Product.id == item.product_id
                ).first()

                item_rows.append({

                    "Product": (
                        product.name if product else "Unknown"
                    ),

                    "Quantity": item.quantity,

                    "Unit Price": item.unit_price,

                    "Line Total": item.total_price

                })

            st.dataframe(
                pd.DataFrame(item_rows),
                use_container_width=True,
                hide_index=True
            )

        else:

            st.info(
                "No products have been added to this order."
            )

        current_total = db.query(Order).filter(
            Order.id == order_id
        ).first().total_amount

        st.metric(
            "Updated Order Total",
            f"₹{float(current_total or 0):,.2f}"
        )

    finally:

        db.close()


# ============================================================
# INVENTORY ALLOCATION MANAGEMENT
# ============================================================

def render_order_allocation():

    st.subheader("🏭 Inventory Allocation")

    st.caption(
        "Analyse available inventory across warehouses "
        "before reserving customer orders."
    )

    db = SessionLocal()

    try:

        pending_orders = get_orders(
            db,
            status="pending"
        )

        if not pending_orders:

            st.info(
                "No pending orders available for allocation."
            )

            return

        order_options = {

            order.order_number: order.id

            for order in pending_orders

        }

        selected_order_number = st.selectbox(
            "Select Customer Order",
            list(order_options.keys()),
            key="allocation_order_selection"
        )

        order_id = order_options[
            selected_order_number
        ]

        order_items = get_order_items(
            db,
            order_id
        )

        if not order_items:

            st.warning(
                "This order does not contain any products."
            )

            return

        st.divider()

        st.subheader(
            f"Allocation Plan: {selected_order_number}"
        )

        allocation_results = []

        for item in order_items:

            plan = generate_order_item_allocation_plan(
                db,
                item.id
            )

            st.markdown(
                f"### {plan['product_name']}"
            )

            col1, col2, col3, col4 = st.columns(4)

            col1.metric(
                "Required",
                f"{plan['required_quantity']:,.2f}"
            )

            col2.metric(
                "Allocated",
                f"{plan['allocated_quantity']:,.2f}"
            )

            col3.metric(
                "Remaining",
                f"{plan['remaining_quantity']:,.2f}"
            )

            col4.metric(
                "Status",
                plan["status"]
            )

            if plan["status"] == "FULLY_FULFILLABLE":

                st.success(
                    "This product can be fully supplied."
                )

            elif plan["status"] == "PARTIALLY_FULFILLABLE":

                st.warning(
                    "Available stock is insufficient "
                    "to fulfil the complete quantity."
                )

            else:

                st.error(
                    "No available stock for this product."
                )

            if plan["allocations"]:

                allocation_df = pd.DataFrame(
                    plan["allocations"]
                )

                allocation_df.columns = [
                    "Warehouse ID",
                    "Warehouse",
                    "Recommended Quantity"
                ]

                st.dataframe(
                    allocation_df,
                    use_container_width=True,
                    hide_index=True
                )

            else:

                st.info(
                    "No warehouse allocation is available."
                )

            allocation_results.append(plan)

            st.divider()

        # ----------------------------------------------------
        # COMPLETE ORDER ALLOCATION SUMMARY
        # ----------------------------------------------------

        st.subheader("Complete Order Assessment")

        fully_available = all(
            result["status"] == "FULLY_FULFILLABLE"
            for result in allocation_results
        )

        partially_available = any(
            result["allocated_quantity"] > 0
            for result in allocation_results
        )

        total_required = sum(
            result["required_quantity"]
            for result in allocation_results
        )

        total_allocated = sum(
            result["allocated_quantity"]
            for result in allocation_results
        )

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Total Required",
            f"{total_required:,.2f}"
        )

        col2.metric(
            "Total Allocatable",
            f"{total_allocated:,.2f}"
        )

        col3.metric(
            "Unallocated",
            f"{total_required - total_allocated:,.2f}"
        )

        if fully_available:

            st.success(
                "COMPLETE ORDER: All products are fully available."
            )

        elif partially_available:

            st.warning(
                "PARTIAL ORDER: Some inventory is available, "
                "but the complete order cannot be fulfilled."
            )

        else:

            st.error(
                "ORDER NOT FULFILLABLE: No required inventory "
                "is currently available."
            )

        st.info(
            "This is an allocation preview only. "
            "Inventory has not been reserved or deducted."
        )

    except Exception as error:

        st.error(
            f"Allocation analysis failed: {error}"
        )

    finally:

        db.close()


# ============================================================
# INVENTORY RESERVATION
# ============================================================

def render_order_reservations():

    st.subheader("🔒 Inventory Reservation")

    st.caption(
        "Reserve available warehouse inventory "
        "for complete customer orders."
    )

    db = SessionLocal()

    try:

        pending_orders = get_orders(
            db,
            status="pending"
        )

        if not pending_orders:

            st.info(
                "There are no pending orders to reserve."
            )

        else:

            order_options = {
                order.order_number: order.id
                for order in pending_orders
            }

            selected_number = st.selectbox(
                "Select Pending Order",
                list(order_options.keys()),
                key="reservation_order_selection"
            )

            order_id = order_options[selected_number]

            order = db.query(Order).filter(
                Order.id == order_id
            ).first()

            items = get_order_items(
                db,
                order_id
            )

            st.write(
                f"**Order Number:** {order.order_number}"
            )

            st.write(
                f"**Order Value:** "
                f"₹{float(order.total_amount or 0):,.2f}"
            )

            st.write("**Products in Order:**")

            item_rows = []

            for item in items:

                product = db.query(Product).filter(
                    Product.id == item.product_id
                ).first()

                item_rows.append({

                    "Product": (
                        product.name if product else "Unknown"
                    ),

                    "Quantity": item.quantity,

                    "Unit Price": item.unit_price,

                    "Total": item.total_price

                })

            if item_rows:

                st.dataframe(
                    pd.DataFrame(item_rows),
                    use_container_width=True,
                    hide_index=True
                )

            st.warning(
                "Reservation will commit inventory for "
                "the complete order. If any item cannot "
                "be fully reserved, the backend will "
                "roll back the transaction."
            )

            with st.form("reserve_complete_order_form"):

                confirm = st.checkbox(
                    "I confirm that I want to reserve "
                    "inventory for this complete order."
                )

                submitted = st.form_submit_button(
                    "Reserve Complete Order",
                    use_container_width=True
                )

                if submitted:

                    if not confirm:

                        st.warning(
                            "Please confirm before proceeding."
                        )

                    else:

                        try:

                            result = reserve_entire_order(
                                db,
                                order_id
                            )

                            st.success(
                                "Inventory reserved successfully!"
                            )

                            st.json(result)

                            st.rerun()

                        except Exception as error:

                            st.error(
                                f"Reservation failed: {error}"
                            )

    except Exception as error:

        st.error(
            f"Unable to load reservations: {error}"
        )

    finally:

        db.close()


# ============================================================
# ORDER FULFILMENT
# ============================================================

def render_order_fulfilment():

    st.subheader("🚚 Order Fulfilment")

    st.caption(
        "Fulfil reserved customer orders "
        "and deduct committed inventory."
    )

    db = SessionLocal()

    try:

        reserved_orders = get_orders(
            db,
            status="reserved"
        )

        if not reserved_orders:

            st.info(
                "No reserved orders are currently awaiting fulfilment."
            )

            return

        order_options = {

            order.order_number: order.id

            for order in reserved_orders

        }

        selected_number = st.selectbox(
            "Select Reserved Order",
            list(order_options.keys()),
            key="fulfilment_order_selection"
        )

        order_id = order_options[selected_number]

        order = db.query(Order).filter(
            Order.id == order_id
        ).first()

        items = get_order_items(
            db,
            order_id
        )

        st.write(
            f"**Order Number:** {order.order_number}"
        )

        st.write(
            f"**Order Value:** "
            f"₹{float(order.total_amount or 0):,.2f}"
        )

        st.write("**Reserved Order Items:**")

        item_rows = []

        for item in items:

            product = db.query(Product).filter(
                Product.id == item.product_id
            ).first()

            item_rows.append({

                "Product": (
                    product.name if product else "Unknown"
                ),

                "Reserved Quantity": item.quantity,

                "Unit Price": item.unit_price,

                "Total": item.total_price

            })

        if item_rows:

            st.dataframe(
                pd.DataFrame(item_rows),
                use_container_width=True,
                hide_index=True
            )

        st.warning(
            "Fulfilment will deduct the reserved quantities "
            "from warehouse inventory and create inventory "
            "movement records."
        )

        with st.form("fulfil_complete_order_form"):

            confirm = st.checkbox(
                "I confirm that this order is ready for fulfilment."
            )

            submitted = st.form_submit_button(
                "Fulfil Complete Order",
                use_container_width=True
            )

            if submitted:

                if not confirm:

                    st.warning(
                        "Please confirm before proceeding."
                    )

                else:

                    try:

                        result = fulfil_entire_order(
                            db,
                            order_id
                        )

                        st.success(
                            "Customer order fulfilled successfully!"
                        )

                        st.json(result)

                        st.info(
                            "The order is now eligible for shipment generation."
                        )

                        st.rerun()

                    except Exception as error:

                        st.error(
                            f"Order fulfilment failed: {error}"
                        )

    except Exception as error:

        st.error(
            f"Unable to load fulfilment data: {error}"
        )

    finally:

        db.close()


# ============================================================
# SHIPMENT GENERATION FROM FULFILLED ORDERS
# ============================================================

def render_order_shipment_generation():

    st.subheader("🚚 Generate Shipments")

    st.caption(
        "Create warehouse-wise shipments from fulfilled orders."
    )

    db = SessionLocal()

    try:

        fulfilled_orders = get_orders(
            db,
            status="fulfilled"
        )

        if not fulfilled_orders:

            st.info(
                "No fulfilled orders are available for shipment generation."
            )

            return

        available_orders = []

        for order in fulfilled_orders:

            existing_shipments = db.query(Shipment).filter(
                Shipment.order_id == order.id
            ).count()

            if existing_shipments == 0:

                available_orders.append(order)

        if not available_orders:

            st.success(
                "All fulfilled orders already have generated shipments."
            )

            return

        order_options = {

            order.order_number: order.id

            for order in available_orders

        }

        selected_number = st.selectbox(
            "Select Fulfilled Order",
            list(order_options.keys()),
            key="shipment_generation_order"
        )

        order_id = order_options[selected_number]

        order = db.query(Order).filter(
            Order.id == order_id
        ).first()

        items = get_order_items(
            db,
            order_id
        )

        st.write(
            f"**Order Number:** {order.order_number}"
        )

        st.write(
            f"**Order Value:** ₹{float(order.total_amount or 0):,.2f}"
        )

        st.write(
            f"**Order Products:** {len(items)}"
        )

        st.warning(
            "Shipment generation groups fulfilled inventory "
            "by supplying warehouse. This operation does not "
            "deduct inventory again."
        )

        with st.form("generate_order_shipments_form"):

            confirm = st.checkbox(
                "I confirm that I want to generate shipments."
            )

            submitted = st.form_submit_button(
                "Generate Shipments",
                use_container_width=True
            )

            if submitted:

                if not confirm:

                    st.warning(
                        "Please confirm shipment generation."
                    )

                else:

                    try:

                        result = create_shipments_from_order(
                            db,
                            order_id
                        )

                        st.success(
                            "Shipments generated successfully!"
                        )

                        st.metric(
                            "Shipments Created",
                            result["shipments_created"]
                        )

                        if result["shipments"]:

                            shipment_df = pd.DataFrame(
                                result["shipments"]
                            )

                            st.dataframe(
                                shipment_df,
                                use_container_width=True,
                                hide_index=True
                            )

                        st.info(
                            "You can now manage these shipments "
                            "in Shipment Control Tower."
                        )

                        st.rerun()

                    except Exception as error:

                        st.error(
                            f"Shipment generation failed: {error}"
                        )

    except Exception as error:

        st.error(
            f"Unable to load shipment generation data: {error}"
        )

    finally:

        db.close()


# ============================================================
# ORDER HISTORY AND SEARCH
# ============================================================

def render_order_history():

    st.subheader("📚 Order History")

    st.caption(
        "Search and inspect customer orders and their shipment status."
    )

    db = SessionLocal()

    try:

        markets = (
            db.query(Market)
            .order_by(Market.name)
            .all()
        )

        market_options = {
            "All Markets": None
        }

        for market in markets:

            market_options[
                f"{market.name} ({market.market_code})"
            ] = market.id

        col1, col2 = st.columns(2)

        with col1:

            selected_status = st.selectbox(
                "Filter by Status",
                [
                    "All",
                    "pending",
                    "reserved",
                    "fulfilled",
                    "cancelled"
                ],
                key="order_history_status"
            )

        with col2:

            selected_market = st.selectbox(
                "Filter by Market",
                list(market_options.keys()),
                key="order_history_market"
            )

        status_filter = (
            None if selected_status == "All"
            else selected_status
        )

        market_id = market_options[selected_market]

        orders = get_orders(
            db,
            status=status_filter,
            market_id=market_id
        )

        search_number = st.text_input(
            "Search Order Number",
            placeholder="Enter order number..."
        )

        if search_number.strip():

            orders = [
                order for order in orders
                if search_number.strip().lower()
                in order.order_number.lower()
            ]

        st.metric(
            "Matching Orders",
            len(orders)
        )

        if not orders:

            st.info(
                "No orders match the selected filters."
            )

            return

        order_rows = []

        for order in orders:

            market = db.query(Market).filter(
                Market.id == order.market_id
            ).first()

            shipment_count = db.query(Shipment).filter(
                Shipment.order_id == order.id
            ).count()

            order_rows.append({

                "Order Number": order.order_number,

                "Market": (
                    market.name if market else "Unknown"
                ),

                "Order Date": order.order_date,

                "Delivery Date": order.required_delivery_date,

                "Status": order.status,

                "Order Value": float(
                    order.total_amount or 0
                ),

                "Shipments": shipment_count

            })

        st.dataframe(
            pd.DataFrame(order_rows),
            use_container_width=True,
            hide_index=True
        )

        # ----------------------------------------------------
        # INDIVIDUAL ORDER DETAILS
        # ----------------------------------------------------

        st.divider()

        st.subheader("Order Details")

        order_lookup = {
            order.order_number: order.id
            for order in orders
        }

        selected_order_number = st.selectbox(
            "Inspect Order",
            list(order_lookup.keys()),
            key="history_order_details"
        )

        selected_order_id = order_lookup[
            selected_order_number
        ]

        selected_order = db.query(Order).filter(
            Order.id == selected_order_id
        ).first()

        items = get_order_items(
            db,
            selected_order_id
        )

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Order Status",
            selected_order.status.upper()
        )

        col2.metric(
            "Total Products",
            len(items)
        )

        col3.metric(
            "Order Value",
            f"₹{float(selected_order.total_amount or 0):,.2f}"
        )

        st.write("**Products:**")

        item_rows = []

        for item in items:

            product = db.query(Product).filter(
                Product.id == item.product_id
            ).first()

            item_rows.append({

                "Product": (
                    product.name if product else "Unknown"
                ),

                "Quantity": item.quantity,

                "Unit Price": item.unit_price,

                "Total": item.total_price

            })

        if item_rows:

            st.dataframe(
                pd.DataFrame(item_rows),
                use_container_width=True,
                hide_index=True
            )

        st.write("**Associated Shipments:**")

        shipments = db.query(Shipment).filter(
            Shipment.order_id == selected_order_id
        ).order_by(Shipment.id.desc()).all()

        if shipments:

            shipment_rows = []

            for shipment in shipments:

                shipment_rows.append({

                    "Shipment Number": shipment.shipment_number,

                    "Origin": shipment.origin,

                    "Destination": shipment.destination,

                    "Status": shipment.status,

                    "Expected Delivery": (
                        shipment.expected_delivery_date
                    )

                })

            st.dataframe(
                pd.DataFrame(shipment_rows),
                use_container_width=True,
                hide_index=True
            )

        else:

            st.info(
                "No shipments have been generated for this order."
            )

        # ----------------------------------------------------
        # ORDER CANCELLATION
        # ----------------------------------------------------

        if selected_order.status in ("pending", "reserved"):

            st.divider()

            with st.expander("Cancel Customer Order"):

                st.warning(
                    "Cancellation releases active reservations. "
                    "Orders containing fulfilled inventory cannot "
                    "be cancelled through this operation."
                )

                with st.form("cancel_customer_order_form"):

                    reason = st.text_area(
                        "Cancellation Reason"
                    )

                    confirm = st.checkbox(
                        "I confirm this order cancellation."
                    )

                    submitted = st.form_submit_button(
                        "Cancel Order"
                    )

                    if submitted:

                        if not confirm:

                            st.warning(
                                "Please confirm cancellation."
                            )

                        else:

                            try:

                                result = cancel_order(
                                    db=db,
                                    order_id=selected_order_id,
                                    cancellation_reason=reason
                                )

                                st.success(
                                    "Order cancelled successfully."
                                )

                                st.json(result)

                                st.rerun()

                            except Exception as error:

                                st.error(
                                    f"Cancellation failed: {error}"
                                )

    except Exception as error:

        st.error(
            f"Unable to load order history: {error}"
        )

    finally:

        db.close()


# ============================================================
# MAIN ORDERS MANAGEMENT PAGE
# ============================================================

def render_orders_management():

    st.title("📦 Orders Management")

    st.caption(
        "Manage customer orders, inventory allocation, "
        "reservations, fulfilment and shipment generation."
    )

    tab1, tab2, tab3, tab4, tab5, tab6, tab7, tab8 = st.tabs([
        "Overview",
        "Create Order",
        "Add Products",
        "Inventory Allocation",
        "Reservations",
        "Fulfilment",
        "Shipment Generation",
        "Order History"
    ])

    with tab1:
        render_order_overview()

    with tab2:
        render_create_order()

    with tab3:
        render_add_order_items()

    with tab4:
        render_order_allocation()

    with tab5:
        render_order_reservations()

    with tab6:
        render_order_fulfilment()

    with tab7:
        render_order_shipment_generation()

    with tab8:
        render_order_history()
