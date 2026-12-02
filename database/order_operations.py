from sqlalchemy.orm import Session
from sqlalchemy import func

from database.models import (
    Order,
    OrderItem,
    Product,
    Market,
    Inventory,
    Warehouse,
    InventoryTransfer,
    OrderReservation,
    InventoryMovement
)
import uuid
import math



# ==========================================
# ORDER STATUS MANAGEMENT
# ==========================================

def update_order_status(
    db: Session,
    order_id: int
):
    """
    Automatically determines the overall order status
    from the reservation and fulfilment history
    of all order items.

    This function does not commit.
    The calling operation controls the transaction.
    """

    order = db.query(Order).filter(
        Order.id == order_id
    ).first()

    if not order:
        raise ValueError("Order does not exist.")


    # Do not overwrite terminal order statuses

    if order.status in (
        "cancelled",
        "shipped",
        "delivered"
    ):
        return order.status

    items = db.query(OrderItem).filter(
        OrderItem.order_id == order_id
    ).all()

    if not items:
        order.status = "pending"
        return order.status

    all_fulfilled = True
    all_reserved_or_fulfilled = True
    any_fulfilled = False

    tolerance = 0.000001

    for item in items:

        reservations = db.query(OrderReservation).filter(
            OrderReservation.order_item_id == item.id
        ).all()

        fulfilled_quantity = sum(
            float(r.quantity)
            for r in reservations
            if r.status == "fulfilled"
        )

        active_quantity = sum(
            float(r.quantity)
            for r in reservations
            if r.status == "active"
        )

        required_quantity = float(item.quantity)

        if fulfilled_quantity > tolerance:
            any_fulfilled = True

        item_fulfilled = (
            fulfilled_quantity + tolerance >= required_quantity
        )

        item_reserved = (
            fulfilled_quantity + active_quantity + tolerance
            >= required_quantity
        )

        if not item_fulfilled:
            all_fulfilled = False

        if not item_reserved:
            all_reserved_or_fulfilled = False


    if all_fulfilled:

        order.status = "fulfilled"

    elif any_fulfilled:

        order.status = "partially_fulfilled"

    elif all_reserved_or_fulfilled:

        order.status = "reserved"

    else:

        order.status = "pending"

    return order.status






# ==========================================
# CUSTOMER ORDER MANAGEMENT
# ==========================================


def create_order(
    db: Session,
    market_id: int,
    required_delivery_date=None,
    remarks=None
):
    """
    Creates a new customer order.

    Creating an order does not reserve or deduct inventory.
    """

    try:

        # 1. Validate market

        market = db.query(Market).filter(
            Market.id == market_id
        ).first()

        if not market:
            raise ValueError("Market does not exist.")

        if market.status != "active":
            raise ValueError("Market is not active.")

        # 2. Generate unique order number

        order_number = (
            f"ORD-{uuid.uuid4().hex[:10].upper()}"
        )

        # 3. Create order

        order = Order(
            order_number=order_number,
            market_id=market_id,
            required_delivery_date=required_delivery_date,
            status="pending",
            total_amount=0,
            remarks=remarks
        )

        db.add(order)

        db.commit()

        db.refresh(order)

        return order

    except Exception:

        db.rollback()

        raise


# ==========================================
# ADD ORDER ITEMS
# ==========================================


