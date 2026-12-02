from sqlalchemy.orm import Session

from datetime import datetime, timezone
from sqlalchemy import func

import math
from database.approval_operations import update_approval_decision

from database.models import (
    Factory,
    Warehouse,
    Market,
    Product,
    Inventory,
    InventoryMovement,
    InventoryTransfer,
    Approval,
    AuditLog
)

import uuid


# ==========================================
# FACTORY OPERATIONS
# ==========================================

def create_factory(db: Session, factory_data: dict):

    try:
        factory = Factory(**factory_data)

        db.add(factory)
        db.commit()
        db.refresh(factory)

        return factory

    except Exception:
        db.rollback()
        raise


def get_factories(db: Session):

    return db.query(Factory).all()



# ============================================================
# ADDITIONAL FACTORY MANAGEMENT OPERATIONS
# ============================================================


def get_factory_by_id(db: Session, factory_id: int):

    return db.query(Factory).filter(
        Factory.id == factory_id
    ).first()


def update_factory(db: Session, factory_id: int, factory_data: dict):

    factory = get_factory_by_id(db, factory_id)

    if not factory:
        raise ValueError("Factory not found.")

    allowed_fields = {
        "factory_code",
        "name",
        "location",
        "city",
        "state",
        "country",
        "latitude",
        "longitude",
        "production_capacity"
    }

    try:

        for field, value in factory_data.items():

            if field not in allowed_fields:
                raise ValueError(
                    f"Field '{field}' cannot be updated."
                )

            setattr(factory, field, value)

        db.commit()
        db.refresh(factory)

        return factory

    except Exception:

        db.rollback()
        raise


def set_factory_status(db: Session, factory_id: int, status: str):

    factory = get_factory_by_id(db, factory_id)

    if not factory:
        raise ValueError("Factory not found.")

    if status not in ("active", "inactive"):
        raise ValueError(
            "Factory status must be active or inactive."
        )

    try:

        factory.status = status

        db.commit()
        db.refresh(factory)

        return factory

    except Exception:

        db.rollback()
        raise



# ==========================================
# WAREHOUSE OPERATIONS
# ==========================================

def create_warehouse(db: Session, warehouse_data: dict):

    try:
        warehouse = Warehouse(**warehouse_data)

        db.add(warehouse)
        db.commit()
        db.refresh(warehouse)

        return warehouse

    except Exception:
        db.rollback()
        raise


def get_warehouses(db: Session):

    return db.query(Warehouse).all()



def get_warehouse_by_id(db: Session, warehouse_id: int):

    return db.query(Warehouse).filter(
        Warehouse.id == warehouse_id
    ).first()


def update_warehouse(db: Session, warehouse_id: int, warehouse_data: dict):

    warehouse = get_warehouse_by_id(db, warehouse_id)

    if not warehouse:
        raise ValueError("Warehouse not found.")

    allowed_fields = {
        "warehouse_code",
        "name",
        "factory_id",
        "location",
        "city",
        "state",
        "country",
        "latitude",
        "longitude",
        "storage_capacity"
    }

    try:

        for field, value in warehouse_data.items():

            if field not in allowed_fields:
                raise ValueError(
                    f"Field '{field}' cannot be updated."
                )

            setattr(warehouse, field, value)

        db.commit()
        db.refresh(warehouse)

        return warehouse

    except Exception:

        db.rollback()
        raise


def set_warehouse_status(db: Session, warehouse_id: int, status: str):

    warehouse = get_warehouse_by_id(db, warehouse_id)

    if not warehouse:
        raise ValueError("Warehouse not found.")

    if status not in ("active", "inactive"):
        raise ValueError(
            "Warehouse status must be active or inactive."
        )

    try:

        warehouse.status = status

        db.commit()
        db.refresh(warehouse)

        return warehouse

    except Exception:

        db.rollback()
        raise



# ==========================================
# MARKET OPERATIONS
# ==========================================

def create_market(db: Session, market_data: dict):

    try:
        market = Market(**market_data)

        db.add(market)
        db.commit()
        db.refresh(market)

        return market

    except Exception:
        db.rollback()
        raise


def get_markets(db: Session):

    return db.query(Market).all()


def get_market_by_id(db: Session, market_id: int):

    return db.query(Market).filter(
        Market.id == market_id
    ).first()


