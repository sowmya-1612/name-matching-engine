"""
Generates a synthetic 'police records' dataset for demo purposes.
No real personal data is used. Names are drawn from common Indian
name components with intentional misspellings/transliteration
variants injected, to realistically exercise the fuzzy + phonetic
matching engine.
"""
import csv
import random
from pathlib import Path

FIRST_NAMES = [
    "Mohammed", "Mohamed", "Muhammad", "Rahul", "Rahool", "Suresh", "Suraj",
    "Anjali", "Anjaly", "Priya", "Preeya", "Kiran", "Kieran", "Vikram",
    "Vikrum", "Sanjay", "Sanjai", "Deepak", "Deepuk", "Farhan", "Farhaan",
    "Asha", "Aasha", "Ravi", "Ravee", "Imran", "Imraan", "Lakshmi", "Lakshmee",
    "Arjun", "Arjoon", "Nisha", "Neesha", "Kavya", "Kaviya", "Salman", "Salmaan",
]

LAST_NAMES = [
    "Khan", "Kahn", "Sharma", "Sharmaa", "Reddy", "Reddi", "Iyer", "Iyar",
    "Patel", "Pattel", "Nair", "Nayar", "Gupta", "Guptaa", "Singh", "Sinh",
    "Rao", "Raoo", "Verma", "Varma", "Hussain", "Hussein", "Pillai", "Pilai",
]

CITIES = ["Hyderabad", "Secunderabad", "Warangal", "Vijayawada", "Vizag", "Karimnagar"]
GENDERS = ["M", "F"]


def random_dob(rng: random.Random) -> str:
    year = rng.randint(1965, 2005)
    month = rng.randint(1, 12)
    day = rng.randint(1, 28)
    return f"{year:04d}-{month:02d}-{day:02d}"


def generate(n: int = 250, seed: int = 42, out_path: str = "data/sample_records.csv"):
    rng = random.Random(seed)
    rows = []
    for i in range(1, n + 1):
        fn = rng.choice(FIRST_NAMES)
        ln = rng.choice(LAST_NAMES)
        rows.append({
            "id_number": f"PR{i:05d}",
            "name": f"{fn} {ln}",
            "dob": random_dob(rng),
            "gender": rng.choice(GENDERS),
            "address": f"{rng.randint(1,200)} {rng.choice(['Main Rd','Gandhi Nagar','MG Road','Tank Bund Rd','Jubilee Hills'])}, {rng.choice(CITIES)}",
            "case_type": rng.choice(["Theft", "Missing Person", "Fraud", "Assault", "Cybercrime", "Traffic Violation"]),
        })

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    return out_path


if __name__ == "__main__":
    path = generate()
    print(f"Wrote synthetic dataset to {path}")
