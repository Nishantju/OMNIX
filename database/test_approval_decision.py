import uuid

from database.connection import SessionLocal
from database.models import Employee, Approval

from database.approval_operations import (
    update_approval_decision
)


def test_approval_decision():

    db = SessionLocal()

    manager = None
    approval = None

    try:

        print("\n======================================")
        print("OMNIX CENTRALIZED APPROVAL TEST")
        print("======================================")

        # ----------------------------------
        # TEST 1: CREATE MANAGER
        # ----------------------------------

        print("\nTEST 1: CREATING TEST MANAGER")

        unique_id = uuid.uuid4().hex[:8].upper()

        manager = Employee(
            employee_code=f"DEC-MGR-{unique_id}",
            full_name="Decision Test Manager",
            role="manager",
            email=f"decision-{unique_id}@test.com",
            status="active"
        )

        db.add(manager)
        db.commit()
        db.refresh(manager)

        print("Manager ID:", manager.id)

        # ----------------------------------
        # TEST 2: CREATE PENDING APPROVAL
        # ----------------------------------

        print("\nTEST 2: CREATING PENDING APPROVAL")

        approval = Approval(
            approval_number=f"APR-{uuid.uuid4().hex[:10].upper()}",
            entity_type="decision_test",
            entity_id=manager.id,
            requested_by=manager.id,
            approval_status="pending"
        )

        db.add(approval)
        db.commit()
        db.refresh(approval)

        print("Approval:", approval.approval_number)
        print("Initial status:", approval.approval_status)

        # ----------------------------------
        # TEST 3: INVALID DECISION
        # ----------------------------------

        print("\nTEST 3: VALIDATING INVALID DECISION")

        try:

            update_approval_decision(
                db=db,
                entity_type="decision_test",
                entity_id=manager.id,
                reviewed_by=manager.id,
                decision="cancelled"
            )

            raise AssertionError(
                "Invalid decision was not rejected."
            )

        except ValueError as error:

            print("Invalid decision blocked:", error)

        db.rollback()

        # ----------------------------------
        # TEST 4: APPROVE REQUEST
        # ----------------------------------

        print("\nTEST 4: APPROVING REQUEST")

        result = update_approval_decision(
            db=db,
            entity_type="decision_test",
            entity_id=manager.id,
            reviewed_by=manager.id,
            decision="approved"
        )

        assert result.approval_status == "approved"
        assert result.reviewed_by == manager.id
        assert result.reviewed_at is not None

        print("Approval decision: PASSED")
        print("Status:", result.approval_status)
        print("Reviewed by:", result.reviewed_by)
        print("Reviewed at:", result.reviewed_at)

        # Commit the successful approval decision

        db.commit()

        print("Approval transaction committed: PASSED")

        # ----------------------------------
        # TEST 5: DUPLICATE DECISION
        # ----------------------------------

        print("\nTEST 5: DUPLICATE DECISION PROTECTION")

        try:

            update_approval_decision(
                db=db,
                entity_type="decision_test",
                entity_id=manager.id,
                reviewed_by=manager.id,
                decision="rejected"
            )

            raise AssertionError(
                "Duplicate decision was not blocked."
            )

        except ValueError as error:

            print("Duplicate decision blocked:", error)

        db.rollback()

        assert approval.approval_status == "approved"

        print("Original approval status preserved: PASSED")

        print("\n======================================")
        print("ALL CENTRALIZED APPROVAL TESTS PASSED")
        print("======================================")

    except Exception as error:

        db.rollback()

        print("\nTEST FAILED:", error)

        raise

    finally:

        print("\nCLEANING UP TEST RECORDS")

        try:

            if approval is not None:
                db.delete(approval)

            if manager is not None:
                db.delete(manager)

            db.commit()

            print("TEST RECORDS CLEANED UP")

        except Exception as cleanup_error:

            db.rollback()

            print("CLEANUP ERROR:", cleanup_error)

        db.close()


if __name__ == "__main__":

    test_approval_decision()