def add_order_item(
    db: Session,
    order_id: int,
    product_id: int,
    quantity: float,
    unit_price: float
):
    """
    Adds a product to an existing pending order.

    Unit price is explicitly supplied because Product.unit_cost
    is not necessarily the customer selling price.
    """

    try:

        # 1. Validate quantity and price

        if not math.isfinite(quantity) or quantity <= 0:
            raise ValueError(
                "Order quantity must be greater than zero."
            )

        if not math.isfinite(unit_price) or unit_price < 0:
            raise ValueError(
                "Unit price cannot be negative."
            )

        # 2. Retrieve and lock order

        order = db.query(Order).filter(
            Order.id == order_id
        ).with_for_update().first()

        if not order:
            raise ValueError("Order does not exist.")

        if order.status != "pending":
            raise ValueError(
                "Items can only be added to pending orders."
            )

        # 3. Validate product

        product = db.query(Product).filter(
            Product.id == product_id
        ).first()

        if not product:
            raise ValueError("Product does not exist.")

        if product.status != "active":
            raise ValueError("Product is not active.")

        # 4. Prevent duplicate product lines

        existing_item = db.query(OrderItem).filter(
            OrderItem.order_id == order_id,
            OrderItem.product_id == product_id
        ).first()

        if existing_item:
            raise ValueError(
                "Product already exists in this order."
            )

        # 5. Calculate item total

        total_price = quantity * unit_price

        # 6. Create order item

        order_item = OrderItem(
            order_id=order_id,
            product_id=product_id,
            quantity=quantity,
            unit_price=unit_price,
            total_price=total_price
        )

        db.add(order_item)

        db.flush()

        # 7. Recalculate order total

        order.total_amount = calculate_order_total(
            db,
            order_id
        )

        # 8. Commit

        db.commit()

        db.refresh(order_item)

        return order_item

    except Exception:

        db.rollback()

        raise


# ==========================================
# ORDER TOTAL CALCULATION
# ==========================================


def calculate_order_total(
    db: Session,
    order_id: int
):
    """
    Calculates the total monetary value of an order.
    """

    order = db.query(Order).filter(
        Order.id == order_id
    ).first()

    if not order:
        raise ValueError("Order does not exist.")

    total = db.query(
        func.coalesce(
            func.sum(OrderItem.total_price),
            0
        )
    ).filter(
        OrderItem.order_id == order_id
    ).scalar()

    return float(total)




# ==========================================
# ORDER RETRIEVAL AND MONITORING
# ==========================================


def get_order_by_id(db: Session, order_id: int):

    return db.query(Order).filter(
        Order.id == order_id
    ).first()


def get_order_by_number(db: Session, order_number: str):

    return db.query(Order).filter(
        Order.order_number == order_number
    ).first()


def get_orders(
    db: Session,
    status=None,
    market_id=None
):
    """
    Retrieves customer orders with optional filters.
    """

    query = db.query(Order)

    if status is not None:

        query = query.filter(
            Order.status == status
        )

    if market_id is not None:

        query = query.filter(
            Order.market_id == market_id
        )

    return query.order_by(
        Order.order_date.desc(),
        Order.id.desc()
    ).all()


def get_order_items(db: Session, order_id: int):

    order = get_order_by_id(db, order_id)

    if not order:
        raise ValueError("Order does not exist.")

    return db.query(OrderItem).filter(
        OrderItem.order_id == order_id
    ).all()


# ==========================================
# INVENTORY AVAILABILITY ENGINE
# ==========================================


def get_warehouse_inventory_availability(
    db: Session,
    product_id: int,
    warehouse_id: int
):
    """
    Calculates stock available for new customer orders
    in a specific warehouse.
    """

    product = db.query(Product).filter(
        Product.id == product_id
    ).first()

    if not product:
        raise ValueError("Product does not exist.")

    warehouse = db.query(Warehouse).filter(
        Warehouse.id == warehouse_id
    ).first()

    if not warehouse:
        raise ValueError("Warehouse does not exist.")

    if warehouse.status != "active":
        raise ValueError("Warehouse is not active.")

    inventory = db.query(Inventory).filter(
        Inventory.product_id == product_id,
        Inventory.warehouse_id == warehouse_id
    ).first()

    if inventory is None:
        physical_stock = 0.0
        reserved_stock = 0.0
        damaged_stock = 0.0

    else:
        physical_stock = inventory.quantity_available or 0
        reserved_stock = inventory.quantity_reserved or 0
        damaged_stock = inventory.quantity_damaged or 0

    # Account for outbound transfers that have
    # been requested or approved but not dispatched.

    active_transfers = db.query(
        InventoryTransfer
    ).filter(
        InventoryTransfer.product_id == product_id,
        InventoryTransfer.source_warehouse_id == warehouse_id,
        InventoryTransfer.status.in_([
            "pending_approval",
            "approved"
        ])
    ).all()

    transfer_committed = sum(
        transfer.quantity for transfer in active_transfers
    )

    available_to_promise = max(
        0.0,
        physical_stock
        - reserved_stock
        - damaged_stock
        - transfer_committed
    )

    return {
        "product_id": product_id,
        "warehouse_id": warehouse_id,
        "warehouse_name": warehouse.name,
        "physical_stock": physical_stock,
        "reserved_stock": reserved_stock,
        "damaged_stock": damaged_stock,
        "transfer_committed": transfer_committed,
        "available_to_promise": available_to_promise
    }


