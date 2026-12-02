from database.connection import SessionLocal

from database.models import (
    Order,
    OrderItem,
    OrderReservation,
    InventoryMovement,
    Market,
    Product,
    Inventory
)

from database.order_operations import (
    create_order,
    add_order_item,
    get_network_inventory_availability,
    reserve_order_item,
    fulfil_order_item
)


def test_order_fulfilment():

    db = SessionLocal()

    test_orders = []
    original_inventory = {}
    test_order_item_ids = []

    print("\n======================================")
    print("OMNIX ORDER FULFILMENT TEST")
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

        # 2. Find warehouses with available stock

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

        # 4. Create test order

        first_stock = available_warehouses[0]["available_to_promise"]

        second_stock = available_warehouses[1]["available_to_promise"]

        required_quantity = first_stock + min(1.0, second_stock)

        order = create_order(
            db=db,
            market_id=market.id,
            remarks="OMNIX order fulfilment integration test"
        )

        test_orders.append(order)

        order_item = add_order_item(
            db=db,
            order_id=order.id,
            product_id=product.id,
            quantity=required_quantity,
            unit_price=10.0
        )

        test_order_item_ids.append(order_item.id)

        print("\nTEST 1: ORDER CREATION")
        print("Order:", order.order_number)
        print("Required quantity:", required_quantity)
        print("ORDER CREATION: PASSED")

        # 5. Reserve inventory

        reservation_result = reserve_order_item(
            db=db,
            order_item_id=order_item.id
        )

        assert reservation_result["status"] == "RESERVED"

        print("\nTEST 2: INVENTORY RESERVATION")
        print("Reserved:", reservation_result["reserved_quantity"])
        print("RESERVATION: PASSED")

        # 6. Fulfil order item

        fulfilment_result = fulfil_order_item(
            db=db,
            order_item_id=order_item.id
        )

        print("\nTEST 3: ORDER FULFILMENT")
        print("Required:", fulfilment_result["required_quantity"])
        print("Fulfilled:", fulfilment_result["fulfilled_quantity"])
        print("Status:", fulfilment_result["status"])

        assert fulfilment_result["status"] == "FULFILLED"

        assert abs(
            fulfilment_result["fulfilled_quantity"] - required_quantity
        ) < 0.000001

        assert len(fulfilment_result["fulfilment_records"]) >= 2

        print("ORDER FULFILMENT: PASSED")

        # 7. Verify physical and reserved inventory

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
            physical_before - physical_after - required_quantity
        ) < 0.000001

        assert abs(
            reserved_after - reserved_before
        ) < 0.000001

        print("\nTEST 4: INVENTORY DEDUCTION")
        print("Physical before:", physical_before)
        print("Physical after:", physical_after)
        print("Reserved before:", reserved_before)
        print("Reserved after:", reserved_after)
        print("INVENTORY DEDUCTION: PASSED")

        # 8. Verify reservation lifecycle

        reservations = db.query(OrderReservation).filter(
            OrderReservation.order_item_id == order_item.id
        ).all()

        assert len(reservations) >= 2

        for reservation in reservations:

            assert reservation.status == "fulfilled"
            assert reservation.fulfilled_at is not None

        print("\nTEST 5: RESERVATION FULFILMENT HISTORY")
        print("Fulfilled reservation records:", len(reservations))
        print("RESERVATION HISTORY: PASSED")

        # 9. Verify inventory movement history

        movements = db.query(InventoryMovement).filter(
            InventoryMovement.reference_type == "order_item",
            InventoryMovement.reference_id == order_item.id,
            InventoryMovement.movement_type == "order_dispatch"
        ).all()

        assert len(movements) >= 2

        movement_quantity = sum(
            movement.quantity for movement in movements
        )

        assert abs(
            movement_quantity - required_quantity
        ) < 0.000001

        print("\nTEST 6: INVENTORY MOVEMENT HISTORY")
        print("Movement records:", len(movements))
        print("Movement quantity:", movement_quantity)
        print("MOVEMENT HISTORY: PASSED")

        # 10. Verify duplicate fulfilment is rejected

        print("\nTEST 7: DUPLICATE FULFILMENT PROTECTION")

        duplicate_blocked = False

        try:

            fulfil_order_item(
                db=db,
                order_item_id=order_item.id
            )

        except ValueError as error:

            duplicate_blocked = True

            print("Duplicate fulfilment blocked:", error)

        assert duplicate_blocked

        print("DUPLICATE FULFILMENT PROTECTION: PASSED")

        print("\n======================================")
        print("ALL ORDER FULFILMENT TESTS PASSED")
        print("======================================")

    finally:

        # 11. Remove test movements and reservations

        for order_item_id in test_order_item_ids:

            db.query(InventoryMovement).filter(
                InventoryMovement.reference_type == "order_item",
                InventoryMovement.reference_id == order_item_id,
                InventoryMovement.movement_type == "order_dispatch"
            ).delete(synchronize_session=False)

            db.query(OrderReservation).filter(
                OrderReservation.order_item_id == order_item_id
            ).delete(synchronize_session=False)

        # 12. Remove test orders

        for order in test_orders:

            db.query(OrderItem).filter(
                OrderItem.order_id == order.id
            ).delete(synchronize_session=False)

            db.delete(order)

        # 13. Restore original inventory values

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
    test_order_fulfilment()