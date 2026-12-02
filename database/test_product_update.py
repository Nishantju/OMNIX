from database.connection import SessionLocal
from database.models import Product
from database.operations import update_product
import uuid

db = SessionLocal()
product = None

try:
    print("\nPRODUCT UPDATE TEST")
    print("=" * 40)

    # Create a temporary product.
    product = Product(
        sku=f"TEST-{uuid.uuid4().hex[:10].upper()}",
        name="Temporary Test Product",
        category="Test",
        unit="units"
    )

    db.add(product)
    db.commit()
    db.refresh(product)

    product_id = product.id

    print("1. Temporary product created: PASS")

    # Test valid physical specifications.
    updated = update_product(
        db,
        product_id,
        {
            "unit_weight": 2.5,
            "unit_volume": 0.01
        }
    )

    assert updated.unit_weight == 2.5
    assert updated.unit_volume == 0.01

    print("2. Weight and volume update: PASS")

    # Test rejection of negative weight.
    try:
        update_product(
            db,
            product_id,
            {"unit_weight": -5}
        )
        raise AssertionError("Negative weight was accepted.")

    except ValueError:
        print("3. Negative weight rejection: PASS")

    # Verify original valid values remain unchanged.
    db.refresh(product)

    assert product.unit_weight == 2.5
    assert product.unit_volume == 0.01

    print("4. Existing specifications preserved: PASS")

finally:
    if product is not None:
        db.delete(product)
        db.commit()
        print("5. Temporary product cleanup: PASS")

    db.close()

print("\nALL PRODUCT UPDATE TESTS PASSED")
