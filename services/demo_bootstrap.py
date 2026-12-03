from database.connection import SessionLocal, create_database_tables
from database.models import Employee


DEMO_EMPLOYEE_CODE = "OMNIX-DEMO"


def provision_demo_employee():
    """
    Create or retrieve a dedicated, non-admin demo employee.
    Never modifies existing employee accounts.
    """

    create_database_tables()

    db = SessionLocal()

    try:
        employee = (
            db.query(Employee)
            .filter(Employee.employee_code == DEMO_EMPLOYEE_CODE)
            .first()
        )

        if employee is not None:

            if employee.status != "active":
                raise RuntimeError(
                    "The existing OMNIX demo employee is inactive."
                )

            if employee.role != "demo":
                raise RuntimeError(
                    "The OMNIX demo employee code is assigned "
                    "to an unexpected role."
                )

        else:
            employee = Employee(
                employee_code=DEMO_EMPLOYEE_CODE,
                full_name="OMNIX Demo Viewer",
                email=None,
                password_hash=None,
                department="Demonstration",
                designation="Demo Viewer",
                role="demo",
                employment_type="Demo",
                status="active"
            )

            db.add(employee)
            db.flush()

        demo_employee_id = employee.id

        db.commit()

        return demo_employee_id

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()
