from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from database.models import (
    Shipment,
    Route,
    Vehicle,
    AuditLog
)


# ==========================================================
# DATETIME UTILITIES
# ==========================================================

def get_current_time():
    """
    Return the current UTC time.
    """

    return datetime.now(timezone.utc)


def normalize_datetime(value):
    """
    Convert a datetime into timezone-aware UTC.

    SQLite may return naive datetime objects even when
    timezone=True is specified in the SQLAlchemy model.
    """

    if value is None:
        return None

    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)


# ==========================================================
# 1. CALCULATE SHIPMENT ETA
# ==========================================================

def calculate_shipment_eta(
    db: Session,
    shipment_id: int
):
    """
    Calculate estimated arrival time using:

        Travel time = Route distance / Vehicle average speed

        ETA = Dispatch time + Travel time

    Assumptions:
        - Route distance is measured in kilometres.
        - Vehicle average speed is measured in km/hour.
        - Travel speed remains constant.
        - Traffic, weather, breaks and road conditions
          are not included in this initial model.
    """

    shipment = (
        db.query(Shipment)
        .filter(Shipment.id == shipment_id)
        .first()
    )

    if not shipment:
        raise ValueError("Shipment does not exist.")

    if shipment.status != "in_transit":
        raise ValueError(
            "ETA can only be calculated for in-transit shipments."
        )

    if shipment.dispatch_date is None:
        raise ValueError(
            "Shipment dispatch date is not available."
        )

    if shipment.route_id is None:
        raise ValueError(
            "Shipment has no assigned route."
        )

    if shipment.vehicle_id is None:
        raise ValueError(
            "Shipment has no assigned vehicle."
        )

    route = (
        db.query(Route)
        .filter(Route.id == shipment.route_id)
        .first()
    )

    if not route:
        raise ValueError("Shipment route does not exist.")

    vehicle = (
        db.query(Vehicle)
        .filter(Vehicle.id == shipment.vehicle_id)
        .first()
    )

    if not vehicle:
        raise ValueError("Shipment vehicle does not exist.")

    if route.distance_km is None or route.distance_km <= 0:
        raise ValueError(
            "Route distance must be greater than zero."
        )

    if vehicle.average_speed is None or vehicle.average_speed <= 0:
        raise ValueError(
            "Vehicle average speed must be greater than zero."
        )

    # Calculate estimated travel duration.
    travel_time_hours = (
        route.distance_km / vehicle.average_speed
    )

    travel_duration = timedelta(
        hours=travel_time_hours
    )

    dispatch_time = normalize_datetime(
        shipment.dispatch_date
    )

    estimated_arrival = (
        dispatch_time + travel_duration
    )

    return {
        "shipment_id": shipment.id,
        "shipment_number": shipment.shipment_number,
        "distance_km": route.distance_km,
        "average_speed_kmph": vehicle.average_speed,
        "estimated_travel_hours": round(
            travel_time_hours,
            2
        ),
        "dispatch_date": dispatch_time,
        "estimated_arrival": estimated_arrival
    }


# ==========================================================
# 2. GET COMPLETE SHIPMENT TRACKING INFORMATION
# ==========================================================