def update_market(db: Session, market_id: int, market_data: dict):

    market = get_market_by_id(db, market_id)

    if not market:
        raise ValueError("Market not found.")

    allowed_fields = {
        "market_code",
        "name",
        "location",
        "city",
        "state",
        "country",
        "latitude",
        "longitude",
        "demand_capacity"
    }

    try:

        for field, value in market_data.items():

            if field not in allowed_fields:
                raise ValueError(
                    f"Field '{field}' cannot be updated."
                )

            setattr(market, field, value)

        db.commit()
        db.refresh(market)

        return market

    except Exception:

        db.rollback()
        raise


def set_market_status(db: Session, market_id: int, status: str):

    market = get_market_by_id(db, market_id)

    if not market:
        raise ValueError("Market not found.")

    if status not in ("active", "inactive"):
        raise ValueError(
            "Market status must be active or inactive."
        )

    try:

        market.status = status

        db.commit()
        db.refresh(market)

        return market

    except Exception:

        db.rollback()
        raise



# ==========================================
# PRODUCT OPERATIONS
# ==========================================

def create_product(db: Session, product_data: dict):

    try:
        product = Product(**product_data)

        db.add(product)
        db.commit()
        db.refresh(product)

        return product

    except Exception:
        db.rollback()
        raise


def get_products(db: Session):

    return db.query(Product).all()


def get_product_by_sku(db: Session, sku: str):

    return db.query(Product).filter(
        Product.sku == sku
    ).first()


def update_product(
    db: Session,
    product_id: int,
    product_data: dict
):
    """
    Update product information without modifying inventory,
    reservations, orders or shipment records.
    """

    try:

        product = (
            db.query(Product)
            .filter(Product.id == product_id)
            .with_for_update()
            .first()
        )

        if not product:
            raise ValueError("Product does not exist.")

        allowed_fields = {
            "sku",
            "name",
            "category",
            "description",
            "unit",
            "unit_weight",
            "unit_volume",
            "unit_cost",
            "minimum_stock_level",
            "maximum_stock_level",
            "shelf_life_days",
            "status"
        }

        unknown_fields = set(product_data) - allowed_fields

        if unknown_fields:
            raise ValueError(
                f"Unsupported product fields: {unknown_fields}"
            )

        # Validate physical and commercial numeric specifications.
        numeric_fields = {
            "unit_weight",
            "unit_volume",
            "unit_cost",
            "minimum_stock_level",
            "maximum_stock_level"
        }

        for field in numeric_fields:

            if field not in product_data:
                continue

            value = product_data[field]

            if value is None:
                continue

            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or value < 0
            ):
                raise ValueError(
                    f"{field} must be a finite, non-negative number."
                )

        # Validate SKU uniqueness.
        if "sku" in product_data:

            new_sku = str(product_data["sku"]).strip().upper()

            if not new_sku:
                raise ValueError("SKU cannot be empty.")

            existing = (
                db.query(Product)
                .filter(
                    Product.sku == new_sku,
                    Product.id != product_id
                )
                .first()
            )

            if existing:
                raise ValueError("This SKU already exists.")

            product_data["sku"] = new_sku

        if "name" in product_data:
            if not str(product_data["name"]).strip():
                raise ValueError("Product name cannot be empty.")

            product_data["name"] = str(
                product_data["name"]
            ).strip()

        for field, value in product_data.items():
            setattr(product, field, value)

        db.commit()
        db.refresh(product)

        return product

    except Exception:
        db.rollback()
        raise


# ==========================================
# INVENTORY OPERATIONS
# ==========================================

def get_inventory(db: Session):

    return db.query(Inventory).all()


def get_warehouse_inventory(db: Session, warehouse_id: int):

    return db.query(Inventory).filter(
        Inventory.warehouse_id == warehouse_id
    ).all()


def get_product_inventory(db: Session, product_id: int):

    return db.query(Inventory).filter(
        Inventory.product_id == product_id
    ).all()


# ==========================================
# STOCK MOVEMENT OPERATIONS
# ==========================================

