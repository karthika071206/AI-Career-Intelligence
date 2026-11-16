"""Aptitude questions generated with random numbers, so the correct answer is always computed, never guessed."""
import math
import random


def _fmt(x):
    if isinstance(x, float):
        return str(int(x)) if x == int(x) else f"{x:.2f}".rstrip("0").rstrip(".")
    return str(x)


def _options(correct, rng, step=None, positive=True):
    """Return (options, correct_index) with four distinct, plausible numeric options."""
    step = step or max(1, abs(correct) * 0.1)
    values = {correct}
    guard = 0
    while len(values) < 4 and guard < 200:
        guard += 1
        delta = rng.choice([-3, -2, -1, 1, 2, 3, 4]) * step
        cand = correct + delta
        if isinstance(correct, int):
            cand = int(round(cand))
        else:
            cand = round(cand, 2)
        if (not positive or cand > 0) and cand != correct:
            values.add(cand)
    opts = list(values)
    rng.shuffle(opts)
    return [_fmt(o) for o in opts], opts.index(correct)


def _q(topic, text, correct, rng, step=None, explanation=""):
    options, idx = _options(correct, rng, step)
    return {"topic": topic, "question": text, "options": options, "answer_index": idx,
            "reference": f"Correct answer: {options[idx]}. {explanation}".strip()}


