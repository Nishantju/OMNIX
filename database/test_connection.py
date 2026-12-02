from database.connection import test_connection


success, message = test_connection()

if success:
    print("OMNIX DATABASE STATUS: ONLINE")
    print(message)

else:
    print("OMNIX DATABASE STATUS: OFFLINE")
    print(message)