def adjust_inventory(
    db: Session,
    product_id: int,
    warehouse_id: int,
    quantity_change: float,
    movement_type: str,
    remarks: str = None
):

    try:

        inventory = db.query(Inventory).filter(
            Inventory.product_id == product_id,
            Inventory.warehouse_id == warehouse_id
        ).first()

        if inventory is None:

            if quantity_change < 0:
                raise ValueError(
                    "Cannot remove stock: inventory record does not exist."
                )

            inventory = Inventory(
                product_id=product_id,
                warehouse_id=warehouse_id,
                quantity_available=0,
                quantity_reserved=0,
                quantity_damaged=0
            )

            db.add(inventory)
            db.flush()

        new_quantity = inventory.quantity_available + quantity_change

        if new_quantity < 0:
            raise ValueError("Insufficient available inventory.")

        inventory.quantity_available = new_quantity

        movement = InventoryMovement(
            product_id=product_id,
            warehouse_id=warehouse_id,
            movement_type=movement_type,
            quantity=abs(quantity_change),
            remarks=remarks
        )

        db.add(movement)

        db.commit()

        db.refresh(inventory)

        return inventory

    except Exception:
        db.rollback()
        raise




# ==========================================
# INVENTORY INTELLIGENCE
# ==========================================

def get_total_available_stock(db: Session, product_id: int):

    inventory_records = db.query(Inventory).filter(
        Inventory.product_id == product_id
    ).all()

    return sum(
        record.quantity_available
        for record in inventory_records
    )


def get_low_stock_inventory(db: Session):

    return (
        db.query(Inventory)
        .join(Product, Inventory.product_id == Product.id)
        .join(Warehouse, Inventory.warehouse_id == Warehouse.id)
        .filter(
            Inventory.quantity_available
            < Product.minimum_stock_level
        )
        .all()
    )


def calculate_replenishment_quantity(
    current_stock: float,
    minimum_stock: float,
    target_stock: float = None
):

    if target_stock is None:
        target_stock = minimum_stock * 2

    if current_stock >= minimum_stock:
        return 0

    required_quantity = target_stock - current_stock

    return max(0, required_quantity)






# ==========================================
# NETWORK-WIDE INVENTORY INTELLIGENCE
# ==========================================

def get_transferable_surplus(
    db: Session,
    product_id: int,
    warehouse_id: int
):

    inventory = db.query(Inventory).filter(
        Inventory.product_id == product_id,
        Inventory.warehouse_id == warehouse_id
    ).first()

    if inventory is None:
        return 0

    product = db.query(Product).filter(
        Product.id == product_id
    ).first()

    if product is None:
        raise ValueError("Product does not exist.")

    minimum_stock = product.minimum_stock_level or 0

    transferable_surplus = (
        inventory.quantity_available - minimum_stock
    )

    return max(0, transferable_surplus)







def find_supplying_warehouses(
    db: Session,
    product_id: int,
    destination_warehouse_id: int
):

    warehouses = get_warehouses(db)

    supplying_warehouses = []

    for warehouse in warehouses:

        if warehouse.id == destination_warehouse_id:
            continue

        surplus = get_unreserved_transferable_surplus(
            db,
            product_id,
            warehouse.id
        )

        if surplus > 0:

            supplying_warehouses.append({
                "warehouse_id": warehouse.id,
                "warehouse_name": warehouse.name,
                "transferable_surplus": surplus
            })

    supplying_warehouses.sort(
        key=lambda item: item["transferable_surplus"],
        reverse=True
    )

    return supplying_warehouses




# ==========================================
# REPLENISHMENT PLANNING ENGINE
# ==========================================

