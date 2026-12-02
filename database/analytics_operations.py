from sqlalchemy import func
from database.fleet_analytics import get_fleet_capacity_dashboard
from database.models import (
    Factory,
    Warehouse,
    Market,
    Product,
    Inventory,
    InventoryMovement,
    Order,
    OrderItem,
    OrderReservation,
    Shipment,
    Vehicle,
    Route,
    Employee,
    Task,
    Incident,
    RecoveryPlan,
    CargoRecovery,
    InventoryTransfer,
    DemandForecast,
    OptimizationResult,
    Driver,
    Shift,
    EmployeeShift,
)


# ============================================================
# EXECUTIVE OVERVIEW
# ============================================================

def get_executive_overview(db):

    total_available = (
        db.query(
            func.coalesce(
                func.sum(Inventory.quantity_available), 0
            )
        ).scalar()
    )

    total_reserved = (
        db.query(
            func.coalesce(
                func.sum(Inventory.quantity_reserved), 0
            )
        ).scalar()
    )

    total_damaged = (
        db.query(
            func.coalesce(
                func.sum(Inventory.quantity_damaged), 0
            )
        ).scalar()
    )

    total_order_value = (
        db.query(
            func.coalesce(
                func.sum(Order.total_amount), 0
            )
        ).scalar()
    )

    open_incidents = db.query(Incident).filter(
        Incident.status != "resolved"
    ).count()

    return {

        "factories": db.query(Factory).count(),

        "warehouses": db.query(Warehouse).count(),

        "markets": db.query(Market).count(),

        "products": db.query(Product).count(),

        "inventory_records": db.query(Inventory).count(),

        "total_available_stock": float(total_available or 0),

        "total_reserved_stock": float(total_reserved or 0),

        "total_damaged_stock": float(total_damaged or 0),

        "orders": db.query(Order).count(),

        "total_order_value": float(total_order_value or 0),

        "shipments": db.query(Shipment).count(),

        "vehicles": db.query(Vehicle).count(),

        "employees": db.query(Employee).count(),

        "tasks": db.query(Task).count(),

        "open_incidents": open_incidents,

        "recovery_plans": db.query(RecoveryPlan).count(),

        "cargo_recoveries": db.query(CargoRecovery).count(),

        "inventory_transfers": db.query(InventoryTransfer).count(),

        "demand_forecasts": db.query(DemandForecast).count(),

        "optimization_results": db.query(OptimizationResult).count()
    }


# ============================================================
# INVENTORY ANALYTICS
# ============================================================

def get_inventory_analytics(db):

    inventory_records = (
        db.query(Inventory, Product, Warehouse)
        .join(Product, Inventory.product_id == Product.id)
        .join(Warehouse, Inventory.warehouse_id == Warehouse.id)
        .order_by(Product.name, Warehouse.name)
        .all()
    )

    inventory_details = []

    low_stock_records = []

    product_totals = {}

    warehouse_totals = {}

    total_available = 0.0
    total_reserved = 0.0
    total_damaged = 0.0

    for inventory, product, warehouse in inventory_records:

        available = float(inventory.quantity_available or 0)
        reserved = float(inventory.quantity_reserved or 0)
        damaged = float(inventory.quantity_damaged or 0)

        total_available += available
        total_reserved += reserved
        total_damaged += damaged

        is_low_stock = (
            product.minimum_stock_level is not None
            and available < float(product.minimum_stock_level)
        )

        record = {

            "Product": product.name,

            "SKU": product.sku,

            "Warehouse": warehouse.name,

            "Available Quantity": available,

            "Reserved Quantity": reserved,

            "Damaged Quantity": damaged,

            "Minimum Stock Level": product.minimum_stock_level,

            "Maximum Stock Level": product.maximum_stock_level,

            "Low Stock": is_low_stock,

            "Last Updated": inventory.last_updated
        }

        inventory_details.append(record)

        if is_low_stock:
            low_stock_records.append(record)

        # Product-wise aggregation

        if product.id not in product_totals:

            product_totals[product.id] = {

                "Product": product.name,

                "Available Quantity": 0.0,

                "Reserved Quantity": 0.0,

                "Damaged Quantity": 0.0
            }

        product_totals[product.id]["Available Quantity"] += available

        product_totals[product.id]["Reserved Quantity"] += reserved

        product_totals[product.id]["Damaged Quantity"] += damaged

        # Warehouse-wise aggregation

        if warehouse.id not in warehouse_totals:

            warehouse_totals[warehouse.id] = {

                "Warehouse": warehouse.name,

                "Available Quantity": 0.0,

                "Reserved Quantity": 0.0,

                "Damaged Quantity": 0.0
            }

        warehouse_totals[warehouse.id]["Available Quantity"] += available

        warehouse_totals[warehouse.id]["Reserved Quantity"] += reserved

        warehouse_totals[warehouse.id]["Damaged Quantity"] += damaged

    # --------------------------------------------------------
    # INVENTORY MOVEMENT SUMMARY
    # --------------------------------------------------------

    movement_summary = (
        db.query(
            InventoryMovement.movement_type,
            func.count(InventoryMovement.id),
            func.coalesce(func.sum(InventoryMovement.quantity), 0)
        )
        .group_by(InventoryMovement.movement_type)
        .all()
    )

    movement_details = [

        {
            "Movement Type": movement_type,

            "Number of Movements": count,

            "Total Quantity": float(quantity or 0)
        }

        for movement_type, count, quantity in movement_summary
    ]

    return {

        "total_available_stock": total_available,

        "total_reserved_stock": total_reserved,

        "total_damaged_stock": total_damaged,

        "total_inventory_records": len(inventory_records),

        "low_stock_count": len(low_stock_records),

        "inventory_details": inventory_details,

        "low_stock_records": low_stock_records,

        "product_summary": list(product_totals.values()),

        "warehouse_summary": list(warehouse_totals.values()),

        "movement_summary": movement_details
    }


