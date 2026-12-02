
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
    get_order_by_id,
    get_order_by_number,
    get_orders,
    get_order_items
)


def test_order_monitoring():

    db = SessionLocal()

    test_order = None

    print("\n======================================")
    print("OMNIX ORDER MONITORING TEST")
    print("======================================")

    try:

        # 1. Retrieve active market and product

        market = db.query(Market).filter(
            Market.status == "active"
        ).first()

        product = db.query(Product).filter(
            Product.status == "active"
        ).first()

        if not market or not product:
            raise ValueError(
                "Active market or product not found."
            )

        # 2. Create test order

        print("\nTEST 1: CREATE TEST ORDER")

        test_order = create_order(
            db=db,
            market_id=market.id,
            remarks="Order monitoring test"
        )

        print("Order Number:", test_order.order_number)

        print("ORDER CREATION: PASSED")

        # 3. Add an order item

        print("\nTEST 2: ADD ORDER ITEM")

        add_order_item(
            db=db,
            order_id=test_order.id,
            product_id=product.id,
            quantity=25,
            unit_price=100
        )

        print("ORDER ITEM CREATION: PASSED")

        # 4. Test retrieval by ID

        print("\nTEST 3: RETRIEVE ORDER BY ID")

        retrieved_order = get_order_by_id(
            db,
            test_order.id
        )

        assert retrieved_order is not None
        assert retrieved_order.id == test_order.id

        print("Retrieved:", retrieved_order.order_number)
        print("ORDER ID SEARCH: PASSED")

        # 5. Test retrieval by order number

        print("\nTEST 4: RETRIEVE ORDER BY NUMBER")

        retrieved_order = get_order_by_number(
            db,
            test_order.order_number
        )

        assert retrieved_order is not None
        assert retrieved_order.order_number == test_order.order_number

        print("ORDER NUMBER SEARCH: PASSED")

        # 6. Test all orders retrieval

        print("\nTEST 5: RETRIEVE ALL ORDERS")

        orders = get_orders(db)

        assert any(
            order.id == test_order.id
            for order in orders
        )

        print("Orders Retrieved:", len(orders))
        print("ALL ORDERS RETRIEVAL: PASSED")

        # 7. Test status filtering

        print("\nTEST 6: FILTER ORDERS BY STATUS")

        pending_orders = get_orders(
            db,
            status="pending"
        )

        assert any(
            order.id == test_order.id
            for order in pending_orders
        )

        print("Pending Orders:", len(pending_orders))
        print("STATUS FILTERING: PASSED")

        # 8. Test market filtering

        print("\nTEST 7: FILTER ORDERS BY MARKET")

        market_orders = get_orders(
            db,
            market_id=market.id
        )

        assert any(
            order.id == test_order.id
            for order in market_orders
        )

        print("Market Orders:", len(market_orders))
        print("MARKET FILTERING: PASSED")

        # 9. Test order items retrieval

        print("\nTEST 8: RETRIEVE ORDER ITEMS")

        items = get_order_items(
            db,
            test_order.id
        )

        assert len(items) == 1
        assert items[0].quantity == 25

        print("Items Retrieved:", len(items))
        print("ORDER ITEMS RETRIEVAL: PASSED")

        print("\n======================================")
        print("ALL ORDER MONITORING TESTS PASSED")
        print("======================================")

    finally:

        # Clean up test records

        if test_order is not None:

            db.query(OrderItem).filter(
                OrderItem.order_id == test_order.id
            ).delete(synchronize_session=False)

            db.delete(test_order)

            db.commit()

        db.close()


if __name__ == "__main__":

    test_order_monitoring()
