
import uuid

from sqlalchemy.orm import Session

from datetime import datetime, timezone

import math
from database.models import AuditLog
from utils.authorization import require_permission


from database.models import (
    Order,
    OrderItem,
    OrderReservation,
    Inventory,
    Warehouse,
    Market,
    Product,
    Shipment,
    ShipmentItem,
    Vehicle,
    Driver,
    Employee,
    VehicleAssignment,
    Route
)


def create_shipments_from_order(db: Session, order_id: int):
    """
    Create one shipment per supplying warehouse
    for a fully fulfilled customer order.

    Inventory is NOT deducted here.
    Inventory was already deducted during order fulfilment.
    """

    try:
        order = (
            db.query(Order)
            .filter(Order.id == order_id)
            .with_for_update()
            .first()
        )

        if not order:
            raise ValueError("Order does not exist.")

        if order.status != "fulfilled":
            raise ValueError(
                "Only fully fulfilled orders can generate shipments."
            )

        if not order.market_id:
            raise ValueError(
                "Order must have a destination market."
            )

        market = (
            db.query(Market)
            .filter(Market.id == order.market_id)
            .first()
        )

        if not market:
            raise ValueError("Destination market does not exist.")

        if market.status != "active":
            raise ValueError("Destination market is not active.")

        existing_shipments = (
            db.query(Shipment)
            .filter(Shipment.order_id == order_id)
            .count()
        )

        if existing_shipments:
            raise ValueError(
                "Shipments have already been created for this order."
            )

        order_items = (
            db.query(OrderItem)
            .filter(OrderItem.order_id == order_id)
            .order_by(OrderItem.id)
            .all()
        )

        if not order_items:
            raise ValueError("Order contains no items.")

        # Group fulfilled quantities by supplying warehouse.
        warehouse_shipments = {}

        for order_item in order_items:

            fulfilled_reservations = (
                db.query(OrderReservation, Inventory, Warehouse)
                .join(
                    Inventory,
                    OrderReservation.inventory_id == Inventory.id
                )
                .join(
                    Warehouse,
                    Inventory.warehouse_id == Warehouse.id
                )
                .filter(
                    OrderReservation.order_item_id == order_item.id,
                    OrderReservation.status == "fulfilled"
                )
                .all()
            )

            fulfilled_quantity = sum(
                reservation.quantity
                for reservation, inventory, warehouse
                in fulfilled_reservations
            )

            if fulfilled_quantity < order_item.quantity - 1e-9:
                raise ValueError(
                    f"Order item {order_item.id} is not fully fulfilled."
                )

            if fulfilled_quantity > order_item.quantity + 1e-9:
                raise ValueError(
                    f"Order item {order_item.id} has excess fulfilled quantity."
                )

            for reservation, inventory, warehouse in fulfilled_reservations:

                warehouse_id = warehouse.id

                if warehouse_id not in warehouse_shipments:
                    warehouse_shipments[warehouse_id] = {
                        "warehouse": warehouse,
                        "items": {}
                    }

                product_id = order_item.product_id

                if product_id not in warehouse_shipments[warehouse_id]["items"]:
                    warehouse_shipments[warehouse_id]["items"][product_id] = {
                        "product": db.query(Product)
                        .filter(Product.id == product_id)
                        .first(),
                        "quantity": 0.0
                    }

                warehouse_shipments[warehouse_id]["items"][product_id][
                    "quantity"
                ] += reservation.quantity

        created_shipments = []

        for warehouse_id, shipment_data in warehouse_shipments.items():

            warehouse = shipment_data["warehouse"]

            origin = (
                warehouse.location
                or warehouse.name
                or warehouse.city
            )

            destination = (
                market.location
                or market.name
                or market.city
            )

            total_weight = 0.0
            total_volume = 0.0

            weight_known = True
            volume_known = True

            shipment = Shipment(
                shipment_number=f"SHP-{uuid.uuid4().hex[:10].upper()}",
                order_id=order.id,
                origin=origin,
                destination=destination,
                expected_delivery_date=order.required_delivery_date,
                status="planned"
            )

            db.add(shipment)
            db.flush()

            for product_id, item_data in shipment_data["items"].items():

                product = item_data["product"]
                quantity = item_data["quantity"]

                if not product:
                    raise ValueError(
                        f"Product {product_id} does not exist."
                    )

                if product.unit_weight is None:
                    weight_known = False
                else:
                    if product.unit_weight < 0:
                        raise ValueError("Product weight cannot be negative.")

                    total_weight += product.unit_weight * quantity

                if product.unit_volume is None:
                    volume_known = False
                else:
                    if product.unit_volume < 0:
                        raise ValueError("Product volume cannot be negative.")

                    total_volume += product.unit_volume * quantity

                shipment_item = ShipmentItem(
                    shipment_id=shipment.id,
                    product_id=product.id,
                    quantity=quantity
                )

                db.add(shipment_item)

            shipment.total_weight = (
                total_weight if weight_known else None
            )

            shipment.total_volume = (
                total_volume if volume_known else None
            )

            created_shipments.append({
                "shipment_id": shipment.id,
                "shipment_number": shipment.shipment_number,
                "warehouse_id": warehouse.id,
                "warehouse_name": warehouse.name,
                "origin": origin,
                "destination": destination,
                "total_weight": shipment.total_weight,
                "total_volume": shipment.total_volume
            })

        db.commit()

        return {
            "order_id": order.id,
            "order_number": order.order_number,
            "shipments_created": len(created_shipments),
            "shipments": created_shipments,
            "status": "SUCCESS"
        }

    except Exception:
        db.rollback()
        raise


