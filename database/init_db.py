from database.connection import create_database_tables

def initialize_database():

    try:
        create_database_tables()

        print("================================")
        print("OMNIX DATABASE INITIALIZED")
        print("================================")

        print("Factories: READY")
        print("Warehouses: READY")
        print("Markets: READY")
        print("Products: READY")
        print("Inventory: READY")
        print("Inventory Movements: READY")

    except Exception as error:

        print("DATABASE INITIALIZATION FAILED")
        print(error)


if __name__ == "__main__":
    initialize_database()