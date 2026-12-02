import uuid

from database.connection import SessionLocal
from database.models import Employee, Approval

from database.approval_operations import (
    get_approval_by_id,
    get_approval_by_number,
    get_pending_approvals,
    get_approvals_by_employee,
    get_approval_history,
    get_approval_summary
)


def test_approval_operations():

    db = SessionLocal()

    test_employee = None
    test_approvals = []

    try:

        print("\n======================================")
        print("OMNIX APPROVAL OPERATIONS TEST")
        print("======================================")

        # ----------------------------------
        # TEST 1: CREATE TEST EMPLOYEE
        # ----------------------------------

        print("\nTEST 1: CREATING TEST EMPLOYEE")

        unique_id = uuid.uuid4().hex[:8].upper()

        test_employee = Employee(
            employee_code=f"APR-TEST-{unique_id}",
            full_name="Approval Test Employee",
            role="manager",
            email=f"approval-{unique_id}@test.com",
            status="active"
        )

        db.add(test_employee)
        db.commit()
        db.refresh(test_employee)

        employee_id = test_employee.id

        print("Employee created:", employee_id)

        # ----------------------------------
        # TEST 2: CREATE APPROVAL RECORDS
        # ----------------------------------

        print("\nTEST 2: CREATING APPROVAL RECORDS")

        statuses = [
            "pending",
            "approved",
            "rejected"
        ]

        for status in statuses:

            approval = Approval(
                approval_number=(
                    f"APR-{uuid.uuid4().hex[:10].upper()}"
                ),
                entity_type="approval_test",
                entity_id=test_employee.id,
                requested_by=employee_id,
                reviewed_by=(
                    employee_id if status != "pending" else None
                ),
                approval_status=status,
                comments=(
                    "Test approval comment"
                    if status == "rejected"
                    else None
                )
            )

            db.add(approval)
            db.flush()

            test_approvals.append(approval)

        db.commit()

        for approval in test_approvals:
            db.refresh(approval)

        print("Created approvals:", len(test_approvals))

        # ----------------------------------
        # TEST 3: RETRIEVE BY ID
        # ----------------------------------

        print("\nTEST 3: RETRIEVING APPROVAL BY ID")

        result = get_approval_by_id(
            db,
            test_approvals[0].id
        )

        assert result is not None
        assert result.id == test_approvals[0].id

        print("Approval retrieval by ID: PASSED")

        # ----------------------------------
        # TEST 4: RETRIEVE BY NUMBER
        # ----------------------------------

        print("\nTEST 4: RETRIEVING APPROVAL BY NUMBER")

        result = get_approval_by_number(
            db,
            test_approvals[0].approval_number
        )

        assert result is not None
        assert (
            result.approval_number
            == test_approvals[0].approval_number
        )

        print("Approval retrieval by number: PASSED")

        # ----------------------------------
        # TEST 5: PENDING APPROVALS
        # ----------------------------------

        print("\nTEST 5: RETRIEVING PENDING APPROVALS")

        pending = get_pending_approvals(db)

        pending_ids = {
            approval.id for approval in pending
        }

        assert test_approvals[0].id in pending_ids

        assert all(
            approval.approval_status == "pending"
            for approval in pending
        )

        print("Pending approval retrieval: PASSED")

        # ----------------------------------
        # TEST 6: EMPLOYEE APPROVALS
        # ----------------------------------

        print("\nTEST 6: RETRIEVING EMPLOYEE APPROVALS")

        employee_records = get_approvals_by_employee(
            db,
            employee_id,
            involvement="all"
        )

        employee_ids = {
            approval.id for approval in employee_records
        }

        for approval in test_approvals:
            assert approval.id in employee_ids

        print("Employee approval retrieval: PASSED")

        # Requested approvals

        requested = get_approvals_by_employee(
            db,
            employee_id,
            involvement="requested"
        )

        assert len([
            a for a in requested
            if a.entity_type == "approval_test"
            and a.entity_id == employee_id
        ]) == 3

        print("Requested approvals filter: PASSED")

        # Reviewed approvals

        reviewed = get_approvals_by_employee(
            db,
            employee_id,
            involvement="reviewed"
        )

        reviewed_test_ids = {
            a.id for a in reviewed
        }

        assert test_approvals[1].id in reviewed_test_ids
        assert test_approvals[2].id in reviewed_test_ids
        assert test_approvals[0].id not in reviewed_test_ids

        print("Reviewed approvals filter: PASSED")

        # ----------------------------------
        # TEST 7: APPROVAL HISTORY
        # ----------------------------------

        print("\nTEST 7: RETRIEVING APPROVAL HISTORY")

        history = get_approval_history(
            db,
            entity_type="approval_test",
            entity_id=employee_id
        )

        assert len(history) == 3

        assert all(
            approval.requester is not None
            for approval in history
        )

        print("Approval history retrieval: PASSED")
        print("Requester details retrieval: PASSED")

        # ----------------------------------
        # TEST 8: APPROVAL SUMMARY
        # ----------------------------------

        print("\nTEST 8: APPROVAL SUMMARY")

        summary = get_approval_summary(db)

        assert summary["total"] >= 3

        assert summary["pending"] >= 1
        assert summary["approved"] >= 1
        assert summary["rejected"] >= 1

        print("Approval summary:", summary)

        print("Approval summary calculation: PASSED")

        print("\n======================================")
        print("ALL APPROVAL OPERATIONS TESTS PASSED")
        print("======================================")

    except Exception as error:

        db.rollback()

        print("\nTEST FAILED:", error)

        raise

    finally:

        # ----------------------------------
        # CLEANUP
        # ----------------------------------

        print("\nCLEANING UP TEST RECORDS")

        try:

            for approval in test_approvals:
                db.delete(approval)

            db.commit()

            if test_employee is not None:

                db.delete(test_employee)
                db.commit()

            print("TEST RECORDS CLEANED UP")

        except Exception as cleanup_error:

            db.rollback()

            print("CLEANUP ERROR:", cleanup_error)

        db.close()


if __name__ == "__main__":

    test_approval_operations()