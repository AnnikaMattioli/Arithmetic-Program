"""Adaptive selection and timed session rules independent of Tkinter."""
from collections import defaultdict
from dataclasses import dataclass
from statistics import median
import random
import time

from questions import BASIC, CATEGORIES

TARGETS = (6, 10, 16)

@dataclass(frozen=True)
class Mode:
    name: str
    seconds: int = 0
    limit: int = 0
    level: int = 2
    categories: tuple = CATEGORIES
    penalty: int = 0
    sprint: bool = False
    adaptive: bool = False

    @property
    def key(self):
        return f"{self.name}|{self.seconds}|{self.limit}|{self.level}"

PRACTICE = Mode("Adaptive practice", adaptive=True)
PRESETS = (
    Mode("Optiver-style", 480, 80, categories=CATEGORIES[:7], penalty=1),
    Mode("Flow Traders-style", 360, 60, categories=CATEGORIES[:6], penalty=1),
    Mode("Flow Traders 75-in-10 practice", 600, 75, categories=CATEGORIES[:6], penalty=1),
    Mode("Zetamac-style sprint", 120, categories=BASIC, sprint=True),
)

class Adaptive:
    def __init__(self, rng=None):
        self.rng = rng or random.Random()
        self.levels = dict.fromkeys(CATEGORIES, 2)
        self.history = defaultdict(list)
        self.at_current_level = dict.fromkeys(CATEGORIES, 0)

    def record(self, category, level, correct, seconds):
        recent = self.history[category, level]
        recent.append((correct, seconds))
        if len(recent) > 20:
            del recent[0]
        if self.levels[category] != level:
            return
        self.at_current_level[category] += 1
        if self.at_current_level[category] < 10:
            return
        sample = recent[-10:]
        accuracy = sum(correct for correct, _ in sample) / len(sample)
        pace = median(seconds for _, seconds in sample)
        if accuracy >= .9 and pace <= TARGETS[level - 1] and level < 3:
            self.levels[category] += 1
            self.at_current_level[category] = 0
        elif accuracy <= .5 and level > 1:
            self.levels[category] -= 1
            self.at_current_level[category] = 0

    def weight(self, category):
        level = self.levels[category]
        sample = self.history[category, level][-12:]
        if not sample:
            return 2.0
        errors = sum(not correct for correct, _ in sample) / len(sample)
        correct_times = [seconds for correct, seconds in sample if correct]
        pace = median(correct_times) if correct_times else TARGETS[level - 1]
        slow = min(1.5, max(0, pace / TARGETS[level - 1] - 1))
        return 1 + (4 * errors + 2 * slow) * len(sample) / (len(sample) + 4)

    def choose(self, categories=CATEGORIES):
        category, = self.rng.choices(categories, [self.weight(c) for c in categories])
        return category, self.levels[category]

class Round:
    def __init__(self, mode, clock=time.monotonic):
        self.mode = mode
        self.clock = clock
        self.started = self.clock()
        self.shown = self.started
        self.deadline = self.started + mode.seconds if mode.seconds else None
        self.attempted = self.correct = self.errors = 0

    def remaining(self, now=None):
        if self.deadline is None:
            return None
        now = self.clock() if now is None else now
        return max(0, self.deadline - now)

    def finished(self, now=None):
        return self.remaining(now) == 0 or bool(self.mode.limit and self.attempted >= self.mode.limit)

    def record(self, correct):
        self.attempted += 1
        self.correct += int(correct)
        self.errors += int(not correct)

    @property
    def score(self):
        return self.correct - self.mode.penalty * self.errors
