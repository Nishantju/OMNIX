from datetime import date, timedelta

from database.connection import get_db
from database.models import Employee, Shift, EmployeeShift

from database.employee_operations import create_employee

from database.workforce_operations import (
    create_shift,
    get_shifts,
    schedule_employee_shift,
    get_employee_shifts,
    clock_in_employee,
    clock_out_employee,
    cancel_employee_shift,
    get_workforce_summary
)


TEST_EMPLOYEE_CODE = "TEST-WORKFORCE-001"
TEST_EMPLOYEE_EMAIL = "test.workforce@omnix.local"
TEST_SHIFT_NAME = "TEST-WORKFORCE-DAY"


def cleanup_test_records(db):
    """Remove only records belonging to this workforce test."""

    employee = db.query(Employee).filter(
        Employee.employee_code == TEST_EMPLOYEE_CODE
    ).first()

    shifts = db.query(Shift).filter(
        Shift.shift_name == TEST_SHIFT_NAME
    ).all()

    shift_ids = [shift.id for shift in shifts]

    if employee:
        db.query(EmployeeShift).filter(
            EmployeeShift.employee_id == employee.id
        ).delete(synchronize_session=False)

    if shift_ids:
        db.query(EmployeeShift).filter(
            EmployeeShift.shift_id.in_(shift_ids)
        ).delete(synchronize_session=False)

    if shifts:
        db.query(Shift).filter(
            Shift.id.in_(shift_ids)
        ).delete(synchronize_session=False)

    if employee:
        db.delete(employee)

    db.commit()


