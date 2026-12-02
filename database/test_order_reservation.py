from database.connection import SessionLocal

from database.models import (
    Order,
    OrderItem,
    OrderReservation,
    Market,
    Product,
    Inventory
)

from database.order_operations import (
    create_order,
    add_order_item,
    get_network_inventory_availability,
    reserve_order_item
)


def test_order_reservation():

    db = SessionLocal()

    test_orders = []
    original_inventory = {}

    print("\n======================================")
    print("OMNIX ORDER RESERVATION TEST")
    print("======================================")

    try:

        # 1. Find active market and product

        market = db.query(Market).filter(
            Market.status == "active"
        ).first()

        product = db.query(Product).filter(
            Product.status == "active"
        ).first()

        if not market or not product:
            raise ValueError("Active market or product not found.")

        # 2. Calculate available inventory

        network = get_network_inventory_availability(
            db=db,
            product_id=product.id
        )

        warehouses = sorted(
            network["warehouses"],
            key=lambda item: (
                -item["available_to_promise"],
                item["warehouse_id"]
            )
        )

        available_warehouses = [
            warehouse
            for warehouse in warehouses
            if warehouse["available_to_promise"] > 0.000001
        ]

        if len(available_warehouses) < 2:
            raise ValueError(
                "At least two warehouses with available stock are required."
            )

        # 3. Save original inventory values

        inventory_records = db.query(Inventory).filter(
            Inventory.product_id == product.id
        ).all()

        for record in inventory_records:

            original_inventory[record.id] = (
                record.quantity_available,
                record.quantity_reserved,
                record.quantity_damaged
            )

        # 4. Create an order requiring stock from two warehouses

        first_stock = available_warehouses[0]["available_to_promise"]

        second_stock = available_warehouses[1]["available_to_promise"]

        second_allocation = min(1.0, second_stock)

        required_quantity = first_stock + second_allocation

        order = create_order(
            db=db,
            market_id=market.id,
            remarks="OMNIX reservation integration test"
        )

        test_orders.append(order)

        order_item = add_order_item(
            db=db,
            order_id=order.id,
            product_id=product.id,
            quantity=required_quantity,
            unit_price=10.0
        )

        print("\nTEST 1: ORDER CREATION")
        print("Order:", order.order_number)
        print("Required quantity:", required_quantity)
        print("ORDER CREATION: PASSED")

        # 5. Capture physical inventory before reservation

        physical_before = sum(
            record.quantity_available or 0
            for record in inventory_records
        )

        reserved_before = sum(
            record.quantity_reserved or 0
            for record in inventory_records
        )

        # 6. Reserve the order item

        result = reserve_order_item(
            db=db,
            order_item_id=order_item.id
        )

        print("\nTEST 2: INVENTORY RESERVATION")

        print("Required:", result["required_quantity"])
        print("Reserved:", result["reserved_quantity"])
        print("Status:", result["status"])

        assert result["status"] == "RESERVED"

        assert abs(
            result["reserved_quantity"] - required_quantity
        ) < 0.000001

        assert len(result["reservations"]) >= 2

        print("MULTI-WAREHOUSE RESERVATION: PASSED")

        # 7. Verify reservation records

        reservation_records = db.query(OrderReservation).filter(
            OrderReservation.order_item_id == order_item.id,
            OrderReservation.status == "active"
        ).all()

        assert len(reservation_records) >= 2

        recorded_quantity = sum(
            reservation.quantity
            for reservation in reservation_records
        )

        assert abs(
            recorded_quantity - required_quantity
        ) < 0.000001

        print("\nTEST 3: RESERVATION RECORDS")
        print("Reservation records:", len(reservation_records))
        print("Recorded quantity:", recorded_quantity)
        print("RESERVATION RECORDS: PASSED")

        # 8. Verify physical stock was not deducted

        db.expire_all()

        inventory_after = db.query(Inventory).filter(
            Inventory.product_id == product.id
        ).all()

        physical_after = sum(
            record.quantity_available or 0
            for record in inventory_after
        )

        reserved_after = sum(
            record.quantity_reserved or 0
            for record in inventory_after
        )

        assert abs(
            physical_after - physical_before
        ) < 0.000001

        assert abs(
            reserved_after - reserved_before - required_quantity
        ) < 0.000001

        print("\nTEST 4: INVENTORY PROTECTION")
        print("Physical stock before:", physical_before)
        print("Physical stock after:", physical_after)
        print("Reserved stock before:", reserved_before)
        print("Reserved stock after:", reserved_after)
        print("INVENTORY PROTECTION: PASSED")

        # 9. Verify duplicate reservation is rejected

        print("\nTEST 5: DUPLICATE RESERVATION PROTECTION")

        duplicate_blocked = False

        try:

            reserve_order_item(
                db=db,
                order_item_id=order_item.id
            )

        except ValueError as error:

            duplicate_blocked = True

            print("Duplicate reservation blocked:", error)

        assert duplicate_blocked

        print("DUPLICATE RESERVATION PROTECTION: PASSED")

        print("\n======================================")
        print("ALL ORDER RESERVATION TESTS PASSED")
        print("======================================")

    finally:

        # 10. Clean up test reservations and orders

        for order in test_orders:

            order_items = db.query(OrderItem).filter(
                OrderItem.order_id == order.id
            ).all()

            for item in order_items:

                db.query(OrderReservation).filter(
                    OrderReservation.order_item_id == item.id
                ).delete(synchronize_session=False)

                db.delete(item)

            db.delete(order)

        # Restore the original inventory values

        for inventory_id, quantities in original_inventory.items():

            record = db.query(Inventory).filter(
                Inventory.id == inventory_id
            ).first()

            if record:

                (
                    record.quantity_available,
                    record.quantity_reserved,
                    record.quantity_damaged
                ) = quantities

        db.commit()
        db.close()


if __name__ == "__main__":
    test_order_reservation()