def recalculate_shipment_dimensions(
    db: Session,
    shipment_id: int
):
    """
    Recalculate shipment weight and volume using current
    product specifications.

    Only planned shipments can be recalculated.

    Existing route, vehicle, order, shipment items and
    other shipment information remain unchanged.
    """

    try:

        shipment = (
            db.query(Shipment)
            .filter(Shipment.id == shipment_id)
            .with_for_update()
            .first()
        )

        if not shipment:
            raise ValueError("Shipment does not exist.")

        if shipment.status != "planned":
            raise ValueError(
                "Only planned shipments can have their "
                "dimensions recalculated."
            )

        shipment_items = (
            db.query(ShipmentItem, Product)
            .outerjoin(
                Product,
                ShipmentItem.product_id == Product.id
            )
            .filter(
                ShipmentItem.shipment_id == shipment.id
            )
            .all()
        )

        if not shipment_items:
            raise ValueError(
                "Shipment has no products to calculate."
            )

        total_weight = 0.0
        total_volume = 0.0

        for item, product in shipment_items:

            if not product:
                raise ValueError(
                    f"Product ID {item.product_id} does not exist."
                )

            if product.unit_weight is None:
                raise ValueError(
                    f"Weight specification is missing for "
                    f"{product.name}."
                )

            if product.unit_volume is None:
                raise ValueError(
                    f"Volume specification is missing for "
                    f"{product.name}."
                )

            if (
                not math.isfinite(product.unit_weight)
                or product.unit_weight < 0
            ):
                raise ValueError(
                    f"Invalid weight specification for {product.name}."
                )

            if (
                not math.isfinite(product.unit_volume)
                or product.unit_volume < 0
            ):
                raise ValueError(
                    f"Invalid volume specification for {product.name}."
                )

            if (
                not math.isfinite(item.quantity)
                or item.quantity <= 0
            ):
                raise ValueError(
                    f"Invalid quantity for {product.name}."
                )

            total_weight += (
                product.unit_weight * item.quantity
            )

            total_volume += (
                product.unit_volume * item.quantity
            )

        if (
            not math.isfinite(total_weight)
            or not math.isfinite(total_volume)
        ):
            raise ValueError(
                "Calculated shipment dimensions are invalid."
            )

        # Update only the two dimension fields.
        shipment.total_weight = total_weight
        shipment.total_volume = total_volume

        db.commit()
        db.refresh(shipment)

        return {
            "status": "SUCCESS",
            "shipment_id": shipment.id,
            "shipment_number": shipment.shipment_number,
            "total_weight": shipment.total_weight,
            "total_volume": shipment.total_volume
        }

    except Exception:
        db.rollback()
        raise



def get_shipment_by_id(db: Session, shipment_id: int):

    return (
        db.query(Shipment)
        .filter(Shipment.id == shipment_id)
        .first()
    )


def get_shipment_by_number(db: Session, shipment_number: str):

    return (
        db.query(Shipment)
        .filter(
            Shipment.shipment_number == shipment_number
        )
        .first()
    )


