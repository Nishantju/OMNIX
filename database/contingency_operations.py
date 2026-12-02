import uuid
import math
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from database.models import (
    Incident,
    Shipment,
    Vehicle,
    Route,
    Product,
    RecoveryPlan,
    CargoRecovery,
    Approval,
    AuditLog
)

from database.approval_operations import (
    update_approval_decision
)

from utils.authorization import (
    require_permission,
    get_employee_permissions
)


# ============================================================
# VALID INCIDENT TYPES AND SEVERITIES
# ============================================================

VALID_INCIDENT_TYPES = {
    "vehicle_breakdown",
    "road_accident",
    "route_disruption",
    "cargo_damage",
    "cargo_loss",
    "delivery_delay",
    "theft",
    "weather_disruption",
    "other"
}

VALID_SEVERITIES = {
    "low",
    "medium",
    "high",
    "critical"
}

VALID_INCIDENT_STATUSES = {
    "reported",
    "under_investigation",
    "recovery_in_progress",
    "resolved"
}


# ============================================================
# AUDIT HELPER
# ============================================================

def _add_incident_audit(
    db,
    employee_id,
    action,
    incident_id,
    previous_value=None,
    new_value=None
):

    db.add(
        AuditLog(
            employee_id=employee_id,
            action=action,
            entity_type="incident",
            entity_id=incident_id,
            previous_value=previous_value,
            new_value=new_value
        )
    )


# ============================================================
# CREATE INCIDENT
# ============================================================

def create_incident(
    db: Session,
    reported_by: int,
    incident_type: str,
    severity: str = "medium",
    shipment_id: int = None,
    vehicle_id: int = None,
    location: str = None,
    description: str = None
):

    # 1. Authorization

    require_permission(
        db,
        reported_by,
        "report_incident"
    )

    # 2. Validate incident type

    if not incident_type:
        raise ValueError(
            "Incident type is required."
        )

    incident_type = incident_type.strip().lower()

    if incident_type not in VALID_INCIDENT_TYPES:
        raise ValueError(
            "Invalid incident type."
        )

    # 3. Validate severity

    if not severity:
        raise ValueError(
            "Incident severity is required."
        )

    severity = severity.strip().lower()

    if severity not in VALID_SEVERITIES:
        raise ValueError(
            "Invalid incident severity."
        )

    # 4. Validate shipment

    if shipment_id is not None:

        if shipment_id <= 0:
            raise ValueError(
                "Invalid shipment ID."
            )

        shipment = db.query(Shipment).filter(
            Shipment.id == shipment_id
        ).first()

        if shipment is None:
            raise ValueError(
                "Shipment does not exist."
            )

    # 5. Validate vehicle

    if vehicle_id is not None:

        if vehicle_id <= 0:
            raise ValueError(
                "Invalid vehicle ID."
            )

        vehicle = db.query(Vehicle).filter(
            Vehicle.id == vehicle_id
        ).first()

        if vehicle is None:
            raise ValueError(
                "Vehicle does not exist."
            )

    # 6. Validate text fields

    if location is not None:
        location = location.strip() or None

    if description is not None:
        description = description.strip() or None

    if location and len(location) > 255:
        raise ValueError(
            "Location cannot exceed 255 characters."
        )

    # 7. Generate incident number

    incident_number = (
        f"INC-{uuid.uuid4().hex[:12].upper()}"
    )

    # 8. Create incident

    incident = Incident(
        incident_number=incident_number,
        incident_type=incident_type,
        severity=severity,
        shipment_id=shipment_id,
        vehicle_id=vehicle_id,
        location=location,
        description=description,
        status="reported"
    )

    try:

        db.add(incident)

        db.flush()

        # 9. Audit record

        _add_incident_audit(
            db=db,
            employee_id=reported_by,
            action="incident_reported",
            incident_id=incident.id,
            previous_value=None,
            new_value="reported"
        )

        db.commit()

        db.refresh(incident)

        return incident

    except Exception:

        db.rollback()

        raise


# ============================================================
# GET INCIDENT BY ID
# ============================================================

def get_incident_by_id(
    db: Session,
    incident_id: int,
    employee_id: int
):

    if incident_id <= 0:
        raise ValueError(
            "Invalid incident ID."
        )

    require_permission(
        db,
        employee_id,
        "view_all_incidents"
    )

    return db.query(Incident).filter(
        Incident.id == incident_id
    ).first()


# ============================================================
# GET INCIDENT BY NUMBER
# ============================================================