def get_network_inventory_availability(
    db: Session,
    product_id: int
):
    """
    Calculates available stock across all active warehouses.
    """

    product = db.query(Product).filter(
        Product.id == product_id
    ).first()

    if not product:
        raise ValueError("Product does not exist.")

    warehouses = db.query(Warehouse).filter(
        Warehouse.status == "active"
    ).order_by(Warehouse.id).all()

    warehouse_results = []

    total_physical = 0.0
    total_reserved = 0.0
    total_damaged = 0.0
    total_transfer_committed = 0.0
    total_available = 0.0

    for warehouse in warehouses:

        availability = get_warehouse_inventory_availability(
            db=db,
            product_id=product_id,
            warehouse_id=warehouse.id
        )

        warehouse_results.append(availability)

        total_physical += availability["physical_stock"]
        total_reserved += availability["reserved_stock"]
        total_damaged += availability["damaged_stock"]
        total_transfer_committed += availability["transfer_committed"]
        total_available += availability["available_to_promise"]

    return {
        "product_id": product_id,
        "product_name": product.name,
        "warehouses": warehouse_results,
        "total_physical_stock": total_physical,
        "total_reserved_stock": total_reserved,
        "total_damaged_stock": total_damaged,
        "total_transfer_committed": total_transfer_committed,
        "total_available_to_promise": total_available
    }



# ==========================================
# ORDER ITEM ALLOCATION ENGINE
# ==========================================


def generate_order_item_allocation_plan(
    db: Session,
    order_item_id: int
):
    """
    Generates a warehouse allocation plan
    for one customer order item.

    Does not modify or reserve inventory.
    """

    order_item = db.query(OrderItem).filter(
        OrderItem.id == order_item_id
    ).first()

    if not order_item:
        raise ValueError("Order item does not exist.")

    order = db.query(Order).filter(
        Order.id == order_item.order_id
    ).first()

    if not order:
        raise ValueError("Associated order does not exist.")

    if order.status != "pending":
        raise ValueError(
            "Allocation is only allowed for pending orders."
        )

    required_quantity = float(order_item.quantity)

    if not math.isfinite(required_quantity) or required_quantity <= 0:
        raise ValueError("Invalid order quantity.")

    network = get_network_inventory_availability(
        db=db,
        product_id=order_item.product_id
    )

    warehouses = sorted(
        network["warehouses"],
        key=lambda item: (
            -item["available_to_promise"],
            item["warehouse_id"]
        )
    )

    remaining_quantity = required_quantity
    allocations = []

    for warehouse in warehouses:

        available_quantity = warehouse["available_to_promise"]

        if available_quantity <= 0:
            continue

        allocated_quantity = min(
            available_quantity,
            remaining_quantity
        )

        if allocated_quantity > 0:

            allocations.append({
                "warehouse_id": warehouse["warehouse_id"],
                "warehouse_name": warehouse["warehouse_name"],
                "quantity": allocated_quantity
            })

            remaining_quantity -= allocated_quantity

        if remaining_quantity <= 0.000001:
            remaining_quantity = 0.0
            break

    if remaining_quantity == 0:

        status = "FULLY_FULFILLABLE"

    elif allocations:

        status = "PARTIALLY_FULFILLABLE"

    else:

        status = "NO_STOCK_AVAILABLE"

    return {
        "order_id": order.id,
        "order_number": order.order_number,
        "order_item_id": order_item.id,
        "product_id": order_item.product_id,
        "product_name": network["product_name"],
        "required_quantity": required_quantity,
        "allocated_quantity": required_quantity - remaining_quantity,
        "remaining_quantity": remaining_quantity,
        "allocations": allocations,
        "status": status
    }



# ==========================================
# ORDER INVENTORY RESERVATION
# ==========================================

