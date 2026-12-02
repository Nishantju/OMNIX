from database.connection import SessionLocal

from database.operations import (
    get_products,
    get_inventory,
    get_total_available_stock,
    get_low_stock_inventory,
    calculate_replenishment_quantity
)


def run_inventory_test():

    db = SessionLocal()

    try:

        print("\n===================================")
        print("OMNIX INVENTORY INTELLIGENCE TEST")
        print("===================================\n")

        # 1. TOTAL STOCK

        print("TOTAL PRODUCT STOCK")

        for product in get_products(db):

            total_stock = get_total_available_stock(
                db,
                product.id
            )

            print(
                f"{product.name}: {total_stock} units"
            )

        # 2. LOW STOCK DETECTION

        print("\nLOW STOCK ALERTS")

        low_stock_records = get_low_stock_inventory(db)

        if not low_stock_records:

            print("No low-stock alerts.")

        else:

            for item in low_stock_records:

                product = item.product
                warehouse = item.warehouse

                required = calculate_replenishment_quantity(
                    current_stock=item.quantity_available,
                    minimum_stock=product.minimum_stock_level
                )

                print("\n-----------------------------")

                print("Product:", product.name)
                print("Warehouse:", warehouse.name)

                print(
                    "Available Stock:",
                    item.quantity_available
                )

                print(
                    "Minimum Stock:",
                    product.minimum_stock_level
                )

                print(
                    "Suggested Replenishment:",
                    required
                )

        # 3. INVENTORY SUMMARY

        print("\nINVENTORY SUMMARY")

        print(
            "Total Inventory Records:",
            len(get_inventory(db))
        )

        print(
            "Low Stock Records:",
            len(low_stock_records)
        )

        print("\nOMNIX INVENTORY INTELLIGENCE TEST COMPLETED")

    except Exception as error:

        print("INVENTORY TEST FAILED:", error)

        raise

    finally:

        db.close()


if __name__ == "__main__":
    run_inventory_test()