def get_incident_by_number(
    db: Session,
    incident_number: str,
    employee_id: int
):

    if not incident_number:
        raise ValueError(
            "Incident number is required."
        )

    require_permission(
        db,
        employee_id,
        "view_all_incidents"
    )

    return db.query(Incident).filter(
        Incident.incident_number == incident_number.strip()
    ).first()


# ============================================================
# GET INCIDENTS
# ============================================================

def get_incidents(
    db: Session,
    employee_id: int,
    severity: str = None,
    status: str = None,
    incident_type: str = None
):

    permissions = None

    from utils.authorization import get_employee_permissions

    permissions = get_employee_permissions(
        db,
        employee_id
    )

    query = db.query(Incident)

    # Managers and administrators can view all incidents.

    if "view_all_incidents" not in permissions:

        # Other employees can view incidents they reported.
        # The reporting employee is identified through AuditLog.

        reported_incident_ids = select(
            AuditLog.entity_id
        ).where(
            AuditLog.employee_id == employee_id,
            AuditLog.entity_type == "incident",
            AuditLog.action == "incident_reported"
        )

        query = query.filter(
            Incident.id.in_(
                reported_incident_ids
            )
        )

    # Severity filter

    if severity is not None:

        severity = severity.strip().lower()

        if severity not in VALID_SEVERITIES:
            raise ValueError(
                "Invalid severity filter."
            )

        query = query.filter(
            Incident.severity == severity
        )

    # Status filter

    if status is not None:

        status = status.strip().lower()

        if status not in VALID_INCIDENT_STATUSES:
            raise ValueError(
                "Invalid incident status filter."
            )

        query = query.filter(
            Incident.status == status
        )

    # Incident type filter

    if incident_type is not None:

        incident_type = incident_type.strip().lower()

        if incident_type not in VALID_INCIDENT_TYPES:
            raise ValueError(
                "Invalid incident type filter."
            )

        query = query.filter(
            Incident.incident_type == incident_type
        )

    return query.order_by(
        Incident.reported_at.desc()
    ).all()




# ============================================================
# RECOVERY PLAN CREATION
# ============================================================