def reserve_order_item(
    db: Session,
    order_item_id: int,
    commit: bool = True
):
    """
    Reserves inventory across warehouses for one order item.

    Physical stock is not deducted.
    Only quantity_reserved is increased.

    Only fully fulfillable items can be reserved.
    """

    try:

        # 1. Find order item

        order_item = db.query(OrderItem).filter(
            OrderItem.id == order_item_id
        ).first()

        if not order_item:
            raise ValueError("Order item does not exist.")

        # 2. Find associated order

        order = db.query(Order).filter(
            Order.id == order_item.order_id
        ).first()

        if not order:
            raise ValueError("Associated order does not exist.")

        if order.status not in ("pending", "reserved"):
            raise ValueError(
                "This order cannot accept new reservations."
            )

        # 3. Prevent duplicate active reservations

        existing_reservation = db.query(OrderReservation).filter(
            OrderReservation.order_item_id == order_item_id,
            OrderReservation.status == "active"
        ).first()

        if existing_reservation:
            raise ValueError(
                "This order item already has an active reservation."
            )

        # 4. Generate allocation plan

        allocation_plan = generate_order_item_allocation_plan(
            db=db,
            order_item_id=order_item_id
        )

        if allocation_plan["status"] != "FULLY_FULFILLABLE":
            raise ValueError(
                "Insufficient inventory. Full reservation is not possible."
            )

        # 5. Revalidate and lock inventory rows

        reservations_created = []
        total_reserved = 0.0

        for allocation in allocation_plan["allocations"]:

            warehouse_id = allocation["warehouse_id"]
            requested_quantity = float(allocation["quantity"])

            inventory = db.query(Inventory).filter(
                Inventory.product_id == order_item.product_id,
                Inventory.warehouse_id == warehouse_id
            ).with_for_update().first()

            if inventory is None:
                raise ValueError(
                    "Inventory record disappeared during reservation."
                )

            # Recalculate current availability

            availability = get_warehouse_inventory_availability(
                db=db,
                product_id=order_item.product_id,
                warehouse_id=warehouse_id
            )

            if availability["available_to_promise"] + 0.000001 < requested_quantity:
                raise ValueError(
                    "Inventory changed. Reservation cannot be completed."
                )

            # 6. Increase reserved quantity

            inventory.quantity_reserved = (
                float(inventory.quantity_reserved or 0)
                + requested_quantity
            )

            # 7. Create reservation record

            reservation = OrderReservation(
                order_item_id=order_item_id,
                inventory_id=inventory.id,
                quantity=requested_quantity,
                status="active"
            )

            db.add(reservation)

            reservations_created.append({
                "warehouse_id": warehouse_id,
                "warehouse_name": allocation["warehouse_name"],
                "inventory_id": inventory.id,
                "quantity": requested_quantity
            })

            total_reserved += requested_quantity

        # 8. Flush pending reservation records

        db.flush()

        # 9. Update overall order status

        update_order_status(db, order.id)

        # 9. Commit only when requested

        if commit:
            db.commit()
        return {
            "order_id": order.id,
            "order_number": order.order_number,
            "order_item_id": order_item_id,
            "product_id": order_item.product_id,
            "required_quantity": float(order_item.quantity),
            "reserved_quantity": total_reserved,
            "status": "RESERVED",
            "reservations": reservations_created
        }

    except Exception:

        db.rollback()
        raise



# ==========================================
# RESERVE ENTIRE CUSTOMER ORDER
# ==========================================

def reserve_entire_order(
    db: Session,
    order_id: int
):
    """
    Reserves every item in an order within one transaction.
    """

    try:
        order = db.query(Order).filter(
            Order.id == order_id
        ).with_for_update().first()

        if not order:
            raise ValueError("Order does not exist.")

        if order.status not in ("pending", "reserved"):
            raise ValueError(
                "Order cannot be reserved in its current status."
            )

        items = db.query(OrderItem).filter(
            OrderItem.order_id == order_id
        ).order_by(OrderItem.id).all()

        if not items:
            raise ValueError("Order contains no items.")

        results = []

        for item in items:

            existing = db.query(OrderReservation).filter(
                OrderReservation.order_item_id == item.id,
                OrderReservation.status == "active"
            ).first()

            if existing:
                raise ValueError(
                    f"Order item {item.id} already has an active reservation."
                )

            result = reserve_order_item(
                db=db,
                order_item_id=item.id,
                commit=False
            )

            results.append(result)

        update_order_status(db, order_id)

        db.commit()

        return {
            "order_id": order_id,
            "order_number": order.order_number,
            "status": order.status,
            "items_reserved": len(results),
            "reservation_results": results
        }

    except Exception:
        db.rollback()
        raise




