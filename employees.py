import csv
import os
import random
from datetime import date, timedelta
from pathlib import Path

import psycopg
from dotenv import load_dotenv

load_dotenv()
CSV_FILE = Path("data/employees.csv")
COLUMNS = ["emp_id", "name", "username", "department", "title", "band", "salary",
           "pay_type", "manager_username", "joining_date", "leave_total",
           "leave_used", "self_rating", "manager_rating"]


def connect():
    return psycopg.connect(os.environ["DB_URL"])


# make 30 fake employees
def make_csv():
    random.seed(42)
    people = [  # name, username, department, title, band, manager
        ("Arun Mehta", "arun", "Leadership", "CEO", "L4", ""),
        ("Grace Kim", "grace", "Engineering", "Engineering Director", "L3", "arun"),
        ("David Cole", "david", "HR", "HR Director", "L3", "arun"),
        ("Meera Shah", "meera", "Engineering", "Engineering Manager", "L2", "grace"),
        ("Carlos Ruiz", "carlos", "Engineering", "Data Manager", "L2", "grace"),
        ("Priya Nair", "priya", "HR", "HR Manager", "L2", "david"),
        ("Ravi Kumar", "ravi", "Engineering", "Intern", "L1", "meera"),
    ]
    names = ("Asha Ben Chen Dina Eli Farah Gabe Hana Ivan Jade Kofi Lena Marco Nia Omar "
             "Paula Quinn Rosa Sam Tara Uma Victor Wen").split()
    for i, first in enumerate(names):
        manager, department, title = [
            ("meera", "Engineering", "Software Engineer"),
            ("carlos", "Engineering", "Data Analyst"),
            ("priya", "HR", "HR Associate")][i % 3]
        people.append((f"{first} Demo", first.lower(), department, title, "L1", manager))

    pay = {"L4": (250000, 300000), "L3": (170000, 210000),
           "L2": (110000, 140000), "L1": (65000, 95000)}
    CSV_FILE.parent.mkdir(exist_ok=True)
    with CSV_FILE.open("w", newline="") as f:
        out = csv.writer(f)
        out.writerow(COLUMNS)
        for n, (name, username, department, title, band, manager) in enumerate(people, 1):
            hourly = title == "Intern"
            salary = random.randint(20, 25) if hourly else random.randrange(*pay[band], 1000)
            joined = date(2019, 1, 1) + timedelta(days=random.randrange(2800))
            out.writerow([f"NC{n:03}", name, username, department, title, band, salary,
                          "hourly" if hourly else "yearly", manager, joined, 18,
                          random.randrange(12), random.randint(3, 5), random.randint(2, 5)])


# load the CSV into its own table
def load():
    with connect() as db, CSV_FILE.open() as f:
        db.execute("DROP TABLE IF EXISTS employees")
        db.execute("""CREATE TABLE employees (
            emp_id text, name text, username text PRIMARY KEY, department text,
            title text, band text, salary int, pay_type text, manager_username text,
            joining_date date, leave_total int, leave_used int,
            self_rating int, manager_rating int)""")
        for row in csv.DictReader(f):
            db.execute(f"INSERT INTO employees VALUES ({','.join(['%s'] * len(COLUMNS))})",
                       [row[c] for c in COLUMNS])


# only fetch rows this user is allowed to see
def fetch(user, role, person):
    person = person.strip().lower() or "me"
    where, values = "(%s OR username = %s OR manager_username = %s)", [role in ("hr", "ceo"), user, user]
    if person == "team":
        where += " AND manager_username = %s"
        values.append(user)
    elif person != "all":
        name = user if person == "me" else person
        where += " AND (username = %s OR lower(name) = %s)"
        values += [name, name]
    with connect() as db:
        rows = db.execute(f"SELECT {','.join(COLUMNS)} FROM employees WHERE {where} ORDER BY emp_id",
                          values).fetchall()
        result = [dict(zip(COLUMNS, row)) for row in rows]
        # leave booked in the app also counts
        if result and db.execute("SELECT to_regclass('leave_requests')").fetchone()[0]:
            for r in result:
                r["leave_used"] += db.execute("SELECT count(*) FROM leave_requests WHERE employee = %s",
                                              (r["username"],)).fetchone()[0]
    return result


# build the reply in code, so the AI never sees the data
def records(user, role, person, field):
    rows = fetch(user, role, person)
    if not rows:
        return "I can't find a record that you're allowed to see."
    lines = []
    for r in rows:
        unit = "per hour" if r["pay_type"] == "hourly" else "per year"
        facts = {
            "salary": f"salary ${r['salary']:,} {unit}",
            "rating": f"self rating {r['self_rating']}/5, manager rating {r['manager_rating']}/5",
            "leave": f"leave left {r['leave_total'] - r['leave_used']} of {r['leave_total']}",
            "manager": f"reports to {r['manager_username'] or 'nobody'}",
            "joining": f"joined {r['joining_date']}",
            "band": f"{r['title']}, band {r['band']}",
        }
        shown = [facts[field]] if field in facts else list(facts.values())
        lines.append(f"{r['name']} ({r['emp_id']}): " + "; ".join(shown))
    return "\n".join(lines)


# create and load the data
if __name__ == "__main__":
    make_csv()
    load()
    print("30 fake employees saved to data/employees.csv and the database.")
