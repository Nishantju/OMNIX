
from database.connection import SessionLocal

from database.models import (
    Order,
    OrderItem,
    Product,
    Market
)

from database.order_operations import (
    create_order,
    add_order_item,
    calculate_order_total
)


def test_order_operations():

    db = SessionLocal()

    test_order = None

    print("\n======================================")
    print("OMNIX CUSTOMER ORDER MANAGEMENT TEST")
    print("======================================")

    try:

        # 1. Retrieve test market

        market = db.query(Market).filter(
            Market.status == "active"
        ).first()

        if not market:
            raise ValueError("No active market found.")

        # 2. Retrieve test products

        products = db.query(Product).filter(
            Product.status == "active"
        ).order_by(Product.id).limit(2).all()

        if len(products) < 2:
            raise ValueError("At least two active products required.")

        print("\nTEST 1: ORDER CREATION")

        test_order = create_order(
            db=db,
            market_id=market.id,
            remarks="OMNIX automated order test"
        )

        print("Order Number:", test_order.order_number)
        print("Order Status:", test_order.status)

        assert test_order.status == "pending"
        assert test_order.total_amount == 0

        print("ORDER CREATION: PASSED")

        # 3. Add first product

        print("\nTEST 2: ADD FIRST ORDER ITEM")

        first_item = add_order_item(
            db=db,
            order_id=test_order.id,
            product_id=products[0].id,
            quantity=100,
            unit_price=50
        )

        print("Product:", products[0].name)
        print("Quantity:", first_item.quantity)
        print("Total:", first_item.total_price)

        assert first_item.total_price == 5000

        print("FIRST ORDER ITEM: PASSED")

        # 4. Add second product

        print("\nTEST 3: ADD SECOND ORDER ITEM")

        second_item = add_order_item(
            db=db,
            order_id=test_order.id,
            product_id=products[1].id,
            quantity=50,
            unit_price=80
        )

        print("Product:", products[1].name)
        print("Quantity:", second_item.quantity)
        print("Total:", second_item.total_price)

        assert second_item.total_price == 4000

        print("SECOND ORDER ITEM: PASSED")

        # 5. Verify order total

        print("\nTEST 4: ORDER TOTAL CALCULATION")

        calculated_total = calculate_order_total(
            db,
            test_order.id
        )

        db.refresh(test_order)

        print("Calculated Total:", calculated_total)
        print("Stored Order Total:", test_order.total_amount)

        assert calculated_total == 9000
        assert test_order.total_amount == 9000

        print("ORDER TOTAL: PASSED")

        # 6. Verify database item count

        print("\nTEST 5: ORDER ITEM DATABASE VERIFICATION")

        item_count = db.query(OrderItem).filter(
            OrderItem.order_id == test_order.id
        ).count()

        print("Order Items:", item_count)

        assert item_count == 2

        print("DATABASE VERIFICATION: PASSED")

        print("\n======================================")
        print("ALL ORDER TESTS PASSED")
        print("======================================")

    finally:

        # Remove test records

        if test_order is not None:

            db.query(OrderItem).filter(
                OrderItem.order_id == test_order.id
            ).delete(synchronize_session=False)

            db.delete(test_order)

            db.commit()

        db.close()


if __name__ == "__main__":

    test_order_operations()
