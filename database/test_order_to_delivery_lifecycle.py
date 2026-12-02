
import uuid
from datetime import datetime, timedelta, timezone

from database.connection import SessionLocal

from database.models import (
    Warehouse,
    Market,
    Product,
    Inventory,
    Order,
    OrderItem,
    OrderReservation,
    InventoryMovement,
    Vehicle,
    Employee,
    Driver,
    Route,
    Shipment,
    ShipmentItem,
    VehicleAssignment,
    AuditLog
)

from database.order_operations import (
    create_order,
    add_order_item,
    reserve_entire_order,
    fulfil_entire_order
)

from database.shipment_operations import (
    create_shipments_from_order,
    assign_shipment_vehicle,
    dispatch_shipment,
    deliver_shipment
)

from database.route_operations import (
    create_route,
    assign_route_to_shipment
)


def test_order_to_delivery_lifecycle():

    db = SessionLocal()

    token = uuid.uuid4().hex[:8].upper()

    # Track created records for safe cleanup.
    warehouse_ids = []
    market_id = None
    product_id = None
    inventory_ids = []
    order_id = None
    order_item_ids = []
    vehicle_ids = []
    employee_ids = []
    driver_ids = []
    route_ids = []
    shipment_ids = []
    assignment_ids = []

    print("\n==========================================")
    print("OMNIX ORDER-TO-DELIVERY LIFECYCLE TEST")
    print("==========================================")

    try:

        # ======================================
        # 1. CREATE TEST WAREHOUSES
        # ======================================

        warehouse_a = Warehouse(
            warehouse_code=f"TEST-WHA-{token}",
            name=f"Test Warehouse A {token}",
            location=f"Test Origin A {token}",
            city="Pune",
            state="Maharashtra",
            country="India",
            status="active"
        )

        warehouse_b = Warehouse(
            warehouse_code=f"TEST-WHB-{token}",
            name=f"Test Warehouse B {token}",
            location=f"Test Origin B {token}",
            city="Mumbai",
            state="Maharashtra",
            country="India",
            status="active"
        )

        db.add_all([warehouse_a, warehouse_b])
        db.commit()

        db.refresh(warehouse_a)
        db.refresh(warehouse_b)

        warehouse_ids = [
            warehouse_a.id,
            warehouse_b.id
        ]

        print("TEST 1: TWO TEST WAREHOUSES CREATED - PASSED")

        # ======================================
        # 2. CREATE TEST MARKET
        # ======================================

        market = Market(
            market_code=f"TEST-MKT-{token}",
            name=f"Test Customer Market {token}",
            location=f"Test Destination {token}",
            city="Nagpur",
            state="Maharashtra",
            country="India",
            status="active"
        )

        db.add(market)
        db.commit()
        db.refresh(market)

        market_id = market.id

        print("TEST 2: TEST MARKET CREATED - PASSED")

        # ======================================
        # 3. CREATE TEST PRODUCT
        # ======================================

        product = Product(
            sku=f"TEST-SKU-{token}",
            name=f"Test Product {token}",
            category="Integration Test",
            unit="units",
            unit_weight=1.0,
            unit_volume=0.5,
            unit_cost=100.0,
            status="active"
        )

        db.add(product)
        db.commit()
        db.refresh(product)

        product_id = product.id

        print("TEST 3: TEST PRODUCT CREATED - PASSED")

        # ======================================
        # 4. CREATE INVENTORY IN TWO WAREHOUSES
        # ======================================

        inventory_a = Inventory(
            product_id=product.id,
            warehouse_id=warehouse_a.id,
            quantity_available=60.0,
            quantity_reserved=0.0,
            quantity_damaged=0.0
        )

        inventory_b = Inventory(
            product_id=product.id,
            warehouse_id=warehouse_b.id,
            quantity_available=40.0,
            quantity_reserved=0.0,
            quantity_damaged=0.0
        )

        db.add_all([inventory_a, inventory_b])
        db.commit()

        db.refresh(inventory_a)
        db.refresh(inventory_b)

        inventory_ids = [
            inventory_a.id,
            inventory_b.id
        ]

        print("TEST 4: INVENTORY CREATED - PASSED")
        print("Warehouse A stock: 60")
        print("Warehouse B stock: 40")

        # ======================================
        # 5. CREATE DISPATCHER EMPLOYEE
        # ======================================

        dispatcher = Employee(
            employee_code=f"TEST-DISP-{token}",
            full_name=f"Test Dispatcher {token}",
            email=f"dispatcher-{token}@omnix.test",
            department="Logistics",
            designation="Dispatcher",
            role="dispatcher",
            employment_type="full_time",
            joining_date=datetime.now(timezone.utc),
            status="active"
        )

        db.add(dispatcher)
        db.commit()
        db.refresh(dispatcher)

        employee_ids.append(dispatcher.id)

        print("TEST 5: DISPATCHER CREATED - PASSED")

        # ======================================
        # 6. CREATE TWO DRIVERS
        # ======================================

        driver_employees = []
        drivers = []

        for number in range(1, 3):

            employee = Employee(
                employee_code=f"TEST-DRV-EMP-{number}-{token}",
                full_name=f"Test Driver {number} {token}",
                email=f"driver-{number}-{token}@omnix.test",
                department="Transport",
                designation="Delivery Driver",
                role="driver",
                employment_type="full_time",
                joining_date=datetime.now(timezone.utc),
                status="active"
            )

            db.add(employee)
            db.flush()

            driver = Driver(
                employee_id=employee.id,
                license_number=f"TEST-LIC-{number}-{token}",
                license_expiry=datetime.now(timezone.utc)
                + timedelta(days=365),
                license_category="Heavy Vehicle",
                experience_years=5.0,
                maximum_daily_hours=8.0,
                status="available"
            )

            db.add(driver)
            db.flush()

            driver_employees.append(employee)
            drivers.append(driver)

            employee_ids.append(employee.id)
            driver_ids.append(driver.id)

        db.commit()

        print("TEST 6: TWO DRIVERS CREATED - PASSED")

        # ======================================
        # 7. CREATE TWO VEHICLES
        # ======================================

        vehicles = []

        for number in range(1, 3):

            vehicle = Vehicle(
                vehicle_number=f"TEST-VEH-{number}-{token}",
                vehicle_type="Delivery Truck",
                capacity_weight=500.0,
                capacity_volume=300.0,
                fuel_type="Diesel",
                fuel_efficiency=8.0,
                average_speed=50.0,
                status="available",
                maintenance_status="operational"
            )

            db.add(vehicle)
            db.flush()

            vehicles.append(vehicle)
            vehicle_ids.append(vehicle.id)

        db.commit()

        print("TEST 7: TWO VEHICLES CREATED - PASSED")

        # ======================================
        # 8. CREATE CUSTOMER ORDER
        # ======================================

        order = create_order(
            db=db,
            market_id=market.id,
            required_delivery_date=datetime.now(timezone.utc)
            + timedelta(days=7),
            remarks="Two-warehouse integration test"
        )

        order_id = order.id

        order_item = add_order_item(
            db=db,
            order_id=order.id,
            product_id=product.id,
            quantity=100.0,
            unit_price=150.0
        )

        order_item_ids.append(order_item.id)

        print("TEST 8: CUSTOMER ORDER CREATED - PASSED")
        print("Order quantity: 100")

        # ======================================
        # 9. RESERVE INVENTORY ACROSS WAREHOUSES
        # ======================================

        reservation_result = reserve_entire_order(
            db=db,
            order_id=order.id
        )

        assert reservation_result["status"] == "reserved"

        reservations = (
            db.query(OrderReservation)
            .filter(
                OrderReservation.order_item_id == order_item.id,
                OrderReservation.status == "active"
            )
            .all()
        )

        assert len(reservations) == 2

        reserved_by_warehouse = {
            reservation.inventory_id: reservation.quantity
            for reservation in reservations
        }

        assert abs(
            reserved_by_warehouse[inventory_a.id] - 60.0
        ) < 0.000001

        assert abs(
            reserved_by_warehouse[inventory_b.id] - 40.0
        ) < 0.000001

        db.refresh(order)
        assert order.status == "reserved"

        print("TEST 9: MULTI-WAREHOUSE RESERVATION - PASSED")
        print("Warehouse A reserved: 60")
        print("Warehouse B reserved: 40")

        # ======================================
        # 10. FULFIL CUSTOMER ORDER
        # ======================================

        fulfilment_result = fulfil_entire_order(
            db=db,
            order_id=order.id
        )

        assert fulfilment_result["status"] == "fulfilled"

        db.refresh(order)
        db.refresh(inventory_a)
        db.refresh(inventory_b)

        assert order.status == "fulfilled"

        assert abs(inventory_a.quantity_available) < 0.000001
        assert abs(inventory_b.quantity_available) < 0.000001

        assert abs(inventory_a.quantity_reserved) < 0.000001
        assert abs(inventory_b.quantity_reserved) < 0.000001

        fulfilled_reservations = (
            db.query(OrderReservation)
            .filter(
                OrderReservation.order_item_id == order_item.id,
                OrderReservation.status == "fulfilled"
            )
            .all()
        )

        assert len(fulfilled_reservations) == 2

        print("TEST 10: ORDER FULFILMENT - PASSED")
        print("Warehouse A fulfilled: 60")
        print("Warehouse B fulfilled: 40")

        # ======================================
        # 11. GENERATE SHIPMENTS
        # ======================================

        shipment_result = create_shipments_from_order(
            db=db,
            order_id=order.id
        )

        assert shipment_result["status"] == "SUCCESS"
        assert shipment_result["shipments_created"] == 2

        shipments = (
            db.query(Shipment)
            .filter(Shipment.order_id == order.id)
            .order_by(Shipment.id)
            .all()
        )

        assert len(shipments) == 2

        shipment_ids = [shipment.id for shipment in shipments]

        shipment_quantities = {}

        for shipment in shipments:

            items = (
                db.query(ShipmentItem)
                .filter(ShipmentItem.shipment_id == shipment.id)
                .all()
            )

            assert len(items) == 1

            shipment_quantities[shipment.id] = items[0].quantity

        assert sorted(shipment_quantities.values()) == [40.0, 60.0]

        print("TEST 11: TWO SHIPMENTS GENERATED - PASSED")

        for shipment in shipments:
            print(
                f"Shipment {shipment.shipment_number}: "
                f"{shipment_quantities[shipment.id]} units"
            )

        # ======================================
        # 12. CREATE AND ASSIGN TWO ROUTES
        # ======================================

        for index, shipment in enumerate(shipments):

            route = create_route(
                db=db,
                route_code=f"TEST-ROUTE-{index + 1}-{token}",
                origin=shipment.origin,
                destination=shipment.destination,
                distance_km=150.0 + index * 50,
                estimated_duration_hours=3.0 + index,
                route_type="standard"
            )

            route_ids.append(route.id)

            route_result = assign_route_to_shipment(
                db=db,
                shipment_id=shipment.id,
                route_id=route.id
            )

            assert route_result["status"] == "SUCCESS"

        print("TEST 12: TWO ROUTES ASSIGNED - PASSED")

        # ======================================
        # 13. ASSIGN VEHICLES AND DRIVERS
        # ======================================

        for index, shipment in enumerate(shipments):

            assignment_result = assign_shipment_vehicle(
                db=db,
                shipment_id=shipment.id,
                vehicle_id=vehicles[index].id,
                driver_id=drivers[index].id,
                assigned_by=dispatcher.id
            )

            assert assignment_result["status"] == "SUCCESS"

            assignment_ids.append(
                assignment_result["assignment_id"]
            )

            db.refresh(shipment)

            assert shipment.status == "assigned"
            assert shipment.vehicle_id == vehicles[index].id

        assert len(set(vehicle_ids)) == 2
        assert len(set(driver_ids)) == 2

        print("TEST 13: VEHICLES AND DRIVERS ASSIGNED - PASSED")

        # ======================================
        # 14. DISPATCH BOTH SHIPMENTS
        # ======================================

        for shipment in shipments:

            dispatch_result = dispatch_shipment(
                db=db,
                shipment_id=shipment.id,
                dispatched_by=dispatcher.id
            )

            assert dispatch_result["status"] == "SUCCESS"

            db.refresh(shipment)
            assert shipment.status == "in_transit"

        db.refresh(order)

        assert order.status == "shipped"

        print("TEST 14: BOTH SHIPMENTS DISPATCHED - PASSED")
        print("Order status: shipped")

        # ======================================
        # 15. DELIVER FIRST SHIPMENT
        # ======================================

        first_shipment = shipments[0]
        first_driver_employee = driver_employees[0]

        first_delivery = deliver_shipment(
            db=db,
            shipment_id=first_shipment.id,
            delivered_by=first_driver_employee.id,
            actual_cost=2500.0
        )

        assert first_delivery["status"] == "SUCCESS"

        db.refresh(first_shipment)
        db.refresh(order)

        assert first_shipment.status == "delivered"

        # One shipment remains in transit.
        assert order.status == "shipped"

        print("TEST 15: FIRST SHIPMENT DELIVERED - PASSED")
        print("Order remains: shipped")

        # ======================================
        # 16. DELIVER SECOND SHIPMENT
        # ======================================

        second_shipment = shipments[1]
        second_driver_employee = driver_employees[1]

        second_delivery = deliver_shipment(
            db=db,
            shipment_id=second_shipment.id,
            delivered_by=second_driver_employee.id,
            actual_cost=3000.0
        )

        assert second_delivery["status"] == "SUCCESS"

        db.refresh(second_shipment)
        db.refresh(order)

        assert second_shipment.status == "delivered"

        # Both shipments are now delivered.
        assert order.status == "delivered"

        print("TEST 16: SECOND SHIPMENT DELIVERED - PASSED")
        print("Order status: delivered")

        # ======================================
        # 17. VERIFY VEHICLE AND DRIVER RELEASE
        # ======================================

        for vehicle in vehicles:

            db.refresh(vehicle)
            assert vehicle.status == "available"

        for driver in drivers:

            db.refresh(driver)
            assert driver.status == "available"

        assignments = (
            db.query(VehicleAssignment)
            .filter(
                VehicleAssignment.id.in_(assignment_ids)
            )
            .all()
        )

        assert len(assignments) == 2

        for assignment in assignments:
            assert assignment.status == "completed"
            assert assignment.assignment_end is not None

        print("TEST 17: VEHICLE AND DRIVER RELEASE - PASSED")

        # ======================================
        # 18. VERIFY AUDIT LOGS
        # ======================================

        expected_actions = [
            "shipment_vehicle_assigned",
            "shipment_dispatched",
            "shipment_delivered"
        ]

        audit_logs = (
            db.query(AuditLog)
            .filter(
                AuditLog.entity_type == "shipment",
                AuditLog.entity_id.in_(shipment_ids)
            )
            .all()
        )

        audit_actions = [
            log.action for log in audit_logs
        ]

        for action in expected_actions:
            assert audit_actions.count(action) == 2, (
                f"Expected two audit records for {action}"
            )

        print("TEST 18: SHIPMENT AUDIT LOGS - PASSED")

        # ======================================
        # 19. VERIFY FINAL SHIPMENT AND ORDER STATE
        # ======================================

        for shipment in shipments:
            db.refresh(shipment)
            assert shipment.status == "delivered"

        db.refresh(order)
        assert order.status == "delivered"

        assert (
            db.query(Shipment)
            .filter(
                Shipment.order_id == order.id,
                Shipment.status == "delivered"
            )
            .count()
            == 2
        )

        print("TEST 19: FINAL ORDER STATE - PASSED")

        print("\n==========================================")
        print("ALL ORDER-TO-DELIVERY TESTS PASSED")
        print("==========================================")

    except Exception:

        db.rollback()

        print("\nORDER-TO-DELIVERY TEST FAILED")
        raise

    finally:

        # ======================================
        # CLEANUP TEST DATA
        # ======================================

        try:

            db.rollback()

            # Delete audit records before employees/shipments.
            if employee_ids or shipment_ids:

                audit_query = db.query(AuditLog)

                conditions = []

                if employee_ids:
                    conditions.append(
                        AuditLog.employee_id.in_(employee_ids)
                    )

                if shipment_ids:
                    conditions.extend([
                        (
                            (AuditLog.entity_type == "shipment")
                            & AuditLog.entity_id.in_(shipment_ids)
                        )
                    ])

                from sqlalchemy import or_

                db.query(AuditLog).filter(
                    or_(*conditions)
                ).delete(synchronize_session=False)

            # Delete vehicle assignments.
            if assignment_ids:
                db.query(VehicleAssignment).filter(
                    VehicleAssignment.id.in_(assignment_ids)
                ).delete(synchronize_session=False)

            # Delete shipment items.
            if shipment_ids:
                db.query(ShipmentItem).filter(
                    ShipmentItem.shipment_id.in_(shipment_ids)
                ).delete(synchronize_session=False)

            # Delete shipments.
            if shipment_ids:
                db.query(Shipment).filter(
                    Shipment.id.in_(shipment_ids)
                ).delete(synchronize_session=False)

            # Delete routes.
            if route_ids:
                db.query(Route).filter(
                    Route.id.in_(route_ids)
                ).delete(synchronize_session=False)

            # Delete order reservations.
            if order_item_ids:
                db.query(OrderReservation).filter(
                    OrderReservation.order_item_id.in_(order_item_ids)
                ).delete(synchronize_session=False)

            # Delete inventory movements.
            if order_item_ids:
                db.query(InventoryMovement).filter(
                    InventoryMovement.reference_type == "order_item",
                    InventoryMovement.reference_id.in_(order_item_ids)
                ).delete(synchronize_session=False)

            # Delete order items and order.
            if order_item_ids:
                db.query(OrderItem).filter(
                    OrderItem.id.in_(order_item_ids)
                ).delete(synchronize_session=False)

            if order_id is not None:
                db.query(Order).filter(
                    Order.id == order_id
                ).delete(synchronize_session=False)

            # Delete inventory.
            if inventory_ids:
                db.query(Inventory).filter(
                    Inventory.id.in_(inventory_ids)
                ).delete(synchronize_session=False)

            # Delete drivers before employees.
            if driver_ids:
                db.query(Driver).filter(
                    Driver.id.in_(driver_ids)
                ).delete(synchronize_session=False)

            # Delete vehicles.
            if vehicle_ids:
                db.query(Vehicle).filter(
                    Vehicle.id.in_(vehicle_ids)
                ).delete(synchronize_session=False)

            # Delete employees.
            if employee_ids:
                db.query(Employee).filter(
                    Employee.id.in_(employee_ids)
                ).delete(synchronize_session=False)

            # Delete product, market and warehouses.
            if product_id is not None:
                db.query(Product).filter(
                    Product.id == product_id
                ).delete(synchronize_session=False)

            if market_id is not None:
                db.query(Market).filter(
                    Market.id == market_id
                ).delete(synchronize_session=False)

            if warehouse_ids:
                db.query(Warehouse).filter(
                    Warehouse.id.in_(warehouse_ids)
                ).delete(synchronize_session=False)

            db.commit()

            print("\nTest cleanup completed.")

        except Exception as cleanup_error:

            db.rollback()

            print(
                "\nWARNING: Test cleanup encountered an error:",
                cleanup_error
            )

        finally:
            db.close()


if __name__ == "__main__":
    test_order_to_delivery_lifecycle()
