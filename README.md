# Quant Arithmetic

An offline Python desktop trainer for quant recruitment mental maths. Practise 11 arithmetic categories with three difficulty levels, run timed simulations, and review your speed and accuracy in a local dashboard.

## Open and run in VS Code

1. Open the folder containing `app.py` via **File → Open Folder** in VS Code.
2. Choose a Python 3.10 or newer interpreter with Tkinter. In VS Code's integrated terminal, run `python3 -m tkinter` to check that the Tk test window appears, then close it. On macOS, the Python.org installer includes Tkinter. On some Linux distributions, Tkinter is installed separately by the OS.
3. Run `python3 app.py`. On Windows, use `py -3` in place of `python3` if needed.
4. Run `python3 -m unittest -v` in the same folder to run the tests.

There are no Python package dependencies. Progress is saved after each submitted answer in `~/.quant-arithmetic/progress.sqlite3`. Back up that file to keep your progress when switching machines.

## Training

- **Adaptive practice** starts at medium difficulty and gives immediate feedback. Use mistake review or techniques to launch category-specific adaptive practice.
- **Timed tests** use a fixed difficulty, shuffled category cycles, and a countdown. Results include correct, incorrect, unanswered (where capped), accuracy, mean and median response time, and score.
- **Progress** shows category and difficulty statistics, a recent accuracy chart, session history and personal bests by timed settings. **Mistakes** prioritises frequent misses within a category and difficulty, and gives extra weight to misses slower than that group's typical response. **Techniques** ranks category tips by your current adaptive priorities.

Enter submits the focused answer. Esc ends the session. Command+1 through Command+4 on macOS (Ctrl+1 through Ctrl+4 elsewhere) navigate Train, Progress, Mistakes and Techniques between sessions. Answers accept signed integers, decimals and fractions such as `3/4`. For signed percentage change, enter e.g. `-12.5` or `-12.5%`. Estimation questions specify how to round (halfway values round up).

## Timed presets and sources

| Preset | Time / questions | Local scoring |
|---|---|---|
| Optiver-style | 8 min / 80 | +1 correct, −1 incorrect |
| Flow Traders-style | 6 min / 60 | +1 correct, −1 incorrect |
| Flow Traders 75-in-10 practice | 10 min / 75 | +1 correct, −1 incorrect |
| Zetamac-style sprint | 2 min / unlimited | +1 per problem solved. Wrong submissions stay on the same problem. |
| Custom | 1–3600 s / 1–500 | +1 correct |

Unanswered questions score zero. Early exits remain in session history and are excluded from timed personal bests. Each wrong sprint submission is recorded for accuracy and review. The eventual correct attempt is timed from when the problem appeared.

- **Optiver** discusses assessments and mental maths preparation in its recruitment materials. The 80-in-8 timing comes from third-party descriptions. The category mix, typed answer format and scoring here are practice settings. [Optiver recruitment FAQ](https://www.optiver.com/join-us/stories/optiver-europe-recruitment-faq/) · [Third-party 80-in-8 description](https://www.quantt.co.uk/resources/optiver-80-in-8-guide)
- **Flow Traders** confirms a mental maths and sequences test for graduate hiring. One employer FAQ describes 75 questions in 10 minutes. A third-party practice provider uses 60 in 6 and describes multiple choice. Both local presets use typed answers and focus on arithmetic. [Flow Traders graduate hiring](https://www.flowtraders.com/careers/graduates) · [Employer FAQ](https://www.flowtraders.com/careers/job-description/6122583) · [Third-party 60-in-6 description](https://www.tradinginterview.com/courses/company-preparations-course/lessons/flow-traders/topic/round-1-mental-math-test/quizzes/round-1-mental-math-test/)
- **Zetamac** publishes a two-minute drill covering the four basic operations, with subtraction and division reversing addition and multiplication. The local sprint uses that structure with Enter submission and scores solved problems. [Zetamac Arithmetic Game](https://arithmetic.zetamac.com/)

## How adaptive practice works

Each category begins at difficulty 2 with equal sampling weight. Recent misses and correct answers slower than the target increase a category's weight. Small samples have less influence, and every category keeps a positive baseline weight. The response targets are 6, 10 and 16 seconds for difficulties 1, 2 and 3.

Difficulty changes independently by category. After at least ten new attempts at the current difficulty, the latest ten can trigger promotion at 90% accuracy with a median time at or below the target, or demotion at 50% accuracy or lower. The app rebuilds the model by replaying adaptive attempts from SQLite. Timed results stay out of that calculation.

## Files

- `app.py` — Tkinter screens, charts and session interaction
- `questions.py` — generators, exact answer checking and worked techniques
- `training.py` — presets, adaptive selection and session timing/scoring
- `storage.py` — SQLite queries and statistics
- `test_trainer.py` — standard-library unit tests

Possible extensions include filtering trends by mode and adding CSV export.
