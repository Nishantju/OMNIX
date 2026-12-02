from uuid import uuid4

from sqlalchemy import or_

from database.connection import SessionLocal

from database.models import (
    Employee,
    Incident,
    RecoveryPlan,
    CargoRecovery,
    Approval,
    AuditLog
)

from database.contingency_operations import (
    create_incident,
    get_incident_by_id,
    get_incident_by_number,
    get_incidents,
    create_recovery_plan,
    decide_recovery_plan,
    record_cargo_recovery,
    update_incident,
    resolve_incident,
    get_recovery_plans,
    get_cargo_recoveries,
    get_contingency_summary,
    get_incident_audit_history
)


def run_tests():

    db = SessionLocal()

    employee_ids = []
    incident_ids = []
    recovery_plan_ids = []
    cargo_recovery_ids = []

    print("\n==========================================")
    print("OMNIX CONTINGENCY MANAGEMENT TEST")
    print("==========================================")

    try:

        # --------------------------------------
        # TEST SETUP
        # --------------------------------------

        unique = uuid4().hex[:8].upper()

        admin = Employee(
            employee_code=f"TEST-CONT-ADMIN-{unique}",
            full_name="Temporary Contingency Administrator",
            role="admin",
            status="active"
        )

        driver = Employee(
            employee_code=f"TEST-CONT-DRIVER-{unique}",
            full_name="Temporary Contingency Driver",
            role="driver",
            status="active"
        )

        db.add_all([admin, driver])
        db.commit()

        db.refresh(admin)
        db.refresh(driver)

        employee_ids.extend([admin.id, driver.id])

        print("\nTEST SETUP: PASSED")

        # --------------------------------------
        # TEST 1: CREATE INCIDENT
        # --------------------------------------

        incident = create_incident(
            db=db,
            reported_by=admin.id,
            incident_type="vehicle_breakdown",
            severity="high",
            location="Temporary Test Location",
            description="Temporary incident for automated testing."
        )

        incident_ids.append(incident.id)

        assert incident.status == "reported"
        assert incident.severity == "high"
        assert incident.incident_number.startswith("INC-")

        print("TEST 1 - INCIDENT CREATION: PASSED")

        # --------------------------------------
        # TEST 2: INCIDENT RETRIEVAL BY ID
        # --------------------------------------

        fetched = get_incident_by_id(
            db,
            incident.id,
            admin.id
        )

        assert fetched.id == incident.id

        print("TEST 2 - INCIDENT RETRIEVAL BY ID: PASSED")

        # --------------------------------------
        # TEST 3: INCIDENT RETRIEVAL BY NUMBER
        # --------------------------------------

        fetched = get_incident_by_number(
            db,
            incident.incident_number,
            admin.id
        )

        assert fetched.id == incident.id

        print("TEST 3 - INCIDENT RETRIEVAL BY NUMBER: PASSED")

        # --------------------------------------
        # TEST 4: INCIDENT DIRECTORY
        # --------------------------------------

        incidents = get_incidents(
            db,
            employee_id=admin.id
        )

        assert any(
            item.id == incident.id
            for item in incidents
        )

        print("TEST 4 - INCIDENT DIRECTORY: PASSED")

        # --------------------------------------
        # TEST 5: INCIDENT FILTERING
        # --------------------------------------

        filtered = get_incidents(
            db,
            employee_id=admin.id,
            severity="high",
            status="reported",
            incident_type="vehicle_breakdown"
        )

        assert any(
            item.id == incident.id
            for item in filtered
        )

        print("TEST 5 - INCIDENT FILTERING: PASSED")

        # --------------------------------------
        # TEST 6: DRIVER INCIDENT VISIBILITY
        # --------------------------------------

        driver_incidents = get_incidents(
            db,
            employee_id=driver.id
        )

        assert not any(
            item.id == incident.id
            for item in driver_incidents
        )

        print("TEST 6 - DRIVER INCIDENT VISIBILITY: PASSED")

        # --------------------------------------
        # TEST 7: CREATE RECOVERY PLAN
        # --------------------------------------

        plan = create_recovery_plan(
            db=db,
            created_by=admin.id,
            incident_id=incident.id,
            proposed_action="Arrange an alternative transport route.",
            alternative_route_id=1,
            estimated_recovery_cost=500,
            estimated_recovery_hours=3
        )

        recovery_plan_ids.append(plan.id)

        assert plan.status == "proposed"
        assert plan.incident_id == incident.id

        print("TEST 7 - RECOVERY PLAN CREATION: PASSED")

        # --------------------------------------
        # TEST 8: APPROVE RECOVERY PLAN
        # --------------------------------------

        approved_plan = decide_recovery_plan(
            db=db,
            plan_id=plan.id,
            reviewed_by=admin.id,
            decision="approved",
            comments="Approved for contingency testing."
        )

        assert approved_plan.status == "approved"

        print("TEST 8 - RECOVERY PLAN APPROVAL: PASSED")

        # --------------------------------------
        # TEST 9: CREATE SECOND RECOVERY PLAN
        # --------------------------------------

        rejected_plan = create_recovery_plan(
            db=db,
            created_by=admin.id,
            incident_id=incident.id,
            proposed_action="Use an unsuitable temporary recovery method.",
            estimated_recovery_cost=250,
            estimated_recovery_hours=2
        )

        recovery_plan_ids.append(rejected_plan.id)

        assert rejected_plan.status == "proposed"

        print("TEST 9 - SECOND RECOVERY PLAN: PASSED")

        # --------------------------------------
        # TEST 10: REJECT RECOVERY PLAN
        # --------------------------------------

        rejected_plan = decide_recovery_plan(
            db=db,
            plan_id=rejected_plan.id,
            reviewed_by=admin.id,
            decision="rejected",
            comments="Rejected during automated testing."
        )

        assert rejected_plan.status == "rejected"

        print("TEST 10 - RECOVERY PLAN REJECTION: PASSED")

        # --------------------------------------
        # TEST 11: INVALID APPROVAL DECISION
        # --------------------------------------

        try:
            decide_recovery_plan(
                db=db,
                plan_id=plan.id,
                reviewed_by=admin.id,
                decision="pending"
            )

            raise AssertionError(
                "Invalid approval decision was accepted."
            )

        except ValueError:
            print("TEST 11 - INVALID DECISION BLOCKED: PASSED")

        # --------------------------------------
        # TEST 12: RECORD CARGO RECOVERY
        # --------------------------------------

        recovery = record_cargo_recovery(
            db=db,
            recorded_by=admin.id,
            incident_id=incident.id,
            product_id=1,
            quantity_affected=100,
            quantity_recovered=70,
            quantity_damaged=20,
            quantity_lost=5,
            recovery_location="Temporary Recovery Depot",
            remarks="Automated contingency test."
        )

        cargo_recovery_ids.append(recovery.id)

        assert recovery.quantity_affected == 100
        assert recovery.quantity_recovered == 70
        assert recovery.quantity_damaged == 20
        assert recovery.quantity_lost == 5

        print("TEST 12 - CARGO RECOVERY RECORDING: PASSED")

        # --------------------------------------
        # TEST 13: INVALID CARGO BALANCE
        # --------------------------------------

        try:
            record_cargo_recovery(
                db=db,
                recorded_by=admin.id,
                incident_id=incident.id,
                product_id=1,
                quantity_affected=10,
                quantity_recovered=8,
                quantity_damaged=3,
                quantity_lost=0
            )

            raise AssertionError(
                "Invalid cargo quantities were accepted."
            )

        except ValueError:
            print("TEST 13 - INVALID CARGO BALANCE BLOCKED: PASSED")

        # --------------------------------------
        # TEST 14: RECOVERY PLAN DIRECTORY
        # --------------------------------------

        plans = get_recovery_plans(
            db,
            employee_id=admin.id,
            incident_id=incident.id
        )

        assert len(plans) >= 2

        assert any(
            item.id == plan.id and item.status == "approved"
            for item in plans
        )

        print("TEST 14 - RECOVERY PLAN DIRECTORY: PASSED")

        # --------------------------------------
        # TEST 15: CARGO RECOVERY DIRECTORY
        # --------------------------------------

        recoveries = get_cargo_recoveries(
            db,
            employee_id=admin.id,
            incident_id=incident.id,
            product_id=1
        )

        assert any(
            item.id == recovery.id
            for item in recoveries
        )

        print("TEST 15 - CARGO RECOVERY DIRECTORY: PASSED")

        # --------------------------------------
        # TEST 16: UPDATE INCIDENT
        # --------------------------------------

        updated = update_incident(
            db=db,
            incident_id=incident.id,
            updated_by=admin.id,
            severity="critical",
            status="recovery_in_progress",
            location="Updated Temporary Test Location",
            description="Incident updated during automated testing."
        )

        assert updated.severity == "critical"
        assert updated.status == "recovery_in_progress"

        print("TEST 16 - INCIDENT UPDATE: PASSED")

        # --------------------------------------
        # TEST 17: INVALID INCIDENT SEVERITY
        # --------------------------------------

        try:
            update_incident(
                db=db,
                incident_id=incident.id,
                updated_by=admin.id,
                severity="extreme"
            )

            raise AssertionError(
                "Invalid severity was accepted."
            )

        except ValueError:
            print("TEST 17 - INVALID SEVERITY BLOCKED: PASSED")

        # --------------------------------------
        # TEST 18: INCIDENT AUDIT HISTORY
        # --------------------------------------

        history = get_incident_audit_history(
            db,
            incident_id=incident.id,
            employee_id=admin.id
        )

        assert len(history) >= 7

        actions = [item.action for item in history]

        assert "incident_reported" in actions
        assert "recovery_plan_created" in actions
        assert "recovery_plan_approved" in actions
        assert "cargo_recovery_recorded" in actions
        assert "incident_updated" in actions

        print("TEST 18 - INCIDENT AUDIT HISTORY: PASSED")

        # --------------------------------------
        # TEST 19: DRIVER AUDIT ACCESS RESTRICTION
        # --------------------------------------

        try:
            get_incident_audit_history(
                db,
                incident_id=incident.id,
                employee_id=driver.id
            )

            raise AssertionError(
                "Driver accessed administrative audit history."
            )

        except PermissionError:
            print("TEST 19 - AUDIT ACCESS RESTRICTION: PASSED")

        # --------------------------------------
        # TEST 20: DRIVER UPDATE RESTRICTION
        # --------------------------------------

        try:
            update_incident(
                db=db,
                incident_id=incident.id,
                updated_by=driver.id,
                severity="low"
            )

            raise AssertionError(
                "Driver updated an incident without permission."
            )

        except PermissionError:
            print("TEST 20 - UPDATE ACCESS RESTRICTION: PASSED")

        # --------------------------------------
        # TEST 21: CONTINGENCY ANALYTICS
        # --------------------------------------

        summary = get_contingency_summary(
            db,
            employee_id=admin.id
        )

        assert isinstance(summary, dict)

        print("TEST 21 - CONTINGENCY ANALYTICS: PASSED")
        print("Analytics:", summary)

        # --------------------------------------
        # TEST 22: RESOLVE INCIDENT
        # --------------------------------------

        resolved = resolve_incident(
            db=db,
            incident_id=incident.id,
            resolved_by=admin.id,
            resolution_notes="Temporary test incident resolved successfully."
        )

        assert resolved.status == "resolved"
        assert resolved.resolved_at is not None

        print("TEST 22 - INCIDENT RESOLUTION: PASSED")

        # --------------------------------------
        # TEST 23: PREVENT DUPLICATE RESOLUTION
        # --------------------------------------

        try:
            resolve_incident(
                db=db,
                incident_id=incident.id,
                resolved_by=admin.id
            )

            raise AssertionError(
                "Already resolved incident was resolved again."
            )

        except ValueError:
            print("TEST 23 - DUPLICATE RESOLUTION BLOCKED: PASSED")

        print("\n==========================================")
        print("ALL 23 CONTINGENCY TESTS PASSED")
        print("==========================================")

    finally:

        # --------------------------------------
        # CLEANUP TEMPORARY TEST RECORDS
        # --------------------------------------

        if recovery_plan_ids:

            db.query(Approval).filter(
                Approval.entity_type == "recovery_plan",
                Approval.entity_id.in_(recovery_plan_ids)
            ).delete(synchronize_session=False)

        audit_conditions = []

        if incident_ids:
            audit_conditions.append(
                (AuditLog.entity_type == "incident")
                & (AuditLog.entity_id.in_(incident_ids))
            )

        if recovery_plan_ids:
            audit_conditions.append(
                (AuditLog.entity_type == "recovery_plan")
                & (AuditLog.entity_id.in_(recovery_plan_ids))
            )

        if cargo_recovery_ids:
            audit_conditions.append(
                (AuditLog.entity_type == "cargo_recovery")
                & (AuditLog.entity_id.in_(cargo_recovery_ids))
            )

        if audit_conditions:
            db.query(AuditLog).filter(
                or_(*audit_conditions)
            ).delete(synchronize_session=False)

        if cargo_recovery_ids:
            db.query(CargoRecovery).filter(
                CargoRecovery.id.in_(cargo_recovery_ids)
            ).delete(synchronize_session=False)

        if recovery_plan_ids:
            db.query(RecoveryPlan).filter(
                RecoveryPlan.id.in_(recovery_plan_ids)
            ).delete(synchronize_session=False)

        if incident_ids:
            db.query(Incident).filter(
                Incident.id.in_(incident_ids)
            ).delete(synchronize_session=False)

        if employee_ids:
            db.query(Employee).filter(
                Employee.id.in_(employee_ids)
            ).delete(synchronize_session=False)

        db.commit()
        db.close()

        print("\nTEMPORARY CONTINGENCY TEST RECORDS CLEANED UP.")


if __name__ == "__main__":
    run_tests()
