from sqlalchemy import inspect, text

from database.connection import engine


def migrate_employee_password():

    print("\n======================================")
    print("OMNIX EMPLOYEE PASSWORD MIGRATION")
    print("======================================")

    inspector = inspect(engine)

    if not inspector.has_table("employees"):
        raise RuntimeError(
            "Employees table does not exist."
        )

    existing_columns = {
        column["name"]
        for column in inspector.get_columns("employees")
    }

    if "password_hash" in existing_columns:

        print("\nPassword hash column already exists.")
        print("No migration required.")

    else:

        with engine.begin() as connection:

            connection.execute(
                text("""
                    ALTER TABLE employees
                    ADD COLUMN password_hash VARCHAR(256)
                """)
            )

        print("\nPassword hash column added successfully.")

    # Verify migration.

    inspector = inspect(engine)

    updated_columns = {
        column["name"]
        for column in inspector.get_columns("employees")
    }

    if "password_hash" not in updated_columns:
        raise RuntimeError(
            "Password migration verification failed."
        )

    # Verify employee records were preserved.

    with engine.connect() as connection:

        result = connection.execute(
            text("""
                SELECT
                    id,
                    employee_code,
                    full_name,
                    role,
                    password_hash
                FROM employees
            """)
        )

        employees = result.fetchall()

    print("\nEXISTING EMPLOYEE RECORDS")

    if employees:

        for employee in employees:

            print(
                f"ID: {employee.id} | "
                f"Code: {employee.employee_code} | "
                f"Role: {employee.role} | "
                f"Password configured: "
                f"{employee.password_hash is not None}"
            )

    else:

        print("No employees currently registered.")

    print("\nEMPLOYEE PASSWORD MIGRATION: PASSED")
    print("Existing employee records preserved.")


if __name__ == "__main__":
    migrate_employee_password()
