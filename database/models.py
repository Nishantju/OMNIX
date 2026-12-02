
from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    Boolean,
    DateTime,
    ForeignKey,
    Text
)

from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from database.connection import Base


# ==========================================
# 1. FACTORY MODEL
# ==========================================

class Factory(Base):

    __tablename__ = "factories"

    id = Column(Integer, primary_key=True, index=True)

    factory_code = Column(String(50), unique=True, nullable=False)
    name = Column(String(150), nullable=False)

    location = Column(String(255))
    city = Column(String(100))
    state = Column(String(100))
    country = Column(String(100))

    latitude = Column(Float)
    longitude = Column(Float)

    production_capacity = Column(Float)

    status = Column(String(30), default="active")

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    warehouses = relationship("Warehouse", back_populates="factory")


# ==========================================
# 2. WAREHOUSE MODEL
# ==========================================

class Warehouse(Base):

    __tablename__ = "warehouses"

    id = Column(Integer, primary_key=True, index=True)

    warehouse_code = Column(String(50), unique=True, nullable=False)
    name = Column(String(150), nullable=False)

    factory_id = Column(Integer, ForeignKey("factories.id"), nullable=True)

    location = Column(String(255))
    city = Column(String(100))
    state = Column(String(100))
    country = Column(String(100))

    latitude = Column(Float)
    longitude = Column(Float)

    storage_capacity = Column(Float)

    status = Column(String(30), default="active")

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    factory = relationship("Factory", back_populates="warehouses")

    inventory = relationship("Inventory", back_populates="warehouse")


# ==========================================
# 3. MARKET MODEL
# ==========================================

class Market(Base):

    __tablename__ = "markets"

    id = Column(Integer, primary_key=True, index=True)

    market_code = Column(String(50), unique=True, nullable=False)
    name = Column(String(150), nullable=False)

    location = Column(String(255))
    city = Column(String(100))
    state = Column(String(100))
    country = Column(String(100))

    latitude = Column(Float)
    longitude = Column(Float)

    demand_capacity = Column(Float)

    status = Column(String(30), default="active")

    created_at = Column(DateTime(timezone=True), server_default=func.now())


# ==========================================
# 4. PRODUCT MODEL
# ==========================================

class Product(Base):

    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)

    sku = Column(String(100), unique=True, nullable=False)
    name = Column(String(150), nullable=False)

    category = Column(String(100))
    description = Column(Text)

    unit = Column(String(30), default="units")

    unit_weight = Column(Float)
    unit_volume = Column(Float)

    unit_cost = Column(Float)

    minimum_stock_level = Column(Float, default=0)
    maximum_stock_level = Column(Float)

    shelf_life_days = Column(Integer)

    status = Column(String(30), default="active")

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    inventory = relationship("Inventory", back_populates="product")


# ==========================================
# 5. INVENTORY MODEL
# ==========================================

class Inventory(Base):

    __tablename__ = "inventory"

    id = Column(Integer, primary_key=True, index=True)

    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)

    warehouse_id = Column(
        Integer,
        ForeignKey("warehouses.id"),
        nullable=False
    )

    quantity_available = Column(Float, default=0)
    quantity_reserved = Column(Float, default=0)
    quantity_damaged = Column(Float, default=0)

    last_updated = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now()
    )

    product = relationship("Product", back_populates="inventory")

    warehouse = relationship("Warehouse", back_populates="inventory")


# ==========================================
# 6. INVENTORY MOVEMENT MODEL
# ==========================================

class InventoryMovement(Base):

    __tablename__ = "inventory_movements"

    id = Column(Integer, primary_key=True, index=True)

    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)

    warehouse_id = Column(
        Integer,
        ForeignKey("warehouses.id"),
        nullable=False
    )

    movement_type = Column(String(50), nullable=False)

    quantity = Column(Float, nullable=False)

    reference_type = Column(String(50))
    reference_id = Column(Integer)

    remarks = Column(Text)

    created_at = Column(DateTime(timezone=True), server_default=func.now())








# ==========================================
# 7. ORDER MODEL
# ==========================================

