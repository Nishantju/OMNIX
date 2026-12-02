from datetime import datetime, timezone
import math

from sqlalchemy.orm import Session

from database.models import (
    Employee,
    Driver,
    VehicleAssignment
)


# ============================================================
# DRIVER CONFIGURATION
# ============================================================

VALID_DRIVER_STATUSES = {
    "available",
    "unavailable"
}

ACTIVE_ASSIGNMENT_STATUSES = {
    "assigned",
    "in_progress"
}


# ============================================================
# VALIDATION HELPERS
# ============================================================

def validate_positive_number(value, field_name):

    try:
        number = float(value)

    except (TypeError, ValueError):
        raise ValueError(
            f"{field_name} must be a valid number."
        )

    if not math.isfinite(number) or number <= 0:
        raise ValueError(
            f"{field_name} must be greater than zero."
        )

    return number


def normalize_datetime(value):

    if value is None:
        raise ValueError("Driving licence expiry date is required.")

    if not isinstance(value, datetime):
        raise ValueError(
            "Driving licence expiry must be a datetime value."
        )

    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)


def has_active_assignment(db, driver_id):

    return (
        db.query(VehicleAssignment)
        .filter(
            VehicleAssignment.driver_id == driver_id,
            VehicleAssignment.status.in_(
                ACTIVE_ASSIGNMENT_STATUSES
            )
        )
        .first()
        is not None
    )


# ============================================================
# CREATE DRIVER
# ============================================================

def create_driver(
    db: Session,
    employee_id: int,
    license_number: str,
    license_expiry: datetime,
    license_category: str,
    experience_years: float,
    maximum_daily_hours: float = 8
):
    """
    Register an existing active driver employee.

    Employee and Driver are separate database records.
    Driver.employee_id links the two records.
    """

    try:

        employee = (
            db.query(Employee)
            .filter(Employee.id == employee_id)
            .with_for_update()
            .first()
        )

        if not employee:
            raise ValueError("Employee does not exist.")

        if employee.status != "active":
            raise ValueError(
                "Only active employees can be registered as drivers."
            )

        if employee.role != "driver":
            raise ValueError(
                "Employee must have the driver role."
            )

        existing_driver = (
            db.query(Driver)
            .filter(Driver.employee_id == employee_id)
            .first()
        )

        if existing_driver:
            raise ValueError(
                "This employee already has a driver profile."
            )

        if not license_number or not license_number.strip():
            raise ValueError(
                "Driving licence number is required."
            )

        if not license_category or not license_category.strip():
            raise ValueError(
                "Driving licence category is required."
            )

        license_number = license_number.strip().upper()

        existing_license = (
            db.query(Driver)
            .filter(
                Driver.license_number == license_number
            )
            .first()
        )

        if existing_license:
            raise ValueError(
                "Driving licence number already exists."
            )

        license_expiry = normalize_datetime(
            license_expiry
        )

        if license_expiry <= datetime.now(timezone.utc):
            raise ValueError(
                "Driving licence must not be expired."
            )

        experience_years = validate_positive_number(
            experience_years,
            "Driving experience"
        )

        maximum_daily_hours = validate_positive_number(
            maximum_daily_hours,
            "Maximum daily driving hours"
        )

        if maximum_daily_hours > 24:
            raise ValueError(
                "Maximum daily driving hours cannot exceed 24."
            )

        driver = Driver(
            employee_id=employee.id,
            license_number=license_number,
            license_expiry=license_expiry,
            license_category=license_category.strip(),
            experience_years=experience_years,
            maximum_daily_hours=maximum_daily_hours,
            status="available"
        )

        db.add(driver)
        db.commit()
        db.refresh(driver)

        return driver

    except Exception:
        db.rollback()
        raise


# ============================================================
# GET DRIVER BY ID
# ============================================================

def get_driver_by_id(
    db: Session,
    driver_id: int
):

    return (
        db.query(Driver)
        .filter(Driver.id == driver_id)
        .first()
    )


# ============================================================
# GET DRIVER BY EMPLOYEE ID
# ============================================================