def get_shipments(
    db: Session,
    status=None,
    order_id=None,
    vehicle_id=None,
    route_id=None
):

    query = db.query(Shipment)

    if status:
        query = query.filter(Shipment.status == status)

    if order_id is not None:
        query = query.filter(Shipment.order_id == order_id)

    if vehicle_id is not None:
        query = query.filter(Shipment.vehicle_id == vehicle_id)

    if route_id is not None:
        query = query.filter(Shipment.route_id == route_id)

    return query.order_by(Shipment.id.desc()).all()


def get_shipment_items(db: Session, shipment_id: int):

    shipment = get_shipment_by_id(db, shipment_id)

    if not shipment:
        raise ValueError("Shipment does not exist.")

    return (
        db.query(ShipmentItem)
        .filter(ShipmentItem.shipment_id == shipment_id)
        .all()
    )





def assign_shipment_vehicle(
    db: Session,
    shipment_id: int,
    vehicle_id: int,
    driver_id: int,
    assigned_by: int
):
    """
    Assign an available vehicle and driver to a planned shipment.
    """

    try:

        require_permission(
            db,
            assigned_by,
            "assign_shipment"
        )




        shipment = (
            db.query(Shipment)
            .filter(Shipment.id == shipment_id)
            .with_for_update()
            .first()
        )

        if not shipment:
            raise ValueError("Shipment does not exist.")

        if shipment.status != "planned":
            raise ValueError(
                "Only planned shipments can receive assignments."
            )

        if shipment.vehicle_id is not None:
            raise ValueError("Shipment already has an assigned vehicle.")

        # Validate vehicle.
        vehicle = (
            db.query(Vehicle)
            .filter(Vehicle.id == vehicle_id)
            .with_for_update()
            .first()
        )

        if not vehicle:
            raise ValueError("Vehicle does not exist.")

        if vehicle.status != "available":
            raise ValueError("Vehicle is not available.")

        if vehicle.maintenance_status != "operational":
            raise ValueError("Vehicle is not operational.")

        # Validate shipment measurements.
        if shipment.total_weight is None:
            raise ValueError("Shipment weight is unknown.")

        if shipment.total_volume is None:
            raise ValueError("Shipment volume is unknown.")

        if vehicle.capacity_weight is None:
            raise ValueError("Vehicle weight capacity is unknown.")

        if vehicle.capacity_volume is None:
            raise ValueError("Vehicle volume capacity is unknown.")

        if shipment.total_weight > vehicle.capacity_weight:
            raise ValueError("Shipment exceeds vehicle weight capacity.")

        if shipment.total_volume > vehicle.capacity_volume:
            raise ValueError("Shipment exceeds vehicle volume capacity.")

        # Validate driver.
        driver = (
            db.query(Driver)
            .filter(Driver.id == driver_id)
            .with_for_update()
            .first()
        )

        if not driver:
            raise ValueError("Driver does not exist.")

        if driver.status != "available":
            raise ValueError("Driver is not available.")

        employee = (
            db.query(Employee)
            .filter(Employee.id == driver.employee_id)
            .first()
        )

        if not employee or employee.status != "active":
            raise ValueError("Driver's employee account is not active.")

        if not driver.license_expiry:
            raise ValueError("Driver licence expiry date is missing.")

        if driver.license_expiry.date() < datetime.now(timezone.utc).date():
            raise ValueError("Driver licence has expired.")

        # Prevent vehicle or driver double-booking.
        active_assignments = (
            db.query(VehicleAssignment)
            .filter(
                VehicleAssignment.status.in_(
                    ["assigned", "in_progress"]
                )
            )
            .all()
        )

        for assignment in active_assignments:

            if assignment.vehicle_id == vehicle_id:
                raise ValueError(
                    "Vehicle is already assigned to another active shipment."
                )

            if assignment.driver_id == driver_id:
                raise ValueError(
                    "Driver is already assigned to another active shipment."
                )



        previous_status = shipment.status
        # Create assignment.
        assignment = VehicleAssignment(
            vehicle_id=vehicle.id,
            driver_id=driver.id,
            shipment_id=shipment.id,
            assignment_start=datetime.now(timezone.utc),
            status="assigned"
        )

        db.add(assignment)

        shipment.vehicle_id = vehicle.id
        shipment.status = "assigned"

        vehicle.status = "assigned"
        driver.status = "assigned"




        db.add(
            AuditLog(
                employee_id=assigned_by,
                action="shipment_vehicle_assigned",
                entity_type="shipment",
                entity_id=shipment.id,
                previous_value=previous_status,
                new_value=shipment.status
            )
        )

        db.commit()

        return {
            "status": "SUCCESS",
            "shipment_id": shipment.id,
            "shipment_number": shipment.shipment_number,
            "vehicle_id": vehicle.id,
            "vehicle_number": vehicle.vehicle_number,
            "driver_id": driver.id,
            "driver_employee": employee.full_name,
            "assignment_id": assignment.id
        }

    except Exception:
        db.rollback()
        raise