def create_recovery_plan(
    db: Session,
    created_by: int,
    incident_id: int,
    proposed_action: str,
    alternative_vehicle_id: int = None,
    alternative_route_id: int = None,
    estimated_recovery_cost: float = 0,
    estimated_recovery_hours: float = 0
):

    # 1. Authorization

    require_permission(
        db,
        created_by,
        "create_recovery_plan"
    )

    # 2. Validate incident ID

    if incident_id <= 0:
        raise ValueError("Invalid incident ID.")

    incident = db.query(Incident).filter(
        Incident.id == incident_id
    ).with_for_update().first()

    if incident is None:
        raise ValueError("Incident does not exist.")

    if incident.status == "resolved":
        raise ValueError(
            "Cannot create a recovery plan for a resolved incident."
        )

    # 3. Validate proposed action

    if not proposed_action or not proposed_action.strip():
        raise ValueError("Proposed recovery action is required.")

    proposed_action = proposed_action.strip()

    # 4. Validate recovery cost

    if estimated_recovery_cost is None or estimated_recovery_cost < 0:
        raise ValueError("Recovery cost cannot be negative.")

    # 5. Validate recovery time

    if estimated_recovery_hours is None or estimated_recovery_hours < 0:
        raise ValueError("Recovery time cannot be negative.")

    # 6. Retrieve associated shipment if available

    shipment = None

    if incident.shipment_id is not None:

        shipment = db.query(Shipment).filter(
            Shipment.id == incident.shipment_id
        ).first()

    # 7. Validate alternative vehicle

    alternative_vehicle = None

    if alternative_vehicle_id is not None:

        if alternative_vehicle_id <= 0:
            raise ValueError("Invalid alternative vehicle ID.")

        alternative_vehicle = db.query(Vehicle).filter(
            Vehicle.id == alternative_vehicle_id
        ).with_for_update().first()

        if alternative_vehicle is None:
            raise ValueError("Alternative vehicle does not exist.")

        if alternative_vehicle.status != "available":
            raise ValueError(
                "Alternative vehicle must be available."
            )

        if alternative_vehicle.maintenance_status != "operational":
            raise ValueError(
                "Alternative vehicle must be operational."
            )

        # Check shipment capacity when shipment dimensions exist.

        if shipment is not None:

            if shipment.total_weight is None or shipment.total_volume is None:
                raise ValueError(
                    "Shipment weight and volume must be known before "
                    "validating an alternative vehicle."
                )

            if (
                alternative_vehicle.capacity_weight is None
                or alternative_vehicle.capacity_volume is None
            ):
                raise ValueError(
                    "Alternative vehicle capacity information is incomplete."
                )

            if shipment.total_weight > alternative_vehicle.capacity_weight:
                raise ValueError(
                    "Alternative vehicle cannot carry the shipment weight."
                )

            if shipment.total_volume > alternative_vehicle.capacity_volume:
                raise ValueError(
                    "Alternative vehicle cannot carry the shipment volume."
                )

    # 8. Validate alternative route

    alternative_route = None

    if alternative_route_id is not None:

        if alternative_route_id <= 0:
            raise ValueError("Invalid alternative route ID.")

        alternative_route = db.query(Route).filter(
            Route.id == alternative_route_id
        ).first()

        if alternative_route is None:
            raise ValueError("Alternative route does not exist.")

        if alternative_route.status != "active":
            raise ValueError(
                "Alternative route must be active."
            )

    # 9. Generate recovery plan number

    plan_number = (
        f"REC-{uuid.uuid4().hex[:12].upper()}"
    )

    try:

        # 10. Create recovery plan

        plan = RecoveryPlan(
            plan_number=plan_number,
            incident_id=incident_id,
            proposed_action=proposed_action,
            alternative_vehicle_id=alternative_vehicle_id,
            alternative_route_id=alternative_route_id,
            estimated_recovery_cost=float(estimated_recovery_cost),
            estimated_recovery_hours=float(estimated_recovery_hours),
            status="proposed"
        )

        db.add(plan)

        db.flush()

        # 11. Create approval request

        approval = Approval(
            approval_number=f"APR-{uuid.uuid4().hex[:12].upper()}",
            entity_type="recovery_plan",
            entity_id=plan.id,
            requested_by=created_by,
            approval_status="pending"
        )

        db.add(approval)

        # 12. Update incident status

        previous_status = incident.status

        if incident.status == "reported":
            incident.status = "under_investigation"

        # 13. Audit recovery-plan creation

        db.add(
            AuditLog(
                employee_id=created_by,
                action="recovery_plan_created",
                entity_type="recovery_plan",
                entity_id=plan.id,
                previous_value=None,
                new_value="proposed"
            )
        )

        # 14. Audit incident status change when applicable

        if previous_status != incident.status:

            _add_incident_audit(
                db=db,
                employee_id=created_by,
                action="incident_status_updated",
                incident_id=incident.id,
                previous_value=previous_status,
                new_value=incident.status
            )

        db.commit()

        db.refresh(plan)

        return plan

    except Exception:

        db.rollback()

        raise




# ============================================================
# RECOVERY PLAN APPROVAL / REJECTION
# ============================================================

def decide_recovery_plan(
    db: Session,
    plan_id: int,
    reviewed_by: int,
    decision: str,
    comments: str = None
):

    # 1. Validate plan ID

    if plan_id <= 0:
        raise ValueError("Invalid recovery plan ID.")

    # 2. Validate decision

    if decision not in {"approved", "rejected"}:
        raise ValueError(
            "Decision must be approved or rejected."
        )

    # 3. Validate reviewer authorization

    require_permission(
        db,
        reviewed_by,
        "approve_recovery_plan"
    )

    try:

        # 4. Lock recovery plan

        plan = db.query(RecoveryPlan).filter(
            RecoveryPlan.id == plan_id
        ).with_for_update().first()

        if plan is None:
            raise ValueError(
                "Recovery plan does not exist."
            )

        if plan.status != "proposed":
            raise ValueError(
                "Recovery plan has already been reviewed."
            )

        # 5. Update central approval record

        approval = update_approval_decision(
            db=db,
            entity_type="recovery_plan",
            entity_id=plan_id,
            reviewed_by=reviewed_by,
            decision=decision,
            comments=comments,
            required_permission="approve_recovery_plan"
        )

        # 6. Update recovery plan status

        previous_status = plan.status

        plan.status = decision

        # 7. Create audit record

        db.add(
            AuditLog(
                employee_id=reviewed_by,
                action=f"recovery_plan_{decision}",
                entity_type="recovery_plan",
                entity_id=plan.id,
                previous_value=previous_status,
                new_value=decision
            )
        )

        # 8. Commit transaction

        db.commit()

        db.refresh(plan)
        db.refresh(approval)

        return plan

    except Exception:

        db.rollback()

        raise