# ============================================================
# ORDER ANALYTICS
# ============================================================

def get_order_analytics(db):

    orders = (
        db.query(Order)
        .order_by(Order.order_date.desc(), Order.id.desc())
        .all()
    )

    status_summary = (
        db.query(
            Order.status,
            func.count(Order.id)
        )
        .group_by(Order.status)
        .all()
    )

    market_summary = (
        db.query(
            Market.name,
            func.count(Order.id),
            func.coalesce(func.sum(Order.total_amount), 0)
        )
        .join(Order, Order.market_id == Market.id)
        .group_by(Market.id, Market.name)
        .all()
    )

    order_details = []

    for order in orders:

        market = db.query(Market).filter(
            Market.id == order.market_id
        ).first()

        order_details.append({

            "Order Number": order.order_number,

            "Market": market.name if market else "Unassigned",

            "Order Date": order.order_date,

            "Required Delivery Date": order.required_delivery_date,

            "Status": order.status,

            "Order Value": float(order.total_amount or 0)
        })

    status_details = [

        {
            "Status": status,

            "Number of Orders": count
        }

        for status, count in status_summary
    ]

    market_details = [

        {
            "Market": market_name,

            "Number of Orders": count,

            "Total Order Value": float(order_value or 0)
        }

        for market_name, count, order_value in market_summary
    ]

    total_order_quantity = (
        db.query(
            func.coalesce(func.sum(OrderItem.quantity), 0)
        ).scalar()
    )

    fulfilled_quantity = (
        db.query(
            func.coalesce(func.sum(OrderReservation.quantity), 0)
        )
        .filter(OrderReservation.status == "fulfilled")
        .scalar()
    )

    return {

        "total_orders": len(orders),

        "total_order_value": sum(
            float(order.total_amount or 0)
            for order in orders
        ),

        "total_order_quantity": float(total_order_quantity or 0),

        "fulfilled_reserved_quantity": float(
            fulfilled_quantity or 0
        ),

        "status_summary": status_details,

        "market_summary": market_details,

        "order_details": order_details
    }




# ============================================================
# SHIPMENT ANALYTICS
# ============================================================

