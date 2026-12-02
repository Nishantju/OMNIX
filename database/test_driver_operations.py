from datetime import datetime, timedelta, timezone
from uuid import uuid4

from database.connection import SessionLocal

from database.models import Employee, Driver

from database.driver_operations import (
    create_driver,
    get_driver_by_id,
    get_driver_by_employee_id,
    get_driver_by_license,
    get_drivers,
    update_driver,
    update_driver_status
)


# ============================================================
# TEST HELPERS
# ============================================================

def create_test_employee(db, role="driver", status="active"):

    token = uuid4().hex[:10].upper()

    employee = Employee(
        employee_code=f"DRVTEST-{token}",
        full_name=f"Test Driver {token}",
        role=role,
        status=status
    )

    db.add(employee)
    db.commit()
    db.refresh(employee)

    return employee


def future_expiry():

    return datetime.now(timezone.utc) + timedelta(days=365)


def expect_error(function, expected_message):

    try:
        function()

    except ValueError as error:

        assert expected_message.lower() in str(error).lower(), (
            f"Expected '{expected_message}', got '{error}'"
        )

        return

    raise AssertionError(
        f"Expected ValueError containing: {expected_message}"
    )


# ============================================================
# MAIN TEST
# ============================================================

def run_tests():

    db = SessionLocal()

    test_employee_ids = []
    test_driver_ids = []

    passed = 0

    try:

        print("\n======================================")
        print("OMNIX DRIVER MANAGEMENT TEST")
        print("======================================")

        # ----------------------------------------------------
        # TEST 1: Successful driver registration
        # ----------------------------------------------------

        employee = create_test_employee(db)

        test_employee_ids.append(employee.id)

        driver = create_driver(
            db=db,
            employee_id=employee.id,
            license_number=f"TEST-{uuid4().hex[:10]}",
            license_expiry=future_expiry(),
            license_category="LMV",
            experience_years=3,
            maximum_daily_hours=8
        )

        test_driver_ids.append(driver.id)

        assert driver.employee_id == employee.id
        assert driver.status == "available"

        print("TEST 1 PASSED: Driver registration")
        passed += 1

        # ----------------------------------------------------
        # TEST 2: Retrieve driver by ID
        # ----------------------------------------------------

        retrieved = get_driver_by_id(db, driver.id)

        assert retrieved is not None
        assert retrieved.id == driver.id

        print("TEST 2 PASSED: Retrieve driver by ID")
        passed += 1

        # ----------------------------------------------------
        # TEST 3: Retrieve driver by employee ID
        # ----------------------------------------------------

        retrieved = get_driver_by_employee_id(
            db,
            employee.id
        )

        assert retrieved is not None
        assert retrieved.id == driver.id

        print("TEST 3 PASSED: Retrieve driver by employee ID")
        passed += 1

        # ----------------------------------------------------
        # TEST 4: Retrieve driver by licence
        # ----------------------------------------------------

        retrieved = get_driver_by_license(
            db,
            driver.license_number.lower()
        )

        assert retrieved is not None
        assert retrieved.id == driver.id

        print("TEST 4 PASSED: Retrieve driver by licence")
        passed += 1

        # ----------------------------------------------------
        # TEST 5: Duplicate driver profile blocked
        # ----------------------------------------------------

        expect_error(
            lambda: create_driver(
                db=db,
                employee_id=employee.id,
                license_number="ANOTHER-LICENSE",
                license_expiry=future_expiry(),
                license_category="LMV",
                experience_years=2
            ),
            "already has a driver profile"
        )

        print("TEST 5 PASSED: Duplicate driver profile blocked")
        passed += 1

        # ----------------------------------------------------
        # TEST 6: Employee with wrong role blocked
        # ----------------------------------------------------

        admin_employee = create_test_employee(
            db,
            role="admin"
        )

        test_employee_ids.append(admin_employee.id)

        expect_error(
            lambda: create_driver(
                db=db,
                employee_id=admin_employee.id,
                license_number="WRONG-ROLE-TEST",
                license_expiry=future_expiry(),
                license_category="LMV",
                experience_years=2
            ),
            "driver role"
        )

        print("TEST 6 PASSED: Wrong employee role blocked")
        passed += 1

        # ----------------------------------------------------
        # TEST 7: Inactive employee blocked
        # ----------------------------------------------------

        inactive_employee = create_test_employee(
            db,
            role="driver",
            status="inactive"
        )

        test_employee_ids.append(inactive_employee.id)

        expect_error(
            lambda: create_driver(
                db=db,
                employee_id=inactive_employee.id,
                license_number="INACTIVE-TEST",
                license_expiry=future_expiry(),
                license_category="LMV",
                experience_years=2
            ),
            "active employees"
        )

        print("TEST 7 PASSED: Inactive employee blocked")
        passed += 1

        # ----------------------------------------------------
        # TEST 8: Expired licence blocked
        # ----------------------------------------------------

        expect_error(
            lambda: create_driver(
                db=db,
                employee_id=create_test_employee(db).id,
                license_number="EXPIRED-TEST",
                license_expiry=(
                    datetime.now(timezone.utc)
                    - timedelta(days=10)
                ),
                license_category="LMV",
                experience_years=2
            ),
            "must not be expired"
        )

        # Capture the additional employee created above.
        expired_employee = (
            db.query(Employee)
            .filter(
                Employee.employee_code.like("DRVTEST-%")
            )
            .order_by(Employee.id.desc())
            .first()
        )

        if expired_employee and expired_employee.id not in test_employee_ids:
            test_employee_ids.append(expired_employee.id)

        print("TEST 8 PASSED: Expired licence blocked")
        passed += 1

        # ----------------------------------------------------
        # TEST 9: Invalid experience blocked
        # ----------------------------------------------------

        another_employee = create_test_employee(db)
        test_employee_ids.append(another_employee.id)

        expect_error(
            lambda: create_driver(
                db=db,
                employee_id=another_employee.id,
                license_number="INVALID-EXPERIENCE",
                license_expiry=future_expiry(),
                license_category="LMV",
                experience_years=-2
            ),
            "greater than zero"
        )

        print("TEST 9 PASSED: Invalid experience blocked")
        passed += 1

        # ----------------------------------------------------
        # TEST 10: Invalid daily hours blocked
        # ----------------------------------------------------

        expect_error(
            lambda: create_driver(
                db=db,
                employee_id=another_employee.id,
                license_number="INVALID-HOURS",
                license_expiry=future_expiry(),
                license_category="LMV",
                experience_years=2,
                maximum_daily_hours=25
            ),
            "cannot exceed 24"
        )

        print("TEST 10 PASSED: Invalid daily hours blocked")
        passed += 1

        # ----------------------------------------------------
        # TEST 11: Duplicate licence blocked
        # ----------------------------------------------------

        another_employee_2 = create_test_employee(db)
        test_employee_ids.append(another_employee_2.id)

        expect_error(
            lambda: create_driver(
                db=db,
                employee_id=another_employee_2.id,
                license_number=driver.license_number,
                license_expiry=future_expiry(),
                license_category="LMV",
                experience_years=2
            ),
            "licence number already exists"
        )

        print("TEST 11 PASSED: Duplicate licence blocked")
        passed += 1

        # ----------------------------------------------------
        # TEST 12: Driver specifications updated
        # ----------------------------------------------------

        updated = update_driver(
            db=db,
            driver_id=driver.id,
            license_category="HMV",
            experience_years=5,
            maximum_daily_hours=9
        )

        assert updated.license_category == "HMV"
        assert updated.experience_years == 5
        assert updated.maximum_daily_hours == 9

        print("TEST 12 PASSED: Driver specifications updated")
        passed += 1

        # ----------------------------------------------------
        # TEST 13: Driver unavailable
        # ----------------------------------------------------

        updated = update_driver_status(
            db,
            driver.id,
            "unavailable"
        )

        assert updated.status == "unavailable"

        print("TEST 13 PASSED: Driver marked unavailable")
        passed += 1

        # ----------------------------------------------------
        # TEST 14: Driver available again
        # ----------------------------------------------------

        updated = update_driver_status(
            db,
            driver.id,
            "available"
        )

        assert updated.status == "available"

        print("TEST 14 PASSED: Driver marked available")
        passed += 1

        # ----------------------------------------------------
        # TEST 15: Invalid driver status blocked
        # ----------------------------------------------------

        expect_error(
            lambda: update_driver_status(
                db,
                driver.id,
                "on_leave"
            ),
            "available or unavailable"
        )

        print("TEST 15 PASSED: Invalid status blocked")
        passed += 1

        # ----------------------------------------------------
        # TEST 16: Assigned driver protected
        # ----------------------------------------------------

        driver.status = "assigned"
        db.commit()

        expect_error(
            lambda: update_driver_status(
                db,
                driver.id,
                "unavailable"
            ),
            "cannot be changed manually"
        )

        print("TEST 16 PASSED: Assigned driver protected")
        passed += 1

        # ----------------------------------------------------
        # TEST 17: Driver listing and filtering
        # ----------------------------------------------------

        drivers = get_drivers(
            db,
            employee_id=employee.id
        )

        assert any(
            item.id == driver.id
            for item in drivers
        )

        print("TEST 17 PASSED: Driver listing and filtering")
        passed += 1

        # ----------------------------------------------------
        # TEST 18: Missing driver returns None
        # ----------------------------------------------------

        missing = get_driver_by_id(
            db,
            999999999
        )

        assert missing is None

        print("TEST 18 PASSED: Missing driver handled")
        passed += 1

        print("\n======================================")
        print(f"RESULT: {passed}/18 TESTS PASSED")
        print("======================================")

    finally:

        # ----------------------------------------------------
        # CLEANUP TEMPORARY TEST DATA
        # ----------------------------------------------------

        db.rollback()

        for driver_id in test_driver_ids:

            db.query(Driver).filter(
                Driver.id == driver_id
            ).delete(synchronize_session=False)

        for employee_id in test_employee_ids:

            db.query(Employee).filter(
                Employee.id == employee_id
            ).delete(synchronize_session=False)

        db.commit()
        db.close()

        print("\nTEST CLEANUP COMPLETED")


if __name__ == "__main__":
    run_tests()