def generate_replenishment_plan(
    db: Session,
    product_id: int,
    destination_warehouse_id: int,
    target_stock: float = None
):

    # 1. Retrieve product
    product = db.query(Product).filter(
        Product.id == product_id
    ).first()

    if product is None:
        raise ValueError("Product does not exist.")

    # 2. Retrieve destination warehouse
    destination = db.query(Warehouse).filter(
        Warehouse.id == destination_warehouse_id
    ).first()

    if destination is None:
        raise ValueError("Destination warehouse does not exist.")

    # 3. Determine stock thresholds
    # 3. Determine stock thresholds

    minimum_stock = product.minimum_stock_level or 0

    maximum_stock = product.maximum_stock_level

    # Validate configured stock thresholds

    if (
        maximum_stock is not None
        and maximum_stock < minimum_stock
    ):
        raise ValueError(
            "Maximum stock cannot be below minimum stock."
        )

    # Determine default replenishment target

    if target_stock is None:

        if maximum_stock is not None:
            target_stock = maximum_stock

        else:
            target_stock = minimum_stock * 2

    # Validate target stock

    if target_stock < minimum_stock:

        raise ValueError(
            "Target stock cannot be below minimum stock."
        )

    if (
        maximum_stock is not None
        and target_stock > maximum_stock
    ):
        raise ValueError(
            "Target stock cannot exceed maximum stock."
        )

    # 4. Retrieve destination inventory
    destination_inventory = db.query(Inventory).filter(
        Inventory.product_id == product_id,
        Inventory.warehouse_id == destination_warehouse_id
    ).first()

    current_stock = (
        destination_inventory.quantity_available
        if destination_inventory
        else 0
    )

    # 5. Check whether replenishment is necessary

    if current_stock >= minimum_stock:

        return {
            "product": product.name,
            "destination": destination.name,
            "current_stock": current_stock,
            "minimum_stock": minimum_stock,
            "maximum_stock": maximum_stock,
            "target_stock": target_stock,
            "required_quantity": 0,
            "planned_transfers": [],
            "remaining_requirement": 0,
            "status": "NO_REPLENISHMENT_REQUIRED"
        }


    # 6. Calculate replenishment requirement

    required_quantity = max(
        0,
        target_stock - current_stock
    )


    # 7. Identify potential supplying warehouses
    suppliers = find_supplying_warehouses(
        db,
        product_id,
        destination_warehouse_id
    )

    planned_transfers = []
    remaining_requirement = required_quantity

    # 8. Allocate available surplus
    for supplier in suppliers:

        if remaining_requirement <= 0:
            break

        transferable_quantity = min(
            supplier["transferable_surplus"],
            remaining_requirement
        )

        if transferable_quantity <= 0:
            continue

        planned_transfers.append({
            "source_warehouse_id": supplier["warehouse_id"],
            "source_warehouse": supplier["warehouse_name"],
            "destination_warehouse_id": destination.id,
            "destination_warehouse": destination.name,
            "quantity": transferable_quantity
        })

        remaining_requirement -= transferable_quantity

    # 9. Determine planning status
    if remaining_requirement == 0:
        status = "FULLY_FULFILLABLE"

    elif remaining_requirement < required_quantity:
        status = "PARTIALLY_FULFILLABLE"

    else:
        status = "NO_SUPPLY_AVAILABLE"

    # 10. Return recommendation
    return {
        "product": product.name,
        "destination": destination.name,
        "current_stock": current_stock,
        "minimum_stock": minimum_stock,
        "maximum_stock": maximum_stock,
        "target_stock": target_stock,
        "required_quantity": required_quantity,
        "planned_transfers": planned_transfers,
        "remaining_requirement": remaining_requirement,
        "status": status
    }





def _build_inventory_transfer(
    db: Session,
    product_id: int,
    source_warehouse_id: int,
    destination_warehouse_id: int,
    quantity: float,
    requested_by: int = None,
    remarks: str = None
):

    # 1. Validate quantity

    if quantity <= 0:
        raise ValueError(
            "Transfer quantity must be greater than zero."
        )

    # 2. Validate product

    product = db.query(Product).filter(
        Product.id == product_id
    ).first()

    if product is None:
        raise ValueError("Product does not exist.")

    # 3. Validate source warehouse

    source = db.query(Warehouse).filter(
        Warehouse.id == source_warehouse_id
    ).first()

    if source is None:
        raise ValueError(
            "Source warehouse does not exist."
        )

    # 4. Validate destination warehouse

    destination = db.query(Warehouse).filter(
        Warehouse.id == destination_warehouse_id
    ).first()

    if destination is None:
        raise ValueError(
            "Destination warehouse does not exist."
        )

    # 5. Prevent same-warehouse transfers

    if source_warehouse_id == destination_warehouse_id:
        raise ValueError(
            "Source and destination warehouses must be different."
        )

    # 6. Validate requester if provided

    if requested_by is not None:

        from database.models import Employee

        requester = db.query(Employee).filter(
            Employee.id == requested_by
        ).first()

        if requester is None:
            raise ValueError(
                "Requesting employee does not exist."
            )

    # 7. Calculate unreserved transferable surplus

    remaining_surplus = get_unreserved_transferable_surplus(
        db,
        product_id,
        source_warehouse_id
    )

    if quantity > remaining_surplus:
        raise ValueError(
            f"Insufficient transferable surplus. "
            f"Available: {remaining_surplus}, "
            f"Requested: {quantity}"
        )

    # 9. Generate unique transfer number

    transfer_number = (
        f"TRF-{uuid.uuid4().hex[:10].upper()}"
    )

    # 10. Create transfer object

    transfer = InventoryTransfer(
        transfer_number=transfer_number,
        product_id=product_id,
        source_warehouse_id=source_warehouse_id,
        destination_warehouse_id=destination_warehouse_id,
        quantity=quantity,
        status="pending_approval",
        requested_by=requested_by,
        remarks=remarks
    )

    # Add to current database transaction


    db.add(transfer)
    db.flush()



    # Create dedicated approval record

    approval_record = Approval(

        approval_number=f"APR-{uuid.uuid4().hex[:10].upper()}",

        entity_type="inventory_transfer",

        entity_id=transfer.id,

        requested_by=requested_by,

        approval_status="pending"

    )

    db.add(approval_record)





    # Record transfer request in audit log

    from database.models import AuditLog

    audit_record = AuditLog(
        employee_id=requested_by,
        action="inventory_transfer_requested",
        entity_type="inventory_transfer",
        entity_id=transfer.id,
        previous_value=None,
        new_value="pending_approval"
    )

    db.add(audit_record)

    return transfer