def get_driver_by_employee_id(
    db: Session,
    employee_id: int
):

    return (
        db.query(Driver)
        .filter(Driver.employee_id == employee_id)
        .first()
    )


# ============================================================
# GET DRIVER BY LICENCE NUMBER
# ============================================================

def get_driver_by_license(
    db: Session,
    license_number: str
):

    if not license_number:
        return None

    return (
        db.query(Driver)
        .filter(
            Driver.license_number == license_number.strip().upper()
        )
        .first()
    )


# ============================================================
# GET DRIVERS WITH FILTERS
# ============================================================

def get_drivers(
    db: Session,
    status: str = None,
    employee_id: int = None,
    license_category: str = None
):

    query = db.query(Driver)

    if status:

        if status not in VALID_DRIVER_STATUSES and status != "assigned":
            raise ValueError("Invalid driver status filter.")

        query = query.filter(
            Driver.status == status
        )

    if employee_id is not None:

        query = query.filter(
            Driver.employee_id == employee_id
        )

    if license_category:

        query = query.filter(
            Driver.license_category.ilike(
                f"%{license_category}%"
            )
        )

    return query.order_by(
        Driver.id.desc()
    ).all()


# ============================================================
# UPDATE DRIVER SPECIFICATIONS
# ============================================================

def update_driver(
    db: Session,
    driver_id: int,
    license_number: str = None,
    license_expiry: datetime = None,
    license_category: str = None,
    experience_years: float = None,
    maximum_daily_hours: float = None
):
    """
    Update driving credentials and experience.

    Driver availability is managed separately.
    """

    try:

        driver = (
            db.query(Driver)
            .filter(Driver.id == driver_id)
            .with_for_update()
            .first()
        )

        if not driver:
            raise ValueError("Driver does not exist.")

        if license_number is not None:

            if not license_number.strip():
                raise ValueError(
                    "Driving licence number cannot be empty."
                )

            normalized_number = license_number.strip().upper()

            existing_license = (
                db.query(Driver)
                .filter(
                    Driver.license_number == normalized_number,
                    Driver.id != driver.id
                )
                .first()
            )

            if existing_license:
                raise ValueError(
                    "Driving licence number already exists."
                )

            driver.license_number = normalized_number

        if license_expiry is not None:

            normalized_expiry = normalize_datetime(
                license_expiry
            )

            if normalized_expiry <= datetime.now(timezone.utc):
                raise ValueError(
                    "Driving licence must not be expired."
                )

            driver.license_expiry = normalized_expiry

        if license_category is not None:

            if not license_category.strip():
                raise ValueError(
                    "Driving licence category cannot be empty."
                )

            driver.license_category = license_category.strip()

        if experience_years is not None:

            driver.experience_years = validate_positive_number(
                experience_years,
                "Driving experience"
            )

        if maximum_daily_hours is not None:

            hours = validate_positive_number(
                maximum_daily_hours,
                "Maximum daily driving hours"
            )

            if hours > 24:
                raise ValueError(
                    "Maximum daily driving hours cannot exceed 24."
                )

            driver.maximum_daily_hours = hours

        db.commit()
        db.refresh(driver)

        return driver

    except Exception:
        db.rollback()
        raise


# ============================================================
# UPDATE DRIVER AVAILABILITY
# ============================================================

def update_driver_status(
    db: Session,
    driver_id: int,
    new_status: str
):
    """
    Manually change driver availability.

    Assigned drivers cannot be manually released.
    Shipment completion and assignment workflows
    control their operational status.
    """

    try:

        if new_status not in VALID_DRIVER_STATUSES:
            raise ValueError(
                "Driver status must be available or unavailable."
            )

        driver = (
            db.query(Driver)
            .filter(Driver.id == driver_id)
            .with_for_update()
            .first()
        )

        if not driver:
            raise ValueError("Driver does not exist.")

        if driver.status == "assigned":
            raise ValueError(
                "Assigned driver status cannot be changed manually."
            )

        if has_active_assignment(db, driver.id):
            raise ValueError(
                "Driver has an active vehicle assignment."
            )

        employee = (
            db.query(Employee)
            .filter(Employee.id == driver.employee_id)
            .first()
        )

        if not employee or employee.status != "active":
            raise ValueError(
                "Driver's employee account must be active."
            )

        if new_status == "available":

            if driver.license_expiry is None:
                raise ValueError(
                    "Driver licence expiry is not available."
                )

            expiry = normalize_datetime(
                driver.license_expiry
            )

            if expiry <= datetime.now(timezone.utc):
                raise ValueError(
                    "Expired driving licence cannot be used."
                )

        driver.status = new_status

        db.commit()
        db.refresh(driver)

        return driver

    except Exception:
        db.rollback()
        raise



