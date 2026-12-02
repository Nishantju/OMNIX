from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy.orm import Session

from database.models import Task, Employee, AuditLog
from utils.authorization import (
    require_permission,
    get_employee_permissions
)


# ============================================================
# CONSTANTS
# ============================================================

VALID_PRIORITIES = {
    "low",
    "normal",
    "high",
    "critical"
}

VALID_STATUSES = {
    "pending",
    "in_progress",
    "completed",
    "cancelled"
}


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def _get_task(db: Session, task_id: int):

    task = db.query(Task).filter(
        Task.id == task_id
    ).first()

    if task is None:
        raise ValueError("Task does not exist.")

    return task


def _get_active_employee(db: Session, employee_id: int):

    employee = db.query(Employee).filter(
        Employee.id == employee_id
    ).first()

    if employee is None:
        raise ValueError("Employee does not exist.")

    if employee.status != "active":
        raise ValueError(
            "Tasks cannot be assigned to inactive employees."
        )

    return employee


def _utc_now():

    return datetime.now(timezone.utc)


def _as_utc(value):

    if value is None:
        return None

    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)


def _add_task_audit(
    db,
    employee_id,
    action,
    task_id,
    previous_value=None,
    new_value=None
):

    db.add(
        AuditLog(
            employee_id=employee_id,
            action=action,
            entity_type="task",
            entity_id=task_id,
            previous_value=previous_value,
            new_value=new_value
        )
    )


# ============================================================
# 1. CREATE TASK
# ============================================================

def create_task(
    db: Session,
    created_by: int,
    title: str,
    description: str = None,
    assigned_employee_id: int = None,
    priority: str = "normal",
    due_date: datetime = None,
    related_entity_type: str = None,
    related_entity_id: int = None
):

    try:

        require_permission(
            db,
            created_by,
            "create_task"
        )

        if not title or not title.strip():
            raise ValueError("Task title is required.")

        priority = priority.strip().lower()

        if priority not in VALID_PRIORITIES:
            raise ValueError("Invalid task priority.")

        if due_date is not None:

            if not isinstance(due_date, datetime):
                raise ValueError(
                    "Due date must be a datetime value."
                )

            due_date = _as_utc(due_date)

        if assigned_employee_id is not None:

            require_permission(
                db,
                created_by,
                "assign_task"
            )

            _get_active_employee(
                db,
                assigned_employee_id
            )

        task = Task(
            task_number=f"TASK-{uuid4().hex[:12].upper()}",
            title=title.strip(),
            description=description,
            assigned_employee_id=assigned_employee_id,
            related_entity_type=related_entity_type,
            related_entity_id=related_entity_id,
            priority=priority,
            status="pending",
            due_date=due_date
        )

        db.add(task)
        db.flush()

        _add_task_audit(
            db,
            created_by,
            "task_created",
            task.id,
            None,
            "pending"
        )

        db.commit()
        db.refresh(task)

        return task

    except Exception:

        db.rollback()
        raise


# ============================================================
# 2. GET TASK BY ID
# ============================================================

def get_task_by_id(
    db: Session,
    task_id: int
):

    return _get_task(
        db,
        task_id
    )


# ============================================================
# 3. GET TASK DIRECTORY
# ============================================================

def get_tasks(
    db: Session,
    status: str = None,
    priority: str = None,
    employee_id: int = None,
    overdue_only: bool = False
):

    query = db.query(Task)

    if status:

        status = status.strip().lower()

        if status not in VALID_STATUSES:
            raise ValueError("Invalid task status.")

        query = query.filter(
            Task.status == status
        )

    if priority:

        priority = priority.strip().lower()

        if priority not in VALID_PRIORITIES:
            raise ValueError("Invalid task priority.")

        query = query.filter(
            Task.priority == priority
        )

    if employee_id is not None:

        query = query.filter(
            Task.assigned_employee_id == employee_id
        )

    if overdue_only:

        now = _utc_now()

        query = query.filter(
            Task.due_date < now,
            Task.status.in_([
                "pending",
                "in_progress"
            ])
        )

    return query.order_by(
        Task.id.desc()
    ).all()


# ============================================================
# 4. ASSIGN TASK
# ============================================================

def assign_task(
    db: Session,
    task_id: int,
    assigned_employee_id: int,
    assigned_by: int
):

    try:

        require_permission(
            db,
            assigned_by,
            "assign_task"
        )

        task = _get_task(
            db,
            task_id
        )

        if task.status in {
            "completed",
            "cancelled"
        }:
            raise ValueError(
                "Completed or cancelled tasks cannot be reassigned."
            )

        employee = _get_active_employee(
            db,
            assigned_employee_id
        )

        previous_employee = task.assigned_employee_id

        task.assigned_employee_id = employee.id

        _add_task_audit(
            db,
            assigned_by,
            "task_assigned",
            task.id,
            str(previous_employee),
            str(employee.id)
        )

        db.commit()
        db.refresh(task)

        return task

    except Exception:

        db.rollback()
        raise


# ============================================================
# 5. UPDATE TASK
# ============================================================