def create_inventory_transfer(
    db: Session,
    product_id: int,
    source_warehouse_id: int,
    destination_warehouse_id: int,
    quantity: float,
    requested_by: int = None,
    remarks: str = None
):

    try:

        transfer = _build_inventory_transfer(
            db=db,
            product_id=product_id,
            source_warehouse_id=source_warehouse_id,
            destination_warehouse_id=destination_warehouse_id,
            quantity=quantity,
            requested_by=requested_by,
            remarks=remarks
        )

        db.commit()

        db.refresh(transfer)

        return transfer

    except Exception:

        db.rollback()

        raise






# ==========================================
# INVENTORY TRANSFER APPROVAL ENGINE
# ==========================================
def approve_inventory_transfer(
    db,
    transfer_id: int,
    approved_by: int
):

    from datetime import datetime, timezone

    from utils.authorization import require_permission

    try:

        # 1. Validate employee authorization

        require_permission(
            db,
            approved_by,
            "approve_inventory_transfer"
        )

        # 2. Find inventory transfer

        transfer = db.query(InventoryTransfer).filter(
            InventoryTransfer.id == transfer_id
        ).first()

        if transfer is None:
            raise ValueError(
                "Inventory transfer does not exist."
            )

        # 3. Validate transfer status

        if transfer.status != "pending_approval":

            raise ValueError(
                "Only pending transfers can be approved."
            )


        # 4. Find corresponding approval record

        # 4. Update dedicated approval record
        # using centralized approval management

        update_approval_decision(
            db=db,
            entity_type="inventory_transfer",
            entity_id=transfer.id,
            reviewed_by=approved_by,
            decision="approved"
        )

        # 5. Approve inventory transfer

        transfer.status = "approved"

        transfer.approved_by = approved_by

        transfer.approved_at = datetime.now(
            timezone.utc
        )



        # Record approval in the audit log

        from database.models import AuditLog

        audit_record = AuditLog(
            employee_id=approved_by,
            action="inventory_transfer_approved",
            entity_type="inventory_transfer",
            entity_id=transfer.id,
            previous_value="pending_approval",
            new_value="approved"
        )

        db.add(audit_record)


        # 5. Save changes

        db.commit()

        db.refresh(transfer)

        return transfer

    except Exception:

        db.rollback()

        raise




# ==========================================
# INVENTORY TRANSFER REJECTION ENGINE
# ==========================================
def reject_inventory_transfer(
    db,
    transfer_id: int,
    rejected_by: int,
    rejection_reason: str = None
):

    from utils.authorization import require_permission
    from database.models import AuditLog

    try:

        # 1. Validate employee authorization

        require_permission(
            db,
            rejected_by,
            "approve_inventory_transfer"
        )

        # 2. Find transfer

        transfer = db.query(InventoryTransfer).filter(
            InventoryTransfer.id == transfer_id
        ).first()

        if transfer is None:
            raise ValueError(
                "Inventory transfer does not exist."
            )

        # 3. Validate transfer status

        if transfer.status != "pending_approval":

            raise ValueError(
                "Only pending transfers can be rejected."
            )



        # Update dedicated approval record
        # using centralized approval management

        update_approval_decision(
            db=db,
            entity_type="inventory_transfer",
            entity_id=transfer.id,
            reviewed_by=rejected_by,
            decision="rejected",
            comments=rejection_reason
        )






        # 4. Update transfer status

        transfer.status = "rejected"



        # Update dedicated approval record

        # 5. Record rejection reason

        if rejection_reason:

            transfer.remarks = (
                (transfer.remarks or "")
                + f"\nRejection reason: {rejection_reason}"
            )

        # 6. Create audit record

        audit_record = AuditLog(
            employee_id=rejected_by,
            action="inventory_transfer_rejected",
            entity_type="inventory_transfer",
            entity_id=transfer.id,
            previous_value="pending_approval",
            new_value="rejected"
        )

        db.add(audit_record)

        # 7. Commit both changes together

        db.commit()

        db.refresh(transfer)

        return transfer

    except Exception:

        db.rollback()

        raise




