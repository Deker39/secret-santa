from draw import create_secret_draw

names = ["Алексей", "Лена", "Валентин", "Карина", "Анастасия", "Денис"]
fixed = {"Валентин": "Алексей"}
forbidden = {
    ("Карина", "Валентин"),
    ("Лена", "Алексей"),
    ("Анастасия", "Денис"),
    ("Валентин", "Карина"),
    ("Алексей", "Лена"),
    ("Денис", "Анастасия"),
}

result = create_secret_draw(names, forbidden, fixed)

assert result["Валентин"] == "Алексей"
assert all(giver != receiver for giver, receiver in result.items())
assert len(set(result.values())) == len(names)
assert all((giver.casefold(), receiver.casefold()) not in
           {(a.casefold(), b.casefold()) for a, b in forbidden}
           for giver, receiver in result.items())
assert set(result) == set(names)
print("PASS: all six participants assigned exactly once.")
print("PASS: fixed pair Валентин → Алексей.")
print("PASS: all six forbidden pairs respected.")
print("One valid draw:")
for giver, receiver in result.items():
    print(f"{giver} → {receiver}")
