from datetime import datetime, timezone, date, time

from sqlalchemy.exc import IntegrityError

from database.models import Employee, Shift, EmployeeShift


# ============================================================
# WORKFORCE VALIDATION HELPERS
# ============================================================

def _get_employee(db, employee_id):
    employee = db.query(Employee).filter(
        Employee.id == employee_id
    ).first()

    if not employee:
        raise ValueError("Employee does not exist.")

    if employee.status != "active":
        raise ValueError("Employee is not active.")

    return employee


def _get_shift(db, shift_id):
    shift = db.query(Shift).filter(
        Shift.id == shift_id
    ).first()

    if not shift:
        raise ValueError("Shift does not exist.")

    if shift.status != "active":
        raise ValueError("Shift is not active.")

    return shift


def _ensure_utc_aware(value):
    """Normalize database timestamps to timezone-aware UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)


# ============================================================
# 1. SHIFT MANAGEMENT
# ============================================================

def create_shift(
    db,
    shift_name,
    start_time,
    end_time,
    shift_type="day",
    night_allowance=0
):
    """
    Create a workforce shift.

    Times must use HH:MM format.
    """

    if not shift_name or not shift_name.strip():
        raise ValueError("Shift name is required.")

    try:
        datetime.strptime(start_time, "%H:%M")
        datetime.strptime(end_time, "%H:%M")
    except (ValueError, TypeError):
        raise ValueError("Shift times must use HH:MM format.")

    allowed_types = ["day", "night", "general", "rotational"]

    if shift_type not in allowed_types:
        raise ValueError(
            f"Shift type must be one of: {', '.join(allowed_types)}"
        )

    if night_allowance < 0:
        raise ValueError("Night allowance cannot be negative.")

    existing = db.query(Shift).filter(
        Shift.shift_name == shift_name.strip(),
        Shift.status == "active"
    ).first()

    if existing:
        raise ValueError("An active shift with this name already exists.")

    shift = Shift(
        shift_name=shift_name.strip(),
        start_time=start_time,
        end_time=end_time,
        shift_type=shift_type,
        night_allowance=float(night_allowance),
        status="active"
    )

    try:
        db.add(shift)
        db.commit()
        db.refresh(shift)

        return {
            "success": True,
            "message": "Shift created successfully.",
            "shift_id": shift.id,
            "shift_name": shift.shift_name
        }

    except Exception:
        db.rollback()
        raise


def get_shifts(db, status=None):
    query = db.query(Shift)

    if status:
        query = query.filter(Shift.status == status)

    return query.order_by(Shift.id.desc()).all()


def deactivate_shift(db, shift_id):
    shift = db.query(Shift).filter(
        Shift.id == shift_id
    ).first()

    if not shift:
        raise ValueError("Shift does not exist.")

    shift.status = "inactive"

    try:
        db.commit()

        return {
            "success": True,
            "message": "Shift deactivated successfully."
        }

    except Exception:
        db.rollback()
        raise


# ============================================================
# 2. EMPLOYEE SHIFT SCHEDULING
# ============================================================

def schedule_employee_shift(
    db,
    employee_id,
    shift_id,
    shift_date
):
    """
    Schedule an active employee for an active shift.

    shift_date accepts a Python date or YYYY-MM-DD string.
    """

    employee = _get_employee(db, employee_id)
    shift = _get_shift(db, shift_id)

    if isinstance(shift_date, str):
        try:
            shift_date = date.fromisoformat(shift_date)
        except ValueError:
            raise ValueError("Date must use YYYY-MM-DD format.")

    if not isinstance(shift_date, date):
        raise ValueError("A valid shift date is required.")

    scheduled_datetime = datetime.combine(
        shift_date,
        time.min
    ).replace(tzinfo=timezone.utc)

    existing = db.query(EmployeeShift).filter(
        EmployeeShift.employee_id == employee.id,
        EmployeeShift.shift_date == scheduled_datetime,
        EmployeeShift.status != "cancelled"
    ).first()

    if existing:
        raise ValueError(
            "Employee already has a shift scheduled for this date."
        )

    assignment = EmployeeShift(
        employee_id=employee.id,
        shift_id=shift.id,
        shift_date=scheduled_datetime,
        status="scheduled"
    )

    try:
        db.add(assignment)
        db.commit()
        db.refresh(assignment)

        return {
            "success": True,
            "message": "Employee shift scheduled successfully.",
            "employee_shift_id": assignment.id,
            "employee_id": employee.id,
            "shift_id": shift.id
        }

    except Exception:
        db.rollback()
        raise


def get_employee_shifts(
    db,
    employee_id=None,
    shift_date=None,
    status=None
):
    query = db.query(EmployeeShift)

    if employee_id is not None:
        query = query.filter(
            EmployeeShift.employee_id == employee_id
        )

    if shift_date is not None:
        if isinstance(shift_date, str):
            shift_date = date.fromisoformat(shift_date)

        start = datetime.combine(
            shift_date,
            time.min
        ).replace(tzinfo=timezone.utc)

        end = datetime.combine(
            shift_date,
            time.max
        ).replace(tzinfo=timezone.utc)

        query = query.filter(
            EmployeeShift.shift_date >= start,
            EmployeeShift.shift_date <= end
        )

    if status:
        query = query.filter(
            EmployeeShift.status == status
        )

    return query.order_by(
        EmployeeShift.shift_date.desc()
    ).all()


# ============================================================
# 3. ATTENDANCE — CLOCK IN
# ============================================================

def clock_in_employee(db, employee_shift_id):
    """
    Record actual attendance start for a scheduled employee.
    """

    assignment = db.query(EmployeeShift).filter(
        EmployeeShift.id == employee_shift_id
    ).first()

    if not assignment:
        raise ValueError("Employee shift assignment does not exist.")

    if assignment.status not in ["scheduled"]:
        raise ValueError(
            "Clock-in is only allowed for scheduled shifts."
        )

    if assignment.actual_start is not None:
        raise ValueError("Employee has already clocked in.")

    if assignment.actual_end is not None:
        raise ValueError("This shift has already been completed.")

    _get_employee(db, assignment.employee_id)

    assignment.actual_start = datetime.now(timezone.utc)
    assignment.status = "in_progress"

    try:
        db.commit()
        db.refresh(assignment)

        return {
            "success": True,
            "message": "Employee clock-in recorded.",
            "employee_shift_id": assignment.id,
            "actual_start": assignment.actual_start
        }

    except Exception:
        db.rollback()
        raise


# ============================================================
# 4. ATTENDANCE — CLOCK OUT
# ============================================================

def clock_out_employee(db, employee_shift_id):
    """
    Record actual attendance end for an employee.
    """

    assignment = db.query(EmployeeShift).filter(
        EmployeeShift.id == employee_shift_id
    ).first()

    if not assignment:
        raise ValueError("Employee shift assignment does not exist.")

    if assignment.status != "in_progress":
        raise ValueError(
            "Employee must clock in before clocking out."
        )

    if assignment.actual_start is None:
        raise ValueError("Clock-in record is missing.")

    if assignment.actual_end is not None:
        raise ValueError("Employee has already clocked out.")

    actual_end = datetime.now(timezone.utc)
    actual_start = _ensure_utc_aware(assignment.actual_start)

    if actual_end <= actual_start:
        raise ValueError("Invalid attendance time sequence.")

    assignment.actual_end = actual_end
    assignment.status = "completed"

    try:
        db.commit()
        db.refresh(assignment)

        duration = (
            _ensure_utc_aware(assignment.actual_end) - actual_start
        ).total_seconds() / 3600

        return {
            "success": True,
            "message": "Employee clock-out recorded.",
            "employee_shift_id": assignment.id,
            "actual_end": assignment.actual_end,
            "worked_hours": round(duration, 2)
        }

    except Exception:
        db.rollback()
        raise


# ============================================================
# 5. CANCEL A SCHEDULED SHIFT
# ============================================================

def cancel_employee_shift(db, employee_shift_id):
    assignment = db.query(EmployeeShift).filter(
        EmployeeShift.id == employee_shift_id
    ).first()

    if not assignment:
        raise ValueError("Employee shift assignment does not exist.")

    if assignment.status != "scheduled":
        raise ValueError(
            "Only scheduled shifts can be cancelled."
        )

    assignment.status = "cancelled"

    try:
        db.commit()

        return {
            "success": True,
            "message": "Employee shift cancelled successfully."
        }

    except Exception:
        db.rollback()
        raise


# ============================================================
# 6. WORKFORCE SUMMARY
# ============================================================

def get_workforce_summary(db):
    """
    Return workforce and attendance statistics.
    """

    employees = db.query(Employee).filter(
        Employee.status == "active"
    ).all()

    shifts = db.query(Shift).filter(
        Shift.status == "active"
    ).all()

    scheduled = db.query(EmployeeShift).filter(
        EmployeeShift.status == "scheduled"
    ).count()

    in_progress = db.query(EmployeeShift).filter(
        EmployeeShift.status == "in_progress"
    ).count()

    completed = db.query(EmployeeShift).filter(
        EmployeeShift.status == "completed"
    ).count()

    cancelled = db.query(EmployeeShift).filter(
        EmployeeShift.status == "cancelled"
    ).count()

    role_counts = {}

    for employee in employees:
        role_counts[employee.role] = (
            role_counts.get(employee.role, 0) + 1
        )

    return {
        "total_active_employees": len(employees),
        "total_active_shifts": len(shifts),
        "scheduled_shifts": scheduled,
        "employees_clocked_in": in_progress,
        "completed_shifts": completed,
        "cancelled_shifts": cancelled,
        "employees_by_role": role_counts
    }