# ==========================================
# INVENTORY TRANSFER DISPATCH ENGINE
# ==========================================
def dispatch_inventory_transfer(
    db: Session,
    transfer_id: int,
    dispatched_by: int
):
    """
    Dispatches an approved inventory transfer.

    Authorization:
    - Admin
    - Manager
    - Warehouse staff
    - Dispatcher

    Operations:
    - Deducts stock from source warehouse.
    - Creates inventory movement.
    - Changes transfer status to in_transit.
    - Records dispatch in audit log.
    - Does not add stock to destination.
    """

    from database.models import InventoryMovement, AuditLog
    from utils.authorization import require_permission

    try:

        # 1. Validate employee authorization

        require_permission(
            db,
            dispatched_by,
            "dispatch_inventory_transfer"
        )

        # 2. Retrieve and lock transfer

        transfer = db.query(InventoryTransfer).filter(
            InventoryTransfer.id == transfer_id
        ).with_for_update().first()

        if not transfer:
            raise ValueError(
                "Inventory transfer not found."
            )

        if transfer.status != "approved":
            raise ValueError(
                f"Transfer cannot be dispatched. "
                f"Current status: {transfer.status}"
            )

        # 3. Retrieve product

        product = db.query(Product).filter(
            Product.id == transfer.product_id
        ).first()

        if not product:
            raise ValueError("Product not found.")

        # 4. Retrieve and lock source inventory

        source_inventory = db.query(Inventory).filter(
            Inventory.product_id == transfer.product_id,
            Inventory.warehouse_id == transfer.source_warehouse_id
        ).with_for_update().first()

        if not source_inventory:
            raise ValueError(
                "Source inventory record not found."
            )

        # 5. Revalidate transferable surplus

        minimum_stock = product.minimum_stock_level or 0

        available_surplus = (
            source_inventory.quantity_available - minimum_stock
        )

        if transfer.quantity > available_surplus:

            raise ValueError(
                "Insufficient stock surplus at dispatch. "
                f"Available: {max(0, available_surplus)}, "
                f"Required: {transfer.quantity}"
            )

        # 6. Deduct source inventory

        source_inventory.quantity_available -= transfer.quantity

        # 7. Record inventory movement

        movement = InventoryMovement(
            product_id=transfer.product_id,
            warehouse_id=transfer.source_warehouse_id,
            movement_type="transfer_out",
            quantity=transfer.quantity,
            reference_type="inventory_transfer",
            reference_id=transfer.id,
            remarks=f"Dispatched through {transfer.transfer_number}"
        )

        db.add(movement)

        # 8. Update transfer status

        transfer.status = "in_transit"

        transfer.dispatched_at = datetime.now(timezone.utc)

        # 9. Create audit record

        audit_record = AuditLog(
            employee_id=dispatched_by,
            action="inventory_transfer_dispatched",
            entity_type="inventory_transfer",
            entity_id=transfer.id,
            previous_value="approved",
            new_value="in_transit"
        )

        db.add(audit_record)

        # 10. Commit everything together

        db.commit()

        db.refresh(transfer)

        return transfer

    except Exception:

        db.rollback()

        raise


