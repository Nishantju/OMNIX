from database.employee_operations import get_employee_by_id


# ============================================================
# ROLE-BASED PERMISSIONS
# ============================================================

ROLE_PERMISSIONS = {

    "admin": {
        # Inventory permissions
        "approve_inventory_transfer",
        "request_inventory_transfer",
        "dispatch_inventory_transfer",
        "receive_inventory_transfer",

        # Shipment permissions
        "assign_shipment",
        "dispatch_shipment",
        "deliver_shipment",

        # Task management permissions
        "create_task",
        "assign_task",
        "update_task",
        "cancel_task",

        # Contingency management permissions
        "report_incident",
        "view_all_incidents",
        "update_incident",
        "resolve_incident",
        "create_recovery_plan",
        "approve_recovery_plan",
        "assign_recovery_vehicle",
        "record_cargo_recovery",
        "view_recovery_analytics"
    },

    "manager": {
        # Inventory permissions
        "approve_inventory_transfer",
        "request_inventory_transfer",
        "dispatch_inventory_transfer",
        "receive_inventory_transfer",

        # Shipment permissions
        "assign_shipment",
        "dispatch_shipment",
        "deliver_shipment",

        # Task management permissions
        "create_task",
        "assign_task",
        "update_task",
        "cancel_task",

        # Contingency management permissions
        "report_incident",
        "view_all_incidents",
        "update_incident",
        "resolve_incident",
        "create_recovery_plan",
        "approve_recovery_plan",
        "assign_recovery_vehicle",
        "record_cargo_recovery",
        "view_recovery_analytics"
    },

    "engineer": {
        "request_inventory_transfer"
    },

    "warehouse_staff": {
        "dispatch_inventory_transfer",
        "receive_inventory_transfer",

        # Contingency permissions
        "report_incident",
        "record_cargo_recovery"
    },

    "dispatcher": {
        "dispatch_inventory_transfer",
        "assign_shipment",
        "dispatch_shipment",

        # Contingency permissions
        "report_incident"
    },

    "driver": {
        "deliver_shipment",

        # Contingency permissions
        "report_incident"
    }
}


# ============================================================
# EMPLOYEE PERMISSION RETRIEVAL
# ============================================================

def get_employee_permissions(db, employee_id):

    employee = get_employee_by_id(
        db,
        employee_id
    )

    if employee is None:
        raise ValueError(
            "Employee does not exist."
        )

    if employee.status != "active":
        raise PermissionError(
            "Inactive employees cannot perform operations."
        )

    return ROLE_PERMISSIONS.get(
        employee.role,
        set()
    )


# ============================================================
# CENTRALIZED PERMISSION VALIDATION
# ============================================================

def require_permission(
    db,
    employee_id,
    permission
):

    permissions = get_employee_permissions(
        db,
        employee_id
    )

    if permission not in permissions:

        raise PermissionError(
            f"Employee ID {employee_id} "
            f"does not have permission: {permission}"
        )

    return True