
from database.connection import SessionLocal

from database.models import (
    Order,
    OrderItem,
    OrderReservation,
    InventoryMovement,
    Market,
    Product,
    Inventory,
    Shipment,
    ShipmentItem
)

from database.order_operations import (
    create_order,
    add_order_item,
    get_network_inventory_availability,
    reserve_order_item,
    fulfil_order_item
)

from database.shipment_operations import (
    create_shipments_from_order,
    get_shipment_by_id,
    get_shipment_by_number,
    get_shipments,
    get_shipment_items
)


def test_shipment_operations():

    db = SessionLocal()

    test_orders = []
    test_order_item_ids = []
    test_shipment_ids = []

    original_inventory = {}
    original_product_measurements = None

    print("\n======================================")
    print("OMNIX SHIPMENT OPERATIONS TEST")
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

        # 2. Find two warehouses with available stock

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

        # 3. Save original inventory and product measurements

        inventory_records = db.query(Inventory).filter(
            Inventory.product_id == product.id
        ).all()

        for record in inventory_records:

            original_inventory[record.id] = (
                record.quantity_available,
                record.quantity_reserved,
                record.quantity_damaged
            )

        original_product_measurements = (
            product.unit_weight,
            product.unit_volume
        )

        # Set known test measurements

        product.unit_weight = 2.0
        product.unit_volume = 0.5

        db.commit()

        # 4. Create order requiring stock from two warehouses

        first_stock = available_warehouses[0]["available_to_promise"]

        second_stock = available_warehouses[1]["available_to_promise"]

        required_quantity = first_stock + min(1.0, second_stock)

        order = create_order(
            db=db,
            market_id=market.id,
            remarks="OMNIX shipment integration test"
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

        reservation = reserve_order_item(
            db=db,
            order_item_id=order_item.id
        )

        assert reservation["status"] == "RESERVED"

        print("\nTEST 2: INVENTORY RESERVATION")
        print("Reserved:", reservation["reserved_quantity"])
        print("RESERVATION: PASSED")

        # 6. Fulfil order

        fulfilment = fulfil_order_item(
            db=db,
            order_item_id=order_item.id
        )

        assert fulfilment["status"] == "FULFILLED"

        db.expire_all()

        order = db.query(Order).filter(
            Order.id == order.id
        ).first()

        assert order.status == "fulfilled"

        print("\nTEST 3: ORDER FULFILMENT")
        print("Fulfilled:", fulfilment["fulfilled_quantity"])
        print("Order status:", order.status)
        print("FULFILMENT: PASSED")

        # Save inventory after fulfilment

        db.expire_all()

        inventory_after_fulfilment = {
            record.id: (
                record.quantity_available,
                record.quantity_reserved,
                record.quantity_damaged
            )
            for record in db.query(Inventory).filter(
                Inventory.product_id == product.id
            ).all()
        }

        # 7. Create shipments

        result = create_shipments_from_order(
            db=db,
            order_id=order.id
        )

        test_shipment_ids = [
            item["shipment_id"]
            for item in result["shipments"]
        ]

        print("\nTEST 4: SHIPMENT GENERATION")
        print("Shipments created:", result["shipments_created"])

        assert result["status"] == "SUCCESS"
        assert result["shipments_created"] == 2

        print("SHIPMENT GENERATION: PASSED")

        # 8. Verify warehouse grouping

        shipment_warehouse_ids = {
            item["warehouse_id"]
            for item in result["shipments"]
        }

        assert len(shipment_warehouse_ids) == 2

        print("\nTEST 5: WAREHOUSE GROUPING")

        for shipment in result["shipments"]:

            print(
                shipment["shipment_number"],
                "|",
                shipment["warehouse_name"],
                "|",
                shipment["origin"],
                "->",
                shipment["destination"]
            )

        print("WAREHOUSE GROUPING: PASSED")

        # 9. Verify shipment item quantities

        total_shipped_quantity = 0.0

        for shipment_id in test_shipment_ids:

            shipment_items = get_shipment_items(
                db=db,
                shipment_id=shipment_id
            )

            assert len(shipment_items) >= 1

            total_shipped_quantity += sum(
                item.quantity for item in shipment_items
            )

        assert abs(
            total_shipped_quantity - required_quantity
        ) < 0.000001

        print("\nTEST 6: SHIPMENT ITEM QUANTITIES")
        print("Required quantity:", required_quantity)
        print("Shipped quantity:", total_shipped_quantity)
        print("SHIPMENT QUANTITIES: PASSED")

        # 10. Verify weight and volume

        expected_weight = required_quantity * 2.0
        expected_volume = required_quantity * 0.5

        actual_weight = sum(
            shipment["total_weight"]
            for shipment in result["shipments"]
        )

        actual_volume = sum(
            shipment["total_volume"]
            for shipment in result["shipments"]
        )

        assert abs(actual_weight - expected_weight) < 0.000001
        assert abs(actual_volume - expected_volume) < 0.000001

        print("\nTEST 7: WEIGHT AND VOLUME")
        print("Expected weight:", expected_weight)
        print("Actual weight:", actual_weight)
        print("Expected volume:", expected_volume)
        print("Actual volume:", actual_volume)
        print("WEIGHT AND VOLUME: PASSED")

        # 11. Verify shipment retrieval

        first_shipment_id = test_shipment_ids[0]

        shipment = get_shipment_by_id(
            db=db,
            shipment_id=first_shipment_id
        )

        assert shipment is not None

        shipment_by_number = get_shipment_by_number(
            db=db,
            shipment_number=shipment.shipment_number
        )

        assert shipment_by_number is not None

        order_shipments = get_shipments(
            db=db,
            order_id=order.id
        )

        assert len(order_shipments) == 2

        print("\nTEST 8: SHIPMENT RETRIEVAL")
        print("Shipment ID:", shipment.id)
        print("Shipment number:", shipment.shipment_number)
        print("Order shipments:", len(order_shipments))
        print("SHIPMENT RETRIEVAL: PASSED")

        # 12. Verify inventory was not deducted again

        db.expire_all()

        inventory_after_shipment = {
            record.id: (
                record.quantity_available,
                record.quantity_reserved,
                record.quantity_damaged
            )
            for record in db.query(Inventory).filter(
                Inventory.product_id == product.id
            ).all()
        }

        assert (
            inventory_after_shipment
            == inventory_after_fulfilment
        )

        print("\nTEST 9: INVENTORY PROTECTION")
        print("Shipment creation did not modify inventory.")
        print("INVENTORY PROTECTION: PASSED")

        # 13. Verify duplicate shipment protection

        duplicate_blocked = False

        try:

            create_shipments_from_order(
                db=db,
                order_id=order.id
            )

        except ValueError as error:

            duplicate_blocked = True

            print("Duplicate shipment blocked:", error)

        assert duplicate_blocked

        print("\nTEST 10: DUPLICATE SHIPMENT PROTECTION")
        print("DUPLICATE PROTECTION: PASSED")

        print("\n======================================")
        print("ALL SHIPMENT TESTS PASSED")
        print("======================================")

    finally:

        db.rollback()

        # Remove shipment records

        for shipment_id in test_shipment_ids:

            db.query(ShipmentItem).filter(
                ShipmentItem.shipment_id == shipment_id
            ).delete(synchronize_session=False)

            shipment = db.query(Shipment).filter(
                Shipment.id == shipment_id
            ).first()

            if shipment:
                db.delete(shipment)

        # Remove inventory movements and reservations

        for order_item_id in test_order_item_ids:

            db.query(InventoryMovement).filter(
                InventoryMovement.reference_type == "order_item",
                InventoryMovement.reference_id == order_item_id,
                InventoryMovement.movement_type == "order_dispatch"
            ).delete(synchronize_session=False)

            db.query(OrderReservation).filter(
                OrderReservation.order_item_id == order_item_id
            ).delete(synchronize_session=False)

        # Remove test orders

        for order in test_orders:

            db.query(OrderItem).filter(
                OrderItem.order_id == order.id
            ).delete(synchronize_session=False)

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

        # Restore product measurements

        if original_product_measurements is not None:

            product_record = db.query(Product).filter(
                Product.id == product.id
            ).first()

            if product_record:

                (
                    product_record.unit_weight,
                    product_record.unit_volume
                ) = original_product_measurements

        db.commit()
        db.close()

        print("\nTest cleanup completed.")


if __name__ == "__main__":
    test_shipment_operations()