# ==========================================
# ORDER RESERVATION RELEASE
# ==========================================

def release_order_item_reservation(
    db: Session,
    order_item_id: int
):
    """
    Releases all active inventory reservations
    associated with one order item.

    Physical inventory is not modified.
    Reserved quantities are reduced.
    """

    from datetime import datetime, timezone

    try:

        # 1. Validate order item

        order_item = db.query(OrderItem).filter(
            OrderItem.id == order_item_id
        ).first()

        if not order_item:
            raise ValueError("Order item does not exist.")

        # 2. Retrieve active reservations

        reservations = db.query(OrderReservation).filter(
            OrderReservation.order_item_id == order_item_id,
            OrderReservation.status == "active"
        ).with_for_update().all()

        if not reservations:
            raise ValueError(
                "No active reservations exist for this order item."
            )

        released_quantity = 0.0
        released_records = []

        # 3. Release each reservation

        for reservation in reservations:

            inventory = db.query(Inventory).filter(
                Inventory.id == reservation.inventory_id
            ).with_for_update().first()

            if not inventory:
                raise ValueError(
                    "Associated inventory record does not exist."
                )

            reserved_quantity = float(reservation.quantity)

            current_reserved = float(
                inventory.quantity_reserved or 0
            )

            # 4. Validate reserved stock

            if reserved_quantity <= 0:
                raise ValueError(
                    "Invalid reservation quantity."
                )

            if current_reserved + 0.000001 < reserved_quantity:
                raise ValueError(
                    "Inventory reserved quantity is inconsistent."
                )

            # 5. Restore available-to-promise stock

            inventory.quantity_reserved = (
                current_reserved - reserved_quantity
            )

            # Avoid tiny floating-point negative values

            if abs(inventory.quantity_reserved) < 0.000001:
                inventory.quantity_reserved = 0.0

            # 6. Update reservation lifecycle

            reservation.status = "released"

            reservation.released_at = datetime.now(timezone.utc)

            released_quantity += reserved_quantity

            released_records.append({
                "reservation_id": reservation.id,
                "inventory_id": inventory.id,
                "warehouse_id": inventory.warehouse_id,
                "released_quantity": reserved_quantity
            })

        # 7. Commit all releases together
        order = db.query(Order).filter(
            Order.id == order_item.order_id
        ).first()

        update_order_status(db, order.id)
        db.commit()

        return {
            "order_item_id": order_item_id,
            "released_quantity": released_quantity,
            "released_reservation_count": len(released_records),
            "status": "RELEASED",
            "reservations": released_records
        }

    except Exception:

        db.rollback()
        raise



# ==========================================
# ORDER ITEM FULFILMENT
# ==========================================

