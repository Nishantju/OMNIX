from database.connection import get_db
from database.models import Employee

from database.employee_operations import (
    create_employee,
    get_employee_by_id,
    get_employee_by_code,
    get_employees
)


def run_employee_tests():

    print("\n======================================")
    print("OMNIX EMPLOYEE MANAGEMENT TEST")
    print("======================================")

    db_generator = get_db()
    db = next(db_generator)

    test_codes = [
        "TEST-ADM-001",
        "TEST-MGR-001",
        "TEST-ENG-001"
    ]

    try:

        # Clean up records from an earlier test run

        db.query(Employee).filter(
            Employee.employee_code.in_(test_codes)
        ).delete(synchronize_session=False)

        db.commit()

        # TEST 1: Create employees

        print("\nTEST 1: EMPLOYEE REGISTRATION")

        admin = create_employee(
            db=db,
            employee_code="TEST-ADM-001",
            full_name="Test Administrator",
            role="admin",
            email="test.admin@omnix.local",
            department="Administration",
            designation="System Administrator"
        )

        manager = create_employee(
            db=db,
            employee_code="TEST-MGR-001",
            full_name="Test Manager",
            role="manager",
            email="test.manager@omnix.local",
            department="Operations",
            designation="Operations Manager"
        )

        engineer = create_employee(
            db=db,
            employee_code="TEST-ENG-001",
            full_name="Test Engineer",
            role="engineer",
            email="test.engineer@omnix.local",
            department="Engineering",
            designation="Operations Engineer"
        )

        print("Administrator created:", admin.full_name)
        print("Manager created:", manager.full_name)
        print("Engineer created:", engineer.full_name)

        assert admin.role == "admin"
        assert manager.role == "manager"
        assert engineer.role == "engineer"

        # TEST 2: Retrieve employee by ID

        print("\nTEST 2: EMPLOYEE ID LOOKUP")

        found_employee = get_employee_by_id(
            db,
            manager.id
        )

        assert found_employee is not None
        assert found_employee.employee_code == "TEST-MGR-001"

        print("Employee ID lookup: PASSED")

        # TEST 3: Retrieve employee by code

        print("\nTEST 3: EMPLOYEE CODE LOOKUP")

        found_employee = get_employee_by_code(
            db,
            "TEST-ENG-001"
        )

        assert found_employee is not None
        assert found_employee.role == "engineer"

        print("Employee code lookup: PASSED")

        # TEST 4: Retrieve all employees

        print("\nTEST 4: EMPLOYEE LIST")

        employees = get_employees(db)

        test_employees = [
            employee for employee in employees
            if employee.employee_code in test_codes
        ]

        assert len(test_employees) == 3

        print("Registered test employees:", len(test_employees))

        # TEST 5: Filter employees by role

        print("\nTEST 5: ROLE FILTERING")

        managers = get_employees(
            db,
            role="manager"
        )

        assert any(
            employee.employee_code == "TEST-MGR-001"
            for employee in managers
        )

        print("Manager role filtering: PASSED")

        # TEST 6: Invalid role protection

        print("\nTEST 6: INVALID ROLE PROTECTION")

        try:

            create_employee(
                db=db,
                employee_code="TEST-INVALID-001",
                full_name="Invalid Employee",
                role="superuser"
            )

            raise AssertionError(
                "Invalid role was incorrectly accepted."
            )

        except ValueError as error:

            print("Invalid role rejected:", error)

        # TEST 7: Duplicate employee code protection

        print("\nTEST 7: DUPLICATE EMPLOYEE PROTECTION")

        try:

            create_employee(
                db=db,
                employee_code="TEST-MGR-001",
                full_name="Duplicate Manager",
                role="manager"
            )

            raise AssertionError(
                "Duplicate employee code was accepted."
            )

        except ValueError as error:

            print("Duplicate employee rejected:", error)

        print("\nALL EMPLOYEE MANAGEMENT TESTS PASSED")

    finally:

        # Remove only records created by this test

        db.query(Employee).filter(
            Employee.employee_code.in_(test_codes)
        ).delete(synchronize_session=False)

        db.commit()

        db.close()
        db_generator.close()

        print("\nTEST RECORDS CLEANED UP")


if __name__ == "__main__":
    run_employee_tests()