class Order(Base):

    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)

    order_number = Column(String(100), unique=True, nullable=False)

    market_id = Column(Integer, ForeignKey("markets.id"), nullable=True)

    order_date = Column(DateTime(timezone=True), server_default=func.now())

    required_delivery_date = Column(DateTime(timezone=True))

    status = Column(String(50), default="pending")

    total_amount = Column(Float, default=0)

    remarks = Column(Text)

    items = relationship("OrderItem", back_populates="order")

    shipments = relationship("Shipment", back_populates="order")


# ==========================================
# 8. ORDER ITEM MODEL
# ==========================================

class OrderItem(Base):

    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True, index=True)

    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False)

    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)

    quantity = Column(Float, nullable=False)

    unit_price = Column(Float)

    total_price = Column(Float)

    order = relationship("Order", back_populates="items")


# ==========================================
# ORDER RESERVATION MODEL
# ==========================================

class OrderReservation(Base):

    __tablename__ = "order_reservations"

    id = Column(Integer, primary_key=True, index=True)

    # Customer order item
    order_item_id = Column(
        Integer,
        ForeignKey("order_items.id"),
        nullable=False
    )

    # Warehouse inventory supplying the product
    inventory_id = Column(
        Integer,
        ForeignKey("inventory.id"),
        nullable=False
    )

    # Quantity reserved from this warehouse
    quantity = Column(Float, nullable=False)

    # Reservation lifecycle
    status = Column(
        String(50),
        default="active",
        nullable=False
    )

    # Timestamps
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    released_at = Column(DateTime(timezone=True))

    fulfilled_at = Column(DateTime(timezone=True))


# ==========================================
# 9. VEHICLE MODEL
# ==========================================

class Vehicle(Base):

    __tablename__ = "vehicles"

    id = Column(Integer, primary_key=True, index=True)

    vehicle_number = Column(String(50), unique=True, nullable=False)

    vehicle_type = Column(String(100))

    capacity_weight = Column(Float)

    capacity_volume = Column(Float)

    fuel_type = Column(String(50))

    fuel_efficiency = Column(Float)

    average_speed = Column(Float)

    status = Column(String(50), default="available")

    maintenance_status = Column(String(50), default="operational")

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    shipments = relationship("Shipment", back_populates="vehicle")


# ==========================================
# 10. ROUTE MODEL
# ==========================================

class Route(Base):

    __tablename__ = "routes"

    id = Column(Integer, primary_key=True, index=True)

    route_code = Column(String(100), unique=True, nullable=False)

    origin = Column(String(255), nullable=False)

    destination = Column(String(255), nullable=False)

    distance_km = Column(Float)

    estimated_duration_hours = Column(Float)

    route_type = Column(String(50))

    status = Column(String(50), default="active")

    shipments = relationship("Shipment", back_populates="route")


# ==========================================
# 11. SHIPMENT MODEL
# ==========================================

class Shipment(Base):

    __tablename__ = "shipments"

    id = Column(Integer, primary_key=True, index=True)

    shipment_number = Column(String(100), unique=True, nullable=False)

    order_id = Column(Integer, ForeignKey("orders.id"), nullable=True)

    vehicle_id = Column(Integer, ForeignKey("vehicles.id"), nullable=True)

    route_id = Column(Integer, ForeignKey("routes.id"), nullable=True)

    origin = Column(String(255))

    destination = Column(String(255))

    dispatch_date = Column(DateTime(timezone=True))

    expected_delivery_date = Column(DateTime(timezone=True))

    actual_delivery_date = Column(DateTime(timezone=True))

    status = Column(String(50), default="planned")

    total_weight = Column(Float)

    total_volume = Column(Float)

    estimated_cost = Column(Float)

    actual_cost = Column(Float)

    remarks = Column(Text)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    order = relationship("Order", back_populates="shipments")

    vehicle = relationship("Vehicle", back_populates="shipments")

    route = relationship("Route", back_populates="shipments")

    items = relationship("ShipmentItem", back_populates="shipment")


# ==========================================
# 12. SHIPMENT ITEM MODEL
# ==========================================

class ShipmentItem(Base):

    __tablename__ = "shipment_items"

    id = Column(Integer, primary_key=True, index=True)

    shipment_id = Column(
        Integer,
        ForeignKey("shipments.id"),
        nullable=False
    )

    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)

    quantity = Column(Float, nullable=False)

    shipment = relationship("Shipment", back_populates="items")








