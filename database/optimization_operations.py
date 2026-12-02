import json
import uuid

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from database.models import (
    Product,
    Warehouse,
    Inventory,
    OptimizationResult,
)

from database.operations import (
    get_unreserved_transferable_surplus,
)


# ============================================================
# INVENTORY OPTIMIZATION ENGINE
# ============================================================

def generate_inventory_optimization(db: Session):
    """
    Generate network-wide inventory replenishment recommendations.

    This function is READ-ONLY.

    It does not:
    - Create inventory transfers.
    - Reserve inventory.
    - Modify stock.
    - Change warehouse records.

    It uses existing OMNIX transfer-surplus calculations.
    """

    # --------------------------------------------------------
    # 1. Retrieve active products and warehouses
    # --------------------------------------------------------

    products = db.query(Product).filter(
        Product.status == "active"
    ).all()

    warehouses = db.query(Warehouse).filter(
        Warehouse.status == "active"
    ).all()

    recommendations = []

    # --------------------------------------------------------
    # 2. Process each product independently
    # --------------------------------------------------------

    for product in products:

        minimum_stock = product.minimum_stock_level or 0
        maximum_stock = product.maximum_stock_level

        if minimum_stock <= 0:
            continue

        if (
            maximum_stock is not None
            and maximum_stock < minimum_stock
        ):
            continue

        target_stock = (
            maximum_stock
            if maximum_stock is not None
            else minimum_stock * 2
        )

        # ----------------------------------------------------
        # 3. Calculate available surplus for each supplier
        # ----------------------------------------------------

        remaining_surplus = {}

        for warehouse in warehouses:

            surplus = get_unreserved_transferable_surplus(
                db,
                product.id,
                warehouse.id
            )

            remaining_surplus[warehouse.id] = surplus

        # ----------------------------------------------------
        # 4. Identify warehouses requiring replenishment
        # ----------------------------------------------------

        shortage_warehouses = []

        for warehouse in warehouses:

            inventory = db.query(Inventory).filter(
                Inventory.product_id == product.id,
                Inventory.warehouse_id == warehouse.id
            ).first()

            current_stock = (
                inventory.quantity_available
                if inventory is not None
                else 0
            )

            if current_stock >= minimum_stock:
                continue

            required_quantity = max(
                0,
                target_stock - current_stock
            )

            shortage_ratio = (
                (minimum_stock - current_stock)
                / minimum_stock
            )

            shortage_warehouses.append({
                "warehouse_id": warehouse.id,
                "warehouse_name": warehouse.name,
                "current_stock": current_stock,
                "minimum_stock": minimum_stock,
                "target_stock": target_stock,
                "required_quantity": required_quantity,
                "shortage_ratio": shortage_ratio,
            })

        # ----------------------------------------------------
        # 5. Prioritize the most severe shortages
        # ----------------------------------------------------

        shortage_warehouses.sort(
            key=lambda item: item["shortage_ratio"],
            reverse=True
        )

        # ----------------------------------------------------
        # 6. Allocate supplier surplus
        # ----------------------------------------------------

        for destination in shortage_warehouses:

            remaining_requirement = (
                destination["required_quantity"]
            )

            planned_transfers = []

            suppliers = [
                warehouse
                for warehouse in warehouses
                if warehouse.id != destination["warehouse_id"]
            ]

            suppliers.sort(
                key=lambda warehouse: remaining_surplus[
                    warehouse.id
                ],
                reverse=True
            )

            for supplier in suppliers:

                if remaining_requirement <= 0:
                    break

                available_surplus = remaining_surplus[
                    supplier.id
                ]

                if available_surplus <= 0:
                    continue

                transfer_quantity = min(
                    available_surplus,
                    remaining_requirement
                )

                planned_transfers.append({
                    "source_warehouse_id": supplier.id,
                    "source_warehouse": supplier.name,
                    "destination_warehouse_id":
                        destination["warehouse_id"],
                    "destination_warehouse":
                        destination["warehouse_name"],
                    "quantity": transfer_quantity,
                })

                remaining_surplus[supplier.id] -= (
                    transfer_quantity
                )

                remaining_requirement -= transfer_quantity

            # ------------------------------------------------
            # 7. Determine fulfillment status
            # ------------------------------------------------

            if remaining_requirement <= 0:
                status = "FULLY_FULFILLABLE"

            elif remaining_requirement < (
                destination["required_quantity"]
            ):
                status = "PARTIALLY_FULFILLABLE"

            else:
                status = "NO_SUPPLY_AVAILABLE"

            # ------------------------------------------------
            # 8. Calculate priority
            # ------------------------------------------------

            if destination["shortage_ratio"] >= 0.75:
                priority = "CRITICAL"

            elif destination["shortage_ratio"] >= 0.50:
                priority = "HIGH"

            elif destination["shortage_ratio"] >= 0.25:
                priority = "MEDIUM"

            else:
                priority = "LOW"

            recommendations.append({
                "product_id": product.id,
                "product_name": product.name,
                "sku": product.sku,
                "unit": product.unit,
                "destination_warehouse_id":
                    destination["warehouse_id"],
                "destination_warehouse":
                    destination["warehouse_name"],
                "current_stock":
                    destination["current_stock"],
                "minimum_stock":
                    destination["minimum_stock"],
                "target_stock":
                    destination["target_stock"],
                "required_quantity":
                    destination["required_quantity"],
                "planned_transfers": planned_transfers,
                "recommended_quantity": (
                    destination["required_quantity"]
                    - remaining_requirement
                ),
                "remaining_requirement": max(
                    0,
                    remaining_requirement
                ),
                "priority": priority,
                "status": status,
                "shortage_ratio":
                    destination["shortage_ratio"],
            })

    # --------------------------------------------------------
    # 9. Rank all recommendations
    # --------------------------------------------------------

    priority_order = {
        "CRITICAL": 4,
        "HIGH": 3,
        "MEDIUM": 2,
        "LOW": 1,
    }

    recommendations.sort(
        key=lambda item: (
            priority_order[item["priority"]],
            item["shortage_ratio"],
        ),
        reverse=True
    )

    # --------------------------------------------------------
    # 10. Return optimization result
    # --------------------------------------------------------

    return {
        "optimization_type": "inventory_optimization",
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "total_recommendations": len(recommendations),
        "fully_fulfillable": sum(
            1 for item in recommendations
            if item["status"] == "FULLY_FULFILLABLE"
        ),
        "partially_fulfillable": sum(
            1 for item in recommendations
            if item["status"] == "PARTIALLY_FULFILLABLE"
        ),
        "unfulfillable": sum(
            1 for item in recommendations
            if item["status"] == "NO_SUPPLY_AVAILABLE"
        ),
        "recommendations": recommendations,
    }


