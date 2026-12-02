from database.connection import get_db
from database.models import Employee

from database.employee_operations import create_employee

from utils.authorization import (
    get_employee_permissions,
    require_permission
)


def run_authorization_tests():

    print("\n======================================")
    print("OMNIX AUTHORIZATION TEST")
    print("======================================")

    db_generator = get_db()
    db = next(db_generator)

    test_employees = [
        ("TEST-AUTH-ADM", "Test Admin", "admin"),
        ("TEST-AUTH-MGR", "Test Manager", "manager"),
        ("TEST-AUTH-ENG", "Test Engineer", "engineer"),
        ("TEST-AUTH-WHS", "Test Warehouse Staff", "warehouse_staff"),
        ("TEST-AUTH-DSP", "Test Dispatcher", "dispatcher"),
        ("TEST-AUTH-DRV", "Test Driver", "driver")
    ]

    employee_ids = []

    try:

        # TEST 1: Create test employees

        print("\nTEST 1: CREATING TEST EMPLOYEES")

        for code, name, role in test_employees:

            employee = create_employee(
                db=db,
                employee_code=code,
                full_name=name,
                role=role
            )

            employee_ids.append(employee.id)

            print(
                f"{employee.full_name}: "
                f"{employee.role}"
            )

        # TEST 2: Display employee permissions

        print("\nTEST 2: ROLE PERMISSIONS")

        for employee_id in employee_ids:

            employee = db.query(Employee).filter(
                Employee.id == employee_id
            ).first()

            permissions = get_employee_permissions(
                db,
                employee_id
            )

            print(
                f"\n{employee.role.upper()}:"
            )

            print(
                "Permissions:",
                sorted(permissions)
            )

        # TEST 3: Admin approval permission

        print("\nTEST 3: ADMIN APPROVAL")

        assert require_permission(
            db,
            employee_ids[0],
            "approve_inventory_transfer"
        )

        print("Admin approval permission: PASSED")

        # TEST 4: Manager approval permission

        print("\nTEST 4: MANAGER APPROVAL")

        assert require_permission(
            db,
            employee_ids[1],
            "approve_inventory_transfer"
        )

        print("Manager approval permission: PASSED")

        # TEST 5: Engineer approval restriction

        print("\nTEST 5: ENGINEER RESTRICTION")

        try:

            require_permission(
                db,
                employee_ids[2],
                "approve_inventory_transfer"
            )

            raise AssertionError(
                "Engineer was incorrectly allowed to approve."
            )

        except PermissionError:

            print("Engineer approval correctly rejected.")

        # TEST 6: Engineer request permission

        print("\nTEST 6: ENGINEER REQUEST")

        assert require_permission(
            db,
            employee_ids[2],
            "request_inventory_transfer"
        )

        print("Engineer request permission: PASSED")

        # TEST 7: Warehouse dispatch permission

        print("\nTEST 7: WAREHOUSE DISPATCH")

        assert require_permission(
            db,
            employee_ids[3],
            "dispatch_inventory_transfer"
        )

        print("Warehouse dispatch permission: PASSED")

        # TEST 8: Dispatcher permission

        print("\nTEST 8: DISPATCHER PERMISSION")

        assert require_permission(
            db,
            employee_ids[4],
            "dispatch_inventory_transfer"
        )

        print("Dispatcher permission: PASSED")

        # TEST 9: Driver restriction

        print("\nTEST 9: DRIVER RESTRICTION")

        try:

            require_permission(
                db,
                employee_ids[5],
                "approve_inventory_transfer"
            )

            raise AssertionError(
                "Driver was incorrectly allowed to approve."
            )

        except PermissionError:

            print("Driver approval correctly rejected.")

        # TEST 10: Inactive employee restriction

        print("\nTEST 10: INACTIVE EMPLOYEE")

        driver = db.query(Employee).filter(
            Employee.id == employee_ids[5]
        ).first()

        driver.status = "inactive"
        db.commit()

        try:

            get_employee_permissions(
                db,
                employee_ids[5]
            )

            raise AssertionError(
                "Inactive employee was incorrectly authorized."
            )

        except PermissionError:

            print("Inactive employee correctly rejected.")

        print("\nALL AUTHORIZATION TESTS PASSED")

    finally:

        # Clean up test employees

        db.query(Employee).filter(
            Employee.id.in_(employee_ids)
        ).delete(synchronize_session=False)

        db.commit()

        db.close()
        db_generator.close()

        print("\nTEST EMPLOYEES CLEANED UP")


if __name__ == "__main__":
    run_authorization_tests()