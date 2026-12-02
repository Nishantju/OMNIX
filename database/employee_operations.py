from sqlalchemy.orm import Session

from database.models import Employee


# Allowed OMNIX employee roles
VALID_EMPLOYEE_ROLES = {
    "admin",
    "manager",
    "engineer",
    "warehouse_staff",
    "dispatcher",
    "driver"
}


def create_employee(
    db: Session,
    employee_code: str,
    full_name: str,
    role: str,
    email: str = None,
    phone: str = None,
    department: str = None,
    designation: str = None,
    employment_type: str = None
):
    try:

        # 1. Validate employee code

        if not employee_code or not employee_code.strip():
            raise ValueError("Employee code is required.")

        # 2. Validate employee name

        if not full_name or not full_name.strip():
            raise ValueError("Employee name is required.")

        # 3. Validate role

        role = role.strip().lower()

        if role not in VALID_EMPLOYEE_ROLES:
            raise ValueError(
                f"Invalid employee role: {role}"
            )

        # 4. Check duplicate employee code

        existing_employee = db.query(Employee).filter(
            Employee.employee_code == employee_code
        ).first()

        if existing_employee:
            raise ValueError(
                "Employee code already exists."
            )

        # 5. Check duplicate email

        if email:

            existing_email = db.query(Employee).filter(
                Employee.email == email
            ).first()

            if existing_email:
                raise ValueError(
                    "Employee email already exists."
                )

        # 6. Create employee

        employee = Employee(
            employee_code=employee_code.strip(),
            full_name=full_name.strip(),
            email=email,
            phone=phone,
            department=department,
            designation=designation,
            role=role,
            employment_type=employment_type,
            status="active"
        )

        db.add(employee)
        db.commit()
        db.refresh(employee)

        return employee

    except Exception:
        db.rollback()
        raise


def get_employee_by_id(
    db: Session,
    employee_id: int
):

    return db.query(Employee).filter(
        Employee.id == employee_id
    ).first()


def get_employee_by_code(
    db: Session,
    employee_code: str
):

    return db.query(Employee).filter(
        Employee.employee_code == employee_code
    ).first()


def get_employees(
    db: Session,
    role: str = None,
    status: str = None
):

    query = db.query(Employee)

    if role:

        role = role.strip().lower()

        if role not in VALID_EMPLOYEE_ROLES:
            raise ValueError("Invalid employee role.")

        query = query.filter(
            Employee.role == role
        )

    if status:

        query = query.filter(
            Employee.status == status
        )

    return query.order_by(Employee.id).all()