def get_shipment_analytics(db):

    shipments = (
        db.query(Shipment)
        .order_by(Shipment.created_at.desc(), Shipment.id.desc())
        .all()
    )

    # --------------------------------------------------------
    # STATUS SUMMARY
    # --------------------------------------------------------

    status_summary = (
        db.query(
            Shipment.status,
            func.count(Shipment.id)
        )
        .group_by(Shipment.status)
        .all()
    )

    status_details = [
        {
            "Status": status,
            "Number of Shipments": count
        }
        for status, count in status_summary
    ]

    # --------------------------------------------------------
    # DELIVERY PERFORMANCE
    # --------------------------------------------------------

    delivered_shipments = [
        shipment
        for shipment in shipments
        if shipment.actual_delivery_date is not None
    ]

    on_time_shipments = 0
    late_shipments = 0
    delivery_comparisons_available = 0

    for shipment in delivered_shipments:

        if shipment.expected_delivery_date is None:
            continue

        delivery_comparisons_available += 1

        if (
            shipment.actual_delivery_date
            <= shipment.expected_delivery_date
        ):
            on_time_shipments += 1
        else:
            late_shipments += 1

    on_time_rate = None

    if delivery_comparisons_available > 0:

        on_time_rate = (
            on_time_shipments
            / delivery_comparisons_available
        ) * 100

    # --------------------------------------------------------
    # TRANSPORTATION COSTS
    # --------------------------------------------------------

    estimated_cost_values = [
        float(shipment.estimated_cost)
        for shipment in shipments
        if shipment.estimated_cost is not None
    ]

    actual_cost_values = [
        float(shipment.actual_cost)
        for shipment in shipments
        if shipment.actual_cost is not None
    ]

    # --------------------------------------------------------
    # SHIPMENT DETAILS
    # --------------------------------------------------------

    shipment_details = []

    for shipment in shipments:

        vehicle = None
        route = None

        if shipment.vehicle_id is not None:

            vehicle = db.query(Vehicle).filter(
                Vehicle.id == shipment.vehicle_id
            ).first()

        if shipment.route_id is not None:

            route = db.query(Route).filter(
                Route.id == shipment.route_id
            ).first()

        shipment_details.append({

            "Shipment Number": shipment.shipment_number,

            "Origin": shipment.origin,

            "Destination": shipment.destination,

            "Status": shipment.status,

            "Vehicle": (
                vehicle.vehicle_number
                if vehicle else "Not Assigned"
            ),

            "Route": (
                route.route_code
                if route else "Not Assigned"
            ),

            "Dispatch Date": shipment.dispatch_date,

            "Expected Delivery": shipment.expected_delivery_date,

            "Actual Delivery": shipment.actual_delivery_date,

            "Weight (kg)": float(shipment.total_weight or 0),

            "Volume (m3)": float(shipment.total_volume or 0),

            "Estimated Cost": (
                float(shipment.estimated_cost)
                if shipment.estimated_cost is not None
                else None
            ),

            "Actual Cost": (
                float(shipment.actual_cost)
                if shipment.actual_cost is not None
                else None
            )
        })

    return {

        "total_shipments": len(shipments),

        "delivered_shipments": len(delivered_shipments),

        "pending_delivery_shipments": (
            len(shipments) - len(delivered_shipments)
        ),

        "on_time_shipments": on_time_shipments,

        "late_shipments": late_shipments,

        "delivery_comparisons_available": (
            delivery_comparisons_available
        ),

        "on_time_delivery_rate": on_time_rate,

        "estimated_transportation_cost": sum(
            estimated_cost_values
        ),

        "actual_transportation_cost": sum(
            actual_cost_values
        ),

        "estimated_cost_records": len(
            estimated_cost_values
        ),

        "actual_cost_records": len(
            actual_cost_values
        ),

        "status_summary": status_details,

        "shipment_details": shipment_details
    }





# ============================================================
# FLEET ANALYTICS
# ============================================================