# ============================================================
# SAVE OPTIMIZATION RESULT
# ============================================================

def save_optimization_result(
    db: Session,
    optimization_result: dict,
):
    """
    Save generated optimization recommendations.

    Only optimization history is written.
    Inventory and transfer records remain unchanged.
    """

    if not optimization_result:
        raise ValueError(
            "Optimization result cannot be empty."
        )

    optimization_number = (
        f"OPT-{uuid.uuid4().hex[:12].upper()}"
    )

    try:

        record = OptimizationResult(
            optimization_number=optimization_number,
            optimization_type=optimization_result.get(
                "optimization_type"
            ),
            objective="Minimize warehouse stock shortages",
            input_parameters=json.dumps({
                "source": "OMNIX inventory database",
                "warehouse_filter": "active",
                "product_filter": "active",
                "transfer_reservations_considered": True,
                "automatic_transfer_execution": False,
            }),
            recommended_solution=json.dumps(
                optimization_result
            ),
            estimated_cost=None,
            estimated_savings=None,
            status="generated",
        )

        db.add(record)
        db.commit()
        db.refresh(record)

        return record

    except Exception:
        db.rollback()
        raise





# ============================================================
# OPTIMIZATION HISTORY
# ============================================================

def get_optimization_history(
    db: Session,
    optimization_type: str = None,
    limit: int = 100,
):
    """
    Retrieve previously saved optimization results.
    """

    query = db.query(OptimizationResult)

    if optimization_type:
        query = query.filter(
            OptimizationResult.optimization_type
            == optimization_type
        )

    return (
        query
        .order_by(OptimizationResult.created_at.desc())
        .limit(limit)
        .all()
    )


def get_optimization_by_id(
    db: Session,
    optimization_id: int,
):
    """
    Retrieve one optimization result by database ID.
    """

    return db.query(OptimizationResult).filter(
        OptimizationResult.id == optimization_id
    ).first()