# ============================================================
# REGISTER EMPLOYEE AND DRIVER ATOMICALLY
# ============================================================

def register_driver(
    db: Session,
    employee_code: str,
    full_name: str,
    license_number: str,
    license_expiry: datetime,
    license_category: str,
    experience_years: float,
    email: str = None,
    phone: str = None,
    maximum_daily_hours: float = 8
):
    """
    Create an Employee with driver role and its Driver profile
    in one database transaction.

    If either record fails, both records are rolled back.
    """

    try:

        # ----------------------------------------------------
        # EMPLOYEE VALIDATION
        # ----------------------------------------------------

        if not employee_code or not employee_code.strip():
            raise ValueError(
                "Employee code is required."
            )

        if not full_name or not full_name.strip():
            raise ValueError(
                "Employee full name is required."
            )

        employee_code = employee_code.strip().upper()
        full_name = full_name.strip()

        existing_employee = (
            db.query(Employee)
            .filter(
                Employee.employee_code == employee_code
            )
            .first()
        )

        if existing_employee:
            raise ValueError(
                "Employee code already exists."
            )

        if email:

            email = email.strip().lower()

            existing_email = (
                db.query(Employee)
                .filter(Employee.email == email)
                .first()
            )

            if existing_email:
                raise ValueError(
                    "Employee email already exists."
                )

        # ----------------------------------------------------
        # DRIVER VALIDATION
        # ----------------------------------------------------

        if not license_number or not license_number.strip():
            raise ValueError(
                "Driving licence number is required."
            )

        if not license_category or not license_category.strip():
            raise ValueError(
                "Driving licence category is required."
            )

        license_number = license_number.strip().upper()

        existing_license = (
            db.query(Driver)
            .filter(
                Driver.license_number == license_number
            )
            .first()
        )

        if existing_license:
            raise ValueError(
                "Driving licence number already exists."
            )

        license_expiry = normalize_datetime(
            license_expiry
        )

        if license_expiry <= datetime.now(timezone.utc):
            raise ValueError(
                "Driving licence must not be expired."
            )

        experience_years = validate_positive_number(
            experience_years,
            "Driving experience"
        )

        maximum_daily_hours = validate_positive_number(
            maximum_daily_hours,
            "Maximum daily driving hours"
        )

        if maximum_daily_hours > 24:
            raise ValueError(
                "Maximum daily driving hours cannot exceed 24."
            )

        # ----------------------------------------------------
        # CREATE EMPLOYEE
        # ----------------------------------------------------

        employee = Employee(
            employee_code=employee_code,
            full_name=full_name,
            role="driver",
            email=email,
            phone=phone,
            status="active"
        )

        db.add(employee)

        # Generate employee ID without committing.
        db.flush()

        # ----------------------------------------------------
        # CREATE DRIVER PROFILE
        # ----------------------------------------------------

        driver = Driver(
            employee_id=employee.id,
            license_number=license_number,
            license_expiry=license_expiry,
            license_category=license_category.strip(),
            experience_years=experience_years,
            maximum_daily_hours=maximum_daily_hours,
            status="available"
        )

        db.add(driver)

        # ----------------------------------------------------
        # COMMIT BOTH RECORDS TOGETHER
        # ----------------------------------------------------

        db.commit()

        db.refresh(employee)
        db.refresh(driver)

        return driver

    except Exception:

        db.rollback()
        raise
