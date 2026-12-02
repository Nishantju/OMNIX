from database.models import (
    Vehicle,
    VehicleAssignment,
    Shipment
)


ACTIVE_ASSIGNMENT_STATUSES = [
    "assigned",
    "in_progress"
]


# ============================================================
# FLEET CAPACITY DASHBOARD
# ============================================================

def get_fleet_capacity_dashboard(db):
    """
    Generate read-only fleet capacity and readiness analytics.

    No vehicle, shipment or assignment records are modified.
    """

    vehicles = (
        db.query(Vehicle)
        .order_by(Vehicle.vehicle_number)
        .all()
    )

    assignments = (
        db.query(VehicleAssignment)
        .filter(
            VehicleAssignment.status.in_(
                ACTIVE_ASSIGNMENT_STATUSES
            )
        )
        .all()
    )

    # --------------------------------------------------------
    # ACTIVE ASSIGNMENTS BY VEHICLE
    # --------------------------------------------------------

    assignments_by_vehicle = {}

    for assignment in assignments:

        assignments_by_vehicle.setdefault(
            assignment.vehicle_id,
            []
        ).append(assignment)

    # --------------------------------------------------------
    # FLEET COUNTS
    # --------------------------------------------------------

    total_vehicles = len(vehicles)

    available_vehicles = 0
    assigned_vehicles = 0
    maintenance_vehicles = 0
    unavailable_vehicles = 0
    ready_vehicles = 0

    total_weight_capacity = 0.0
    total_volume_capacity = 0.0

    available_weight_capacity = 0.0
    available_volume_capacity = 0.0

    fleet_records = []
    alerts = []

    # --------------------------------------------------------
    # VEHICLE-BY-VEHICLE ANALYSIS
    # --------------------------------------------------------

    for vehicle in vehicles:

        vehicle_assignments = assignments_by_vehicle.get(
            vehicle.id,
            []
        )

        is_assigned = (
            vehicle.status == "assigned"
            or len(vehicle_assignments) > 0
        )

        is_maintenance = (
            vehicle.status == "maintenance"
            or vehicle.maintenance_status != "operational"
        )

        is_available = (
            vehicle.status == "available"
            and vehicle.maintenance_status == "operational"
            and not vehicle_assignments
        )

        if vehicle.status == "available":
            available_vehicles += 1

        if is_assigned:
            assigned_vehicles += 1

        if is_maintenance:
            maintenance_vehicles += 1

        if vehicle.status == "unavailable":
            unavailable_vehicles += 1

        if is_available:
            ready_vehicles += 1

        # ----------------------------------------------------
        # CAPACITY VALIDATION
        # ----------------------------------------------------

        weight_capacity = vehicle.capacity_weight
        volume_capacity = vehicle.capacity_volume

        valid_weight = (
            weight_capacity is not None
            and float(weight_capacity) > 0
        )

        valid_volume = (
            volume_capacity is not None
            and float(volume_capacity) > 0
        )

        if valid_weight:
            total_weight_capacity += float(weight_capacity)

        if valid_volume:
            total_volume_capacity += float(volume_capacity)

        if is_available:

            if valid_weight:
                available_weight_capacity += float(
                    weight_capacity
                )

            if valid_volume:
                available_volume_capacity += float(
                    volume_capacity
                )

        # ----------------------------------------------------
        # ACTIVE SHIPMENT LOAD
        # ----------------------------------------------------

        shipment_weight = 0.0
        shipment_volume = 0.0

        shipment_number = None

        if vehicle_assignments:

            if len(vehicle_assignments) > 1:

                alerts.append({
                    "Vehicle": vehicle.vehicle_number,
                    "Alert": "Multiple active assignments",
                    "Severity": "Critical"
                })

            assignment = vehicle_assignments[0]

            if assignment.shipment_id is not None:

                shipment = db.query(Shipment).filter(
                    Shipment.id == assignment.shipment_id
                ).first()

                if shipment:

                    shipment_number = shipment.shipment_number

                    shipment_weight = float(
                        shipment.total_weight or 0
                    )

                    shipment_volume = float(
                        shipment.total_volume or 0
                    )

        # ----------------------------------------------------
        # UTILIZATION
        # ----------------------------------------------------

        weight_utilization = None
        volume_utilization = None

        remaining_weight = None
        remaining_volume = None

        if valid_weight:

            weight_utilization = (
                shipment_weight / float(weight_capacity)
            ) * 100

            remaining_weight = (
                float(weight_capacity) - shipment_weight
            )

        if valid_volume:

            volume_utilization = (
                shipment_volume / float(volume_capacity)
            ) * 100

            remaining_volume = (
                float(volume_capacity) - shipment_volume
            )

        # ----------------------------------------------------
        # OVERLOADING ALERTS
        # ----------------------------------------------------

        if (
            weight_utilization is not None
            and weight_utilization > 100
        ):

            alerts.append({
                "Vehicle": vehicle.vehicle_number,
                "Alert": "Weight capacity exceeded",
                "Severity": "Critical"
            })

        if (
            volume_utilization is not None
            and volume_utilization > 100
        ):

            alerts.append({
                "Vehicle": vehicle.vehicle_number,
                "Alert": "Volume capacity exceeded",
                "Severity": "Critical"
            })

        # ----------------------------------------------------
        # FLEET RECORD
        # ----------------------------------------------------

        fleet_records.append({

            "Vehicle ID": vehicle.id,

            "Vehicle Number": vehicle.vehicle_number,

            "Vehicle Type": vehicle.vehicle_type,

            "Weight Capacity (kg)": weight_capacity,

            "Volume Capacity (m3)": volume_capacity,

            "Vehicle Status": vehicle.status,

            "Maintenance Status": vehicle.maintenance_status,

            "Active Assignments": len(vehicle_assignments),

            "Shipment Number": shipment_number,

            "Current Load (kg)": shipment_weight,

            "Current Load (m3)": shipment_volume,

            "Weight Utilization (%)": weight_utilization,

            "Volume Utilization (%)": volume_utilization,

            "Remaining Weight (kg)": remaining_weight,

            "Remaining Volume (m3)": remaining_volume,

            "Fleet Ready": is_available
        })

    # --------------------------------------------------------
    # RETURN DASHBOARD DATA
    # --------------------------------------------------------

    return {

        "total_vehicles": total_vehicles,

        "available_vehicles": available_vehicles,

        "assigned_vehicles": assigned_vehicles,

        "maintenance_vehicles": maintenance_vehicles,

        "unavailable_vehicles": unavailable_vehicles,

        "ready_vehicles": ready_vehicles,

        "total_weight_capacity": total_weight_capacity,

        "total_volume_capacity": total_volume_capacity,

        "available_weight_capacity": available_weight_capacity,

        "available_volume_capacity": available_volume_capacity,

        "fleet_records": fleet_records,

        "alerts": alerts
    }