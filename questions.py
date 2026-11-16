"""Exact arithmetic, question generation and mental calculation techniques."""
from dataclasses import dataclass
from fractions import Fraction
from math import lcm
import random
import re

CATEGORIES = (
    "Addition", "Subtraction", "Multiplication", "Division", "Decimals",
    "Fractions", "Percentages", "Percentage change", "Ratios", "Estimation", "Mixed",
)
BASIC = CATEGORIES[:4]
TECHNIQUES = {
    "Addition": ("Use round numbers", "47 + 38 = 47 + 40 − 2 = 85."),
    "Subtraction": ("Use complements", "Count up from 78 to 100 (+22), then to 143 (+43). The difference is 65."),
    "Multiplication": ("Split the multiplier", "27 × 14 = 27 × 10 + 27 × 4 = 378."),
    "Division": ("Reverse multiplication", "For 252 ÷ 14, find 14 × 18 by subtracting 28 from 280."),
    "Decimals": ("Scale both numbers", "For 3.7 + 1.6, add 37 and 16, then divide by 10."),
    "Fractions": ("Find a common denominator", "1/4 + 1/6 = 3/12 + 2/12 = 5/12. Also, 1/8 = 0.125 and 3/8 = 0.375."),
    "Percentages": ("Build from 10% and 1%", "17% of 200 is (10 + 5 + 2)% of 200 = 20 + 10 + 4 = 34."),
    "Percentage change": ("Use the starting value as the base", "From 80 to 92, the increase is 12/80 = 15%."),
    "Ratios": ("Find one share", "Split 56 in a 3:4 ratio. One share is 56 ÷ 7 = 8, so the first part is 24."),
    "Estimation": ("Round at the requested step", "To estimate 48 × 32 by rounding each to tens, use 50 × 30 = 1,500."),
    "Mixed": ("Work in order", "For (35 − 11) × 3 + 7, do the brackets first, then multiply, then add."),
}
EXTRA_TIPS = (
    ("Multiply by 11", "46 × 11 = 460 + 46 = 506. This handles carries automatically."),
    ("Multiply by 25", "48 × 25 = 48 × 100 ÷ 4 = 1,200."),
    ("Square a number ending in 5", "65² = 6 × 7 × 100 + 25 = 4,225."),
)
NUMBER = re.compile(r"[+-]?(?:[0-9]+/[1-9][0-9]*|[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")

def parse_answer(raw, percent=False):
    value = raw.strip().replace("−", "-")
    if percent:
        value = value.removesuffix("%").rstrip()
    if len(value) > 40 or not NUMBER.fullmatch(value):
        raise ValueError("Enter an integer, decimal or fraction such as 3/4.")
    return Fraction(value)

@dataclass(frozen=True)
class Question:
    category: str
    level: int
    prompt: str
    answer: Fraction
    explanation: str

    @property
    def answer_text(self):
        return str(self.answer) + ("%" if self.category == "Percentage change" else "")

    def check(self, raw):
        return parse_answer(raw, self.category == "Percentage change") == self.answer

class Generator:
    def __init__(self, rng=None):
        self.rng = rng or random.Random()
        self.recent = []

    def next(self, category, level, sprint=False):
        for _ in range(30):
            question = self.build(category, level, sprint)
            if question.prompt not in self.recent:
                break
        self.recent = (self.recent + [question.prompt])[-100:]
        return question

    def build(self, category, level, sprint=False):
        draw = self.rng.randint
        choose = self.rng.choice
        a, b = (draw(2, (30, 100, 999)[level - 1]) for _ in range(2))
        x = draw(2, (12, 25, 99)[level - 1])
        y = draw(2, (9, 15, 35)[level - 1])
        if sprint:
            a, b, x, y = draw(2, 100), draw(2, 100), draw(2, 12), draw(2, 100)
        if category == "Addition":
            tens, rest = divmod(b, 10)
            prompt, answer = f"{a} + {b}", a + b
            steps = f"{a} + {tens * 10} + {rest}"
        elif category == "Subtraction":
            prompt, answer = f"{a + b} − {b}", a
            steps = f"Count from {b} up to {a + b}. The difference is {a}"
        elif category == "Multiplication":
            tens, rest = divmod(y, 10)
            prompt, answer = f"{x} × {y}", x * y
            steps = f"{x} × {tens * 10} + {x} × {rest}"
        elif category == "Division":
            prompt, answer = f"{x * y} ÷ {x}", y
            steps = f"{x} × {y} = {x * y}, so the quotient is {y}"
        elif category == "Decimals":
            scale = 10 if level < 3 else 100
            digits = 1 if scale == 10 else 2
            subtract = level > 1 and self.rng.choice((True, False))
            sign = "−" if subtract else "+"
            prompt = f"{a / scale:.{digits}f} {sign} {b / scale:.{digits}f}"
            answer = Fraction(a - b if subtract else a + b, scale)
            steps = f"({a} {sign} {b}) ÷ {scale}"
        elif category == "Fractions":
            d = choose((3, 4, 5, 8, 10, 12))
            e = choose((d, 2 * d)) if level < 3 else choose((4, 6, 8, 10, 12))
            n, m = draw(1, d - 1), draw(1, e - 1)
            common = lcm(d, e)
            left, right = n * (common // d), m * (common // e)
            subtract = level > 1 and choose((True, False))
            sign = "−" if subtract else "+"
            prompt = f"{n}/{d} {sign} {m}/{e}"
            answer = Fraction(left - right if subtract else left + right, common)
            steps = f"{left}/{common} {sign} {right}/{common}"
        elif category == "Percentages":
            percent = choose((5, 10, 20, 25, 50)) if level == 1 else draw(2, 85)
            base = x * (10 if level < 3 else 4)
            prompt, answer = f"{percent}% of {base}", Fraction(percent * base, 100)
            steps = f"{base} × {percent} ÷ 100"
        elif category == "Percentage change":
            base = x * (10 if level == 1 else 20)
            percent = choose((-30, -20, -10, 10, 20, 30)) if level < 3 else draw(2, 19) * choose((-5, 5))
            new = base * (100 + percent) // 100
            prompt, answer = f"From {base} to {new}\nSigned percentage change (%)?", percent
            steps = f"({new} − {base}) ÷ {base} × 100"
        elif category == "Ratios":
            left, right = draw(2, 3 + 2 * level), draw(2, 3 + 2 * level)
            total = (left + right) * x
            prompt, answer = f"Split {total} in the ratio {left}:{right}.\nWhat is the first share?", left * x
            steps = f"{total} ÷ ({left} + {right}) × {left}"
        elif category == "Estimation":
            unit = 100 if level == 3 else 10
            low = 12 if unit == 10 else 120
            a, b = draw(low, low * (4 + level)), draw(low, low * (4 + level))
            first, second = ((value + unit // 2) // unit * unit for value in (a, b))
            sign = "+" if level == 1 else "×"
            prompt = f"Round each to the nearest {unit}, then calculate.\n{a} {sign} {b}"
            answer = first + second if level == 1 else first * second
            steps = f"{first} {sign} {second} (round halfway up)"
        elif category == "Mixed":
            prompt, answer = f"({a + b} − {b}) × {y} + {x}", a * y + x
            steps = f"{a} × {y} + {x}"
        else:
            raise ValueError(f"Unknown category {category}")
        answer = Fraction(answer)
        if category == "Percentage change":
            explanation = f"{steps} = {answer}%"
        elif category in ("Division", "Subtraction", "Estimation"):
            explanation = f"{steps}. Answer {answer}."
        else:
            explanation = f"{steps} = {answer}"
        return Question(category, level, prompt, answer, explanation)
