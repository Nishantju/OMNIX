from datetime import timedelta

from sqlalchemy.orm import Session

from database.models import (
    Shipment,
    Employee,
    Driver,
    VehicleAssignment
)

from database.shipment_tracking import (
    get_shipment_tracking,
    get_active_shipments
)

from database.notification_operations import (
    create_notification,
    create_notifications_for_roles
)


# ==========================================================
# NOTIFICATION CONFIGURATION
# ==========================================================

MANAGEMENT_ROLES = [
    "admin",
    "manager",
    "dispatcher"
]


# ==========================================================
# 1. APPROACHING DEADLINE NOTIFICATIONS
# ==========================================================

def notify_approaching_deadlines(
    db: Session,
    threshold_hours: float = 2.0
):
    """
    Notify managers and dispatchers when a shipment is
    approaching its customer delivery deadline.

    Conditions:
        - Shipment must be in transit.
        - Customer deadline must exist.
        - Deadline must be in the future.
        - Deadline must be within the configured threshold.
        - Calculated ETA must not predict a delay.

    Duplicate notifications are prevented per shipment.
    """

    if threshold_hours <= 0:
        raise ValueError(
            "Deadline threshold must be greater than zero."
        )

    active_shipments = get_active_shipments(db)

    created_notifications = []

    current_time = (
        active_shipments[0]["dispatch_date"]
        if False else None
    )

    # Use the current UTC time from the tracking module.
    from database.shipment_tracking import get_current_time

    current_time = get_current_time()

    for tracking in active_shipments:

        deadline = tracking["customer_delivery_deadline"]

        if deadline is None:
            continue

        remaining_time = deadline - current_time

        # Deadline has already passed.
        if remaining_time.total_seconds() <= 0:
            continue

        # Deadline is outside the warning window.
        if remaining_time > timedelta(hours=threshold_hours):
            continue

        # Do not classify a projected delay as approaching deadline.
        if tracking["projected_late"]:
            continue

        notifications = create_notifications_for_roles(
            db=db,
            roles=["manager", "dispatcher"],
            title="Shipment Approaching Delivery Deadline",
            message=(
                f"Shipment {tracking['shipment_number']} "
                f"is approaching its customer delivery deadline. "
                f"Destination: {tracking['destination']}. "
                f"Estimated arrival: {tracking['estimated_arrival']}."
            ),
            notification_type="shipment_approaching_deadline",
            priority="normal",
            reference_type="shipment",
            reference_id=tracking["shipment_id"]
        )

        created_notifications.extend(notifications)

    return created_notifications


# ==========================================================
# 2. PROJECTED DELAY AND OVERDUE NOTIFICATIONS
# ==========================================================

def notify_delayed_shipments(db: Session):
    """
    Notify management about delayed shipments.

    PROJECTED_DELAY:
        Calculated ETA is later than the customer deadline.

    OVERDUE:
        Current time has passed the customer deadline
        while shipment remains in transit.

    Overdue notifications take priority over projected delay.
    """

    active_shipments = get_active_shipments(db)

    created_notifications = []

    for tracking in active_shipments:

        if tracking["overdue"]:

            notification_type = "shipment_overdue"
            title = "Shipment Overdue"
            priority = "critical"

            message = (
                f"Shipment {tracking['shipment_number']} "
                f"has passed its customer delivery deadline. "
                f"Destination: {tracking['destination']}."
            )

        elif tracking["projected_late"]:

            notification_type = "shipment_projected_delay"
            title = "Shipment Delay Predicted"
            priority = "high"

            message = (
                f"Shipment {tracking['shipment_number']} "
                f"is projected to arrive after its customer "
                f"delivery deadline. "
                f"Estimated arrival: {tracking['estimated_arrival']}. "
                f"Deadline: {tracking['customer_delivery_deadline']}."
            )

        else:
            continue

        notifications = create_notifications_for_roles(
            db=db,
            roles=MANAGEMENT_ROLES,
            title=title,
            message=message,
            notification_type=notification_type,
            priority=priority,
            reference_type="shipment",
            reference_id=tracking["shipment_id"]
        )

        created_notifications.extend(notifications)

    return created_notifications