def run_workforce_tests():

    print("\n======================================")
    print("OMNIX WORKFORCE MANAGEMENT TEST")
    print("======================================")

    db_generator = get_db()
    db = next(db_generator)

    try:

        cleanup_test_records(db)

        # TEST 1: Employee registration

        print("\nTEST 1: TEMPORARY EMPLOYEE REGISTRATION")

        employee = create_employee(
            db=db,
            employee_code=TEST_EMPLOYEE_CODE,
            full_name="Test Workforce Employee",
            role="engineer",
            email=TEST_EMPLOYEE_EMAIL,
            department="Operations",
            designation="Workforce Test Employee"
        )

        assert employee.id is not None
        assert employee.status == "active"

        print("Temporary employee created:", employee.full_name)

        # TEST 2: Shift creation

        print("\nTEST 2: SHIFT CREATION")

        result = create_shift(
            db=db,
            shift_name=TEST_SHIFT_NAME,
            start_time="09:00",
            end_time="17:00",
            shift_type="day",
            night_allowance=0
        )

        shift_id = result["shift_id"]

        assert result["success"] is True

        print("Shift created:", result["shift_name"])

        # TEST 3: Duplicate shift protection

        print("\nTEST 3: DUPLICATE SHIFT PROTECTION")

        try:

            create_shift(
                db=db,
                shift_name=TEST_SHIFT_NAME,
                start_time="10:00",
                end_time="18:00"
            )

            raise AssertionError(
                "Duplicate shift was incorrectly accepted."
            )

        except ValueError as error:

            print("Duplicate shift rejected:", error)

        # TEST 4: Shift directory

        print("\nTEST 4: SHIFT DIRECTORY")

        shifts = get_shifts(
            db,
            status="active"
        )

        assert any(
            shift.id == shift_id
            for shift in shifts
        )

        print("Shift directory: PASSED")

        # TEST 5: Employee shift scheduling

        print("\nTEST 5: EMPLOYEE SHIFT SCHEDULING")

        first_date = date.today() + timedelta(days=1)

        result = schedule_employee_shift(
            db=db,
            employee_id=employee.id,
            shift_id=shift_id,
            shift_date=first_date
        )

        employee_shift_id = result["employee_shift_id"]

        assert result["success"] is True

        print("Employee shift scheduled:", employee_shift_id)

        # TEST 6: Duplicate scheduling protection

        print("\nTEST 6: DUPLICATE SCHEDULING PROTECTION")

        try:

            schedule_employee_shift(
                db=db,
                employee_id=employee.id,
                shift_id=shift_id,
                shift_date=first_date
            )

            raise AssertionError(
                "Duplicate employee scheduling was accepted."
            )

        except ValueError as error:

            print("Duplicate scheduling rejected:", error)

        # TEST 7: Employee shift lookup

        print("\nTEST 7: EMPLOYEE SHIFT LOOKUP")

        assignments = get_employee_shifts(
            db,
            employee_id=employee.id,
            shift_date=first_date
        )

        assert any(
            assignment.id == employee_shift_id
            for assignment in assignments
        )

        print("Employee shift lookup: PASSED")

        # TEST 8: Clock-in

        print("\nTEST 8: EMPLOYEE CLOCK-IN")

        result = clock_in_employee(
            db,
            employee_shift_id
        )

        assert result["success"] is True

        assignment = db.query(EmployeeShift).filter(
            EmployeeShift.id == employee_shift_id
        ).first()

        assert assignment.actual_start is not None
        assert assignment.status == "in_progress"

        print("Clock-in recorded successfully.")

        # TEST 9: Duplicate clock-in protection

        print("\nTEST 9: DUPLICATE CLOCK-IN PROTECTION")

        try:

            clock_in_employee(
                db,
                employee_shift_id
            )

            raise AssertionError(
                "Duplicate clock-in was accepted."
            )

        except ValueError as error:

            print("Duplicate clock-in rejected:", error)

        # TEST 10: Clock-out

        print("\nTEST 10: EMPLOYEE CLOCK-OUT")

        result = clock_out_employee(
            db,
            employee_shift_id
        )

        assert result["success"] is True
        assert result["worked_hours"] >= 0

        assignment = db.query(EmployeeShift).filter(
            EmployeeShift.id == employee_shift_id
        ).first()

        assert assignment.actual_end is not None
        assert assignment.status == "completed"

        print("Clock-out recorded successfully.")
        print("Calculated worked hours:", result["worked_hours"])

        # TEST 11: Completed shift cannot be cancelled

        print("\nTEST 11: COMPLETED SHIFT PROTECTION")

        try:

            cancel_employee_shift(
                db,
                employee_shift_id
            )

            raise AssertionError(
                "Completed shift was incorrectly cancelled."
            )

        except ValueError as error:

            print("Completed shift protected:", error)

        # TEST 12: Schedule another shift for cancellation

        print("\nTEST 12: SHIFT CANCELLATION")

        second_date = date.today() + timedelta(days=2)

        second_result = schedule_employee_shift(
            db=db,
            employee_id=employee.id,
            shift_id=shift_id,
            shift_date=second_date
        )

        second_assignment_id = second_result["employee_shift_id"]

        cancel_result = cancel_employee_shift(
            db,
            second_assignment_id
        )

        assert cancel_result["success"] is True

        cancelled_assignment = db.query(EmployeeShift).filter(
            EmployeeShift.id == second_assignment_id
        ).first()

        assert cancelled_assignment.status == "cancelled"

        print("Scheduled shift cancelled successfully.")

        # TEST 13: Workforce summary

        print("\nTEST 13: WORKFORCE SUMMARY")

        summary = get_workforce_summary(db)

        assert summary["total_active_employees"] >= 1
        assert summary["total_active_shifts"] >= 1
        assert summary["employees_by_role"].get("engineer", 0) >= 1

        print("Active employees:", summary["total_active_employees"])
        print("Active shifts:", summary["total_active_shifts"])
        print("Scheduled shifts:", summary["scheduled_shifts"])
        print("Employees clocked in:", summary["employees_clocked_in"])
        print("Completed shifts:", summary["completed_shifts"])
        print("Cancelled shifts:", summary["cancelled_shifts"])

        print("\nALL WORKFORCE MANAGEMENT TESTS PASSED")

    finally:

        cleanup_test_records(db)

        db.close()
        db_generator.close()

        print("\nTEST RECORDS CLEANED UP")


if __name__ == "__main__":
    run_workforce_tests()