def get_fleet_analytics(db):

    # Reuse the existing, tested fleet calculation engine.

    fleet = get_fleet_capacity_dashboard(db)

    fleet_records = fleet["fleet_records"]

    # --------------------------------------------------------
    # AGGREGATE CURRENT LOAD
    # --------------------------------------------------------

    total_current_weight = sum(
        float(record["Current Load (kg)"] or 0)
        for record in fleet_records
    )

    total_current_volume = sum(
        float(record["Current Load (m3)"] or 0)
        for record in fleet_records
    )

    # --------------------------------------------------------
    # TOTAL FLEET UTILIZATION
    # --------------------------------------------------------

    total_weight_capacity = fleet["total_weight_capacity"]

    total_volume_capacity = fleet["total_volume_capacity"]

    weight_utilization = None

    volume_utilization = None

    if total_weight_capacity > 0:

        weight_utilization = (
            total_current_weight / total_weight_capacity
        ) * 100

    if total_volume_capacity > 0:

        volume_utilization = (
            total_current_volume / total_volume_capacity
        ) * 100

    # --------------------------------------------------------
    # VEHICLE STATUS SUMMARY
    # --------------------------------------------------------

    status_summary = {}

    for record in fleet_records:

        status = record["Vehicle Status"]

        status_summary[status] = (
            status_summary.get(status, 0) + 1
        )

    return {

        "total_vehicles": fleet["total_vehicles"],

        "available_vehicles": fleet["available_vehicles"],

        "assigned_vehicles": fleet["assigned_vehicles"],

        "maintenance_vehicles": fleet["maintenance_vehicles"],

        "unavailable_vehicles": fleet["unavailable_vehicles"],

        "ready_vehicles": fleet["ready_vehicles"],

        "total_weight_capacity": total_weight_capacity,

        "total_volume_capacity": total_volume_capacity,

        "available_weight_capacity": fleet["available_weight_capacity"],

        "available_volume_capacity": fleet["available_volume_capacity"],

        "current_weight_load": total_current_weight,

        "current_volume_load": total_current_volume,

        "weight_utilization_percentage": weight_utilization,

        "volume_utilization_percentage": volume_utilization,

        "status_summary": status_summary,

        "fleet_records": fleet_records,

        "alerts": fleet["alerts"]
    }




# ============================================================
# WORKFORCE ANALYTICS
# ============================================================

def get_workforce_analytics(db):

    # --------------------------------------------------------
    # REUSE EXISTING TESTED ANALYTICS
    # --------------------------------------------------------

    from database.workforce_operations import (
        get_workforce_summary
    )

    from database.task_operations import (
        get_task_summary,
        get_employee_task_summary
    )

    workforce = get_workforce_summary(db)
    tasks = get_task_summary(db)

    # --------------------------------------------------------
    # EMPLOYEE DISTRIBUTION
    # --------------------------------------------------------

    employees = db.query(Employee).all()

    employees_by_department = {}
    employees_by_role = {}
    employment_status = {}

    for employee in employees:

        department = employee.department or "Unspecified"
        role = employee.role or "Unspecified"
        status = employee.status or "Unspecified"

        employees_by_department[department] = (
            employees_by_department.get(department, 0) + 1
        )

        employees_by_role[role] = (
            employees_by_role.get(role, 0) + 1
        )

        employment_status[status] = (
            employment_status.get(status, 0) + 1
        )

    # --------------------------------------------------------
    # DRIVER ANALYTICS
    # --------------------------------------------------------

    drivers = db.query(Driver).all()

    driver_status_summary = {}

    for driver in drivers:

        status = driver.status or "Unspecified"

        driver_status_summary[status] = (
            driver_status_summary.get(status, 0) + 1
        )

    # --------------------------------------------------------
    # SHIFT DISTRIBUTION
    # --------------------------------------------------------

    shifts = db.query(Shift).all()

    shift_type_summary = {}

    for shift in shifts:

        shift_type = shift.shift_type or "Unspecified"

        shift_type_summary[shift_type] = (
            shift_type_summary.get(shift_type, 0) + 1
        )

    # --------------------------------------------------------
    # ATTENDANCE RECORDS
    # --------------------------------------------------------

    employee_shifts = db.query(EmployeeShift).all()

    attendance_summary = {}

    for assignment in employee_shifts:

        status = assignment.status or "Unspecified"

        attendance_summary[status] = (
            attendance_summary.get(status, 0) + 1
        )

    # --------------------------------------------------------
    # EMPLOYEE TASK PERFORMANCE
    # --------------------------------------------------------

    employee_task_records = []

    active_employees = [
        employee
        for employee in employees
        if employee.status == "active"
    ]

    for employee in active_employees:

        employee_tasks = get_employee_task_summary(
            db,
            employee.id
        )

        employee_task_records.append({

            "Employee ID": employee.id,

            "Employee Name": employee.full_name,

            "Department": employee.department,

            "Role": employee.role,

            "Total Tasks": employee_tasks["total_tasks"],

            "Pending": employee_tasks["pending"],

            "In Progress": employee_tasks["in_progress"],

            "Completed": employee_tasks["completed"],

            "Cancelled": employee_tasks["cancelled"],

            "Overdue": employee_tasks["overdue"]
        })

    # --------------------------------------------------------
    # RETURN WORKFORCE ANALYTICS
    # --------------------------------------------------------

    return {

        # Employee summary

        "total_employees": len(employees),

        "active_employees": workforce[
            "total_active_employees"
        ],

        "employees_by_department": employees_by_department,

        "employees_by_role": employees_by_role,

        "employment_status": employment_status,

        # Driver summary

        "total_drivers": len(drivers),

        "driver_status_summary": driver_status_summary,

        # Shift summary

        "total_active_shifts": workforce[
            "total_active_shifts"
        ],

        "shift_type_summary": shift_type_summary,

        # Attendance summary

        "scheduled_shifts": workforce[
            "scheduled_shifts"
        ],

        "employees_clocked_in": workforce[
            "employees_clocked_in"
        ],

        "completed_shifts": workforce[
            "completed_shifts"
        ],

        "cancelled_shifts": workforce[
            "cancelled_shifts"
        ],

        "attendance_summary": attendance_summary,

        # Task summary

        "task_summary": tasks,

        "employee_task_records": employee_task_records
    }