# ==========================================
# INVENTORY TRANSFER RECEIPT ENGINE
# ==========================================
def receive_inventory_transfer(
    db: Session,
    transfer_id: int,
    received_by: int
):
    """
    Receives an inventory transfer at the destination warehouse.

    Authorization:
    - Admin
    - Manager
    - Warehouse staff

    Operations:
    - Validates employee authorization.
    - Validates that the transfer is in transit.
    - Adds stock to destination inventory.
    - Creates an inventory movement record.
    - Updates transfer status to completed.
    - Records receipt in audit log.
    - Prevents duplicate receipt.
    """

    from database.models import InventoryMovement, AuditLog
    from utils.authorization import require_permission

    try:

        # 1. Validate employee authorization

        require_permission(
            db,
            received_by,
            "receive_inventory_transfer"
        )

        # 2. Retrieve and lock transfer

        transfer = db.query(InventoryTransfer).filter(
            InventoryTransfer.id == transfer_id
        ).with_for_update().first()

        if not transfer:
            raise ValueError(
                "Inventory transfer not found."
            )

        if transfer.status != "in_transit":
            raise ValueError(
                f"Transfer cannot be received. "
                f"Current status: {transfer.status}"
            )

        # 3. Retrieve destination inventory

        destination_inventory = db.query(Inventory).filter(
            Inventory.product_id == transfer.product_id,
            Inventory.warehouse_id == transfer.destination_warehouse_id
        ).with_for_update().first()

        # 4. Create inventory record if it does not exist

        if not destination_inventory:

            destination_inventory = Inventory(
                product_id=transfer.product_id,
                warehouse_id=transfer.destination_warehouse_id,
                quantity_available=0
            )

            db.add(destination_inventory)

            db.flush()

        # 5. Add received quantity

        destination_inventory.quantity_available += transfer.quantity

        # 6. Create inventory movement record

        movement = InventoryMovement(
            product_id=transfer.product_id,
            warehouse_id=transfer.destination_warehouse_id,
            movement_type="transfer_in",
            quantity=transfer.quantity,
            reference_type="inventory_transfer",
            reference_id=transfer.id,
            remarks=f"Received through {transfer.transfer_number}"
        )

        db.add(movement)

        # 7. Complete transfer

        current_time = datetime.now(timezone.utc)

        transfer.status = "completed"

        transfer.received_at = current_time

        transfer.completed_at = current_time

        # 8. Create audit record

        audit_record = AuditLog(
            employee_id=received_by,
            action="inventory_transfer_received",
            entity_type="inventory_transfer",
            entity_id=transfer.id,
            previous_value="in_transit",
            new_value="completed"
        )

        db.add(audit_record)

        # 9. Commit all operations together

        db.commit()

        db.refresh(transfer)

        return transfer

    except Exception:

        db.rollback()

        raise




# ==========================================
# INVENTORY TRANSFER MONITORING ENGINE
# ==========================================


def get_inventory_transfers(
    db: Session,
    status: str = None,
    transfer_number: str = None,
    product_id: int = None,
    source_warehouse_id: int = None,
    destination_warehouse_id: int = None
):
    """
    Retrieves inventory transfers with optional filters.
    """

    query = db.query(InventoryTransfer)

    if status:
        query = query.filter(
            InventoryTransfer.status == status
        )

    if transfer_number:
        query = query.filter(
            InventoryTransfer.transfer_number.ilike(
                f"%{transfer_number}%"
            )
        )

    if product_id:
        query = query.filter(
            InventoryTransfer.product_id == product_id
        )

    if source_warehouse_id:
        query = query.filter(
            InventoryTransfer.source_warehouse_id == source_warehouse_id
        )

    if destination_warehouse_id:
        query = query.filter(
            InventoryTransfer.destination_warehouse_id == destination_warehouse_id
        )

    return query.order_by(
        InventoryTransfer.created_at.desc()
    ).all()


def get_inventory_transfer_by_number(
    db: Session,
    transfer_number: str
):
    """
    Retrieves one transfer using its unique transfer number.
    """

    return db.query(InventoryTransfer).filter(
        InventoryTransfer.transfer_number == transfer_number
    ).first()


def get_transfers_in_transit(db: Session):
    """
    Retrieves all transfers currently in transit.
    """

    return db.query(InventoryTransfer).filter(
        InventoryTransfer.status == "in_transit"
    ).order_by(
        InventoryTransfer.dispatched_at.asc()
    ).all()

def get_total_inventory_in_transit(db: Session, product_id=None):
    """
    Calculates the total quantity of inventory currently
    in transit across warehouse transfers.

    Optionally filters by product_id.
    """

    query = db.query(
        func.coalesce(
            func.sum(InventoryTransfer.quantity),
            0
        )
    ).filter(
        InventoryTransfer.status == "in_transit"
    )

    if product_id is not None:
        query = query.filter(
            InventoryTransfer.product_id == product_id
        )

    total_quantity = query.scalar()

    return float(total_quantity)



