"""Tkinter entry point for Quant Arithmetic."""
from collections import defaultdict
from math import ceil
import random
import sqlite3
import sys
import tkinter as tk
from tkinter import messagebox, ttk

from questions import CATEGORIES, EXTRA_TIPS, Generator, TECHNIQUES
from storage import Storage, summarize
from training import Adaptive, Mode, PRACTICE, PRESETS, Round

BG = "#edf2f6"
INK = "#14283b"
MUTED = "#4c6376"
ACCENT = "#08796f"
NAV = "#14283b"
FONT = "TkDefaultFont"

class Trainer:
    def __init__(self, root, storage):
        self.root = root
        self.storage = storage
        self.generator = Generator()
        self.adaptive = Adaptive()
        self.round = None
        self.timer_job = None
        self.rng = random.Random()
        for row in storage.attempts(adaptive_only=True):
            self.adaptive.record(row["category"], row["level"], row["correct"], row["seconds"])

        root.title("Quant Arithmetic")
        root.geometry("1030x760")
        root.minsize(760, 560)
        root.configure(bg=BG)
        root.protocol("WM_DELETE_WINDOW", self.close)
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("TFrame", background=BG)
        style.configure("TLabel", background=BG, foreground=INK, font=(FONT, 12))
        style.configure("TButton", padding=(12, 7), font=(FONT, 11))
        style.configure("Accent.TButton", background=ACCENT, foreground="white")
        style.map("Accent.TButton", background=[("active", "#05655d")])
        style.configure("TEntry", padding=6)
        style.configure("Treeview", rowheight=26, font=(FONT, 11))

        self.nav = tk.Frame(root, bg=NAV, padx=20, pady=12)
        self.nav.pack(fill="x")
        tk.Label(self.nav, text="Quant Arithmetic", bg=NAV, fg="white",
                 font=(FONT, 16, "bold")).pack(side="left", padx=(0, 16))
        self.nav_buttons = []
        for name, page in (("Train", self.home), ("Progress", self.progress),
                           ("Mistakes", self.mistakes), ("Techniques", self.techniques)):
            button = ttk.Button(self.nav, text=name, command=page)
            button.pack(side="left", padx=3)
            self.nav_buttons.append(button)

        self.main = ttk.Frame(root, padding=(24, 18))
        self.main.pack(fill="both", expand=True)
        root.bind("<Escape>", lambda event: self.finish("ended") if self.round else None)
        modifier = "Command" if sys.platform == "darwin" else "Control"
        for key, page in enumerate((self.home, self.progress, self.mistakes, self.techniques), 1):
            root.bind(f"<{modifier}-Key-{key}>", lambda event, show=page: self.navigate(show))
        self.home()

    def navigate(self, page):
        if self.round is None:
            page()
        return "break"

    def page(self, title, subtitle=""):
        for child in self.main.winfo_children():
            child.destroy()
        self.label(self.main, title, size=24, bold=True).pack(anchor="w")
        if subtitle:
            self.label(self.main, subtitle, color=MUTED).pack(anchor="w", pady=(4, 14))

    def label(self, parent, text="", size=12, bold=False, color=INK, **options):
        return ttk.Label(parent, text=text, foreground=color,
                         font=(FONT, size, "bold" if bold else "normal"), **options)

    def home(self):
        self.page("Training", "Type an answer and press Enter. Use Esc to end a session.")
        ttk.Button(self.main, text="Start adaptive practice", style="Accent.TButton",
                   command=lambda: self.start(PRACTICE)).pack(anchor="w", pady=(0, 12))
        self.label(self.main, "Unofficial timed simulations", 16, True).pack(anchor="w", pady=(6, 5))
        for mode in PRESETS:
            row = ttk.Frame(self.main)
            row.pack(fill="x", pady=3)
            ttk.Button(row, text=mode.name, width=31,
                       command=lambda selected=mode: self.start(selected)).pack(side="left")
            length = f"{mode.limit} questions · " if mode.limit else "Unlimited questions · "
            scoring = " · +1 correct, −1 wrong" if mode.penalty else " · +1 per solved question"
            self.label(row, length + f"{mode.seconds // 60} min" + scoring,
                       color=MUTED).pack(side="left", padx=10)
        self.label(self.main, "Custom timed test", 16, True).pack(anchor="w", pady=(14, 6))
        settings = ttk.Frame(self.main)
        settings.pack(anchor="w")
        for column, (title, default, attribute) in enumerate((
            ("Seconds", "120", "custom_seconds"), ("Questions", "20", "custom_count"),
            ("Difficulty (1–3)", "2", "custom_level"),
        )):
            self.label(settings, title).grid(row=0, column=column, sticky="w", padx=(0, 12))
            entry = ttk.Entry(settings, width=12)
            entry.insert(0, default)
            entry.grid(row=1, column=column, sticky="w", padx=(0, 12))
            setattr(self, attribute, entry)
        ttk.Button(settings, text="Start custom test", command=self.custom).grid(row=1, column=3)
        self.custom_error = self.label(self.main, color="#a03232")
        self.custom_error.pack(anchor="w", pady=4)

    def custom(self):
        try:
            seconds, count, level = (int(entry.get()) for entry in
                                     (self.custom_seconds, self.custom_count, self.custom_level))
            if not (1 <= seconds <= 3600 and 1 <= count <= 500 and 1 <= level <= 3):
                raise ValueError
        except ValueError:
            self.custom_error.configure(text="Use 1–3600 seconds, 1–500 questions and difficulty 1–3.")
            return
        self.start(Mode("Custom timed test", seconds, count, level))

    def start(self, mode, category=None):
        try:
            self.session = self.storage.start(mode)
        except sqlite3.Error as error:
            messagebox.showerror("Could not start session", str(error), parent=self.root)
            return
        self.generator.recent.clear()
        self.category = category
        self.deck = []
        for button in self.nav_buttons:
            button.state(["disabled"])
        self.page(f"Practise {category.lower()}" if category else mode.name)
        top = ttk.Frame(self.main)
        top.pack(fill="x", pady=(14, 4))
        self.counter = self.label(top, color=MUTED)
        self.counter.pack(side="left")
        self.timer = self.label(top, size=21, bold=True, color=ACCENT)
        self.timer.pack(side="right")
        self.bar = ttk.Progressbar(self.main, maximum=mode.limit or mode.seconds or 100)
        if mode.seconds:
            self.bar.pack(fill="x")
        area = ttk.Frame(self.main)
        area.pack(fill="both", expand=True)
        self.prompt = self.label(area, size=26, bold=True, justify="center", anchor="center",
                                 wraplength=650)
        self.prompt.pack(pady=(52, 20), fill="x")
        self.entry = ttk.Entry(area, font=(FONT, 25), width=20, justify="center")
        self.entry.pack()
        self.entry.bind("<Return>", self.submit)
        self.entry.bind("<KP_Enter>", self.submit)
        self.feedback = self.label(area, color=MUTED, wraplength=630, justify="center")
        self.feedback.pack(pady=14)
        self.round = Round(mode)
        self.next_question()
        self.tick()

    def next_question(self):
        mode = self.round.mode
        if mode.adaptive:
            category, level = self.adaptive.choose((self.category,) if self.category else CATEGORIES)
        else:
            if not self.deck:
                self.deck = list(mode.categories)
                self.rng.shuffle(self.deck)
            category, level = self.deck.pop(), mode.level
        self.question = self.generator.next(category, level, mode.sprint)
        self.prompt.configure(text=self.question.prompt)
        count = self.round.attempted
        progress = f"Question {count + 1}"
        if mode.limit:
            progress += f" of {mode.limit}"
            self.bar["value"] = count
        if mode.adaptive:
            progress += f"  ·  {category}  ·  Difficulty {level}"
        self.counter.configure(text=progress)
        self.entry.delete(0, "end")
        self.entry.focus_set()
        self.round.shown = self.round.clock()

    def tick(self):
        self.timer_job = None
        if self.round.finished():
            self.finish("completed")
            return
        remaining = self.round.remaining()
        if remaining is not None:
            minutes, seconds = divmod(ceil(remaining), 60)
            self.timer.configure(text=f"{minutes:02d}:{seconds:02d}")
            if not self.round.mode.limit:
                self.bar["value"] = self.round.mode.seconds - remaining
            self.timer_job = self.root.after(50, self.tick)

    def submit(self, event=None):
        run = self.round
        if run is None:
            return "break"
        now = run.clock()
        if run.finished(now):
            self.finish("completed")
            return "break"
        raw = self.entry.get().strip()
        try:
            correct = self.question.check(raw)
        except ValueError as error:
            self.feedback.configure(text=str(error))
            return "break"
        try:
            self.storage.record(self.session, self.question, raw, correct, now - run.shown)
        except sqlite3.Error as error:
            self.feedback.configure(text=f"Could not save answer. Press Enter to retry. {error}")
            return "break"
        run.record(correct)
        if run.mode.adaptive:
            self.adaptive.record(self.question.category, self.question.level, correct, now - run.shown)
            self.feedback.configure(text="Correct" if correct else self.question.explanation)
        elif run.mode.sprint and not correct:
            self.feedback.configure(text="")
            self.entry.selection_range(0, "end")
            self.entry.icursor("end")
            return "break"
        else:
            self.feedback.configure(text="")
        if run.finished(now):
            self.finish("completed")
        else:
            self.next_question()
        return "break"

    def finish(self, status, closing=False):
        run = self.round
        if run.mode.adaptive or run.finished():
            status = "completed"
        try:
            self.storage.finish(self.session, status, run.score)
        except sqlite3.Error as error:
            messagebox.showerror("Could not save session result", str(error), parent=self.root)
            if self.timer_job is None and not closing and run.mode.seconds:
                self.timer_job = self.root.after(1000, self.tick)
            return False
        self.round = None
        if self.timer_job is not None:
            self.root.after_cancel(self.timer_job)
            self.timer_job = None
        if closing:
            return True
        for button in self.nav_buttons:
            button.state(["!disabled"])
        _, accuracy, average, middle = summarize(self.storage.attempts(session=self.session))
        title = "Session results" if status == "completed" else "Session ended early"
        self.page(title, run.mode.name)
        self.label(self.main, f"Score  {run.score}", size=32, bold=True, color=ACCENT).pack(anchor="w")
        detail = (f"{run.correct} correct · {run.errors} incorrect · {accuracy:.0%} accuracy\n"
                  f"{average:.1f}s average · {middle:.1f}s median response")
        if run.mode.limit:
            detail += f"\n{run.mode.limit - run.attempted} unanswered"
        self.label(self.main, detail).pack(anchor="w", pady=(12, 18))
        for text, command in (("Train again", self.home), ("Review session mistakes", self.session_mistakes),
                              ("View progress", self.progress)):
            ttk.Button(self.main, text=text, command=command).pack(anchor="w", pady=4)
        return True

    def close(self):
        if self.round is None or self.finish("ended", closing=True):
            self.storage.db.close()
            self.root.destroy()

    def table(self, parent, columns):
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True)
        tree = ttk.Treeview(frame, columns=tuple(range(len(columns))), show="headings", selectmode="browse")
        vertical = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        horizontal = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        tree.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        for index, (title, width) in enumerate(columns):
            tree.heading(index, text=title)
            tree.column(index, width=width, minwidth=width, anchor="w")
        return tree

    def progress(self):
        rows = self.storage.attempts()
        count, accuracy, average, middle = summarize(rows)
        subtitle = (f"{count:,} attempts    ·    {accuracy:.1%} accuracy    ·    "
                    f"{average:.1f}s average    ·    {middle:.1f}s median") if count else "Complete a training session to see your statistics here."
        self.page("Progress", subtitle)
        tabs = ttk.Notebook(self.main)
        tabs.pack(fill="both", expand=True, pady=(3, 0))
        overview, history, bests = (ttk.Frame(tabs, padding=12) for _ in range(3))
        tabs.add(overview, text="Skills")
        tabs.add(history, text="Session history")
        tabs.add(bests, text="Personal bests")
        groups = defaultdict(list)
        levels = defaultdict(list)
        for row in rows:
            groups[row["category"]].append(row)
            levels[row["level"]].append(row)
        qualified = [category for category in groups if len(groups[category]) >= 5]
        if qualified:
            ranked = sorted(qualified, key=lambda category: (summarize(groups[category])[1],
                                                             -summarize(groups[category])[3]))
            self.label(overview, f"Strongest: {ranked[-1]}   ·   Needs work: {ranked[0]}"
                       if len(ranked) > 1 else f"Most practised area: {ranked[0]}",
                       bold=True).pack(anchor="w", pady=(0, 8))
        metrics = ttk.Notebook(overview)
        metrics.pack(fill="both", expand=True)
        skills, difficulty = (ttk.Frame(metrics, padding=6) for _ in range(2))
        metrics.add(skills, text="By category")
        metrics.add(difficulty, text="By difficulty")
        self.skill_chart(skills, [(category, summarize(groups[category])) for category in CATEGORIES])
        self.skill_chart(difficulty, [(f"Difficulty {level}", summarize(levels[level])) for level in range(1, 4)])

        sessions = self.storage.sessions(limit=200)
        visible = [row for row in sessions if row["attempted"]][:12]
        self.label(history, "Accuracy over the latest 12 sessions with answers", bold=True).pack(anchor="w")
        self.history_chart(history, list(reversed(visible)))
        history_table = self.table(history, (("Date and time", 150), ("Mode", 225), ("Status", 100),
                                             ("Answered", 75), ("Accuracy", 75), ("Score", 65)))
        for row in sessions:
            rate = f'{row["correct"] / row["attempted"]:.0%}' if row["attempted"] else "—"
            history_table.insert("", "end", values=(row["started"], row["mode"], row["status"],
                                                     row["attempted"], rate,
                                                     row["score"] if row["score"] is not None else "—"))
        self.label(bests, "Best scores from completed timed tests, grouped by settings.", color=MUTED).pack(anchor="w", pady=(0, 8))
        best_table = self.table(bests, (("Mode", 235), ("Seconds", 90), ("Questions", 90),
                                       ("Difficulty", 90), ("Best score", 90), ("Runs", 70)))
        for row in self.storage.bests():
            _, seconds, count, level = row["mode_key"].split("|")
            best_table.insert("", "end", values=(row["mode"], seconds,
                                                  count if count != "0" else "Unlimited",
                                                  level, row["best"], row["runs"]))

    def skill_chart(self, parent, entries):
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True)
        canvas = tk.Canvas(frame, bg="white", highlightthickness=0)
        scroll = ttk.Scrollbar(frame, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        def draw(event):
            canvas.delete("all")
            left, right = 150, max(210, event.width - 215)
            canvas.create_text(10, 16, text="Skill", anchor="w", fill=MUTED, font=(FONT, 10, "bold"))
            canvas.create_text(left, 16, text="Accuracy", anchor="w", fill=MUTED, font=(FONT, 10, "bold"))
            canvas.create_text(right + 12, 16, text="Attempts / Mean / Median", anchor="w",
                               fill=MUTED, font=(FONT, 10, "bold"))
            for index, (caption, (count, rate, pace, middle)) in enumerate(entries):
                y = 43 + index * 27
                canvas.create_text(10, y, text=caption, anchor="w", fill=INK)
                canvas.create_rectangle(left, y - 6, right, y + 6, fill=BG, width=0)
                if count:
                    canvas.create_rectangle(left, y - 6, left + (right - left) * rate,
                                            y + 6, fill=ACCENT, width=0)
                text = f"{rate:>4.0%}   {count:,}   /   {pace:.1f}s   /   {middle:.1f}s" if count else "—"
                canvas.create_text(right + 12, y, text=text, anchor="w", fill=INK)
            canvas.configure(scrollregion=(0, 0, event.width, 40 + len(entries) * 27))

        canvas.bind("<Configure>", draw)

    def history_chart(self, parent, sessions):
        canvas = tk.Canvas(parent, height=118, bg="white", highlightthickness=0)
        canvas.pack(fill="x", pady=(6, 10))

        def draw(event):
            canvas.delete("all")
            if not sessions:
                canvas.create_text(15, 55, text="No answers recorded yet.", anchor="w", fill=MUTED)
                return
            for percent in (0, 50, 100):
                y = 94 - percent * .75
                canvas.create_text(6, y, text=f"{percent}%", anchor="w", fill=MUTED)
                canvas.create_line(52, y, event.width - 15, y, fill=BG)
            points = []
            for index, row in enumerate(sessions):
                x = 58 + index * (event.width - 83) / max(1, len(sessions) - 1)
                y = 94 - 75 * row["correct"] / row["attempted"]
                points.append((x, y))
            if len(points) > 1:
                canvas.create_line([coordinate for point in points for coordinate in point],
                                   fill=ACCENT, width=2)
            for x, y in points:
                canvas.create_oval(x - 3, y - 3, x + 3, y + 3, fill=ACCENT, outline="")
            canvas.create_text(56, 107, text=sessions[0]["started"][:10], anchor="w", fill=MUTED)
            if len(sessions) > 1:
                canvas.create_text(event.width - 15, 107, text=sessions[-1]["started"][:10],
                                   anchor="e", fill=MUTED)

        canvas.bind("<Configure>", draw)

    def mistakes(self, session=None):
        rows = self.storage.mistakes()
        if session is not None:
            rows = [row for row in rows if row["session_id"] == session]
        self.page("Mistake review", "Repeated and unusually slow misses appear first."
                  if rows else "There are no recorded mistakes to review.")
        if not rows:
            return
        details = ttk.Frame(self.main)
        details.pack(side="bottom", fill="x", pady=(12, 0))
        explanation = self.label(details, wraplength=660, justify="left")
        explanation.pack(anchor="w")
        similar = ttk.Button(details, text="Practise this category", style="Accent.TButton")
        similar.pack(anchor="w", pady=(8, 0))
        tree = self.table(self.main, (("Question", 270), ("Category", 130), ("Your answer", 100),
                                      ("Correct answer", 110), ("Time", 75)))
        for index, row in enumerate(rows):
            tree.insert("", "end", iid=str(index), values=(row["prompt"].replace("\n", "  "),
                        row["category"], row["answer"], row["expected"], f'{row["seconds"]:.1f}s'))

        def select(event=None):
            selected = tree.selection()
            if selected:
                row = rows[int(selected[0])]
                name, tip = TECHNIQUES[row["category"]]
                explanation.configure(text=f'{row["prompt"]}\nYour answer: {row["answer"]}  ·  '
                                           f'Correct: {row["expected"]}  ·  {row["seconds"]:.1f}s\n'
                                           f'{row["explanation"]}\n{name}. {tip}')
                similar.configure(command=lambda: self.start(PRACTICE, row["category"]))

        tree.bind("<<TreeviewSelect>>", select)
        tree.selection_set("0")
        select()

    def session_mistakes(self):
        self.mistakes(self.session)

    def techniques(self):
        self.page("Mental maths techniques", "Select a technique to see a worked example.")
        pane = ttk.Panedwindow(self.main, orient="horizontal")
        pane.pack(fill="both", expand=True)
        left, right = ttk.Frame(pane), ttk.Frame(pane, padding=15)
        pane.add(left, weight=2)
        pane.add(right, weight=3)
        listbox = tk.Listbox(left, exportselection=False, font=(FONT, 12),
                             bg="white", fg=INK, selectbackground=ACCENT, activestyle="none")
        listbox.pack(fill="both", expand=True)
        heading = self.label(right, size=18, bold=True, wraplength=380)
        heading.pack(anchor="w")
        text = self.label(right, wraplength=380, justify="left")
        text.pack(anchor="w", pady=10)
        practise = ttk.Button(right, text="Practise this category")
        entries = [(category, *TECHNIQUES[category])
                   for category in sorted(CATEGORIES, key=self.adaptive.weight, reverse=True)]
        entries += [(None, name, tip) for name, tip in EXTRA_TIPS]
        for category, name, _ in entries:
            listbox.insert("end", f"{category} · {name}" if category else name)

        def select(event=None):
            if listbox.curselection():
                category, name, tip = entries[listbox.curselection()[0]]
                heading.configure(text=name)
                text.configure(text=tip)
                if category:
                    practise.configure(command=lambda: self.start(PRACTICE, category))
                    practise.pack(anchor="w", pady=8)
                else:
                    practise.pack_forget()

        listbox.bind("<<ListboxSelect>>", select)
        listbox.selection_set(0)
        select()

def main():
    root = tk.Tk()
    try:
        storage = Storage()
    except (OSError, sqlite3.Error) as error:
        root.withdraw()
        messagebox.showerror("Could not open progress database", str(error), parent=root)
        root.destroy()
        return
    Trainer(root, storage)
    root.mainloop()

if __name__ == "__main__":
    main()