def dispatch_shipment(
    db: Session,
    shipment_id: int,
    dispatched_by: int
):
    """
    Dispatch an assigned shipment.
    """

    try:

        require_permission(
            db,
            dispatched_by,
            "dispatch_shipment"
        )



        shipment = (
            db.query(Shipment)
            .filter(Shipment.id == shipment_id)
            .with_for_update()
            .first()
        )

        if not shipment:
            raise ValueError("Shipment does not exist.")

        if shipment.status != "assigned":
            raise ValueError(
                "Only assigned shipments can be dispatched."
            )

        if not shipment.vehicle_id:
            raise ValueError("Shipment has no assigned vehicle.")

        # Validate assigned route.
        if shipment.route_id is None:
            raise ValueError("Shipment has no assigned route.")

        route = (
            db.query(Route)
            .filter(Route.id == shipment.route_id)
            .with_for_update()
            .first()
        )

        if not route:
            raise ValueError("Assigned route does not exist.")

        if route.status != "active":
            raise ValueError("Assigned route is not active.")

        if (
            route.origin.strip().casefold()
            != shipment.origin.strip().casefold()
        ):
            raise ValueError("Route origin does not match shipment origin.")

        if (
            route.destination.strip().casefold()
            != shipment.destination.strip().casefold()
        ):
            raise ValueError(
                "Route destination does not match shipment destination."
            )


        assignment = (
            db.query(VehicleAssignment)
            .filter(
                VehicleAssignment.shipment_id == shipment.id,
                VehicleAssignment.status == "assigned"
            )
            .with_for_update()
            .first()
        )

        if not assignment:
            raise ValueError(
                "Active vehicle and driver assignment not found."
            )

        vehicle = (
            db.query(Vehicle)
            .filter(Vehicle.id == assignment.vehicle_id)
            .first()
        )

        driver = (
            db.query(Driver)
            .filter(Driver.id == assignment.driver_id)
            .first()
        )

        if not vehicle or not driver:
            raise ValueError(
                "Assigned vehicle or driver does not exist."
            )

        if vehicle.status != "assigned":
            raise ValueError("Vehicle assignment status is invalid.")

        if driver.status != "assigned":
            raise ValueError("Driver assignment status is invalid.")

                # Capture previous status for audit.
        previous_status = shipment.status

        # Dispatch shipment.
        shipment.status = "in_transit"
        shipment.dispatch_date = datetime.now(timezone.utc)

        # Update assignment.
        assignment.status = "in_progress"

        db.flush()

        # Update order only when every shipment is dispatched.
        if shipment.order_id:

            order = (
                db.query(Order)
                .filter(Order.id == shipment.order_id)
                .with_for_update()
                .first()
            )

            if order:

                order_shipments = (
                    db.query(Shipment)
                    .filter(Shipment.order_id == order.id)
                    .all()
                )

                all_dispatched = all(
                    item.status in ["in_transit", "delivered"]
                    for item in order_shipments
                )

                if all_dispatched:
                    order.status = "shipped"

        # Record shipment dispatch.
        db.add(
            AuditLog(
                employee_id=dispatched_by,
                action="shipment_dispatched",
                entity_type="shipment",
                entity_id=shipment.id,
                previous_value=previous_status,
                new_value=shipment.status
            )
        )

        db.commit()

        return {
            "status": "SUCCESS",
            "shipment_id": shipment.id,
            "shipment_number": shipment.shipment_number,
            "shipment_status": shipment.status,
            "vehicle_number": vehicle.vehicle_number,
            "driver_name": driver.employee.full_name,
            "dispatch_date": shipment.dispatch_date
        }

    except Exception:
        db.rollback()
        raise

