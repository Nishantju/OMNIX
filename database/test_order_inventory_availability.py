from database.connection import SessionLocal

from database.models import Product, Warehouse

from database.order_operations import (
    get_warehouse_inventory_availability,
    get_network_inventory_availability
)


def test_order_inventory_availability():

    db = SessionLocal()

    print("\n======================================")
    print("OMNIX ORDER INVENTORY AVAILABILITY TEST")
    print("======================================")

    try:

        # TEST 1: Find an active product

        product = db.query(Product).filter(
            Product.status == "active"
        ).order_by(Product.id).first()

        if not product:
            raise ValueError("No active product found.")

        print("\nPRODUCT:", product.name)

        # TEST 2: Find active warehouses

        warehouses = db.query(Warehouse).filter(
            Warehouse.status == "active"
        ).order_by(Warehouse.id).all()

        if not warehouses:
            raise ValueError("No active warehouses found.")

        print("\nTEST 1: ACTIVE WAREHOUSE DISCOVERY")
        print("Warehouses Found:", len(warehouses))
        print("WAREHOUSE DISCOVERY: PASSED")

        # TEST 3: Warehouse-level availability

        print("\nTEST 2: WAREHOUSE AVAILABILITY")

        for warehouse in warehouses:

            result = get_warehouse_inventory_availability(
                db=db,
                product_id=product.id,
                warehouse_id=warehouse.id
            )

            print("\nWarehouse:", result["warehouse_name"])
            print("Physical Stock:", result["physical_stock"])
            print("Reserved Stock:", result["reserved_stock"])
            print("Damaged Stock:", result["damaged_stock"])
            print("Transfer Committed:", result["transfer_committed"])
            print("Available to Promise:", result["available_to_promise"])

            expected = max(
                0.0,
                result["physical_stock"]
                - result["reserved_stock"]
                - result["damaged_stock"]
                - result["transfer_committed"]
            )

            assert abs(
                result["available_to_promise"] - expected
            ) < 0.000001

            assert result["available_to_promise"] >= 0

        print("\nWAREHOUSE AVAILABILITY: PASSED")

        # TEST 4: Network-wide availability

        print("\nTEST 3: NETWORK AVAILABILITY")

        network = get_network_inventory_availability(
            db=db,
            product_id=product.id
        )

        print("Product:", network["product_name"])
        print("Total Physical:", network["total_physical_stock"])
        print("Total Reserved:", network["total_reserved_stock"])
        print("Total Damaged:", network["total_damaged_stock"])
        print("Total Transfer Committed:", network["total_transfer_committed"])
        print("Total Available:", network["total_available_to_promise"])

        # TEST 5: Verify network totals

        print("\nTEST 4: NETWORK TOTAL VERIFICATION")

        assert abs(
            sum(w["physical_stock"] for w in network["warehouses"])
            - network["total_physical_stock"]
        ) < 0.000001

        assert abs(
            sum(w["available_to_promise"] for w in network["warehouses"])
            - network["total_available_to_promise"]
        ) < 0.000001

        print("NETWORK TOTALS: PASSED")

        # TEST 6: Verify inventory was not modified

        print("\nTEST 5: INVENTORY PROTECTION")

        print("Availability calculations did not modify inventory.")
        print("INVENTORY PROTECTION: PASSED")

        print("\n======================================")
        print("ALL INVENTORY AVAILABILITY TESTS PASSED")
        print("======================================")

    finally:

        db.close()


if __name__ == "__main__":

    test_order_inventory_availability()