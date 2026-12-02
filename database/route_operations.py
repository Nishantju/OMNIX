import math

from sqlalchemy.orm import Session

from database.models import Route, Shipment


# ============================================================
# ROUTE CONFIGURATION
# ============================================================

VALID_ROUTE_STATUSES = [
    "active",
    "inactive"
]

ACTIVE_SHIPMENT_STATUSES = [
    "planned",
    "assigned",
    "in_transit"
]


# ============================================================
# VALIDATION HELPERS
# ============================================================

def validate_positive_number(value, field_name):

    try:
        number = float(value)

    except (TypeError, ValueError):
        raise ValueError(
            f"{field_name} must be a valid number."
        )

    if not math.isfinite(number) or number <= 0:
        raise ValueError(
            f"{field_name} must be greater than zero."
        )

    return number


def get_active_shipments_using_route(db, route_id):

    return (
        db.query(Shipment)
        .filter(
            Shipment.route_id == route_id,
            Shipment.status.in_(ACTIVE_SHIPMENT_STATUSES)
        )
        .all()
    )


# ============================================================
# CREATE ROUTE
# ============================================================

def create_route(
    db: Session,
    route_code: str,
    origin: str,
    destination: str,
    distance_km: float,
    estimated_duration_hours: float,
    route_type: str = "standard"
):

    try:

        if not route_code or not route_code.strip():
            raise ValueError("Route code is required.")

        if not origin or not origin.strip():
            raise ValueError("Route origin is required.")

        if not destination or not destination.strip():
            raise ValueError("Route destination is required.")

        if origin.strip().casefold() == destination.strip().casefold():
            raise ValueError(
                "Origin and destination cannot be identical."
            )

        if not route_type or not route_type.strip():
            raise ValueError("Route type is required.")

        distance_km = validate_positive_number(
            distance_km,
            "Route distance"
        )

        estimated_duration_hours = validate_positive_number(
            estimated_duration_hours,
            "Estimated duration"
        )

        route_code = route_code.strip().upper()

        existing_route = (
            db.query(Route)
            .filter(Route.route_code == route_code)
            .first()
        )

        if existing_route:
            raise ValueError("Route code already exists.")

        route = Route(
            route_code=route_code,
            origin=origin.strip(),
            destination=destination.strip(),
            distance_km=distance_km,
            estimated_duration_hours=estimated_duration_hours,
            route_type=route_type.strip(),
            status="active"
        )

        db.add(route)
        db.commit()
        db.refresh(route)

        return route

    except Exception:
        db.rollback()
        raise


# ============================================================
# GET ROUTE BY ID
# ============================================================

def get_route_by_id(db: Session, route_id: int):

    return (
        db.query(Route)
        .filter(Route.id == route_id)
        .first()
    )


# ============================================================
# GET ROUTE BY CODE
# ============================================================

def get_route_by_code(db: Session, route_code: str):

    if not route_code:
        return None

    return (
        db.query(Route)
        .filter(
            Route.route_code == route_code.strip().upper()
        )
        .first()
    )


# ============================================================
# GET ROUTES WITH FILTERS
# ============================================================

def get_routes(
    db: Session,
    status: str = None,
    origin: str = None,
    destination: str = None,
    route_type: str = None
):

    query = db.query(Route)

    if status:
        query = query.filter(
            Route.status == status
        )

    if origin:
        query = query.filter(
            Route.origin.ilike(f"%{origin}%")
        )

    if destination:
        query = query.filter(
            Route.destination.ilike(f"%{destination}%")
        )

    if route_type:
        query = query.filter(
            Route.route_type == route_type
        )

    return query.order_by(
        Route.id.desc()
    ).all()


# ============================================================
# UPDATE ROUTE SPECIFICATIONS
# ============================================================