def deliver_shipment(
    db: Session,
    shipment_id: int,
    delivered_by: int,
    actual_cost: float = None
):
    """
    Complete delivery of an in-transit shipment.

    Shipment delivery is committed before notification creation.
    Notification failures do not undo a successful delivery.
    """

    try:

        require_permission(
            db,
            delivered_by,
            "deliver_shipment"
        )

        shipment = (
            db.query(Shipment)
            .filter(Shipment.id == shipment_id)
            .with_for_update()
            .first()
        )

        if not shipment:
            raise ValueError("Shipment does not exist.")

        if shipment.status != "in_transit":
            raise ValueError(
                "Only in-transit shipments can be delivered."
            )

        if actual_cost is not None and actual_cost < 0:
            raise ValueError("Actual cost cannot be negative.")

        assignment = (
            db.query(VehicleAssignment)
            .filter(
                VehicleAssignment.shipment_id == shipment.id,
                VehicleAssignment.status == "in_progress"
            )
            .with_for_update()
            .first()
        )

        if not assignment:
            raise ValueError(
                "Active shipment assignment not found."
            )

        vehicle = (
            db.query(Vehicle)
            .filter(Vehicle.id == assignment.vehicle_id)
            .first()
        )

        driver = (
            db.query(Driver)
            .filter(Driver.id == assignment.driver_id)
            .first()
        )

        if not vehicle or not driver:
            raise ValueError(
                "Assigned vehicle or driver does not exist."
            )

        # Validate the employee confirming delivery.
        delivery_employee = (
            db.query(Employee)
            .filter(Employee.id == delivered_by)
            .first()
        )

        if not delivery_employee:
            raise ValueError(
                "Delivery-confirming employee does not exist."
            )

        # Drivers can only confirm their own assigned shipments.
        if delivery_employee.role == "driver":

            if driver.employee_id != delivered_by:
                raise ValueError(
                    "Drivers can only confirm their own assigned shipments."
                )

        # Capture previous status for audit.
        previous_status = shipment.status

        # Complete shipment.
        delivery_time = datetime.now(timezone.utc)

        shipment.status = "delivered"
        shipment.actual_delivery_date = delivery_time

        if actual_cost is not None:
            shipment.actual_cost = actual_cost

        # Complete assignment.
        assignment.status = "completed"
        assignment.assignment_end = delivery_time

        # Release resources.
        vehicle.status = "available"
        driver.status = "available"

        db.flush()

        # Update order only when all shipments are delivered.
        if shipment.order_id:

            order = (
                db.query(Order)
                .filter(Order.id == shipment.order_id)
                .with_for_update()
                .first()
            )

            if order:

                order_shipments = (
                    db.query(Shipment)
                    .filter(Shipment.order_id == order.id)
                    .all()
                )

                all_delivered = all(
                    item.status == "delivered"
                    for item in order_shipments
                )

                if all_delivered:
                    order.status = "delivered"

        # Record shipment delivery.
        db.add(
            AuditLog(
                employee_id=delivered_by,
                action="shipment_delivered",
                entity_type="shipment",
                entity_id=shipment.id,
                previous_value=previous_status,
                new_value=shipment.status
            )
        )

        # Commit the actual delivery first.
        db.commit()

        # Preserve the delivery result independently of notifications.
        delivery_result = {
            "status": "SUCCESS",
            "shipment_id": shipment.id,
            "shipment_number": shipment.shipment_number,
            "shipment_status": shipment.status,
            "actual_delivery_date": shipment.actual_delivery_date,
            "actual_cost": shipment.actual_cost,
            "vehicle_number": vehicle.vehicle_number,
            "vehicle_status": vehicle.status,
            "driver_status": driver.status,
            "assignment_status": assignment.status
        }

    except Exception:
        db.rollback()
        raise

    # --------------------------------------------------
    # POST-COMMIT NOTIFICATION
    # --------------------------------------------------

    try:

        from database.shipment_notification_service import (
            notify_shipment_delivered
        )

        notifications = notify_shipment_delivered(
            db,
            shipment_id
        )

        delivery_result["notification_status"] = "SUCCESS"
        delivery_result["notifications_created"] = len(
            notifications
        )

    except Exception as notification_error:

        # Notification failure must not undo the committed delivery.
        db.rollback()

        delivery_result["notification_status"] = "FAILED"
        delivery_result["notifications_created"] = 0
        delivery_result["notification_error"] = str(
            notification_error
        )

    return delivery_result
