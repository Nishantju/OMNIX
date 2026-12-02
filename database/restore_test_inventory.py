from database.connection import get_db

from database.models import (
    Product,
    Warehouse,
    Inventory,
    InventoryTransfer
)


def restore_test_inventory():

    db_generator = get_db()
    db = next(db_generator)

    try:

        # 1. Find Product A

        product = db.query(Product).filter(
            Product.sku == "PRD001"
        ).first()

        if not product:
            raise ValueError("Product PRD001 not found.")

        # 2. Find Central Warehouse

        warehouse = db.query(Warehouse).filter(
            Warehouse.warehouse_code == "WH001"
        ).first()

        if not warehouse:
            raise ValueError("Warehouse WH001 not found.")

        # 3. Find inventory record

        inventory = db.query(Inventory).filter(
            Inventory.product_id == product.id,
            Inventory.warehouse_id == warehouse.id
        ).first()

        if not inventory:
            raise ValueError("Inventory record not found.")

        # 4. Check for active transfers

        active_transfers = db.query(InventoryTransfer).filter(
            InventoryTransfer.product_id == product.id,
            InventoryTransfer.source_warehouse_id == warehouse.id,
            InventoryTransfer.status.in_([
                "pending_approval",
                "approved",
                "in_transit"
            ])
        ).count()

        if active_transfers > 0:
            raise RuntimeError(
                "Active transfers exist. Inventory correction stopped."
            )

        # 5. Verify expected current quantity

        print("PRODUCT:", product.name)
        print("WAREHOUSE:", warehouse.name)
        print("CURRENT STOCK:", inventory.quantity_available)

        if inventory.quantity_available != 490:
            raise RuntimeError(
                "Unexpected stock quantity. "
                "Expected 490. Correction stopped."
            )

        # 6. Restore original test quantity

        inventory.quantity_available = 500

        db.commit()

        print("\nINVENTORY CORRECTION SUCCESSFUL")
        print("RESTORED STOCK:", inventory.quantity_available)

    except Exception:

        db.rollback()
        raise

    finally:

        db.close()
        db_generator.close()


if __name__ == "__main__":
    restore_test_inventory()