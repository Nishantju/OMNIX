from sqlalchemy.orm import Session

from database.models import Vehicle


# ============================================================
# VEHICLE CONFIGURATION
# ============================================================

VALID_VEHICLE_STATUSES = {
    "available",
    "assigned",
    "maintenance",
    "unavailable"
}

VALID_MAINTENANCE_STATUSES = {
    "operational",
    "maintenance"
}


# ============================================================
# VALIDATION
# ============================================================

def validate_positive_number(value, field_name):

    if value is None or value <= 0:
        raise ValueError(
            f"{field_name} must be greater than zero."
        )

    return float(value)


# ============================================================
# CREATE VEHICLE
# ============================================================

def create_vehicle(
    db: Session,
    vehicle_number: str,
    vehicle_type: str,
    capacity_weight: float,
    capacity_volume: float,
    fuel_type: str,
    fuel_efficiency: float,
    average_speed: float
):
    """
    Register a new transportation vehicle.
    """

    try:

        if not vehicle_number or not vehicle_number.strip():
            raise ValueError("Vehicle number is required.")

        if not vehicle_type or not vehicle_type.strip():
            raise ValueError("Vehicle type is required.")

        if not fuel_type or not fuel_type.strip():
            raise ValueError("Fuel type is required.")

        capacity_weight = validate_positive_number(
            capacity_weight,
            "Weight capacity"
        )

        capacity_volume = validate_positive_number(
            capacity_volume,
            "Volume capacity"
        )

        fuel_efficiency = validate_positive_number(
            fuel_efficiency,
            "Fuel efficiency"
        )

        average_speed = validate_positive_number(
            average_speed,
            "Average speed"
        )

        vehicle_number = vehicle_number.strip().upper()

        existing_vehicle = (
            db.query(Vehicle)
            .filter(
                Vehicle.vehicle_number == vehicle_number
            )
            .first()
        )

        if existing_vehicle:
            raise ValueError(
                "Vehicle number already exists."
            )

        vehicle = Vehicle(
            vehicle_number=vehicle_number,
            vehicle_type=vehicle_type.strip(),
            capacity_weight=capacity_weight,
            capacity_volume=capacity_volume,
            fuel_type=fuel_type.strip(),
            fuel_efficiency=fuel_efficiency,
            average_speed=average_speed,
            status="available",
            maintenance_status="operational"
        )

        db.add(vehicle)
        db.commit()
        db.refresh(vehicle)

        return vehicle

    except Exception:
        db.rollback()
        raise


# ============================================================
# GET VEHICLE BY ID
# ============================================================

def get_vehicle_by_id(db: Session, vehicle_id: int):

    return (
        db.query(Vehicle)
        .filter(Vehicle.id == vehicle_id)
        .first()
    )


# ============================================================
# GET VEHICLE BY NUMBER
# ============================================================

def get_vehicle_by_number(
    db: Session,
    vehicle_number: str
):

    return (
        db.query(Vehicle)
        .filter(
            Vehicle.vehicle_number == vehicle_number.strip().upper()
        )
        .first()
    )


# ============================================================
# GET VEHICLES WITH FILTERS
# ============================================================

def get_vehicles(
    db: Session,
    status: str = None,
    vehicle_type: str = None,
    fuel_type: str = None,
    maintenance_status: str = None
):

    query = db.query(Vehicle)

    if status:

        query = query.filter(
            Vehicle.status == status
        )

    if vehicle_type:

        query = query.filter(
            Vehicle.vehicle_type.ilike(
                f"%{vehicle_type}%"
            )
        )

    if fuel_type:

        query = query.filter(
            Vehicle.fuel_type.ilike(
                f"%{fuel_type}%"
            )
        )

    if maintenance_status:

        query = query.filter(
            Vehicle.maintenance_status == maintenance_status
        )

    return query.order_by(Vehicle.id.desc()).all()


# ============================================================
# UPDATE VEHICLE SPECIFICATIONS
# ============================================================

