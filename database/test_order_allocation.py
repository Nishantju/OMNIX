from database.connection import SessionLocal

from database.models import (
    Order,
    OrderItem,
    Product,
    Market,
    Inventory
)

from database.order_operations import (
    create_order,
    add_order_item,
    generate_order_item_allocation_plan
)


def test_order_allocation():

    db = SessionLocal()

    test_orders = []

    print("\n======================================")
    print("OMNIX ORDER ALLOCATION TEST")
    print("======================================")

    try:

        market = db.query(Market).filter(
            Market.status == "active"
        ).first()

        product = db.query(Product).filter(
            Product.status == "active"
        ).first()

        if not market or not product:
            raise ValueError("Active market or product not found.")

        inventory_records = db.query(Inventory).filter(
            Inventory.product_id == product.id
        ).all()

        original_quantities = {
            record.id: (
                record.quantity_available,
                record.quantity_reserved,
                record.quantity_damaged
            )
            for record in inventory_records
        }

        total_available = sum(
            max(
                0,
                (record.quantity_available or 0)
                - (record.quantity_reserved or 0)
                - (record.quantity_damaged or 0)
            )
            for record in inventory_records
        )

        if total_available <= 0:
            raise ValueError("No inventory available for testing.")

        test_order = create_order(
            db=db,
            market_id=market.id,
            remarks="Full allocation test"
        )

        test_orders.append(test_order)

        # ==================================
        # TEST 1: FULL ALLOCATION
        # ==================================

        print("\nTEST 1: FULL ALLOCATION")

        full_item = add_order_item(
            db=db,
            order_id=test_order.id,
            product_id=product.id,
            quantity=total_available,
            unit_price=50
        )

        full_plan = generate_order_item_allocation_plan(
            db=db,
            order_item_id=full_item.id
        )

        print("Required:", full_plan["required_quantity"])
        print("Allocated:", full_plan["allocated_quantity"])
        print("Remaining:", full_plan["remaining_quantity"])
        print("Status:", full_plan["status"])

        assert full_plan["status"] == "FULLY_FULFILLABLE"
        assert abs(full_plan["remaining_quantity"]) < 0.000001

        print("FULL ALLOCATION: PASSED")


        partial_order = create_order(
            db=db,
            market_id=market.id,
            remarks="Partial allocation test"
        )

        test_orders.append(partial_order)

        # ==================================
        # TEST 2: PARTIAL ALLOCATION
        # ==================================

        print("\nTEST 2: PARTIAL ALLOCATION")

        partial_item = add_order_item(
            db=db,
            order_id=partial_order.id,
            product_id=product.id,
            quantity=total_available + 100,
            unit_price=50
        )

        partial_plan = generate_order_item_allocation_plan(
            db=db,
            order_item_id=partial_item.id
        )

        print("Required:", partial_plan["required_quantity"])
        print("Allocated:", partial_plan["allocated_quantity"])
        print("Remaining:", partial_plan["remaining_quantity"])
        print("Status:", partial_plan["status"])

        assert partial_plan["status"] == "PARTIALLY_FULFILLABLE"
        assert partial_plan["remaining_quantity"] > 0

        print("PARTIAL ALLOCATION: PASSED")


        no_stock_order = create_order(
            db=db,
            market_id=market.id,
            remarks="No stock allocation test"
        )

        test_orders.append(no_stock_order)

        # ==================================
        # TEST 3: NO STOCK AVAILABLE
        # ==================================

        print("\nTEST 3: NO STOCK AVAILABLE")

        no_stock_item = add_order_item(
            db=db,
            order_id=no_stock_order.id,
            product_id=product.id,
            quantity=total_available + 1000,
            unit_price=50
        )

        # Temporarily simulate zero available stock
        # without changing actual inventory.

        availability_function = generate_order_item_allocation_plan

        from database.order_operations import (
            get_network_inventory_availability
        )

        original_network_function = get_network_inventory_availability

        try:

            import database.order_operations as order_module

            order_module.get_network_inventory_availability = (
                lambda db, product_id: {
                    "product_id": product_id,
                    "product_name": product.name,
                    "warehouses": []
                }
            )

            no_stock_plan = availability_function(
                db=db,
                order_item_id=no_stock_item.id
            )

        finally:

            order_module.get_network_inventory_availability = (
                original_network_function
            )

        print("Required:", no_stock_plan["required_quantity"])
        print("Allocated:", no_stock_plan["allocated_quantity"])
        print("Remaining:", no_stock_plan["remaining_quantity"])
        print("Status:", no_stock_plan["status"])

        assert no_stock_plan["status"] == "NO_STOCK_AVAILABLE"
        assert no_stock_plan["allocated_quantity"] == 0

        print("NO STOCK SCENARIO: PASSED")

        # ==================================
        # TEST 4: INVENTORY PROTECTION
        # ==================================

        print("\nTEST 4: INVENTORY PROTECTION")

        db.expire_all()

        for inventory_id, original_values in original_quantities.items():

            record = db.query(Inventory).filter(
                Inventory.id == inventory_id
            ).first()

            current_values = (
                record.quantity_available,
                record.quantity_reserved,
                record.quantity_damaged
            )

            assert current_values == original_values

        print("Inventory unchanged: PASSED")

        print("\n======================================")
        print("ALL ORDER ALLOCATION TESTS PASSED")
        print("======================================")

    finally:

        for order in test_orders:

            db.query(OrderItem).filter(
                OrderItem.order_id == order.id
            ).delete(synchronize_session=False)

            db.delete(order)

        db.commit()
        db.close()


if __name__ == "__main__":

    test_order_allocation()