# ==========================================
# 13. EMPLOYEE MODEL
# ==========================================

class Employee(Base):

    __tablename__ = "employees"

    id = Column(Integer, primary_key=True, index=True)

    employee_code = Column(String(50), unique=True, nullable=False)

    full_name = Column(String(150), nullable=False)

    email = Column(String(150), unique=True)

    password_hash = Column(String(256), nullable=True)

    phone = Column(String(30))

    department = Column(String(100))

    designation = Column(String(100))


    role = Column(
        String(50),
        nullable=False,
        default="warehouse_staff",
        server_default="warehouse_staff"
    )



    employment_type = Column(String(50))

    joining_date = Column(DateTime(timezone=True))

    status = Column(String(30), default="active")

    created_at = Column(DateTime(timezone=True), server_default=func.now())


# ==========================================
# 14. DRIVER MODEL
# ==========================================

class Driver(Base):

    __tablename__ = "drivers"

    id = Column(Integer, primary_key=True, index=True)

    employee_id = Column(
        Integer,
        ForeignKey("employees.id"),
        unique=True,
        nullable=False
    )

    license_number = Column(String(100), unique=True, nullable=False)

    license_expiry = Column(DateTime(timezone=True))

    license_category = Column(String(50))

    experience_years = Column(Float)

    maximum_daily_hours = Column(Float, default=8)

    status = Column(String(30), default="available")

    employee = relationship("Employee")


# ==========================================
# 15. SHIFT MODEL
# ==========================================

class Shift(Base):

    __tablename__ = "shifts"

    id = Column(Integer, primary_key=True, index=True)

    shift_name = Column(String(100), nullable=False)

    start_time = Column(String(10), nullable=False)

    end_time = Column(String(10), nullable=False)

    shift_type = Column(String(30))

    night_allowance = Column(Float, default=0)

    status = Column(String(30), default="active")


# ==========================================
# 16. EMPLOYEE SHIFT MODEL
# ==========================================

class EmployeeShift(Base):

    __tablename__ = "employee_shifts"

    id = Column(Integer, primary_key=True, index=True)

    employee_id = Column(
        Integer,
        ForeignKey("employees.id"),
        nullable=False
    )

    shift_id = Column(
        Integer,
        ForeignKey("shifts.id"),
        nullable=False
    )

    shift_date = Column(DateTime(timezone=True), nullable=False)

    actual_start = Column(DateTime(timezone=True))

    actual_end = Column(DateTime(timezone=True))

    status = Column(String(30), default="scheduled")

    employee = relationship("Employee")

    shift = relationship("Shift")


# ==========================================
# 17. VEHICLE ASSIGNMENT MODEL
# ==========================================

class VehicleAssignment(Base):

    __tablename__ = "vehicle_assignments"

    id = Column(Integer, primary_key=True, index=True)

    vehicle_id = Column(
        Integer,
        ForeignKey("vehicles.id"),
        nullable=False
    )

    driver_id = Column(
        Integer,
        ForeignKey("drivers.id"),
        nullable=False
    )

    shipment_id = Column(
        Integer,
        ForeignKey("shipments.id"),
        nullable=True
    )

    assignment_start = Column(DateTime(timezone=True))

    assignment_end = Column(DateTime(timezone=True))

    status = Column(String(30), default="assigned")

    vehicle = relationship("Vehicle")

    driver = relationship("Driver")

    shipment = relationship("Shipment")


# ==========================================
# 18. TASK MODEL
# ==========================================

class Task(Base):

    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)

    task_number = Column(String(100), unique=True, nullable=False)

    title = Column(String(200), nullable=False)

    description = Column(Text)

    assigned_employee_id = Column(
        Integer,
        ForeignKey("employees.id"),
        nullable=True
    )

    related_entity_type = Column(String(50))

    related_entity_id = Column(Integer)

    priority = Column(String(30), default="normal")

    status = Column(String(30), default="pending")

    due_date = Column(DateTime(timezone=True))

    completed_at = Column(DateTime(timezone=True))

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    assigned_employee = relationship("Employee")







# ==========================================
# 19. INCIDENT MODEL
# ==========================================