# ============================================================
# RECORD CARGO RECOVERY
# ============================================================

def record_cargo_recovery(
    db: Session,
    recorded_by: int,
    incident_id: int,
    product_id: int,
    quantity_affected: float,
    quantity_recovered: float = 0,
    quantity_damaged: float = 0,
    quantity_lost: float = 0,
    recovery_location: str = None,
    remarks: str = None
):

    # 1. Authorization

    require_permission(
        db,
        recorded_by,
        "record_cargo_recovery"
    )

    # 2. Validate incident

    if incident_id <= 0:
        raise ValueError("Invalid incident ID.")

    incident = db.query(Incident).filter(
        Incident.id == incident_id
    ).with_for_update().first()

    if incident is None:
        raise ValueError("Incident does not exist.")

    if incident.status == "resolved":
        raise ValueError(
            "Cannot record cargo recovery for a resolved incident."
        )

    # 3. Validate product

    if product_id <= 0:
        raise ValueError("Invalid product ID.")

    product = db.query(Product).filter(
        Product.id == product_id
    ).first()

    if product is None:
        raise ValueError("Product does not exist.")

    # 4. Validate quantities

    try:
        quantity_affected = float(quantity_affected)
        quantity_recovered = float(quantity_recovered)
        quantity_damaged = float(quantity_damaged)
        quantity_lost = float(quantity_lost)

    except (TypeError, ValueError):
        raise ValueError(
            "All cargo quantities must be numeric."
        )

    quantities = {
        "affected": quantity_affected,
        "recovered": quantity_recovered,
        "damaged": quantity_damaged,
        "lost": quantity_lost
    }

    for name, value in quantities.items():

        if not math.isfinite(value):
            raise ValueError(
                f"Cargo quantity '{name}' must be finite."
            )

        if value < 0:
            raise ValueError(
                f"Cargo quantity '{name}' cannot be negative."
            )

    if quantity_affected <= 0:
        raise ValueError(
            "Affected quantity must be greater than zero."
        )

    # 5. Validate quantity balance

    accounted_quantity = (
        quantity_recovered
        + quantity_damaged
        + quantity_lost
    )

    if accounted_quantity > quantity_affected:
        raise ValueError(
            "Recovered, damaged and lost quantities "
            "cannot exceed the affected quantity."
        )

    # 6. Validate text fields

    if recovery_location is not None:
        recovery_location = recovery_location.strip() or None

    if recovery_location and len(recovery_location) > 255:
        raise ValueError(
            "Recovery location cannot exceed 255 characters."
        )

    if remarks is not None:
        remarks = remarks.strip() or None

    # 7. Create cargo recovery record

    try:

        recovery = CargoRecovery(
            incident_id=incident_id,
            product_id=product_id,
            quantity_affected=quantity_affected,
            quantity_recovered=quantity_recovered,
            quantity_damaged=quantity_damaged,
            quantity_lost=quantity_lost,
            recovery_location=recovery_location,
            remarks=remarks
        )

        db.add(recovery)

        db.flush()

        # 8. Audit cargo recovery

        db.add(
            AuditLog(
                employee_id=recorded_by,
                action="cargo_recovery_recorded",
                entity_type="cargo_recovery",
                entity_id=recovery.id,
                previous_value=None,
                new_value=(
                    f"Affected: {quantity_affected}; "
                    f"Recovered: {quantity_recovered}; "
                    f"Damaged: {quantity_damaged}; "
                    f"Lost: {quantity_lost}"
                )
            )
        )

        # 9. Add incident history entry

        _add_incident_audit(
            db=db,
            employee_id=recorded_by,
            action="cargo_recovery_recorded",
            incident_id=incident_id,
            previous_value=None,
            new_value=f"Cargo recovery record ID: {recovery.id}"
        )

        db.commit()

        db.refresh(recovery)

        return recovery

    except Exception:

        db.rollback()

        raise