def update_task(
    db: Session,
    task_id: int,
    updated_by: int,
    title: str = None,
    description: str = None,
    priority: str = None,
    due_date: datetime = None
):

    try:

        require_permission(
            db,
            updated_by,
            "update_task"
        )

        task = _get_task(
            db,
            task_id
        )

        if task.status in {
            "completed",
            "cancelled"
        }:
            raise ValueError(
                "Completed or cancelled tasks cannot be edited."
            )

        changes = []

        if title is not None:

            if not title.strip():
                raise ValueError(
                    "Task title cannot be empty."
                )

            changes.append(
                f"title: {task.title} -> {title.strip()}"
            )

            task.title = title.strip()

        if description is not None:

            changes.append(
                "description_updated"
            )

            task.description = description

        if priority is not None:

            priority = priority.strip().lower()

            if priority not in VALID_PRIORITIES:
                raise ValueError(
                    "Invalid task priority."
                )

            changes.append(
                f"priority: {task.priority} -> {priority}"
            )

            task.priority = priority

        if due_date is not None:

            if not isinstance(due_date, datetime):
                raise ValueError(
                    "Due date must be a datetime value."
                )

            new_due_date = _as_utc(due_date)

            changes.append(
                f"due_date: {task.due_date} -> {new_due_date}"
            )

            task.due_date = new_due_date

        if not changes:
            raise ValueError(
                "No task changes were provided."
            )

        _add_task_audit(
            db,
            updated_by,
            "task_updated",
            task.id,
            "previous_values",
            "; ".join(changes)
        )

        db.commit()
        db.refresh(task)

        return task

    except Exception:

        db.rollback()
        raise


# ============================================================
# 6. START TASK
# ============================================================

def start_task(
    db: Session,
    task_id: int,
    employee_id: int
):

    try:

        # Verify that the employee exists and is active.

        get_employee_permissions(
            db,
            employee_id
        )

        task = _get_task(
            db,
            task_id
        )

        if task.assigned_employee_id != employee_id:

            raise PermissionError(
                "Employees can only start their own assigned tasks."
            )

        if task.status != "pending":

            raise ValueError(
                "Only pending tasks can be started."
            )

        task.status = "in_progress"

        _add_task_audit(
            db,
            employee_id,
            "task_started",
            task.id,
            "pending",
            "in_progress"
        )

        db.commit()
        db.refresh(task)

        return task

    except Exception:

        db.rollback()
        raise


# ============================================================
# 7. COMPLETE TASK
# ============================================================

def complete_task(
    db: Session,
    task_id: int,
    employee_id: int
):

    try:

        get_employee_permissions(
            db,
            employee_id
        )

        task = _get_task(
            db,
            task_id
        )

        if task.assigned_employee_id != employee_id:

            raise PermissionError(
                "Employees can only complete their own assigned tasks."
            )

        if task.status != "in_progress":

            raise ValueError(
                "Only in-progress tasks can be completed."
            )

        previous_status = task.status

        task.status = "completed"
        task.completed_at = _utc_now()

        _add_task_audit(
            db,
            employee_id,
            "task_completed",
            task.id,
            previous_status,
            "completed"
        )

        db.commit()
        db.refresh(task)

        return task

    except Exception:

        db.rollback()
        raise


# ============================================================
# 8. CANCEL TASK
# ============================================================

def cancel_task(
    db: Session,
    task_id: int,
    cancelled_by: int
):

    try:

        require_permission(
            db,
            cancelled_by,
            "cancel_task"
        )

        task = _get_task(
            db,
            task_id
        )

        if task.status in {
            "completed",
            "cancelled"
        }:
            raise ValueError(
                "This task cannot be cancelled."
            )

        previous_status = task.status

        task.status = "cancelled"

        _add_task_audit(
            db,
            cancelled_by,
            "task_cancelled",
            task.id,
            previous_status,
            "cancelled"
        )

        db.commit()
        db.refresh(task)

        return task

    except Exception:

        db.rollback()
        raise


# ============================================================
# 9. GET OVERDUE TASKS
# ============================================================

def get_overdue_tasks(
    db: Session
):

    return get_tasks(
        db,
        overdue_only=True
    )


# ============================================================
# 10. TASK SUMMARY
# ============================================================

def get_task_summary(
    db: Session
):

    tasks = db.query(Task).all()

    now = _utc_now()

    summary = {

        "total_tasks": len(tasks),

        "pending": 0,

        "in_progress": 0,

        "completed": 0,

        "cancelled": 0,

        "overdue": 0,

        "unassigned": 0,

        "critical": 0,

        "high": 0
    }

    for task in tasks:

        if task.status in summary:
            summary[task.status] += 1

        if task.assigned_employee_id is None:
            summary["unassigned"] += 1

        if task.priority == "critical":
            summary["critical"] += 1

        if task.priority == "high":
            summary["high"] += 1

        due_date = _as_utc(task.due_date)

        if (
            due_date is not None
            and due_date < now
            and task.status in {
                "pending",
                "in_progress"
            }
        ):

            summary["overdue"] += 1

    return summary


# ============================================================
# 11. EMPLOYEE TASK SUMMARY
# ============================================================

def get_employee_task_summary(
    db: Session,
    employee_id: int
):

    _get_active_employee(
        db,
        employee_id
    )

    tasks = db.query(Task).filter(
        Task.assigned_employee_id == employee_id
    ).all()

    now = _utc_now()

    summary = {

        "employee_id": employee_id,

        "total_tasks": len(tasks),

        "pending": 0,

        "in_progress": 0,

        "completed": 0,

        "cancelled": 0,

        "overdue": 0
    }

    for task in tasks:

        if task.status in summary:
            summary[task.status] += 1

        due_date = _as_utc(task.due_date)

        if (
            due_date is not None
            and due_date < now
            and task.status in {
                "pending",
                "in_progress"
            }
        ):

            summary["overdue"] += 1

    return summary