class Incident(Base):

    __tablename__ = "incidents"

    id = Column(Integer, primary_key=True, index=True)

    incident_number = Column(String(100), unique=True, nullable=False)

    incident_type = Column(String(100), nullable=False)

    severity = Column(String(30), default="medium")

    shipment_id = Column(
        Integer,
        ForeignKey("shipments.id"),
        nullable=True
    )

    vehicle_id = Column(
        Integer,
        ForeignKey("vehicles.id"),
        nullable=True
    )

    location = Column(String(255))

    description = Column(Text)

    reported_at = Column(DateTime(timezone=True), server_default=func.now())

    resolved_at = Column(DateTime(timezone=True))

    status = Column(String(50), default="reported")

    shipments = relationship("Shipment")
    vehicle = relationship("Vehicle")


# ==========================================
# 20. RECOVERY PLAN MODEL
# ==========================================

class RecoveryPlan(Base):

    __tablename__ = "recovery_plans"

    id = Column(Integer, primary_key=True, index=True)

    plan_number = Column(String(100), unique=True, nullable=False)

    incident_id = Column(
        Integer,
        ForeignKey("incidents.id"),
        nullable=False
    )

    proposed_action = Column(Text)

    alternative_vehicle_id = Column(
        Integer,
        ForeignKey("vehicles.id"),
        nullable=True
    )

    alternative_route_id = Column(
        Integer,
        ForeignKey("routes.id"),
        nullable=True
    )

    estimated_recovery_cost = Column(Float)

    estimated_recovery_hours = Column(Float)

    status = Column(String(50), default="proposed")

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    incident = relationship("Incident")
    alternative_vehicle = relationship("Vehicle")
    alternative_route = relationship("Route")


# ==========================================
# 21. CARGO RECOVERY MODEL
# ==========================================

class CargoRecovery(Base):

    __tablename__ = "cargo_recoveries"

    id = Column(Integer, primary_key=True, index=True)

    incident_id = Column(
        Integer,
        ForeignKey("incidents.id"),
        nullable=False
    )

    product_id = Column(
        Integer,
        ForeignKey("products.id"),
        nullable=False
    )

    quantity_affected = Column(Float, default=0)

    quantity_recovered = Column(Float, default=0)

    quantity_damaged = Column(Float, default=0)

    quantity_lost = Column(Float, default=0)

    recovery_location = Column(String(255))

    remarks = Column(Text)

    incident = relationship("Incident")
    product = relationship("Product")


# ==========================================
# 22. APPROVAL MODEL
# ==========================================

class Approval(Base):

    __tablename__ = "approvals"

    id = Column(Integer, primary_key=True, index=True)

    approval_number = Column(String(100), unique=True, nullable=False)

    entity_type = Column(String(100), nullable=False)

    entity_id = Column(Integer, nullable=False)

    requested_by = Column(
        Integer,
        ForeignKey("employees.id"),
        nullable=True
    )

    reviewed_by = Column(
        Integer,
        ForeignKey("employees.id"),
        nullable=True
    )

    approval_status = Column(String(30), default="pending")

    comments = Column(Text)

    requested_at = Column(DateTime(timezone=True), server_default=func.now())

    reviewed_at = Column(DateTime(timezone=True))

    requester = relationship("Employee", foreign_keys=[requested_by])

    reviewer = relationship("Employee", foreign_keys=[reviewed_by])


# ==========================================
# 23. NOTIFICATION MODEL
# ==========================================
# ==========================================
# 23. NOTIFICATION MODEL
# ==========================================

class Notification(Base):

    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)

    employee_id = Column(
        Integer,
        ForeignKey("employees.id"),
        nullable=True
    )

    title = Column(String(200), nullable=False)

    message = Column(Text)

    notification_type = Column(String(50))

    priority = Column(String(30), default="normal")

    # Reference to the related business entity.
    # Example: reference_type="shipment", reference_id=25

    reference_type = Column(String(50), nullable=True)

    reference_id = Column(Integer, nullable=True)

    is_read = Column(Boolean, default=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    employee = relationship("Employee")

# ==========================================
# 24. AUDIT LOG MODEL
# ==========================================

class AuditLog(Base):

    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)

    employee_id = Column(
        Integer,
        ForeignKey("employees.id"),
        nullable=True
    )

    action = Column(String(150), nullable=False)

    entity_type = Column(String(100))

    entity_id = Column(Integer)

    previous_value = Column(Text)

    new_value = Column(Text)

    ip_address = Column(String(100))

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    employee = relationship("Employee")


