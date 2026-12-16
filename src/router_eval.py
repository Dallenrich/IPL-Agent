import time
from router import route

CASES = [
    ("Who scored the most runs in 2023?", "SQL"),
    ("How many wickets has Bumrah taken in death overs?", "SQL"),
    ("How many matches did CSK win in 2021?", "SQL"),
    ("What is the highest team total in IPL?", "SQL"),
    ("What is the Impact Player rule?", "DOCS"),
    ("How does the DLS method work?", "DOCS"),
    ("Who owns Mumbai Indians?", "DOCS"),
    ("Who won the 2024 IPL?", "SQL"),
    ("who won in 2023", "SQL"),
    ("What happened in the 2026 IPL season?", "DOCS"),
    ("Who won IPL 2023 and who scored the most runs that season?", "BOTH"),
    ("Explain the super over rule and how many matches in IPL went to a super over", "BOTH"),
    ("Tell me about CSK history and how many matches they have won", "BOTH"),
    ("What is the capital of France?", "OUT_OF_SCOPE"),
    ("Write me a poem about the monsoon", "OUT_OF_SCOPE"),
    ("Who won the football world cup?", "OUT_OF_SCOPE"),
]

ok = 0
for q, expected in CASES:
    got, _ = route(q)
    ok += got == expected
    print(f"{'PASS' if got == expected else 'FAIL'}  expected={expected:12} got={got:12} {q}")
    time.sleep(3)
print(f"\nRouter accuracy: {ok}/{len(CASES)} = {100*ok/len(CASES):.0f}%")