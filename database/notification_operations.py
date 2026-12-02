from sqlalchemy.orm import Session

from database.models import (
    Notification,
    Employee
)


# ==========================================
# DUPLICATE NOTIFICATION LOOKUP
# ==========================================

def get_existing_notification(
    db: Session,
    employee_id: int,
    notification_type: str,
    reference_type: str,
    reference_id: int
):
    """
    Find an existing notification for the same employee
    and business event.
    """

    if reference_type is None or reference_id is None:
        return None

    return db.query(Notification).filter(
        Notification.employee_id == employee_id,
        Notification.notification_type == notification_type,
        Notification.reference_type == reference_type,
        Notification.reference_id == reference_id
    ).first()


# ==========================================
# NOTIFICATION CREATION
# ==========================================

def create_notification(
    db: Session,
    employee_id: int,
    title: str,
    message: str,
    notification_type: str,
    priority: str = "normal",
    reference_type: str = None,
    reference_id: int = None
):
    """
    Create a notification for one employee.

    Prevent duplicate notifications for the same
    referenced business event.
    """

    try:

        if not title or not title.strip():
            raise ValueError("Notification title is required.")

        if not notification_type or not notification_type.strip():
            raise ValueError("Notification type is required.")

        if (reference_type is None) != (reference_id is None):
            raise ValueError(
                "Reference type and reference ID must be provided together."
            )

        if reference_id is not None and reference_id <= 0:
            raise ValueError("Reference ID must be greater than zero.")

        employee = db.query(Employee).filter(
            Employee.id == employee_id
        ).first()

        if employee is None:
            raise ValueError("Employee does not exist.")

        # Check whether this event was already notified.

        existing = get_existing_notification(
            db,
            employee_id,
            notification_type,
            reference_type,
            reference_id
        )

        if existing:
            return existing

        notification = Notification(
            employee_id=employee_id,
            title=title.strip(),
            message=message,
            notification_type=notification_type,
            priority=priority,
            reference_type=reference_type,
            reference_id=reference_id,
            is_read=False
        )

        db.add(notification)

        db.commit()

        db.refresh(notification)

        return notification

    except Exception:

        db.rollback()

        raise


# ==========================================
# NOTIFICATION TO MULTIPLE EMPLOYEES
# ==========================================

def create_notifications_for_roles(
    db: Session,
    roles: list,
    title: str,
    message: str,
    notification_type: str,
    priority: str = "normal",
    reference_type: str = None,
    reference_id: int = None
):
    """
    Create notifications for active employees
    belonging to specified roles.

    Duplicate events are skipped individually
    for each employee.
    """

    try:

        if not roles:
            raise ValueError("At least one role is required.")

        if (reference_type is None) != (reference_id is None):
            raise ValueError(
                "Reference type and reference ID must be provided together."
            )

        if reference_id is not None and reference_id <= 0:
            raise ValueError("Reference ID must be greater than zero.")

        employees = db.query(Employee).filter(
            Employee.role.in_(roles),
            Employee.status == "active"
        ).all()

        notifications = []

        for employee in employees:

            existing = get_existing_notification(
                db,
                employee.id,
                notification_type,
                reference_type,
                reference_id
            )

            if existing:
                continue

            notification = Notification(
                employee_id=employee.id,
                title=title,
                message=message,
                notification_type=notification_type,
                priority=priority,
                reference_type=reference_type,
                reference_id=reference_id,
                is_read=False
            )

            notifications.append(notification)

        if notifications:

            db.add_all(notifications)

            db.commit()

            for notification in notifications:
                db.refresh(notification)

        return notifications

    except Exception:

        db.rollback()

        raise


# ==========================================
# GET EMPLOYEE NOTIFICATIONS
# ==========================================

def get_notifications(
    db: Session,
    employee_id: int,
    unread_only: bool = False,
    limit: int = 50
):
    """
    Retrieve notifications belonging to one employee.
    """

    employee = db.query(Employee).filter(
        Employee.id == employee_id
    ).first()

    if employee is None:
        raise ValueError("Employee does not exist.")

    if limit < 1:
        raise ValueError("Limit must be greater than zero.")

    query = db.query(Notification).filter(
        Notification.employee_id == employee_id
    )

    if unread_only:

        query = query.filter(
            Notification.is_read.is_(False)
        )

    return query.order_by(
        Notification.created_at.desc(),
        Notification.id.desc()
    ).limit(limit).all()


# ==========================================
# MARK ONE NOTIFICATION AS READ
# ==========================================

def mark_notification_as_read(
    db: Session,
    notification_id: int,
    employee_id: int
):
    """
    Mark a notification as read.

    Employees can only mark their own notifications.
    """

    try:

        notification = db.query(Notification).filter(
            Notification.id == notification_id
        ).first()

        if notification is None:
            raise ValueError("Notification does not exist.")

        if notification.employee_id != employee_id:
            raise PermissionError(
                "Employees can only access their own notifications."
            )

        if notification.is_read:
            return notification

        notification.is_read = True

        db.commit()

        db.refresh(notification)

        return notification

    except Exception:

        db.rollback()

        raise


# ==========================================
# MARK ALL EMPLOYEE NOTIFICATIONS AS READ
# ==========================================

def mark_all_notifications_as_read(
    db: Session,
    employee_id: int
):
    """
    Mark all unread notifications belonging to an employee as read.
    """

    try:

        employee = db.query(Employee).filter(
            Employee.id == employee_id
        ).first()

        if employee is None:
            raise ValueError("Employee does not exist.")

        updated_count = db.query(Notification).filter(
            Notification.employee_id == employee_id,
            Notification.is_read.is_(False)
        ).update(
            {
                Notification.is_read: True
            },
            synchronize_session=False
        )

        db.commit()

        return updated_count

    except Exception:

        db.rollback()

        raise


# ==========================================
# UNREAD NOTIFICATION COUNT
# ==========================================

def get_unread_notification_count(
    db: Session,
    employee_id: int
):
    """
    Return the number of unread notifications for an employee.
    """

    employee = db.query(Employee).filter(
        Employee.id == employee_id
    ).first()

    if employee is None:
        raise ValueError("Employee does not exist.")

    return db.query(Notification).filter(
        Notification.employee_id == employee_id,
        Notification.is_read.is_(False)
    ).count()