def fulfil_order_item(
    db: Session,
    order_item_id: int,
    commit: bool = True
):
    """
    Fulfils one customer order item using active reservations.

    Physical inventory is deducted.
    Reserved inventory is released.
    Reservations are marked fulfilled.
    Inventory movements are recorded.
    """

    from datetime import datetime, timezone

    try:

        # 1. Validate order item

        order_item = db.query(OrderItem).filter(
            OrderItem.id == order_item_id
        ).first()

        if not order_item:
            raise ValueError("Order item does not exist.")

        # 2. Validate associated order

        order = db.query(Order).filter(
            Order.id == order_item.order_id
        ).first()

        if not order:
            raise ValueError("Associated order does not exist.")

        if order.status not in (
            "pending",
            "reserved",
            "partially_fulfilled"
        ):
            raise ValueError(
                "This order cannot be fulfilled in its current status."
            )

        # 3. Retrieve active reservations

        reservations = db.query(OrderReservation).filter(
            OrderReservation.order_item_id == order_item_id,
            OrderReservation.status == "active"
        ).with_for_update().all()

        if not reservations:
            raise ValueError(
                "No active reservations available for fulfilment."
            )

        # 4. Validate total reserved quantity

        total_reserved = sum(
            float(reservation.quantity)
            for reservation in reservations
        )

        required_quantity = float(order_item.quantity)

        if abs(total_reserved - required_quantity) > 0.000001:
            raise ValueError(
                "Reserved quantity does not match order quantity."
            )

        fulfilled_records = []
        total_fulfilled = 0.0

        # 5. Fulfil each reservation

        for reservation in reservations:

            inventory = db.query(Inventory).filter(
                Inventory.id == reservation.inventory_id
            ).with_for_update().first()

            if not inventory:
                raise ValueError(
                    "Associated inventory record does not exist."
                )

            quantity = float(reservation.quantity)

            physical_stock = float(
                inventory.quantity_available or 0
            )

            reserved_stock = float(
                inventory.quantity_reserved or 0
            )

            # 6. Validate inventory

            if quantity <= 0:
                raise ValueError(
                    "Invalid reservation quantity."
                )

            if physical_stock + 0.000001 < quantity:
                raise ValueError(
                    "Insufficient physical inventory for fulfilment."
                )

            if reserved_stock + 0.000001 < quantity:
                raise ValueError(
                    "Insufficient reserved inventory for fulfilment."
                )

            # 7. Deduct physical inventory

            inventory.quantity_available = (
                physical_stock - quantity
            )

            # 8. Release reserved quantity

            inventory.quantity_reserved = (
                reserved_stock - quantity
            )

            if abs(inventory.quantity_available) < 0.000001:
                inventory.quantity_available = 0.0

            if abs(inventory.quantity_reserved) < 0.000001:
                inventory.quantity_reserved = 0.0

            # 9. Mark reservation fulfilled

            reservation.status = "fulfilled"

            reservation.fulfilled_at = datetime.now(timezone.utc)

            # 10. Record inventory movement

            movement = InventoryMovement(
                product_id=order_item.product_id,
                warehouse_id=inventory.warehouse_id,
                movement_type="order_dispatch",
                quantity=quantity,
                reference_type="order_item",
                reference_id=order_item_id,
                remarks="Customer order item fulfilled"
            )

            db.add(movement)

            fulfilled_records.append({
                "reservation_id": reservation.id,
                "inventory_id": inventory.id,
                "warehouse_id": inventory.warehouse_id,
                "fulfilled_quantity": quantity
            })

            total_fulfilled += quantity

        # 11. Update overall order status

        update_order_status(db, order.id)

        # 12. Commit only when requested

        if commit:
            db.commit()

        return {
            "order_id": order.id,
            "order_number": order.order_number,
            "order_item_id": order_item_id,
            "product_id": order_item.product_id,
            "required_quantity": required_quantity,
            "fulfilled_quantity": total_fulfilled,
            "status": "FULFILLED",
            "fulfilment_records": fulfilled_records
        }

    except Exception:

        db.rollback()
        raise


# ==========================================
# FULFIL ENTIRE CUSTOMER ORDER
# ==========================================

def fulfil_entire_order(
    db: Session,
    order_id: int
):
    """
    Fulfils all remaining reserved items in an order
    within one database transaction.

    If any item fails, all changes are rolled back.
    """

    try:

        # 1. Retrieve and lock order

        order = db.query(Order).filter(
            Order.id == order_id
        ).with_for_update().first()

        if not order:
            raise ValueError("Order does not exist.")

        if order.status not in (
            "pending",
            "reserved",
            "partially_fulfilled"
        ):
            raise ValueError(
                "Order cannot be fulfilled in its current status."
            )

        # 2. Retrieve order items

        items = db.query(OrderItem).filter(
            OrderItem.order_id == order_id
        ).order_by(OrderItem.id).all()

        if not items:
            raise ValueError("Order contains no items.")

        results = []
        already_fulfilled = 0

        # 3. Process every order item

        for item in items:

            reservations = db.query(
                OrderReservation
            ).filter(
                OrderReservation.order_item_id == item.id
            ).all()

            fulfilled_quantity = sum(
                float(r.quantity)
                for r in reservations
                if r.status == "fulfilled"
            )

            active_quantity = sum(
                float(r.quantity)
                for r in reservations
                if r.status == "active"
            )

            required_quantity = float(item.quantity)

            # Skip items already fully fulfilled

            if fulfilled_quantity >= required_quantity - 0.000001:
                already_fulfilled += 1
                continue

            # Remaining items must be fully reserved

            if abs(
                active_quantity
                - (required_quantity - fulfilled_quantity)
            ) > 0.000001:
                raise ValueError(
                    f"Order item {item.id} is not fully reserved."
                )

            # 4. Fulfil without committing individually

            result = fulfil_order_item(
                db=db,
                order_item_id=item.id,
                commit=False
            )

            results.append(result)

        # 5. Update order status

        update_order_status(db, order_id)

        # 6. Commit everything together

        db.commit()

        return {
            "order_id": order_id,
            "order_number": order.order_number,
            "status": order.status,
            "items_fulfilled": len(results),
            "items_already_fulfilled": already_fulfilled,
            "fulfilment_results": results
        }

    except Exception:

        db.rollback()
        raise




