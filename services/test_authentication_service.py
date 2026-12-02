from database.connection import SessionLocal

from services.authentication_service import (
    authenticate_employee,
    get_authenticated_employee
)


db = SessionLocal()

try:

    result = authenticate_employee(
        db,
        "INVALID-EMPLOYEE",
        "Invalid-Password-2026!"
    )

    print(
        "Unknown employee rejection:",
        "PASSED" if result is None else "FAILED"
    )

    result = authenticate_employee(
        db,
        "",
        "Invalid-Password-2026!"
    )

    print(
        "Empty employee code rejection:",
        "PASSED" if result is None else "FAILED"
    )

    result = authenticate_employee(
        db,
        "INVALID-EMPLOYEE",
        ""
    )

    print(
        "Empty password rejection:",
        "PASSED" if result is None else "FAILED"
    )

    result = get_authenticated_employee(
        db,
        -1
    )

    print(
        "Invalid session employee rejection:",
        "PASSED" if result is None else "FAILED"
    )

    print("\nAUTHENTICATION SERVICE TEST COMPLETED")

finally:
    db.close()