def update_route(
    db: Session,
    route_id: int,
    origin: str = None,
    destination: str = None,
    distance_km: float = None,
    estimated_duration_hours: float = None,
    route_type: str = None
):

    try:

        route = (
            db.query(Route)
            .filter(Route.id == route_id)
            .with_for_update()
            .first()
        )

        if not route:
            raise ValueError("Route does not exist.")

        # Build updated values without changing the database yet.

        new_origin = (
            origin.strip()
            if origin is not None and origin.strip()
            else route.origin
        )

        if origin is not None and not origin.strip():
            raise ValueError("Route origin cannot be empty.")

        new_destination = (
            destination.strip()
            if destination is not None and destination.strip()
            else route.destination
        )

        if destination is not None and not destination.strip():
            raise ValueError("Route destination cannot be empty.")

        if new_origin.casefold() == new_destination.casefold():
            raise ValueError(
                "Origin and destination cannot be identical."
            )

        new_distance = (
            validate_positive_number(
                distance_km,
                "Route distance"
            )
            if distance_km is not None
            else route.distance_km
        )

        new_duration = (
            validate_positive_number(
                estimated_duration_hours,
                "Estimated duration"
            )
            if estimated_duration_hours is not None
            else route.estimated_duration_hours
        )

        new_route_type = (
            route_type.strip()
            if route_type is not None and route_type.strip()
            else route.route_type
        )

        if route_type is not None and not route_type.strip():
            raise ValueError("Route type cannot be empty.")

        # Check whether any specification actually changes.

        changed = any([
            new_origin != route.origin,
            new_destination != route.destination,
            new_distance != route.distance_km,
            new_duration != route.estimated_duration_hours,
            new_route_type != route.route_type
        ])

        if not changed:
            raise ValueError(
                "No route specification changes were provided."
            )

        # Protect active shipments from route modifications.

        active_shipments = get_active_shipments_using_route(
            db,
            route.id
        )

        if active_shipments:
            shipment_numbers = [
                shipment.shipment_number
                for shipment in active_shipments
            ]

            raise ValueError(
                "Route cannot be modified while active shipments "
                "are using it: "
                + ", ".join(shipment_numbers)
            )

        route.origin = new_origin
        route.destination = new_destination
        route.distance_km = new_distance
        route.estimated_duration_hours = new_duration
        route.route_type = new_route_type

        db.commit()
        db.refresh(route)

        return route

    except Exception:
        db.rollback()
        raise


# ============================================================
# UPDATE ROUTE STATUS
# ============================================================

def update_route_status(
    db: Session,
    route_id: int,
    new_status: str
):

    try:

        if new_status not in VALID_ROUTE_STATUSES:
            raise ValueError(
                "Route status must be active or inactive."
            )

        route = (
            db.query(Route)
            .filter(Route.id == route_id)
            .with_for_update()
            .first()
        )

        if not route:
            raise ValueError("Route does not exist.")

        # Prevent deactivation while shipments depend on the route.

        if new_status == "inactive":

            active_shipments = get_active_shipments_using_route(
                db,
                route.id
            )

            if active_shipments:

                shipment_numbers = [
                    shipment.shipment_number
                    for shipment in active_shipments
                ]

                raise ValueError(
                    "Route cannot be deactivated while active "
                    "shipments are using it: "
                    + ", ".join(shipment_numbers)
                )

        route.status = new_status

        db.commit()
        db.refresh(route)

        return route

    except Exception:
        db.rollback()
        raise


# ============================================================
# ASSIGN ROUTE TO SHIPMENT
# ============================================================

def assign_route_to_shipment(
    db: Session,
    shipment_id: int,
    route_id: int
):

    try:

        shipment = (
            db.query(Shipment)
            .filter(Shipment.id == shipment_id)
            .with_for_update()
            .first()
        )

        if not shipment:
            raise ValueError("Shipment does not exist.")

        if shipment.status not in ["planned", "assigned"]:
            raise ValueError(
                "Routes can only be assigned to planned "
                "or assigned shipments."
            )

        if shipment.route_id is not None:
            raise ValueError(
                "Shipment already has an assigned route."
            )

        route = (
            db.query(Route)
            .filter(Route.id == route_id)
            .with_for_update()
            .first()
        )

        if not route:
            raise ValueError("Route does not exist.")

        if route.status != "active":
            raise ValueError("Route is not active.")

        shipment_origin = shipment.origin.strip().casefold()
        shipment_destination = shipment.destination.strip().casefold()

        route_origin = route.origin.strip().casefold()
        route_destination = route.destination.strip().casefold()

        if shipment_origin != route_origin:
            raise ValueError(
                "Route origin does not match shipment origin."
            )

        if shipment_destination != route_destination:
            raise ValueError(
                "Route destination does not match shipment destination."
            )

        shipment.route_id = route.id

        db.commit()
        db.refresh(shipment)

        return {
            "status": "SUCCESS",
            "shipment_id": shipment.id,
            "shipment_number": shipment.shipment_number,
            "route_id": route.id,
            "route_code": route.route_code,
            "origin": route.origin,
            "destination": route.destination,
            "distance_km": route.distance_km,
            "estimated_duration_hours": route.estimated_duration_hours
        }

    except Exception:
        db.rollback()
        raise