def get_shipment_tracking(
    db: Session,
    shipment_id: int
):
    """
    Retrieve shipment tracking information.

    Includes:
        - Shipment details
        - Current status
        - Route information
        - Vehicle information
        - Calculated ETA
        - Customer delivery deadline
        - Delay prediction
    """

    shipment = (
        db.query(Shipment)
        .filter(Shipment.id == shipment_id)
        .first()
    )

    if not shipment:
        raise ValueError("Shipment does not exist.")

    route = None
    vehicle = None
    eta_result = None

    if shipment.route_id:
        route = (
            db.query(Route)
            .filter(Route.id == shipment.route_id)
            .first()
        )

    if shipment.vehicle_id:
        vehicle = (
            db.query(Vehicle)
            .filter(Vehicle.id == shipment.vehicle_id)
            .first()
        )

    # Calculate ETA only for active shipments.
    if shipment.status == "in_transit":
        eta_result = calculate_shipment_eta(
            db,
            shipment.id
        )

    current_time = get_current_time()

    deadline = normalize_datetime(
        shipment.expected_delivery_date
    )

    estimated_arrival = (
        eta_result["estimated_arrival"]
        if eta_result
        else None
    )

    # Predict whether shipment will miss its deadline.
    projected_late = False

    if deadline and estimated_arrival:
        projected_late = (
            estimated_arrival > deadline
        )

    # Check whether the shipment is already overdue.
    overdue = False

    if (
        deadline
        and shipment.status == "in_transit"
    ):
        overdue = current_time > deadline

    return {
        "shipment_id": shipment.id,
        "shipment_number": shipment.shipment_number,

        "order_id": shipment.order_id,

        "status": shipment.status,

        "origin": shipment.origin,
        "destination": shipment.destination,

        "route": (
            route.route_code
            if route else None
        ),

        "distance_km": (
            route.distance_km
            if route else None
        ),

        "vehicle_number": (
            vehicle.vehicle_number
            if vehicle else None
        ),

        "vehicle_average_speed": (
            vehicle.average_speed
            if vehicle else None
        ),

        "dispatch_date": normalize_datetime(
            shipment.dispatch_date
        ),

        "estimated_arrival": estimated_arrival,

        "customer_delivery_deadline": deadline,

        "actual_delivery_date": normalize_datetime(
            shipment.actual_delivery_date
        ),

        "estimated_travel_hours": (
            eta_result["estimated_travel_hours"]
            if eta_result else None
        ),

        "projected_late": projected_late,

        "overdue": overdue,

        "actual_cost": shipment.actual_cost,

        "estimated_cost": shipment.estimated_cost
    }


# ==========================================================
# 3. GET ALL ACTIVE SHIPMENTS
# ==========================================================

def get_active_shipments(db: Session):
    """
    Retrieve shipments currently in transit.
    """

    shipments = (
        db.query(Shipment)
        .filter(
            Shipment.status == "in_transit"
        )
        .order_by(
            Shipment.dispatch_date.asc()
        )
        .all()
    )

    return [
        get_shipment_tracking(
            db,
            shipment.id
        )
        for shipment in shipments
    ]


# ==========================================================
# 4. DETECT DELAYED SHIPMENTS
# ==========================================================

def detect_delayed_shipments(db: Session):
    """
    Identify shipments that are:

        1. Projected to arrive after their deadline.
        2. Already past their delivery deadline.

    These are different conditions:

        PROJECTED_DELAY:
            Calculated ETA is later than the deadline.

        OVERDUE:
            Current time has passed the deadline
            and shipment is still in transit.
    """

    active_shipments = get_active_shipments(db)

    delayed_shipments = []

    for shipment in active_shipments:

        if (
            shipment["projected_late"]
            or shipment["overdue"]
        ):

            if shipment["overdue"]:
                delay_type = "OVERDUE"

            else:
                delay_type = "PROJECTED_DELAY"

            delayed_shipments.append({
                **shipment,
                "delay_type": delay_type
            })

    return delayed_shipments


# ==========================================================
# 5. GET SHIPMENT TRACKING HISTORY
# ==========================================================

def get_shipment_tracking_history(
    db: Session,
    shipment_id: int
):
    """
    Retrieve audit history associated with a shipment.

    Uses existing AuditLog records rather than creating
    another shipment history table.
    """

    shipment = (
        db.query(Shipment)
        .filter(Shipment.id == shipment_id)
        .first()
    )

    if not shipment:
        raise ValueError("Shipment does not exist.")

    history = (
        db.query(AuditLog)
        .filter(
            AuditLog.entity_type == "shipment",
            AuditLog.entity_id == shipment_id
        )
        .order_by(
            AuditLog.created_at.asc(),
            AuditLog.id.asc()
        )
        .all()
    )

    return [
        {
            "audit_id": record.id,
            "action": record.action,
            "previous_value": record.previous_value,
            "new_value": record.new_value,
            "employee_id": record.employee_id,
            "created_at": normalize_datetime(
                record.created_at
            )
        }
        for record in history
    ]