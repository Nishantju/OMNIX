from datetime import datetime, timedelta, timezone
from uuid import uuid4

from database.connection import SessionLocal
from database.models import Employee, Task, AuditLog

from database.task_operations import (
    create_task,
    get_task_by_id,
    get_tasks,
    assign_task,
    update_task,
    start_task,
    complete_task,
    cancel_task,
    get_overdue_tasks,
    get_task_summary,
    get_employee_task_summary
)


def run_tests():

    db = SessionLocal()

    employees = []
    task_ids = []

    print("\n===================================")
    print("OMNIX TASK MANAGEMENT TEST")
    print("===================================\n")

    try:

        # ----------------------------------------
        # TEST SETUP
        # ----------------------------------------

        unique = uuid4().hex[:8].upper()

        admin = Employee(
            employee_code=f"TEST-ADMIN-{unique}",
            full_name="Temporary Task Administrator",
            role="admin",
            status="active"
        )

        engineer = Employee(
            employee_code=f"TEST-ENG-{unique}",
            full_name="Temporary Task Engineer",
            role="engineer",
            status="active"
        )

        other_engineer = Employee(
            employee_code=f"TEST-ENG2-{unique}",
            full_name="Temporary Task Engineer Two",
            role="engineer",
            status="active"
        )

        db.add_all([
            admin,
            engineer,
            other_engineer
        ])

        db.commit()

        db.refresh(admin)
        db.refresh(engineer)
        db.refresh(other_engineer)

        employees.extend([
            admin.id,
            engineer.id,
            other_engineer.id
        ])

        print("TEST SETUP: SUCCESS")

        # ----------------------------------------
        # TEST 1: CREATE TASK
        # ----------------------------------------

        task = create_task(
            db=db,
            created_by=admin.id,
            title="Test Inventory Inspection",
            description="Temporary task for backend testing",
            assigned_employee_id=engineer.id,
            priority="high",
            due_date=datetime.now(timezone.utc)
            + timedelta(days=2)
        )

        task_ids.append(task.id)

        assert task.status == "pending"
        assert task.priority == "high"
        assert task.assigned_employee_id == engineer.id

        print("TEST 1 - TASK CREATION: PASSED")

        # ----------------------------------------
        # TEST 2: TASK LOOKUP
        # ----------------------------------------

        retrieved = get_task_by_id(
            db,
            task.id
        )

        assert retrieved.id == task.id

        print("TEST 2 - TASK LOOKUP: PASSED")

        # ----------------------------------------
        # TEST 3: TASK ASSIGNMENT
        # ----------------------------------------

        assigned = assign_task(
            db,
            task.id,
            other_engineer.id,
            admin.id
        )

        assert assigned.assigned_employee_id == other_engineer.id

        print("TEST 3 - TASK ASSIGNMENT: PASSED")

        # ----------------------------------------
        # TEST 4: TASK UPDATE
        # ----------------------------------------

        updated = update_task(
            db,
            task.id,
            admin.id,
            title="Updated Inventory Inspection",
            priority="critical",
            description="Updated test description"
        )

        assert updated.title == "Updated Inventory Inspection"
        assert updated.priority == "critical"

        print("TEST 4 - TASK UPDATE: PASSED")

        # ----------------------------------------
        # TEST 5: OWNERSHIP PROTECTION
        # ----------------------------------------

        ownership_blocked = False

        try:

            start_task(
                db,
                task.id,
                engineer.id
            )

        except PermissionError:

            ownership_blocked = True

        assert ownership_blocked

        print("TEST 5 - EMPLOYEE OWNERSHIP: PASSED")

        # ----------------------------------------
        # TEST 6: START TASK
        # ----------------------------------------

        started = start_task(
            db,
            task.id,
            other_engineer.id
        )

        assert started.status == "in_progress"

        print("TEST 6 - START TASK: PASSED")

        # ----------------------------------------
        # TEST 7: COMPLETE TASK
        # ----------------------------------------

        completed = complete_task(
            db,
            task.id,
            other_engineer.id
        )

        assert completed.status == "completed"
        assert completed.completed_at is not None

        print("TEST 7 - COMPLETE TASK: PASSED")

        # ----------------------------------------
        # TEST 8: CANCEL TASK
        # ----------------------------------------

        cancelled_task = create_task(
            db=db,
            created_by=admin.id,
            title="Test Cancellation Task",
            assigned_employee_id=engineer.id
        )

        task_ids.append(cancelled_task.id)

        cancelled = cancel_task(
            db,
            cancelled_task.id,
            admin.id
        )

        assert cancelled.status == "cancelled"

        print("TEST 8 - CANCEL TASK: PASSED")

        # ----------------------------------------
        # TEST 9: UNAUTHORIZED TASK CREATION
        # ----------------------------------------

        unauthorized_blocked = False

        try:

            create_task(
                db=db,
                created_by=engineer.id,
                title="Unauthorized Task"
            )

        except PermissionError:

            unauthorized_blocked = True

        assert unauthorized_blocked

        print("TEST 9 - AUTHORIZATION: PASSED")

        # ----------------------------------------
        # TEST 10: OVERDUE TASK DETECTION
        # ----------------------------------------

        overdue_task = create_task(
            db=db,
            created_by=admin.id,
            title="Test Overdue Task",
            assigned_employee_id=engineer.id,
            due_date=datetime.now(timezone.utc)
            - timedelta(days=1)
        )

        task_ids.append(overdue_task.id)

        overdue_tasks = get_overdue_tasks(db)

        assert any(
            item.id == overdue_task.id
            for item in overdue_tasks
        )

        print("TEST 10 - OVERDUE DETECTION: PASSED")

        # ----------------------------------------
        # TEST 11: TASK DIRECTORY
        # ----------------------------------------

        directory = get_tasks(
            db,
            employee_id=engineer.id
        )

        assert any(
            item.id == overdue_task.id
            for item in directory
        )

        print("TEST 11 - TASK DIRECTORY: PASSED")

        # ----------------------------------------
        # TEST 12: TASK SUMMARY
        # ----------------------------------------

        summary = get_task_summary(db)

        assert "total_tasks" in summary
        assert "pending" in summary
        assert "in_progress" in summary
        assert "completed" in summary
        assert "cancelled" in summary
        assert "overdue" in summary

        print("TEST 12 - TASK SUMMARY: PASSED")

        # ----------------------------------------
        # TEST 13: EMPLOYEE TASK SUMMARY
        # ----------------------------------------

        employee_summary = get_employee_task_summary(
            db,
            engineer.id
        )

        assert employee_summary["employee_id"] == engineer.id
        assert employee_summary["total_tasks"] >= 1

        print("TEST 13 - EMPLOYEE SUMMARY: PASSED")

        # ----------------------------------------
        # TEST 14: AUDIT LOGGING
        # ----------------------------------------

        audit_count = db.query(AuditLog).filter(
            AuditLog.entity_type == "task",
            AuditLog.entity_id.in_(task_ids)
        ).count()

        assert audit_count >= 8

        print("TEST 14 - AUDIT LOGGING: PASSED")

        print("\n===================================")
        print("ALL 14 TASK TESTS PASSED")
        print("===================================")

        print("\nTask summary during test:")
        print(summary)

    finally:

        # ----------------------------------------
        # CLEANUP TEMPORARY TEST RECORDS
        # ----------------------------------------

        if task_ids:

            db.query(AuditLog).filter(
                AuditLog.entity_type == "task",
                AuditLog.entity_id.in_(task_ids)
            ).delete(
                synchronize_session=False
            )

            db.query(Task).filter(
                Task.id.in_(task_ids)
            ).delete(
                synchronize_session=False
            )

        if employees:

            db.query(Employee).filter(
                Employee.id.in_(employees)
            ).delete(
                synchronize_session=False
            )

        db.commit()
        db.close()

        print("\nTEMPORARY TEST RECORDS CLEANED UP.")


if __name__ == "__main__":
    run_tests()