from sqlalchemy.orm import Session

from database.models import Employee
from utils.password_security import (
    hash_password,
    verify_password,
    validate_password
)


# ============================================================
# EMPLOYEE AUTHENTICATION
# ============================================================

def authenticate_employee(
    db: Session,
    employee_code: str,
    password: str
):
    """
    Authenticate an employee using employee code and password.

    Returns:
        Employee object if authentication succeeds.
        None if credentials are invalid or employee is inactive.
    """

    if not isinstance(employee_code, str):
        return None

    if not isinstance(password, str):
        return None

    employee_code = employee_code.strip()

    if not employee_code or not password:
        return None

    employee = (
        db.query(Employee)
        .filter(Employee.employee_code == employee_code)
        .first()
    )

    if employee is None:
        return None

    if employee.status != "active":
        return None

    if not employee.password_hash:
        return None

    if not verify_password(
        password,
        employee.password_hash
    ):
        return None

    return employee


# ============================================================
# CHANGE EMPLOYEE PASSWORD
# ============================================================

def change_employee_password(
    db: Session,
    employee_id: int,
    current_password: str,
    new_password: str
):
    """
    Change an employee password after verifying the current one.

    The database update is committed only after successful
    validation and password verification.
    """

    try:

        employee = (
            db.query(Employee)
            .filter(Employee.id == employee_id)
            .with_for_update()
            .first()
        )

        if employee is None:
            raise ValueError("Employee does not exist.")

        if employee.status != "active":
            raise PermissionError(
                "Inactive employees cannot change passwords."
            )

        if not employee.password_hash:
            raise ValueError(
                "Employee does not have a configured password."
            )

        if not verify_password(
            current_password,
            employee.password_hash
        ):
            raise ValueError(
                "Current password is incorrect."
            )

        validate_password(new_password)

        if verify_password(
            new_password,
            employee.password_hash
        ):
            raise ValueError(
                "New password must be different from the current password."
            )

        employee.password_hash = hash_password(new_password)

        db.commit()
        db.refresh(employee)

        return True

    except Exception:
        db.rollback()
        raise


# ============================================================
# AUTHENTICATED EMPLOYEE RETRIEVAL
# ============================================================

def get_authenticated_employee(
    db: Session,
    employee_id: int
):
    """
    Retrieve an employee and verify that the account remains active.

    This function should be used when validating an existing
    Streamlit login session.
    """

    employee = (
        db.query(Employee)
        .filter(Employee.id == employee_id)
        .first()
    )

    if employee is None:
        return None

    if employee.status != "active":
        return None

    return employee
