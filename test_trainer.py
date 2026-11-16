import random
import re
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from questions import CATEGORIES, Generator, parse_answer
from storage import Storage, summarize
from training import Adaptive, Mode, PRACTICE, PRESETS, Round


class QuestionsTest(unittest.TestCase):
    def test_exact_and_rejected_answers(self):
        for raw in ("0.75", "+.750", "3/4", " 6/8 "):
            self.assertEqual(parse_answer(raw), Fraction(3, 4))
        self.assertEqual(parse_answer("−12.5% ", percent=True), Fraction(-25, 2))
        for raw in ("", "0/0", "1e3", "3 + 4", "nan", "12%", "9" * 41):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_answer(raw)

    def test_generated_questions_have_correct_answers(self):
        generator = Generator(random.Random(113))
        for category in CATEGORIES:
            for level in (1, 2, 3):
                for _ in range(100):
                    question = generator.build(category, level)
                    with self.subTest(question=question.prompt):
                        self.assertEqual(question.answer, self.solve(question.prompt, category))
                        self.assertTrue(question.check(question.answer_text))
                        self.assertFalse(question.check(str(question.answer + 1)))
                        self.assertTrue(question.explanation)

    def test_recent_prompts_and_sprint_ranges(self):
        generator = Generator(random.Random(12))
        prompts = [generator.next("Addition", 2).prompt for _ in range(100)]
        self.assertEqual(len(set(prompts)), len(prompts))
        for _ in range(100):
            a, b = map(int, generator.build("Multiplication", 2, True).prompt.split(" × "))
            self.assertTrue(2 <= a <= 12 and 2 <= b <= 100)

    @staticmethod
    def solve(prompt, category):
        if category == "Percentage change":
            start, end = map(int, prompt.splitlines()[0].removeprefix("From ").split(" to "))
            return Fraction(100 * (end - start), start)
        if category == "Percentages":
            percent, base = map(int, prompt.split("% of "))
            return Fraction(percent * base, 100)
        if category == "Ratios":
            total, left, right = map(int, re.findall(r"\d+", prompt))
            return Fraction(total * left, left + right)
        if category == "Mixed":
            a, b, c, d = map(int, re.findall(r"\d+", prompt))
            return (a - b) * c + d
        if category == "Estimation":
            rule, prompt = prompt.splitlines()
            unit = int(rule.split()[5].rstrip(","))
            a, operator, b = prompt.split()
            a, b = (int((Fraction(int(value), unit) + Fraction(1, 2))) * unit for value in (a, b))
            return a + b if operator == "+" else a * b
        a, operator, b = prompt.split()
        a, b = Fraction(a), Fraction(b)
        operations = {"+": lambda: a + b, "−": lambda: a - b,
                      "×": lambda: a * b, "÷": lambda: a / b}
        return operations[operator]()


class AdaptiveTest(unittest.TestCase):
    def test_starting_balance_and_promotion(self):
        adaptive = Adaptive(random.Random(1))
        self.assertEqual({adaptive.weight(category) for category in CATEGORIES}, {2})
        self.assertEqual({adaptive.choose()[1] for _ in range(30)}, {2})
        for _ in range(9):
            adaptive.record("Addition", 2, True, 4)
        self.assertEqual(adaptive.levels["Addition"], 2)
        adaptive.record("Addition", 2, True, 4)
        self.assertEqual(adaptive.levels["Addition"], 3)

    def test_slow_correct_answers_and_repeated_misses(self):
        adaptive = Adaptive(random.Random(2))
        for _ in range(10):
            adaptive.record("Addition", 2, True, 30)
            adaptive.record("Division", 2, False, 15)
            adaptive.record("Fractions", 2, True, 9)
        self.assertEqual(adaptive.levels["Addition"], 2)
        self.assertEqual(adaptive.levels["Division"], 1)
        self.assertGreater(adaptive.weight("Addition"), adaptive.weight("Fractions"))
        for _ in range(9):
            adaptive.record("Division", 1, False, 8)
        self.assertGreater(adaptive.weight("Division"), adaptive.weight("Fractions"))
        self.assertEqual({adaptive.choose()[0] for _ in range(800)}, set(CATEGORIES))


class RoundTest(unittest.TestCase):
    def test_deadline_and_scoring(self):
        now = [100]
        run = Round(PRESETS[0], clock=lambda: now[0])
        run.record(True)
        run.record(False)
        self.assertEqual(run.score, 0)
        self.assertFalse(run.finished(579.99))
        now[0] = 580
        self.assertTrue(run.finished())
        self.assertEqual(run.remaining(), 0)

    def test_question_limit_and_sprint(self):
        run = Round(Mode("Custom timed test", 360, 2))
        self.assertFalse(run.finished())
        run.record(True)
        run.record(False)
        self.assertTrue(run.finished())
        sprint = Round(PRESETS[-1])
        sprint.record(False)
        sprint.record(True)
        self.assertEqual(sprint.score, 1)
        self.assertFalse(sprint.finished())


class StorageTest(unittest.TestCase):
    def test_persistence_statistics_and_separation(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "nested" / "progress.sqlite3"
            storage = Storage(path)
            question = Generator(random.Random(4)).build("Division", 2)
            practice = storage.start(PRACTICE)
            exam = storage.start(PRESETS[0])
            early = storage.start(PRESETS[0])
            storage.record(practice, question, question.answer_text, True, 4)
            storage.record(practice, question, "0", False, 12)
            storage.record(exam, question, "0", False, 8)
            storage.finish(practice, "completed", 1)
            storage.finish(exam, "completed", -1)
            storage.finish(early, "ended", 0)
            storage.db.close()
            storage = Storage(path)
            try:
                self.assertEqual(summarize(storage.attempts()), (3, 1 / 3, 8, 8))
                self.assertEqual(summarize(storage.attempts(adaptive_only=True)), (2, .5, 8, 8))
                self.assertEqual(len(storage.attempts(session=exam)), 1)
                self.assertEqual(storage.sessions()[0]["status"], "ended")
                self.assertEqual(storage.bests()[0]["best"], -1)
                self.assertEqual(storage.mistakes()[0]["seconds"], 12)
            finally:
                storage.db.close()


if __name__ == "__main__":
    unittest.main()