def update_incident(
    db: Session,
    incident_id: int,
    updated_by: int,
    severity: str = None,
    status: str = None,
    location: str = None,
    description: str = None
):
    """
    Update an existing incident.

    Only employees with update_incident permission
    can modify incident information.
    """

    require_permission(
        db,
        updated_by,
        "update_incident"
    )

    if not isinstance(incident_id, int) or incident_id <= 0:
        raise ValueError("A valid incident ID is required.")

    if all(
        value is None
        for value in [severity, status, location, description]
    ):
        raise ValueError("At least one field must be provided for update.")

    try:

        incident = db.query(Incident).filter(
            Incident.id == incident_id
        ).with_for_update().first()

        if not incident:
            raise ValueError("Incident not found.")

        if incident.status == "resolved":
            raise ValueError("Resolved incidents cannot be modified.")

        changes = []

        # Update severity
        if severity is not None:

            severity = severity.strip().lower()

            if severity not in VALID_SEVERITIES:
                raise ValueError("Invalid incident severity.")

            old_value = incident.severity

            if old_value != severity:

                incident.severity = severity

                changes.append(
                    f"Severity: {old_value} -> {severity}"
                )

        # Update status
        if status is not None:

            status = status.strip().lower()

            if status not in VALID_INCIDENT_STATUSES:
                raise ValueError("Invalid incident status.")

            if status == "resolved":
                raise ValueError(
                    "Use resolve_incident() to resolve an incident."
                )

            old_value = incident.status

            if old_value != status:

                incident.status = status

                changes.append(
                    f"Status: {old_value} -> {status}"
                )

        # Update location
        if location is not None:

            location = location.strip()

            if len(location) > 255:
                raise ValueError(
                    "Incident location cannot exceed 255 characters."
                )

            old_value = incident.location

            if old_value != location:

                incident.location = location

                changes.append(
                    f"Location: {old_value} -> {location}"
                )

        # Update description
        if description is not None:

            description = description.strip()

            old_value = incident.description

            if old_value != description:

                incident.description = description

                changes.append(
                    "Description updated"
                )

        if not changes:
            raise ValueError("No changes detected.")

        _add_incident_audit(
            db,
            updated_by,
            "incident_updated",
            incident.id,
            previous_value="Existing incident information",
            new_value="; ".join(changes)
        )

        db.commit()

        db.refresh(incident)

        return incident

    except Exception:

        db.rollback()

        raise



def resolve_incident(
    db: Session,
    incident_id: int,
    resolved_by: int,
    resolution_notes: str = None
):
    """
    Resolve an incident and record its resolution timestamp.
    """

    require_permission(
        db,
        resolved_by,
        "resolve_incident"
    )

    if not isinstance(incident_id, int) or incident_id <= 0:
        raise ValueError("A valid incident ID is required.")

    if resolution_notes is not None:
        resolution_notes = resolution_notes.strip()

        if len(resolution_notes) > 5000:
            raise ValueError(
                "Resolution notes cannot exceed 5000 characters."
            )

    try:

        incident = db.query(Incident).filter(
            Incident.id == incident_id
        ).with_for_update().first()

        if not incident:
            raise ValueError("Incident not found.")

        if incident.status == "resolved":
            raise ValueError("Incident is already resolved.")

        previous_status = incident.status

        incident.status = "resolved"
        incident.resolved_at = datetime.now(timezone.utc)

        _add_incident_audit(
            db,
            resolved_by,
            "incident_resolved",
            incident.id,
            previous_value=previous_status,
            new_value=(
                f"Status: resolved; "
                f"Resolution notes: {resolution_notes or 'Not provided'}"
            )
        )

        db.commit()
        db.refresh(incident)

        return incident

    except Exception:

        db.rollback()

        raise



def get_recovery_plans(
    db: Session,
    employee_id: int,
    incident_id: int = None,
    status: str = None
):
    """
    Retrieve recovery plans with optional incident and status filters.

    Only authorized incident managers can view recovery plans.
    """

    require_permission(
        db,
        employee_id,
        "view_all_incidents"
    )

    query = db.query(RecoveryPlan)

    if incident_id is not None:

        if not isinstance(incident_id, int) or incident_id <= 0:
            raise ValueError("A valid incident ID is required.")

        query = query.filter(
            RecoveryPlan.incident_id == incident_id
        )

    if status is not None:

        status = status.strip().lower()

        valid_statuses = {
            "proposed",
            "approved",
            "rejected"
        }

        if status not in valid_statuses:
            raise ValueError("Invalid recovery plan status.")

        query = query.filter(
            RecoveryPlan.status == status
        )

    return query.order_by(
        RecoveryPlan.created_at.desc()
    ).all()




