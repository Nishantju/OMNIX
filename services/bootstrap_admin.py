from getpass import getpass

from database.connection import SessionLocal
from database.models import Employee
from utils.password_security import (
    hash_password,
    validate_password
)


def provision_initial_admin():

    db = SessionLocal()

    try:

        print("\n==========================================")
        print("OMNIX INITIAL ADMINISTRATOR SETUP")
        print("==========================================\n")

        # ----------------------------------------------------
        # SAFETY CHECK: NO EXISTING EMPLOYEE ACCOUNTS
        # ----------------------------------------------------

        employee_count = db.query(Employee).count()

        if employee_count > 0:

            print("ADMINISTRATOR SETUP BLOCKED.")
            print(
                "Employee accounts already exist. "
                "Initial administrator provisioning is disabled."
            )

            return False

        # ----------------------------------------------------
        # EMPLOYEE INFORMATION
        # ----------------------------------------------------

        employee_code = input(
            "Enter administrator employee code: "
        ).strip()

        if not employee_code:
            raise ValueError("Employee code cannot be empty.")

        if len(employee_code) > 50:
            raise ValueError("Employee code cannot exceed 50 characters.")

        full_name = input(
            "Enter administrator full name: "
        ).strip()

        if not full_name:
            raise ValueError("Full name cannot be empty.")

        if len(full_name) > 150:
            raise ValueError("Full name cannot exceed 150 characters.")

        email = input(
            "Enter email address (optional): "
        ).strip().lower()

        if email:

            if len(email) > 150:
                raise ValueError("Email cannot exceed 150 characters.")

            if "@" not in email or "." not in email.split("@")[-1]:
                raise ValueError("Enter a valid email address.")

        else:
            email = None

        # ----------------------------------------------------
        # PASSWORD CONFIGURATION
        # ----------------------------------------------------

        password = getpass(
            "\nCreate administrator password: "
        )

        password_confirmation = getpass(
            "Confirm administrator password: "
        )

        if password != password_confirmation:
            raise ValueError("Passwords do not match.")

        validate_password(password)

        # ----------------------------------------------------
        # CREATE ADMINISTRATOR
        # ----------------------------------------------------

        administrator = Employee(
            employee_code=employee_code,
            full_name=full_name,
            email=email,
            role="admin",
            status="active",
            password_hash=hash_password(password)
        )

        db.add(administrator)

        db.commit()

        db.refresh(administrator)

        print("\n==========================================")
        print("INITIAL ADMINISTRATOR CREATED SUCCESSFULLY")
        print("==========================================")

        print("Employee ID:", administrator.id)
        print("Employee Code:", administrator.employee_code)
        print("Full Name:", administrator.full_name)
        print("Role:", administrator.role)
        print("Account Status:", administrator.status)
        print("Password Storage: Secure password hash")

        print("\nOMNIX ADMINISTRATOR SETUP: PASSED")

        return True

    except Exception as error:

        db.rollback()

        print("\nADMINISTRATOR SETUP FAILED.")
        print("Reason:", error)

        return False

    finally:

        db.close()


if __name__ == "__main__":

    provision_initial_admin()
