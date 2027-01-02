import os
import sys

import psycopg
import pytest

sys.path.insert(0, ".")
import employees
from auth import scramble
from policies import add_rule, remove_rule


# load fake employees into the test database
@pytest.fixture(scope="module", autouse=True)
def data():
    with psycopg.connect(os.environ["DB_URL"]) as db:
        db.execute("DROP TABLE IF EXISTS leave_requests")
    employees.load()


@pytest.mark.parametrize("user, role, person, count", [
    ("ravi", "intern", "me", 1),
    ("ravi", "intern", "meera", 0),
    ("ravi", "intern", "all", 1),
    ("meera", "manager", "ravi", 1),
    ("meera", "manager", "priya", 0),
    ("priya", "hr", "all", 30),
])
def test_who_sees_what(user, role, person, count):
    assert len(employees.fetch(user, role, person)) == count


# only HR and CEO can change rules
@pytest.mark.parametrize("role", ["intern", "manager"])
def test_rule_changes_blocked(role):
    with pytest.raises(PermissionError):
        add_rule("x", role, "free holidays")
    with pytest.raises(PermissionError):
        remove_rule("x", role, 1)


# passwords are scrambled with a salt
def test_password_scramble():
    assert scramble("secret", b"a") != scramble("secret", b"b")
    assert b"secret" not in scramble("secret", b"a")
