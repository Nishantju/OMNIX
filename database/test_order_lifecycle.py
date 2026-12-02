from database.connection import SessionLocal

from database.models import (
    Order,
    OrderItem,
    OrderReservation,
    Inventory,
    InventoryMovement,
    Market,
    Product
)

from database.order_operations import (
    create_order,
    add_order_item,
    reserve_entire_order,
    fulfil_entire_order,
    cancel_order
)


def test_order_lifecycle():

    db = SessionLocal()

    test_order_ids = []
    original_inventory = {}

    try:

        print("\n======================================")
        print("OMNIX ORDER LIFECYCLE TEST")
        print("======================================")

        # ----------------------------------
        # 1. GET TEST DATA
        # ----------------------------------

        market = db.query(Market).filter(
            Market.status == "active"
        ).first()

        products = db.query(Product).filter(
            Product.status == "active"
        ).order_by(Product.id).limit(2).all()

        assert market is not None
        assert len(products) == 2

        for product in products:

            inventories = db.query(Inventory).filter(
                Inventory.product_id == product.id
            ).all()

            assert inventories

            for inventory in inventories:

                original_inventory[inventory.id] = (
                    inventory.quantity_available,
                    inventory.quantity_reserved
                )

        print("Test data loaded: PASSED")

        # ----------------------------------
        # 2. CREATE ORDER
        # ----------------------------------

        order = create_order(
            db=db,
            market_id=market.id
        )

        test_order_ids.append(order.id)

        for product in products:

            add_order_item(
                db=db,
                order_id=order.id,
                product_id=product.id,
                quantity=5,
                unit_price=100
            )

        print("Order creation: PASSED")
        print("Order items creation: PASSED")

        # ----------------------------------
        # 3. RESERVE ENTIRE ORDER
        # ----------------------------------

        result = reserve_entire_order(
            db=db,
            order_id=order.id
        )

        db.refresh(order)

        print("\nRESERVATION DEBUG")
        print("Reservation result:", result)
        print("Order status returned:", result["status"])

        db.refresh(order)

        print("Order status in database:", order.status)
        print("\nRESERVATION RECORD DEBUG")

        items = db.query(OrderItem).filter(
            OrderItem.order_id == order.id
        ).all()

        for item in items:

            records = db.query(OrderReservation).filter(
                OrderReservation.order_item_id == item.id
            ).all()

            print(
                "Item:", item.id,
                "| Required:", item.quantity,
                "| Reservations:",
                [
                    (r.quantity, r.status)
                    for r in records
                ]
            )

        assert result["items_reserved"] == 2
        assert order.status == "reserved"

        print("Entire-order reservation: PASSED")
        print("Reserved items:", result["items_reserved"])
        print("Order status:", order.status)

        # ----------------------------------
        # 4. FULFIL ENTIRE ORDER
        # ----------------------------------

        result = fulfil_entire_order(
            db=db,
            order_id=order.id
        )

        db.refresh(order)

        assert result["items_fulfilled"] == 2
        assert order.status == "fulfilled"

        print("Entire-order fulfilment: PASSED")
        print("Fulfilled items:", result["items_fulfilled"])
        print("Order status:", order.status)

        # ----------------------------------
        # 5. PREVENT CANCELLATION AFTER FULFILMENT
        # ----------------------------------

        try:

            cancel_order(
                db=db,
                order_id=order.id,
                cancellation_reason="Lifecycle test"
            )

            raise AssertionError(
                "Cancellation should have been rejected."
            )

        except ValueError as error:

            print("Fulfilled-order cancellation blocked:", error)

        db.refresh(order)

        assert order.status == "fulfilled"

        print("Cancellation protection: PASSED")

        # ----------------------------------
        # 6. CREATE SECOND ORDER
        # ----------------------------------

        cancellation_order = create_order(
            db=db,
            market_id=market.id
        )

        test_order_ids.append(cancellation_order.id)

        add_order_item(
            db=db,
            order_id=cancellation_order.id,
            product_id=products[0].id,
            quantity=5,
            unit_price=100
        )

        # ----------------------------------
        # 7. RESERVE SECOND ORDER
        # ----------------------------------

        reserve_order_item_result = reserve_entire_order(
            db=db,
            order_id=cancellation_order.id
        )

        db.refresh(cancellation_order)

        assert cancellation_order.status == "reserved"

        print("Second-order reservation: PASSED")

        # ----------------------------------
        # 8. CANCEL SECOND ORDER
        # ----------------------------------

        result = cancel_order(
            db=db,
            order_id=cancellation_order.id,
            cancellation_reason="Customer cancellation"
        )

        db.refresh(cancellation_order)

        assert cancellation_order.status == "cancelled"

        assert result["released_quantity"] == 5

        print("Order cancellation: PASSED")
        print("Released quantity:", result["released_quantity"])

        # ----------------------------------
        # 9. VERIFY RESERVATIONS RELEASED
        # ----------------------------------

        active_reservations = db.query(
            OrderReservation
        ).join(
            OrderItem,
            OrderReservation.order_item_id == OrderItem.id
        ).filter(
            OrderItem.order_id == cancellation_order.id,
            OrderReservation.status == "active"
        ).count()

        assert active_reservations == 0

        print("Automatic reservation release: PASSED")

        # ----------------------------------
        # 10. PREVENT DUPLICATE CANCELLATION
        # ----------------------------------

        try:

            cancel_order(
                db=db,
                order_id=cancellation_order.id
            )

            raise AssertionError(
                "Duplicate cancellation should be blocked."
            )

        except ValueError as error:

            print("Duplicate cancellation blocked:", error)

        print("Duplicate cancellation protection: PASSED")

        print("\nALL ORDER LIFECYCLE TESTS PASSED")

    finally:

        # ----------------------------------
        # CLEANUP
        # ----------------------------------

        db.rollback()

        if test_order_ids:

            item_ids = [
                item.id
                for item in db.query(OrderItem).filter(
                    OrderItem.order_id.in_(test_order_ids)
                ).all()
            ]

            if item_ids:

                db.query(OrderReservation).filter(
                    OrderReservation.order_item_id.in_(item_ids)
                ).delete(synchronize_session=False)

                db.query(InventoryMovement).filter(
                    InventoryMovement.reference_type == "order_item",
                    InventoryMovement.reference_id.in_(item_ids)
                ).delete(synchronize_session=False)

                db.query(OrderItem).filter(
                    OrderItem.id.in_(item_ids)
                ).delete(synchronize_session=False)

            db.query(Order).filter(
                Order.id.in_(test_order_ids)
            ).delete(synchronize_session=False)

        # Restore inventory to its original values.

        for inventory_id, values in original_inventory.items():

            inventory = db.query(Inventory).filter(
                Inventory.id == inventory_id
            ).first()

            if inventory:

                inventory.quantity_available = values[0]
                inventory.quantity_reserved = values[1]

        db.commit()
        db.close()

        print("\nTest cleanup completed.")


if __name__ == "__main__":
    test_order_lifecycle()