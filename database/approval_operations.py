from sqlalchemy.orm import Session

from datetime import datetime, timezone

from database.models import Approval
from utils.authorization import require_permission



from database.models import Approval
from sqlalchemy import func
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

def get_approval_by_id(
    db: Session,
    approval_id: int
):
    """
    Retrieve an approval record using its database ID.
    """

    if approval_id <= 0:
        raise ValueError(
            "Approval ID must be greater than zero."
        )

    approval = db.query(Approval).filter(
        Approval.id == approval_id
    ).first()

    return approval


def get_approval_by_number(
    db: Session,
    approval_number: str
):
    """
    Retrieve an approval record using its approval number.
    """

    if not approval_number or not approval_number.strip():

        raise ValueError(
            "Approval number cannot be empty."
        )

    approval = db.query(Approval).filter(
        Approval.approval_number == approval_number.strip()
    ).first()

    return approval


def get_pending_approvals(
    db: Session
):
    """
    Retrieve all approvals awaiting management review.
    """

    approvals = db.query(Approval).filter(
        Approval.approval_status == "pending"
    ).order_by(
        Approval.requested_at.asc(),
        Approval.id.asc()
    ).all()

    return approvals



def get_approvals_by_employee(
    db: Session,
    employee_id: int,
    involvement: str = "all"
):
    """
    Retrieve approval records associated with an employee.

    involvement:
        all       - Requests and reviews
        requested - Approvals requested by the employee
        reviewed  - Approvals reviewed by the employee
    """

    if employee_id <= 0:
        raise ValueError(
            "Employee ID must be greater than zero."
        )

    if involvement not in {"all", "requested", "reviewed"}:
        raise ValueError(
            "Invalid involvement type."
        )

    query = db.query(Approval)

    if involvement == "requested":

        query = query.filter(
            Approval.requested_by == employee_id
        )

    elif involvement == "reviewed":

        query = query.filter(
            Approval.reviewed_by == employee_id
        )

    else:

        query = query.filter(
            or_(
                Approval.requested_by == employee_id,
                Approval.reviewed_by == employee_id
            )
        )

    return query.order_by(
        Approval.requested_at.desc(),
        Approval.id.desc()
    ).all()




def get_approval_history(
    db: Session,
    entity_type: str = None,
    entity_id: int = None,
    approval_status: str = None
):
    """
    Retrieve approval history with requester and reviewer details.

    Optional filters:
        entity_type      - Type of entity requiring approval
        entity_id        - ID of the associated entity
        approval_status  - pending, approved or rejected
    """

    query = db.query(Approval).options(
        joinedload(Approval.requester),
        joinedload(Approval.reviewer)
    )

    if entity_type is not None:

        if not entity_type.strip():
            raise ValueError(
                "Entity type cannot be empty."
            )

        query = query.filter(
            Approval.entity_type == entity_type.strip()
        )

    if entity_id is not None:

        if entity_id <= 0:
            raise ValueError(
                "Entity ID must be greater than zero."
            )

        query = query.filter(
            Approval.entity_id == entity_id
        )

    if approval_status is not None:

        if approval_status not in {
            "pending",
            "approved",
            "rejected"
        }:
            raise ValueError(
                "Invalid approval status."
            )

        query = query.filter(
            Approval.approval_status == approval_status
        )

    return query.order_by(
        Approval.requested_at.desc(),
        Approval.id.desc()
    ).all()


def get_approval_summary(db: Session):
    """
    Generate approval statistics for the management dashboard.
    """

    results = db.query(
        Approval.approval_status,
        func.count(Approval.id)
    ).group_by(
        Approval.approval_status
    ).all()

    summary = {
        "pending": 0,
        "approved": 0,
        "rejected": 0,
        "total": 0
    }

    for status, count in results:

        if status in summary:

            summary[status] = count

        summary["total"] += count

    return summary




def update_approval_decision(
    db: Session,
    entity_type: str,
    entity_id: int,
    reviewed_by: int,
    decision: str,
    comments: str = None,
    required_permission: str = "approve_inventory_transfer"
):
    """
    Centrally update an approval decision.

    Supported decisions:
        approved
        rejected

    The calling business operation is responsible
    for committing or rolling back the transaction.
    """

    # 1. Validate decision

    if decision not in {"approved", "rejected"}:

        raise ValueError(
            "Decision must be approved or rejected."
        )

    # 2. Validate entity information

    if not entity_type or not entity_type.strip():

        raise ValueError(
            "Entity type cannot be empty."
        )

    if entity_id <= 0:

        raise ValueError(
            "Entity ID must be greater than zero."
        )

    # 3. Validate employee authorization

    require_permission(
        db,
        reviewed_by,
        required_permission
    )

    # 4. Retrieve and lock approval record

    approval = db.query(Approval).filter(
        Approval.entity_type == entity_type.strip(),
        Approval.entity_id == entity_id
    ).with_for_update().first()

    if approval is None:

        raise ValueError(
            "Approval record does not exist."
        )

    # 5. Validate approval status

    if approval.approval_status != "pending":

        raise ValueError(
            "This approval has already been reviewed."
        )

    # 6. Update approval decision

    approval.approval_status = decision

    approval.reviewed_by = reviewed_by

    approval.reviewed_at = datetime.now(timezone.utc)

    approval.comments = (
        comments if decision == "rejected" else None
    )

    return approval
