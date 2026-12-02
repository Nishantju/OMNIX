from database.connection import SessionLocal

from database.models import (
    Product,
    Warehouse,
    Inventory,
    InventoryTransfer
)

from database.operations import (
    get_products,
    get_warehouses,
    generate_replenishment_plan
)

def run_replenishment_test():

    db = SessionLocal()

    try:

        print("\n======================================")
        print("OMNIX REPLENISHMENT PLANNING ENGINE")
        print("======================================")

        products = get_products(db)
        warehouses = get_warehouses(db)

        for product in products:

            for destination in warehouses:

                plan = generate_replenishment_plan(
                    db=db,
                    product_id=product.id,
                    destination_warehouse_id=destination.id
                )

                print("\n--------------------------------------")
                print("PRODUCT:", plan["product"])
                print("DESTINATION:", plan["destination"])

                print("Current Stock:", plan["current_stock"])
                print("Minimum Stock:", plan["minimum_stock"])
                print("Maximum Stock:", plan["maximum_stock"])
                print("Target Stock:", plan["target_stock"])

                print(
                    "Required Replenishment:",
                    plan["required_quantity"]
                )

                print("\nSUPPLY ALLOCATION")

                if plan["planned_transfers"]:

                    for transfer in plan["planned_transfers"]:

                        print(
                            f"{transfer['source_warehouse']} "
                            f"-> {transfer['destination_warehouse']} "
                            f"| Quantity: {transfer['quantity']}"
                        )

                else:

                    print("No transfers recommended.")

                print(
                    "\nRemaining Requirement:",
                    plan["remaining_requirement"]
                )

                print("Planning Status:", plan["status"])

        print("\n======================================")
        print("REPLENISHMENT TEST COMPLETED")
        print("======================================")

    except Exception as error:

        print("\nREPLENISHMENT TEST FAILED")
        print(error)

        raise

    finally:

        db.close()


def test_replenishment_scenarios():

    db = SessionLocal()

    try:

        print("\n======================================")
        print("REPLENISHMENT SCENARIO TESTS")
        print("======================================")

        # 1. Retrieve Product A

        product = db.query(Product).filter(
            Product.name == "Product A"
        ).first()

        if product is None:
            raise ValueError("Product A not found.")

        # 2. Retrieve warehouses

        source = db.query(Warehouse).filter(
            Warehouse.name == "Central Warehouse"
        ).first()

        destination = db.query(Warehouse).filter(
            Warehouse.name == "Regional Warehouse"
        ).first()

        if source is None or destination is None:
            raise ValueError("Required warehouses not found.")

        # 3. Retrieve inventory records

        source_inventory = db.query(Inventory).filter(
            Inventory.product_id == product.id,
            Inventory.warehouse_id == source.id
        ).first()

        destination_inventory = db.query(Inventory).filter(
            Inventory.product_id == product.id,
            Inventory.warehouse_id == destination.id
        ).first()

        if source_inventory is None or destination_inventory is None:
            raise ValueError("Required inventory records not found.")

        # 4. Determine existing reservations

        existing_reserved = db.query(
            InventoryTransfer
        ).filter(
            InventoryTransfer.product_id == product.id,
            InventoryTransfer.source_warehouse_id == source.id,
            InventoryTransfer.status.in_([
                "pending_approval",
                "approved"
            ])
        ).all()

        reserved_quantity = sum(
            transfer.quantity
            for transfer in existing_reserved
        )

        minimum_stock = product.minimum_stock_level or 0

        maximum_stock = product.maximum_stock_level

        if maximum_stock is not None and maximum_stock < minimum_stock + 350:
            raise ValueError(
                "Product maximum stock is insufficient for this test."
            )

        # 5. Set controlled temporary inventory

        destination_inventory.quantity_available = (
            minimum_stock - 50
        )

        source_inventory.quantity_available = (
            minimum_stock + reserved_quantity + 150
        )

        db.flush()

        # ======================================
        # TEST 1: FULLY FULFILLABLE
        # ======================================

        print("\nTEST 1: FULLY FULFILLABLE")

        full_plan = generate_replenishment_plan(
            db=db,
            product_id=product.id,
            destination_warehouse_id=destination.id,
            target_stock=minimum_stock + 50
        )

        print("Required:", full_plan["required_quantity"])
        print("Remaining:", full_plan["remaining_requirement"])
        print("Status:", full_plan["status"])

        assert full_plan["status"] == "FULLY_FULFILLABLE"

        assert full_plan["remaining_requirement"] == 0

        print("FULLY FULFILLABLE: PASSED")

        # ======================================
        # TEST 2: PARTIALLY FULFILLABLE
        # ======================================

        print("\nTEST 2: PARTIALLY FULFILLABLE")

        partial_plan = generate_replenishment_plan(
            db=db,
            product_id=product.id,
            destination_warehouse_id=destination.id,
            target_stock=minimum_stock + 350
        )

        print("Required:", partial_plan["required_quantity"])
        print("Remaining:", partial_plan["remaining_requirement"])
        print("Status:", partial_plan["status"])

        assert partial_plan["status"] == "PARTIALLY_FULFILLABLE"

        assert partial_plan["remaining_requirement"] > 0

        assert len(partial_plan["planned_transfers"]) > 0

        print("PARTIALLY FULFILLABLE: PASSED")

        # ======================================
        # TEST 3: NO SUPPLY AVAILABLE
        # ======================================

        print("\nTEST 3: NO SUPPLY AVAILABLE")

        source_inventory.quantity_available = (
            minimum_stock + reserved_quantity
        )

        db.flush()

        no_supply_plan = generate_replenishment_plan(
            db=db,
            product_id=product.id,
            destination_warehouse_id=destination.id,
            target_stock=minimum_stock + 350
        )

        print("Required:", no_supply_plan["required_quantity"])
        print("Remaining:", no_supply_plan["remaining_requirement"])
        print("Status:", no_supply_plan["status"])

        assert no_supply_plan["status"] == "NO_SUPPLY_AVAILABLE"

        assert len(no_supply_plan["planned_transfers"]) == 0

        assert no_supply_plan["remaining_requirement"] > 0

        print("NO SUPPLY AVAILABLE: PASSED")

        print("\n======================================")
        print("ALL REPLENISHMENT SCENARIOS PASSED")
        print("======================================")

    finally:

        # Restore all temporary database changes

        db.rollback()

        db.close()



if __name__ == "__main__":

    run_replenishment_test()

    test_replenishment_scenarios()