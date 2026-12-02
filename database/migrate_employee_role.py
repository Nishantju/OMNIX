from sqlalchemy import inspect, text

from database.connection import engine


def migrate_employee_role():

    print("\n======================================")
    print("OMNIX EMPLOYEE ROLE MIGRATION")
    print("======================================")

    inspector = inspect(engine)

    # 1. Verify employees table exists

    if not inspector.has_table("employees"):
        raise RuntimeError(
            "Employees table does not exist."
        )

    # 2. Check whether role column already exists

    columns = [
        column["name"]
        for column in inspector.get_columns("employees")
    ]

    if "role" in columns:

        print("\nRole column already exists.")
        print("Migration not required.")

        return

    # 3. Add role column safely

    with engine.begin() as connection:

        connection.execute(
            text("""
                ALTER TABLE employees
                ADD COLUMN role VARCHAR(50)
                NOT NULL
                DEFAULT 'warehouse_staff'
            """)
        )

    # 4. Verify migration

    inspector = inspect(engine)

    updated_columns = [
        column["name"]
        for column in inspector.get_columns("employees")
    ]

    if "role" not in updated_columns:
        raise RuntimeError(
            "Employee role migration failed."
        )

    # 5. Display existing employee roles

    with engine.connect() as connection:

        result = connection.execute(
            text("""
                SELECT id, employee_code, full_name, role
                FROM employees
            """)
        )

        employees = result.fetchall()

    print("\nEMPLOYEE ROLE MIGRATION SUCCESSFUL")

    print("\nEXISTING EMPLOYEES")

    if employees:

        for employee in employees:

            print(
                f"ID: {employee.id} | "
                f"Code: {employee.employee_code} | "
                f"Name: {employee.full_name} | "
                f"Role: {employee.role}"
            )

    else:

        print("No employees currently registered.")

    print("\nALL EXISTING EMPLOYEE RECORDS PRESERVED")


if __name__ == "__main__":
    migrate_employee_role()