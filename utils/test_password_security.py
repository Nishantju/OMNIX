from utils.password_security import validate_password


def run_test(name, password, expected):
    try:
        validate_password(password)
        result = True
    except ValueError:
        result = False

    if result == expected:
        print(f"{name}: PASSED")
    else:
        print(f"{name}: FAILED")


run_test("Short password rejection", "short", False)

run_test("Whitespace password rejection", "            ", False)

run_test(
    "Valid password acceptance",
    "OMNIX-Strong-Password-2026!",
    True
)

run_test(
    "Excessively long password rejection",
    "A" * 129,
    False
)

run_test(
    "Non-string password rejection",
    None,
    False
)

print("\nPASSWORD VALIDATION TEST COMPLETED")