# ==========================================================
# 3. SHIPMENT DELIVERY NOTIFICATIONS
# ==========================================================

def notify_shipment_delivered(
    db: Session,
    shipment_id: int
):
    """
    Notify management and the assigned driver when
    a shipment has been delivered.

    Recipients:
        - Admin
        - Manager
        - Dispatcher
        - Assigned driver

    The shipment must already have delivered status.
    """

    shipment = (
        db.query(Shipment)
        .filter(Shipment.id == shipment_id)
        .first()
    )

    if shipment is None:
        raise ValueError("Shipment does not exist.")

    if shipment.status != "delivered":
        raise ValueError(
            "Delivery notification requires delivered shipment status."
        )

    created_notifications = []

    # ------------------------------------------------------
    # MANAGEMENT NOTIFICATIONS
    # ------------------------------------------------------

    management_notifications = create_notifications_for_roles(
        db=db,
        roles=MANAGEMENT_ROLES,
        title="Shipment Successfully Delivered",
        message=(
            f"Shipment {shipment.shipment_number} "
            f"has been successfully delivered to "
            f"{shipment.destination}."
        ),
        notification_type="shipment_delivered",
        priority="normal",
        reference_type="shipment",
        reference_id=shipment.id
    )

    created_notifications.extend(management_notifications)

    # ------------------------------------------------------
    # FIND THE DRIVER WHO COMPLETED THE DELIVERY
    # ------------------------------------------------------

    assignment = (
        db.query(VehicleAssignment)
        .filter(
            VehicleAssignment.shipment_id == shipment.id,
            VehicleAssignment.status == "completed"
        )
        .order_by(
            VehicleAssignment.assignment_end.desc(),
            VehicleAssignment.id.desc()
        )
        .first()
    )

    if assignment is None:
        return created_notifications

    driver = (
        db.query(Driver)
        .filter(Driver.id == assignment.driver_id)
        .first()
    )

    if driver is None:
        return created_notifications

    driver_employee = (
        db.query(Employee)
        .filter(Employee.id == driver.employee_id)
        .first()
    )

    if driver_employee is None:
        return created_notifications

    # ------------------------------------------------------
    # DRIVER NOTIFICATION
    # ------------------------------------------------------

    driver_notification = create_notification(
        db=db,
        employee_id=driver_employee.id,
        title="Shipment Delivery Confirmed",
        message=(
            f"You successfully completed delivery of "
            f"shipment {shipment.shipment_number} "
            f"to {shipment.destination}."
        ),
        notification_type="shipment_delivered",
        priority="normal",
        reference_type="shipment",
        reference_id=shipment.id
    )

    created_notifications.append(driver_notification)

    return created_notifications


# ==========================================================
# 4. PROCESS ALL ACTIVE SHIPMENT NOTIFICATIONS
# ==========================================================

def process_shipment_notifications(
    db: Session,
    approaching_threshold_hours: float = 2.0
):
    """
    Process automatic notifications for all active shipments.

    Checks:
        1. Approaching delivery deadlines.
        2. Projected delivery delays.
        3. Overdue shipments.

    Delivered notifications are handled separately after
    the delivery operation succeeds.
    """

    if approaching_threshold_hours <= 0:
        raise ValueError(
            "Approaching deadline threshold must be greater than zero."
        )

    approaching = notify_approaching_deadlines(
        db=db,
        threshold_hours=approaching_threshold_hours
    )

    delayed = notify_delayed_shipments(
        db=db
    )

    return {
        "approaching_deadline_notifications": approaching,
        "delayed_shipment_notifications": delayed,
        "total_created": len(approaching) + len(delayed)
    }