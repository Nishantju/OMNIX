from database.connection import SessionLocal

from database.operations import (
    get_products,
    get_warehouses,
    get_transferable_surplus,
    find_supplying_warehouses
)


def run_network_inventory_test():

    db = SessionLocal()

    try:

        print("\n======================================")
        print("OMNIX NETWORK INVENTORY INTELLIGENCE")
        print("======================================")

        products = get_products(db)
        warehouses = get_warehouses(db)

        for product in products:

            print(f"\nPRODUCT: {product.name}")

            for destination in warehouses:

                suppliers = find_supplying_warehouses(
                    db,
                    product.id,
                    destination.id
                )

                print(
                    f"\nDestination: {destination.name}"
                )

                if not suppliers:

                    print("No supplying warehouse available.")

                    continue

                print("Potential Supplying Warehouses:")

                for supplier in suppliers:

                    print(
                        f"  Warehouse: {supplier['warehouse_name']} | "
                        f"Transferable Surplus: "
                        f"{supplier['transferable_surplus']}"
                    )

        print("\n======================================")
        print("NETWORK INVENTORY TEST COMPLETED")
        print("======================================")

    except Exception as error:

        print("\nNETWORK INVENTORY TEST FAILED")
        print(error)

        raise

    finally:

        db.close()


if __name__ == "__main__":
    run_network_inventory_test()