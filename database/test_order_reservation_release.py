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
    reserve_order_item,
    release_order_item_reservation
)


def test_order_reservation_release():

    db = SessionLocal()

    test_orders = []
    original_inventory = {}

    print("\n======================================")
    print("OMNIX RESERVATION RELEASE TEST")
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

        # 2. Identify warehouses with available stock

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

        physical_before = sum(
            record.quantity_available or 0
            for record in inventory_records
        )

        reserved_before = sum(
            record.quantity_reserved or 0
            for record in inventory_records
        )

        # 4. Create a test order

        first_stock = available_warehouses[0]["available_to_promise"]

        second_stock = available_warehouses[1]["available_to_promise"]

        required_quantity = first_stock + min(1.0, second_stock)

        order = create_order(
            db=db,
            market_id=market.id,
            remarks="OMNIX reservation release test"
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
        print("Required quantity:", required_quantity)
        print("ORDER CREATION: PASSED")

        # 5. Reserve inventory

        reservation_result = reserve_order_item(
            db=db,
            order_item_id=order_item.id
        )

        assert reservation_result["status"] == "RESERVED"

        print("\nTEST 2: RESERVATION CREATION")
        print("Reserved:", reservation_result["reserved_quantity"])
        print("RESERVATION CREATION: PASSED")

        # 6. Capture inventory after reservation

        db.expire_all()

        inventory_after_reservation = db.query(Inventory).filter(
            Inventory.product_id == product.id
        ).all()

        reserved_after = sum(
            record.quantity_reserved or 0
            for record in inventory_after_reservation
        )

        physical_after_reservation = sum(
            record.quantity_available or 0
            for record in inventory_after_reservation
        )

        # 7. Release reservation

        release_result = release_order_item_reservation(
            db=db,
            order_item_id=order_item.id
        )

        print("\nTEST 3: RESERVATION RELEASE")

        print("Released quantity:", release_result["released_quantity"])

        print(
            "Released records:",
            release_result["released_reservation_count"]
        )

        assert release_result["status"] == "RELEASED"

        assert abs(
            release_result["released_quantity"] - required_quantity
        ) < 0.000001

        print("RESERVATION RELEASE: PASSED")

        # 8. Verify inventory restoration

        db.expire_all()

        inventory_after_release = db.query(Inventory).filter(
            Inventory.product_id == product.id
        ).all()

        physical_after_release = sum(
            record.quantity_available or 0
            for record in inventory_after_release
        )

        reserved_after_release = sum(
            record.quantity_reserved or 0
            for record in inventory_after_release
        )

        assert abs(
            physical_after_release - physical_before
        ) < 0.000001

        assert abs(
            reserved_after_release - reserved_before
        ) < 0.000001

        print("\nTEST 4: INVENTORY RESTORATION")
        print("Physical stock before:", physical_before)
        print("Physical stock after:", physical_after_release)
        print("Reserved stock before:", reserved_before)
        print("Reserved stock after:", reserved_after_release)

        print("INVENTORY RESTORATION: PASSED")

        # 9. Verify reservation lifecycle

        reservation_records = db.query(OrderReservation).filter(
            OrderReservation.order_item_id == order_item.id
        ).all()

        assert len(reservation_records) >= 2

        for reservation in reservation_records:

            assert reservation.status == "released"
            assert reservation.released_at is not None

        print("\nTEST 5: RESERVATION HISTORY")

        print("Reservation records:", len(reservation_records))
        print("All reservations marked released.")
        print("RESERVATION HISTORY: PASSED")

        # 10. Prevent duplicate release

        print("\nTEST 6: DUPLICATE RELEASE PROTECTION")

        duplicate_blocked = False

        try:

            release_order_item_reservation(
                db=db,
                order_item_id=order_item.id
            )

        except ValueError as error:

            duplicate_blocked = True

            print("Duplicate release blocked:", error)

        assert duplicate_blocked

        print("DUPLICATE RELEASE PROTECTION: PASSED")

        print("\n======================================")
        print("ALL RESERVATION RELEASE TESTS PASSED")
        print("======================================")

    finally:

        # 11. Clean up test records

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

        # Restore original inventory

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
    test_order_reservation_release()