# ============================================================
# CONTINGENCY ANALYTICS
# ============================================================

def get_contingency_analytics(db, employee_id):

    from database.contingency_operations import (
        get_contingency_summary
    )

    # --------------------------------------------------------
    # REUSE EXISTING AUTHORIZED CONTINGENCY SUMMARY
    # --------------------------------------------------------

    summary = get_contingency_summary(
        db,
        employee_id
    )

    # --------------------------------------------------------
    # INCIDENT TYPE DISTRIBUTION
    # --------------------------------------------------------

    incidents = db.query(Incident).all()

    incident_type_summary = {}

    incident_details = []

    for incident in incidents:

        incident_type = incident.incident_type or "Unspecified"

        incident_type_summary[incident_type] = (
            incident_type_summary.get(incident_type, 0) + 1
        )

        incident_details.append({

            "Incident Number": incident.incident_number,

            "Incident Type": incident_type,

            "Severity": incident.severity,

            "Status": incident.status,

            "Location": incident.location,

            "Reported At": incident.reported_at,

            "Resolved At": incident.resolved_at
        })

    # --------------------------------------------------------
    # RECOVERY COST ANALYTICS
    # --------------------------------------------------------

    recovery_plans = db.query(RecoveryPlan).all()

    recorded_costs = [
        float(plan.estimated_recovery_cost)
        for plan in recovery_plans
        if plan.estimated_recovery_cost is not None
    ]

    total_estimated_recovery_cost = sum(recorded_costs)

    # --------------------------------------------------------
    # RECOVERY PLAN DETAILS
    # --------------------------------------------------------

    recovery_plan_details = []

    for plan in recovery_plans:

        recovery_plan_details.append({

            "Plan Number": plan.plan_number,

            "Incident ID": plan.incident_id,

            "Status": plan.status,

            "Estimated Recovery Cost": plan.estimated_recovery_cost,

            "Estimated Recovery Hours": plan.estimated_recovery_hours
        })

    # --------------------------------------------------------
    # RETURN CONTINGENCY ANALYTICS
    # --------------------------------------------------------

    return {

        # Incident statistics

        "total_incidents": summary["total_incidents"],

        "incidents_by_status": summary["incidents_by_status"],

        "incidents_by_severity": summary["incidents_by_severity"],

        "incidents_by_type": incident_type_summary,

        "incident_details": incident_details,

        # Recovery plan statistics

        "total_recovery_plans": summary["total_recovery_plans"],

        "recovery_plans_by_status": summary[
            "recovery_plans_by_status"
        ],

        "total_estimated_recovery_cost": (
            total_estimated_recovery_cost
        ),

        "recovery_cost_records": len(recorded_costs),

        "recovery_plan_details": recovery_plan_details,

        # Cargo recovery statistics

        "total_cargo_records": summary["total_cargo_records"],

        "total_cargo_affected": summary["total_cargo_affected"],

        "total_cargo_recovered": summary["total_cargo_recovered"],

        "total_cargo_damaged": summary["total_cargo_damaged"],

        "total_cargo_lost": summary["total_cargo_lost"],

        "total_cargo_unclassified": summary[
            "total_cargo_unclassified"
        ],

        "cargo_recovery_percentage": summary[
            "cargo_recovery_percentage"
        ]
    }
