from getpass import getpass

from database.connection import SessionLocal
from services.authentication_service import (
    authenticate_employee,
    get_authenticated_employee
)
from utils.authorization import get_employee_permissions


db = SessionLocal()

try:

    employee_code = input("Administrator employee code: ").strip()
    password = getpass("Administrator password: ")

    # Verify correct credentials.
    employee = authenticate_employee(
        db,
        employee_code,
        password
    )

    print(
        "Administrator login:",
        "PASSED" if employee else "FAILED"
    )

    if employee:

        print("Employee ID:", employee.id)
        print("Role:", employee.role)

        # Verify database-backed session retrieval.
        session_employee = get_authenticated_employee(
            db,
            employee.id
        )

        print(
            "Session validation:",
            "PASSED" if session_employee else "FAILED"
        )

        # Verify administrator permissions.
        permissions = get_employee_permissions(
            db,
            employee.id
        )

        required_permissions = {
            "approve_inventory_transfer",
            "request_inventory_transfer",
            "dispatch_inventory_transfer",
            "receive_inventory_transfer",
            "assign_shipment",
            "dispatch_shipment",
            "deliver_shipment"
        }

        print(
            "Administrator permissions:",
            "PASSED" if required_permissions.issubset(permissions)
            else "FAILED"
        )

    # Verify incorrect credentials are rejected.
    invalid_employee = authenticate_employee(
        db,
        employee_code,
        "Definitely-Wrong-Password-2026!"
    )

    print(
        "Incorrect password rejection:",
        "PASSED" if invalid_employee is None else "FAILED"
    )

    print("\nADMINISTRATOR AUTHENTICATION TEST COMPLETED")

finally:
    db.close()