# ==========================================
# CANCEL ENTIRE CUSTOMER ORDER
# ==========================================

def cancel_order(
    db: Session,
    order_id: int,
    cancellation_reason: str = None
):
    """
    Cancels a pending or reserved customer order.

    Releases all active inventory reservations.
    Does not modify physical inventory.

    Orders with fulfilled quantities cannot be cancelled
    through this operation.
    """

    from datetime import datetime, timezone

    try:

        # 1. Retrieve and lock order

        order = db.query(Order).filter(
            Order.id == order_id
        ).with_for_update().first()

        if not order:
            raise ValueError("Order does not exist.")

        if order.status not in ("pending", "reserved"):
            raise ValueError(
                "Only pending or fully reserved orders can be cancelled."
            )

        # 2. Retrieve all order items

        items = db.query(OrderItem).filter(
            OrderItem.order_id == order_id
        ).order_by(OrderItem.id).all()

        if not items:
            raise ValueError("Order contains no items.")

        item_ids = [item.id for item in items]

        # 3. Prevent cancellation if anything was fulfilled

        fulfilled_reservations = db.query(
            OrderReservation
        ).filter(
            OrderReservation.order_item_id.in_(item_ids),
            OrderReservation.status == "fulfilled"
        ).first()

        if fulfilled_reservations:
            raise ValueError(
                "Order contains fulfilled inventory. "
                "Use the returns process instead."
            )

        # 4. Retrieve all active reservations

        reservations = db.query(
            OrderReservation
        ).filter(
            OrderReservation.order_item_id.in_(item_ids),
            OrderReservation.status == "active"
        ).with_for_update().all()

        released_quantity = 0.0
        released_count = 0

        # 5. Release every active reservation

        for reservation in reservations:

            inventory = db.query(Inventory).filter(
                Inventory.id == reservation.inventory_id
            ).with_for_update().first()

            if not inventory:
                raise ValueError(
                    "Associated inventory record does not exist."
                )

            quantity = float(reservation.quantity)

            current_reserved = float(
                inventory.quantity_reserved or 0
            )

            if quantity <= 0:
                raise ValueError(
                    "Invalid reservation quantity."
                )

            if current_reserved + 0.000001 < quantity:
                raise ValueError(
                    "Inventory reserved quantity is inconsistent."
                )

            inventory.quantity_reserved = (
                current_reserved - quantity
            )

            if abs(inventory.quantity_reserved) < 0.000001:
                inventory.quantity_reserved = 0.0

            reservation.status = "released"
            reservation.released_at = datetime.now(timezone.utc)

            released_quantity += quantity
            released_count += 1

        # 6. Mark order as cancelled

        order.status = "cancelled"

        # 7. Record cancellation reason

        if cancellation_reason:
            reason = cancellation_reason.strip()

            if reason:
                existing_remarks = order.remarks or ""

                order.remarks = (
                    existing_remarks
                    + f"\nCancellation reason: {reason}"
                ).strip()

        # 8. Commit everything together

        db.commit()

        return {
            "order_id": order.id,
            "order_number": order.order_number,
            "status": "CANCELLED",
            "released_quantity": released_quantity,
            "released_reservation_count": released_count
        }

    except Exception:

        db.rollback()
        raise