def get_cargo_recoveries(
    db: Session,
    employee_id: int,
    incident_id: int = None,
    product_id: int = None
):
    """
    Retrieve cargo recovery records with optional filters.

    Access is restricted to employees who can record
    cargo recovery or view all incidents.
    """

    permissions = get_employee_permissions(
        db,
        employee_id
    )

    if not (
        "record_cargo_recovery" in permissions
        or "view_all_incidents" in permissions
    ):
        raise PermissionError(
            "You do not have permission to view cargo recovery records."
        )

    query = db.query(CargoRecovery)

    if incident_id is not None:

        if not isinstance(incident_id, int) or incident_id <= 0:
            raise ValueError("A valid incident ID is required.")

        query = query.filter(
            CargoRecovery.incident_id == incident_id
        )

    if product_id is not None:

        if not isinstance(product_id, int) or product_id <= 0:
            raise ValueError("A valid product ID is required.")

        query = query.filter(
            CargoRecovery.product_id == product_id
        )

    return query.order_by(
        CargoRecovery.id.desc()
    ).all()


def get_contingency_summary(
    db: Session,
    employee_id: int
):
    """
    Generate contingency management analytics.
    """

    require_permission(
        db,
        employee_id,
        "view_recovery_analytics"
    )

    incidents = db.query(Incident).all()
    recovery_plans = db.query(RecoveryPlan).all()
    cargo_records = db.query(CargoRecovery).all()

    # Incident statistics
    incident_status = {
        status: sum(
            1 for incident in incidents
            if incident.status == status
        )
        for status in VALID_INCIDENT_STATUSES
    }

    incident_severity = {
        severity: sum(
            1 for incident in incidents
            if incident.severity == severity
        )
        for severity in VALID_SEVERITIES
    }

    # Recovery plan statistics
    plan_statuses = {
        "proposed",
        "approved",
        "rejected"
    }

    recovery_plan_status = {
        status: sum(
            1 for plan in recovery_plans
            if plan.status == status
        )
        for status in plan_statuses
    }

    # Cargo recovery statistics
    total_affected = sum(
        record.quantity_affected or 0
        for record in cargo_records
    )

    total_recovered = sum(
        record.quantity_recovered or 0
        for record in cargo_records
    )

    total_damaged = sum(
        record.quantity_damaged or 0
        for record in cargo_records
    )

    total_lost = sum(
        record.quantity_lost or 0
        for record in cargo_records
    )

    recovery_percentage = (
        (total_recovered / total_affected) * 100
        if total_affected > 0
        else 0
    )

    return {
        "total_incidents": len(incidents),

        "incidents_by_status": incident_status,

        "incidents_by_severity": incident_severity,

        "total_recovery_plans": len(recovery_plans),

        "recovery_plans_by_status": recovery_plan_status,

        "total_cargo_records": len(cargo_records),

        "total_cargo_affected": total_affected,

        "total_cargo_recovered": total_recovered,

        "total_cargo_damaged": total_damaged,

        "total_cargo_lost": total_lost,

        "total_cargo_unclassified": (
            total_affected
            - total_recovered
            - total_damaged
            - total_lost
        ),

        "cargo_recovery_percentage": round(
            recovery_percentage,
            2
        )
    }



def get_incident_audit_history(
    db: Session,
    incident_id: int,
    employee_id: int
):
    """
    Retrieve complete audit history for an incident,
    including its recovery plans and cargo recovery records.
    """

    require_permission(
        db,
        employee_id,
        "view_all_incidents"
    )

    if not isinstance(incident_id, int) or incident_id <= 0:
        raise ValueError("A valid incident ID is required.")

    incident = db.query(Incident).filter(
        Incident.id == incident_id
    ).first()

    if not incident:
        raise ValueError("Incident not found.")

    recovery_plan_ids = [
        plan.id
        for plan in db.query(RecoveryPlan.id).filter(
            RecoveryPlan.incident_id == incident_id
        ).all()
    ]

    cargo_recovery_ids = [
        record.id
        for record in db.query(CargoRecovery.id).filter(
            CargoRecovery.incident_id == incident_id
        ).all()
    ]

    from sqlalchemy import or_

    conditions = [
        (
            AuditLog.entity_type == "incident",
            AuditLog.entity_id == incident_id
        )
    ]

    filters = [
        (
            AuditLog.entity_type == "incident"
        ) & (
            AuditLog.entity_id == incident_id
        )
    ]

    if recovery_plan_ids:
        filters.append(
            (AuditLog.entity_type == "recovery_plan")
            & (AuditLog.entity_id.in_(recovery_plan_ids))
        )

    if cargo_recovery_ids:
        filters.append(
            (AuditLog.entity_type == "cargo_recovery")
            & (AuditLog.entity_id.in_(cargo_recovery_ids))
        )

    return db.query(AuditLog).filter(
        or_(*filters)
    ).order_by(
        AuditLog.created_at.asc()
    ).all()
