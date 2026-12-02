from sqlalchemy import inspect, text

from database.connection import engine


def migrate_notification_references():

    print("\n======================================")
    print("OMNIX NOTIFICATION REFERENCE MIGRATION")
    print("======================================")

    inspector = inspect(engine)

    if not inspector.has_table("notifications"):

        raise RuntimeError(
            "Notifications table does not exist. "
            "Initialize the database first."
        )

    existing_columns = {
        column["name"]
        for column in inspector.get_columns("notifications")
    }

    columns_to_add = {
        "reference_type": "VARCHAR(50)",
        "reference_id": "INTEGER"
    }

    with engine.begin() as connection:

        for column_name, column_type in columns_to_add.items():

            if column_name in existing_columns:

                print(
                    f"{column_name}: already exists"
                )

                continue

            connection.execute(
                text(
                    f"""
                    ALTER TABLE notifications
                    ADD COLUMN {column_name} {column_type}
                    """
                )
            )

            print(
                f"{column_name}: added successfully"
            )

    # Verify migration.

    inspector = inspect(engine)

    updated_columns = {
        column["name"]
        for column in inspector.get_columns("notifications")
    }

    for column_name in columns_to_add:

        if column_name not in updated_columns:

            raise RuntimeError(
                f"Migration verification failed: {column_name}"
            )

    print("\nNOTIFICATION REFERENCE MIGRATION SUCCESSFUL")

    print("Existing notification records preserved.")


if __name__ == "__main__":

    migrate_notification_references()