def update_vehicle(
    db: Session,
    vehicle_id: int,
    vehicle_type: str = None,
    capacity_weight: float = None,
    capacity_volume: float = None,
    fuel_type: str = None,
    fuel_efficiency: float = None,
    average_speed: float = None
):

    try:

        vehicle = (
            db.query(Vehicle)
            .filter(Vehicle.id == vehicle_id)
            .with_for_update()
            .first()
        )

        if not vehicle:
            raise ValueError("Vehicle does not exist.")

        if vehicle_type is not None:

            if not vehicle_type.strip():
                raise ValueError("Vehicle type cannot be empty.")

            vehicle.vehicle_type = vehicle_type.strip()

        if capacity_weight is not None:

            vehicle.capacity_weight = validate_positive_number(
                capacity_weight,
                "Weight capacity"
            )

        if capacity_volume is not None:

            vehicle.capacity_volume = validate_positive_number(
                capacity_volume,
                "Volume capacity"
            )

        if fuel_type is not None:

            if not fuel_type.strip():
                raise ValueError("Fuel type cannot be empty.")

            vehicle.fuel_type = fuel_type.strip()

        if fuel_efficiency is not None:

            vehicle.fuel_efficiency = validate_positive_number(
                fuel_efficiency,
                "Fuel efficiency"
            )

        if average_speed is not None:

            vehicle.average_speed = validate_positive_number(
                average_speed,
                "Average speed"
            )

        db.commit()
        db.refresh(vehicle)

        return vehicle

    except Exception:
        db.rollback()
        raise


# ============================================================
# UPDATE VEHICLE AVAILABILITY
# ============================================================

def update_vehicle_status(
    db: Session,
    vehicle_id: int,
    new_status: str
):

    try:

        if new_status not in VALID_VEHICLE_STATUSES:
            raise ValueError(
                "Invalid vehicle status."
            )

        vehicle = (
            db.query(Vehicle)
            .filter(Vehicle.id == vehicle_id)
            .with_for_update()
            .first()
        )

        if not vehicle:
            raise ValueError("Vehicle does not exist.")

        if vehicle.status == "assigned":
            raise ValueError(
                "Assigned vehicle status cannot be changed manually."
            )

        if new_status == "assigned":
            raise ValueError(
                "Vehicles can only become assigned through shipment assignment."
            )

        if (
            new_status == "available"
            and vehicle.maintenance_status != "operational"
        ):
            raise ValueError(
                "Vehicle must be operational before becoming available."
            )

        if (
            new_status == "maintenance"
        ):
            vehicle.maintenance_status = "maintenance"

        elif (
            new_status == "available"
            and vehicle.maintenance_status == "maintenance"
        ):
            raise ValueError(
                "Complete maintenance before making the vehicle available."
            )

        vehicle.status = new_status

        db.commit()
        db.refresh(vehicle)

        return vehicle

    except Exception:
        db.rollback()
        raise


# ============================================================
# UPDATE MAINTENANCE STATUS
# ============================================================

def update_vehicle_maintenance_status(
    db: Session,
    vehicle_id: int,
    new_status: str
):

    try:

        if new_status not in VALID_MAINTENANCE_STATUSES:
            raise ValueError(
                "Invalid maintenance status."
            )

        vehicle = (
            db.query(Vehicle)
            .filter(Vehicle.id == vehicle_id)
            .with_for_update()
            .first()
        )

        if not vehicle:
            raise ValueError("Vehicle does not exist.")

        if vehicle.status == "assigned":
            raise ValueError(
                "Assigned vehicles cannot undergo maintenance status changes."
            )

        vehicle.maintenance_status = new_status

        if new_status == "maintenance":

            vehicle.status = "maintenance"

        elif vehicle.status == "maintenance":

            vehicle.status = "available"

        db.commit()
        db.refresh(vehicle)

        return vehicle

    except Exception:
        db.rollback()
        raise