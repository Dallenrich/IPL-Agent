import time
from rag import retrieve

CASES = [
    {"q": "What is the DLS method?",                    "title": "Duckworth–Lewis–Stern method"},
    {"q": "What is a super over?",                      "title": "Super Over"},
    {"q": "Who won the 2023 IPL final?",                "title": "2023 Indian Premier League"},
    {"q": "who won in 2023",                            "title": "2023 Indian Premier League"},   # ambiguous phrasing
    {"q": "Who won IPL 2024?",                          "title": "2024 Indian Premier League"},
    {"q": "How many teams played in IPL 2025?",         "title": "2025 Indian Premier League"},
    {"q": "What happened in the 2026 IPL season?",      "title": "2026 Indian Premier League"},
    {"q": "What is the Impact Player rule?",            "title": "Indian Premier League", "keyword": "impact player"},
    {"q": "Tell me about the Chennai Super Kings history", "title": "Chennai Super Kings"},
    {"q": "Which franchise is Mumbai Indians owned by?",   "title": "Mumbai Indians"},
    {"q": "When was RCB founded and who owns it?",         "title": "Royal Challengers Bengaluru"},
    {"q": "How is the target calculated after a rain delay?", "title": "Duckworth–Lewis–Stern method"},
]

OUT_OF_SCOPE = [
    "What is the capital of France?",
    "How do I bake a chocolate cake?",
    "Who won the football world cup?",
]

def is_hit(chunk, case):
    if chunk["title"] != case["title"]:
        return False
    kw = case.get("keyword")
    return (kw in chunk["text"].lower()) if kw else True

def main():
    hit1 = hit4 = 0
    for case in CASES:
        hits = retrieve(case["q"], k=4)
        rank = next((i + 1 for i, (_, c) in enumerate(hits) if is_hit(c, case)), None)
        hit1 += rank == 1
        hit4 += rank is not None
        top = hits[0][0]
        print(f"rank={rank}  top_score={top:.3f}  {case['q']}")
        if rank != 1:
            print("   retrieved:", [c["title"] for _, c in hits])
        time.sleep(1)

    n = len(CASES)
    print(f"\nhit@1: {hit1}/{n} = {100*hit1/n:.0f}%")
    print(f"hit@4: {hit4}/{n} = {100*hit4/n:.0f}%")

    print("\nOut-of-scope top scores:")
    for q in OUT_OF_SCOPE:
        print(f"  {retrieve(q, k=1)[0][0]:.3f}  {q}")
        time.sleep(1)

if __name__ == "__main__":
    main()