import math

from database.models import (
    Shipment,
    Vehicle,
    VehicleAssignment
)


# ============================================================
# VEHICLE CAPACITY ANALYSIS
# ============================================================

def analyze_vehicle_capacity(db, shipment_id):
    """
    Analyse available fleet vehicles against a shipment.

    Checks:
    - Shipment weight requirements
    - Shipment volume requirements
    - Vehicle weight capacity
    - Vehicle volume capacity
    - Vehicle availability
    - Vehicle maintenance status
    - Existing active vehicle assignments

    This function is read-only.
    It does not modify shipments, vehicles or assignments.
    """

    shipment = (
        db.query(Shipment)
        .filter(Shipment.id == shipment_id)
        .first()
    )

    if not shipment:
        raise ValueError("Shipment does not exist.")

    if shipment.status != "planned":
        raise ValueError(
            "Capacity analysis is currently available "
            "only for planned shipments."
        )

    if shipment.vehicle_id is not None:
        raise ValueError(
            "Shipment already has an assigned vehicle."
        )

    if shipment.total_weight is None:
        raise ValueError(
            "Shipment weight is unknown. "
            "Recalculate shipment dimensions first."
        )

    if shipment.total_volume is None:
        raise ValueError(
            "Shipment volume is unknown. "
            "Recalculate shipment dimensions first."
        )

    shipment_weight = float(shipment.total_weight)
    shipment_volume = float(shipment.total_volume)

    if (
        not math.isfinite(shipment_weight)
        or shipment_weight < 0
    ):
        raise ValueError("Shipment weight is invalid.")

    if (
        not math.isfinite(shipment_volume)
        or shipment_volume < 0
    ):
        raise ValueError("Shipment volume is invalid.")

    # --------------------------------------------------------
    # FIND VEHICLES WITH EXISTING ACTIVE ASSIGNMENTS
    # --------------------------------------------------------

    active_assignments = (
        db.query(VehicleAssignment.vehicle_id)
        .filter(
            VehicleAssignment.status.in_(
                ["assigned", "in_progress"]
            )
        )
        .all()
    )

    busy_vehicle_ids = {
        result[0]
        for result in active_assignments
    }

    # --------------------------------------------------------
    # RETRIEVE FLEET
    # --------------------------------------------------------

    vehicles = (
        db.query(Vehicle)
        .order_by(Vehicle.id.desc())
        .all()
    )

    if not vehicles:
        return {
            "shipment_id": shipment.id,
            "shipment_number": shipment.shipment_number,
            "shipment_weight": shipment_weight,
            "shipment_volume": shipment_volume,
            "total_vehicles": 0,
            "suitable_vehicles": 0,
            "vehicles": []
        }

    analysis_records = []

    # --------------------------------------------------------
    # ANALYSE EACH VEHICLE
    # --------------------------------------------------------

    for vehicle in vehicles:

        weight_capacity = vehicle.capacity_weight
        volume_capacity = vehicle.capacity_volume

        reasons = []

        # Check operational availability.

        if vehicle.status != "available":
            reasons.append(
                f"Vehicle status is {vehicle.status}."
            )

        if vehicle.maintenance_status != "operational":
            reasons.append(
                "Vehicle is not operational."
            )

        if vehicle.id in busy_vehicle_ids:
            reasons.append(
                "Vehicle has an active assignment."
            )

        # Check weight capacity.

        weight_valid = (
            weight_capacity is not None
            and math.isfinite(float(weight_capacity))
            and float(weight_capacity) > 0
        )

        if not weight_valid:

            reasons.append(
                "Weight capacity is missing or invalid."
            )

            weight_utilization = None
            remaining_weight = None
            weight_exceeded = True

        else:

            weight_capacity = float(weight_capacity)

            weight_utilization = (
                shipment_weight / weight_capacity
            ) * 100

            remaining_weight = (
                weight_capacity - shipment_weight
            )

            weight_exceeded = (
                shipment_weight > weight_capacity
            )

            if weight_exceeded:
                reasons.append(
                    "Shipment exceeds weight capacity."
                )

        # Check volume capacity.

        volume_valid = (
            volume_capacity is not None
            and math.isfinite(float(volume_capacity))
            and float(volume_capacity) > 0
        )

        if not volume_valid:

            reasons.append(
                "Volume capacity is missing or invalid."
            )

            volume_utilization = None
            remaining_volume = None
            volume_exceeded = True

        else:

            volume_capacity = float(volume_capacity)

            volume_utilization = (
                shipment_volume / volume_capacity
            ) * 100

            remaining_volume = (
                volume_capacity - shipment_volume
            )

            volume_exceeded = (
                shipment_volume > volume_capacity
            )

            if volume_exceeded:
                reasons.append(
                    "Shipment exceeds volume capacity."
                )

        # Determine vehicle suitability.

        operationally_available = (
            vehicle.status == "available"
            and vehicle.maintenance_status == "operational"
            and vehicle.id not in busy_vehicle_ids
        )

        suitable = (
            operationally_available
            and weight_valid
            and volume_valid
            and not weight_exceeded
            and not volume_exceeded
        )

        if suitable:

            classification = "Suitable"

        elif not operationally_available:

            classification = "Unavailable"

        elif weight_exceeded and volume_exceeded:

            classification = "Both Exceeded"

        elif weight_exceeded:

            classification = "Weight Exceeded"

        elif volume_exceeded:

            classification = "Volume Exceeded"

        else:

            classification = "Invalid Capacity"

        analysis_records.append({

            "Vehicle ID": vehicle.id,

            "Vehicle Number": vehicle.vehicle_number,

            "Vehicle Type": vehicle.vehicle_type,

            "Weight Capacity (kg)": (
                weight_capacity
                if weight_valid else None
            ),

            "Volume Capacity (m3)": (
                volume_capacity
                if volume_valid else None
            ),

            "Weight Utilization (%)": weight_utilization,

            "Volume Utilization (%)": volume_utilization,

            "Remaining Weight (kg)": remaining_weight,

            "Remaining Volume (m3)": remaining_volume,

            "Vehicle Status": vehicle.status,

            "Maintenance Status": vehicle.maintenance_status,

            "Classification": classification,

            "Suitable": suitable,

            "Reasons": reasons
        })

    # --------------------------------------------------------
    # RETURN ANALYSIS
    # --------------------------------------------------------

    suitable_count = sum(
        1
        for record in analysis_records
        if record["Suitable"]
    )

    # Suitable vehicles first, then other categories.

    analysis_records.sort(
        key=lambda record: (
            not record["Suitable"],
            record["Weight Utilization (%)"]
            if record["Weight Utilization (%)"] is not None
            else float("inf")
        )
    )

    return {

        "shipment_id": shipment.id,

        "shipment_number": shipment.shipment_number,

        "shipment_weight": shipment_weight,

        "shipment_volume": shipment_volume,

        "total_vehicles": len(analysis_records),

        "suitable_vehicles": suitable_count,

        "vehicles": analysis_records
    }