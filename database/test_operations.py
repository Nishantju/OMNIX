from database.connection import SessionLocal

from database.operations import (
    create_factory,
    create_warehouse,
    create_market,
    create_product,
    adjust_inventory,
    get_factories,
    get_warehouses,
    get_markets,
    get_products,
    get_inventory
)

from database.models import Inventory


def get_or_create(db, model, lookup, create_function, data):

    record = db.query(model).filter_by(**lookup).first()

    if record:
        return record

    return create_function(db, data)


def run_test():

    db = SessionLocal()

    try:

        print("\n===================================")
        print("OMNIX SUPPLY CHAIN DATABASE TEST")
        print("===================================\n")

        # 1. FACTORY

        factory = get_or_create(
            db,
            __import__(
                "database.models",
                fromlist=["Factory"]
            ).Factory,
            {"factory_code": "FAC001"},
            create_factory,
            {
                "factory_code": "FAC001",
                "name": "OMNIX Manufacturing Plant",
                "city": "Pune",
                "state": "Maharashtra",
                "country": "India",
                "production_capacity": 10000
            }
        )

        print("Factory:", factory.name)

        # 2. WAREHOUSES

        from database.models import Warehouse, Market, Product

        warehouse_data = [
            {
                "warehouse_code": "WH001",
                "name": "Central Warehouse",
                "factory_id": factory.id,
                "city": "Pune",
                "country": "India",
                "storage_capacity": 20000
            },
            {
                "warehouse_code": "WH002",
                "name": "Regional Warehouse",
                "factory_id": factory.id,
                "city": "Mumbai",
                "country": "India",
                "storage_capacity": 15000
            }
        ]

        warehouses = []

        for data in warehouse_data:

            warehouse = get_or_create(
                db,
                Warehouse,
                {"warehouse_code": data["warehouse_code"]},
                create_warehouse,
                data
            )

            warehouses.append(warehouse)

            print("Warehouse:", warehouse.name)

        # 3. MARKETS

        market_data = [
            {
                "market_code": "MKT001",
                "name": "Pune Market",
                "city": "Pune",
                "country": "India"
            },
            {
                "market_code": "MKT002",
                "name": "Mumbai Market",
                "city": "Mumbai",
                "country": "India"
            }
        ]

        for data in market_data:

            market = get_or_create(
                db,
                Market,
                {"market_code": data["market_code"]},
                create_market,
                data
            )

            print("Market:", market.name)

        # 4. PRODUCTS

        product_data = [
            {
                "sku": "PRD001",
                "name": "Product A",
                "category": "Electronics",
                "unit": "units",
                "unit_cost": 500,
                "minimum_stock_level": 350,
                "maximum_stock_level": 1000
            },
            {
                "sku": "PRD002",
                "name": "Product B",
                "category": "Components",
                "unit": "units",
                "unit_cost": 250,
                "minimum_stock_level": 250,
                "maximum_stock_level": 800
            },
            {
                "sku": "PRD003",
                "name": "Product C",
                "category": "Accessories",
                "unit": "units",
                "unit_cost": 100,
                "minimum_stock_level": 400,
                "maximum_stock_level": 1200
            }
        ]

        products = []

        for data in product_data:

            product = get_or_create(
                db,
                Product,
                {"sku": data["sku"]},
                create_product,
                data
            )

            # Update existing product information
            product.minimum_stock_level = data["minimum_stock_level"]
            product.maximum_stock_level = data["maximum_stock_level"]

            db.commit()

            products.append(product)

            print("Product:", product.name)

        # 5. INITIALIZE INVENTORY

        quantities = [
            [500, 300],
            [400, 200],
            [600, 350]
        ]

        for product, stock_values in zip(products, quantities):

            for warehouse, quantity in zip(warehouses, stock_values):

                existing_inventory = db.query(Inventory).filter_by(
                    product_id=product.id,
                    warehouse_id=warehouse.id
                ).first()

                if existing_inventory is None:

                    adjust_inventory(
                        db=db,
                        product_id=product.id,
                        warehouse_id=warehouse.id,
                        quantity_change=quantity,
                        movement_type="initial_stock",
                        remarks="Initial OMNIX test inventory"
                    )

        print("\n===================================")
        print("DATABASE VERIFICATION")
        print("===================================")

        print("Factories:", len(get_factories(db)))
        print("Warehouses:", len(get_warehouses(db)))
        print("Markets:", len(get_markets(db)))
        print("Products:", len(get_products(db)))
        print("Inventory Records:", len(get_inventory(db)))

        print("\nINVENTORY DETAILS")

        for item in get_inventory(db):

            print(
                f"Product ID: {item.product_id} | "
                f"Warehouse ID: {item.warehouse_id} | "
                f"Available: {item.quantity_available}"
            )

        print("\nOMNIX DATABASE TEST COMPLETED SUCCESSFULLY")

    except Exception as error:

        db.rollback()

        print("\nDATABASE TEST FAILED")
        print(error)

        raise

    finally:

        db.close()


if __name__ == "__main__":
    run_test()