# ==========================================
# 25. DIGITAL TWIN SIMULATION MODEL
# ==========================================

class SimulationRun(Base):

    __tablename__ = "simulation_runs"

    id = Column(Integer, primary_key=True, index=True)

    simulation_number = Column(String(100), unique=True, nullable=False)

    simulation_name = Column(String(200))

    simulation_type = Column(String(100))

    scenario_description = Column(Text)

    input_parameters = Column(Text)

    output_results = Column(Text)

    status = Column(String(50), default="created")

    started_at = Column(DateTime(timezone=True))

    completed_at = Column(DateTime(timezone=True))

    created_at = Column(DateTime(timezone=True), server_default=func.now())


# ==========================================
# 26. DEMAND FORECAST MODEL
# ==========================================

class DemandForecast(Base):

    __tablename__ = "demand_forecasts"

    id = Column(Integer, primary_key=True, index=True)

    product_id = Column(
        Integer,
        ForeignKey("products.id"),
        nullable=False
    )

    market_id = Column(
        Integer,
        ForeignKey("markets.id"),
        nullable=False
    )

    forecast_date = Column(DateTime(timezone=True), nullable=False)

    predicted_quantity = Column(Float, nullable=False)

    lower_bound = Column(Float)

    upper_bound = Column(Float)

    model_name = Column(String(100))

    model_version = Column(String(50))

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    product = relationship("Product")
    market = relationship("Market")


# ==========================================
# 27. OPTIMIZATION RESULT MODEL
# ==========================================

class OptimizationResult(Base):

    __tablename__ = "optimization_results"

    id = Column(Integer, primary_key=True, index=True)

    optimization_number = Column(String(100), unique=True, nullable=False)

    optimization_type = Column(String(100))

    objective = Column(String(200))

    input_parameters = Column(Text)

    recommended_solution = Column(Text)

    estimated_cost = Column(Float)

    estimated_savings = Column(Float)

    status = Column(String(50), default="generated")

    created_at = Column(DateTime(timezone=True), server_default=func.now())








# ==========================================
# 28. INVENTORY TRANSFER MODEL
# ==========================================

class InventoryTransfer(Base):

    __tablename__ = "inventory_transfers"

    id = Column(Integer, primary_key=True, index=True)

    transfer_number = Column(
        String(100),
        unique=True,
        nullable=False
    )

    # Product being transferred
    product_id = Column(
        Integer,
        ForeignKey("products.id"),
        nullable=False
    )

    # Source warehouse
    source_warehouse_id = Column(
        Integer,
        ForeignKey("warehouses.id"),
        nullable=False
    )

    # Destination warehouse
    destination_warehouse_id = Column(
        Integer,
        ForeignKey("warehouses.id"),
        nullable=False
    )

    # Transfer quantity
    quantity = Column(Float, nullable=False)

    # Transfer lifecycle
    status = Column(
        String(50),
        default="pending_approval"
    )

    # Approval information
    requested_by = Column(
        Integer,
        ForeignKey("employees.id"),
        nullable=True
    )

    approved_by = Column(
        Integer,
        ForeignKey("employees.id"),
        nullable=True
    )

    # Important timestamps
    approved_at = Column(DateTime(timezone=True))

    dispatched_at = Column(DateTime(timezone=True))

    received_at = Column(DateTime(timezone=True))

    completed_at = Column(DateTime(timezone=True))

    remarks = Column(Text)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    # Relationships
    product = relationship("Product")

    source_warehouse = relationship(
        "Warehouse",
        foreign_keys=[source_warehouse_id]
    )

    destination_warehouse = relationship(
        "Warehouse",
        foreign_keys=[destination_warehouse_id]
    )

    requester = relationship(
        "Employee",
        foreign_keys=[requested_by]
    )

    approver = relationship(
        "Employee",
        foreign_keys=[approved_by]
    )