def g_percentage(rng):
    p, n = rng.choice([10, 15, 20, 25, 30, 35, 40, 45, 60, 75]), rng.choice([80, 120, 160, 200, 240, 360, 400, 640])
    return _q("Percentages", f"What is {p}% of {n}?", p * n // 100, rng, 5, f"{p}/100 x {n} = {p * n // 100}.")


def g_profit(rng):
    cp, pr = rng.choice([200, 250, 400, 500, 800, 1200]), rng.choice([10, 20, 25, 30, 40])
    sp = cp * (100 + pr) // 100
    return _q("Profit and loss", f"An item bought for Rs {cp} is sold at a profit of {pr}%. What is the selling price (Rs)?", sp, rng, cp // 20, f"SP = {cp} x (100+{pr})/100 = {sp}.")


def g_ratio(rng):
    a, b = rng.choice([(2, 3), (3, 4), (3, 5), (4, 5), (2, 5), (5, 7)])
    k = rng.choice([10, 12, 15, 20, 25])
    total = (a + b) * k
    return _q("Ratio and proportion", f"Rs {total} is divided between A and B in the ratio {a}:{b}. How much does A get (Rs)?", a * k, rng, k // 2 or 1, f"A's share = {a}/{a + b} x {total} = {a * k}.")


def g_speed(rng):
    s, t = rng.choice([30, 40, 45, 50, 60, 72]), rng.choice([2, 3, 4, 5, 6])
    return _q("Speed, time and distance", f"A car travels at {s} km/h for {t} hours. How far does it travel (km)?", s * t, rng, s // 4, f"Distance = speed x time = {s} x {t} = {s * t}.")


def g_avg_speed(rng):
    d, v1, v2 = rng.choice([(60, 20, 30), (120, 40, 60), (90, 30, 45), (100, 25, 50)])
    t = d / v1 + d / v2
    correct = round(2 * d / t, 2)
    return _q("Speed, time and distance", f"A person travels {d} km at {v1} km/h and returns the same {d} km at {v2} km/h. What is the average speed for the whole trip (km/h)?", correct, rng, 2.0,
              f"Total distance {2 * d} / total time {round(t, 2)} = {correct}.")


def g_simple_interest(rng):
    p, r, t = rng.choice([1000, 2000, 5000, 8000]), rng.choice([5, 8, 10, 12]), rng.choice([2, 3, 4, 5])
    return _q("Simple interest", f"What is the simple interest on Rs {p} at {r}% per annum for {t} years (Rs)?", p * r * t // 100, rng, max(10, p * r // 200), f"SI = P x R x T / 100 = {p * r * t // 100}.")


def g_series(rng):
    kind = rng.choice(["ap", "gp", "sq"])
    if kind == "ap":
        a, d = rng.randint(2, 9), rng.randint(2, 7)
        seq = [a + i * d for i in range(5)]
        nxt, why = a + 5 * d, f"common difference {d}"
    elif kind == "gp":
        a, r = rng.randint(1, 4), rng.choice([2, 3])
        seq = [a * r ** i for i in range(5)]
        nxt, why = a * r ** 5, f"common ratio {r}"
    else:
        s = rng.randint(1, 5)
        seq = [(s + i) ** 2 for i in range(5)]
        nxt, why = (s + 5) ** 2, "perfect squares"
    return _q("Number series", f"Find the next number in the series: {', '.join(map(str, seq))}, ?", nxt, rng, 2, f"The pattern uses {why}.")


def g_work(rng):
    a, b = rng.choice([(10, 15), (12, 12), (6, 3), (20, 5), (8, 8), (15, 10), (30, 20)])
    together = round(a * b / (a + b), 2)
    return _q("Time and work", f"A can finish a job in {a} days and B in {b} days. Working together, in how many days will they finish it?", together, rng, 1.0,
              f"Combined rate = 1/{a} + 1/{b}; time = {a}x{b}/({a}+{b}) = {together}.")


def g_average(rng):
    n = rng.choice([4, 5, 6])
    nums = [rng.randint(10, 40) for _ in range(n)]
    avg = round(sum(nums) / n, 2)
    return _q("Averages", f"What is the average of {', '.join(map(str, nums))}?", avg, rng, 1.0, f"Sum {sum(nums)} / {n} = {avg}.")


def g_missing_avg(rng):
    n, avg = rng.choice([4, 5, 6]), rng.choice([20, 25, 30, 40])
    known = [avg + rng.randint(-6, 6) for _ in range(n - 1)]
    miss = avg * n - sum(known)
    if miss <= 0:
        return g_missing_avg(rng)
    return _q("Averages", f"The average of {n} numbers is {avg}. If {n - 1} of the numbers are {', '.join(map(str, known))}, what is the remaining number?", miss, rng, 2, f"Total {avg * n} minus known sum {sum(known)} = {miss}.")


def g_arrangements(rng):
    n = rng.choice([4, 5, 6])
    return _q("Permutations", f"In how many different ways can {n} people stand in a row?", math.factorial(n), rng, math.factorial(n) // 6, f"{n}! = {math.factorial(n)}.")


def g_combinations(rng):
    n, r = rng.choice([(5, 2), (6, 2), (6, 3), (7, 2), (8, 2)])
    return _q("Combinations", f"In how many ways can a committee of {r} be chosen from {n} people?", math.comb(n, r), rng, 2, f"C({n},{r}) = {math.comb(n, r)}.")


def g_probability(rng):
    r, b = rng.choice([(3, 5), (2, 6), (4, 4), (5, 5), (1, 3)])
    num, den = r, r + b
    g = math.gcd(num, den)
    correct = f"{num // g}/{den // g}"
    pool = {correct}
    while len(pool) < 4:
        x, y = rng.randint(1, 6), rng.randint(2, 12)
        if x < y:
            gg = math.gcd(x, y)
            pool.add(f"{x // gg}/{y // gg}")
    opts = list(pool)
    rng.shuffle(opts)
    return {"topic": "Probability", "question": f"A bag has {r} red and {b} blue balls. One ball is picked at random. What is the probability that it is red?",
            "options": opts, "answer_index": opts.index(correct), "reference": f"Correct answer: {correct}. Favourable {r} out of {r + b} total balls."}


def g_age(rng):
    child = rng.randint(5, 12)
    mult = rng.choice([3, 4])
    gap = rng.choice([2, 3, 5, 10])
    parent = child * mult
    return _q("Ages", f"A father is {mult} times as old as his son. The son is {child} years old. How old will the father be in {gap} years?", parent + gap, rng, 2, f"Father now = {mult} x {child} = {parent}; in {gap} years = {parent + gap}.")


def g_discount(rng):
    mp, d = rng.choice([500, 800, 1000, 1500, 2000]), rng.choice([10, 20, 25, 30])
    return _q("Discounts", f"A product marked at Rs {mp} is sold at a {d}% discount. What is the price paid (Rs)?", mp * (100 - d) // 100, rng, mp // 20, f"{mp} x (100-{d})/100 = {mp * (100 - d) // 100}.")


LOGIC = [
    ("Logical reasoning", "All engineers are problem solvers. Some problem solvers are artists. Which statement must be true?",
     ["All artists are engineers", "Some engineers may be artists", "No engineer is an artist", "All problem solvers are engineers"], 1,
     "Only the possibility that some engineers are artists is consistent with the statements."),
    ("Logical reasoning", "Find the odd one out: Python, Java, Linux, C++",
     ["Python", "Java", "Linux", "C++"], 2, "Linux is an operating system; the others are programming languages."),
    ("Logical reasoning", "If MONDAY is coded as NPOEBZ (each letter +1), how is FRIDAY coded?",
     ["GSJEBZ", "GSJEAZ", "ESHCZX", "GSIEBZ"], 0, "Shift each letter forward by one: F->G, R->S, I->J, D->E, A->B, Y->Z."),
    ("Logical reasoning", "Pointing to a photo, Asha says, 'He is the son of my mother's only brother.' How is he related to Asha?",
     ["Brother", "Cousin", "Uncle", "Nephew"], 1, "Her mother's brother's son is her maternal cousin."),
    ("Logical reasoning", "A is taller than B. C is shorter than B. D is taller than A. Who is the shortest?",
     ["A", "B", "C", "D"], 2, "Order: D > A > B > C, so C is the shortest."),
    ("Logical reasoning", "Which number does not belong: 2, 3, 5, 9, 11, 13?",
     ["2", "5", "9", "13"], 2, "All others are prime; 9 is not."),
    ("Logical reasoning", "Five people sit in a row. P is left of Q, R is right of Q, S is left of P and T is right of R. Who is in the middle?",
     ["P", "Q", "R", "S"], 1, "Order is S, P, Q, R, T so Q sits in the middle."),
    ("Logical reasoning", "Statement: Every employee with a laptop works remotely. Rita works remotely. Conclusion: Rita has a laptop. Is the conclusion valid?",
     ["Always valid", "Not necessarily valid", "Always invalid", "Cannot be a statement"], 1, "Remote work does not prove she has a laptop (the rule only runs one way)."),
]

GENERATORS = [g_percentage, g_profit, g_ratio, g_speed, g_avg_speed, g_simple_interest, g_series, g_work,
              g_average, g_missing_avg, g_arrangements, g_combinations, g_probability, g_age, g_discount]


def generate_aptitude(count, rng=None):
    """Return ``count`` unique aptitude MCQs (computed answers + logical reasoning bank)."""
    rng = rng or random.Random()
    out, seen = [], set()
    logic = LOGIC[:]
    rng.shuffle(logic)
    logic_n = min(len(logic), max(2, count // 5))
    for topic, text, options, idx, ref in logic[:logic_n]:
        out.append({"topic": topic, "question": text, "options": list(options), "answer_index": idx, "reference": f"Correct answer: {options[idx]}. {ref}"})
        seen.add(text)
    attempts = 0
    while len(out) < count and attempts < count * 60:
        attempts += 1
        item = GENERATORS[len(out) % len(GENERATORS)](rng)
        if item["question"] in seen or len(set(item["options"])) < 4:
            continue
        seen.add(item["question"])
        out.append(item)
    rng.shuffle(out)
    return out[:count]