def get_transfer_status_summary(db: Session):
    """
    Calculates the number of transfers in each status
    using a single database aggregation query.
    """

    statuses = [
        "pending_approval",
        "approved",
        "rejected",
        "in_transit",
        "completed"
    ]

    results = db.query(
        InventoryTransfer.status,
        func.count(InventoryTransfer.id)
    ).group_by(
        InventoryTransfer.status
    ).all()

    summary = {
        status: 0
        for status in statuses
    }

    for status, count in results:

        if status in summary:
            summary[status] = count

    summary["total"] = sum(summary.values())

    return summary


def get_unreserved_transferable_surplus(
    db: Session,
    product_id: int,
    warehouse_id: int
):

    # 1. Calculate total transferable surplus

    available_surplus = get_transferable_surplus(
        db,
        product_id,
        warehouse_id
    )

    # 2. Identify active transfer reservations

    active_statuses = [
        "pending_approval",
        "approved"
    ]

    existing_transfers = db.query(
        InventoryTransfer
    ).filter(
        InventoryTransfer.product_id == product_id,
        InventoryTransfer.source_warehouse_id == warehouse_id,
        InventoryTransfer.status.in_(active_statuses)
    ).all()

    # 3. Calculate already reserved quantity

    already_reserved = sum(
        transfer.quantity
        for transfer in existing_transfers
    )

    # 4. Calculate remaining transferable surplus

    remaining_surplus = max(
        0,
        available_surplus - already_reserved
    )

    return remaining_surplus





def create_transfers_from_replenishment_plan(
    db: Session,
    product_id: int,
    destination_warehouse_id: int,
    target_stock: float = None,
    requested_by: int = None,
    remarks: str = None
):

    try:

        # 1. Generate replenishment plan

        plan = generate_replenishment_plan(
            db=db,
            product_id=product_id,
            destination_warehouse_id=destination_warehouse_id,
            target_stock=target_stock
        )

        # 2. Retrieve planned transfers

        planned_transfers = plan["planned_transfers"]

        # 3. Check whether transfers are required

        if not planned_transfers:

            return {
                "plan": plan,
                "created_transfers": [],
                "created_count": 0,
                "status": "NO_TRANSFERS_CREATED"
            }

        # 4. Create transfer requests

        created_transfers = []

        for planned_transfer in planned_transfers:

            transfer = _build_inventory_transfer(
                db=db,
                product_id=product_id,
                source_warehouse_id=planned_transfer[
                    "source_warehouse_id"
                ],
                destination_warehouse_id=destination_warehouse_id,
                quantity=planned_transfer["quantity"],
                requested_by=requested_by,
                remarks=remarks
            )

            created_transfers.append(transfer)

        # 5. Commit all transfer requests together

        db.commit()

        # 6. Refresh created records

        for transfer in created_transfers:
            db.refresh(transfer)

        # 7. Return execution result

        return {
            "plan": plan,
            "created_transfers": created_transfers,
            "created_count": len(created_transfers),
            "status": "TRANSFER_REQUESTS_CREATED"
        }

    except Exception:

        # Roll back every transfer if anything fails

        db.rollback()

        raise







def get_inventory_transfer_history(
    db: Session,
    transfer_id: int
):
    """
    Retrieves the complete audit history of an inventory transfer.

    Returns:
    - Transfer identification
    - Action performed
    - Employee who performed the action
    - Previous status
    - New status
    - Timestamp of the action
    """

    from database.models import AuditLog

    # 1. Validate transfer

    transfer = db.query(InventoryTransfer).filter(
        InventoryTransfer.id == transfer_id
    ).first()

    if not transfer:
        raise ValueError(
            "Inventory transfer not found."
        )

    # 2. Retrieve all audit events

    audit_records = db.query(AuditLog).filter(
        AuditLog.entity_type == "inventory_transfer",
        AuditLog.entity_id == transfer_id
    ).order_by(
        AuditLog.created_at.asc(),
        AuditLog.id.asc()
    ).all()

    # 3. Build history response

    history = []

    for record in audit_records:

        employee_name = None
        employee_role = None

        if record.employee:

            employee_name = record.employee.full_name
            employee_role = record.employee.role

        history.append({

            "audit_id": record.id,

            "transfer_id": transfer.id,

            "transfer_number": transfer.transfer_number,

            "action": record.action,

            "employee_id": record.employee_id,

            "employee_name": employee_name,

            "employee_role": employee_role,

            "previous_value": record.previous_value,

            "new_value": record.new_value,

            "timestamp": record.created_at

        })

    return history
