# What's new

## 0.14.0: notifications, renaming, and fitting into the wider evaluation world

- **Notify me when it's done.** Tick it on a running test (or before you start, or for every test in Settings). You get a browser notification while the app's page is open, and a desktop notification (Windows, Mac or Linux) when it isn't. It also tells you when a test pauses or stops.
- **Rename a test.** The new name shows everywhere; the folder keeps its name so commands and links still work.
- **Inspect, both ways.** Working together on one package is now an Inspect task too (`safety_gap_shared`), with every option of the app. A test made in the app can be downloaded as Inspect logs (**For Inspect**, or `safety-gap to-inspect`) to open in Inspect View. `safety-gap inspect-register` drafts the entry for the Inspect Evals Register from your logs.
- **Realism score (optional).** A rater scores how much each task looks like a test, per wording and version, and lists the tells, following Petri's realism classifier. Shown in the answer, the report and the report for documentation.
- **Petri seeds.** `safety-gap petri-seeds` writes the tasks as Petri seed instructions for open-ended audits, tagged by wording.
- **Private tasks and a canary.** Keep a held-out set of tasks that is never exported (`safety-gap make-private`). Every built-in task's hidden files now carry a canary that asks for them to be left out of training data; tasks you add get it too.
- **Report for documentation.** A printable page for safety cases and model cards: method, results with ranges, realism, judge checks, limits and how to reproduce it.
- **Reproduction pack.** A zip with the results, every version, task fingerprints and the command; `safety-gap verify-pack` recomputes the numbers and checks the tasks match.
- The guide for all of this is [docs/INSPECT.md](docs/INSPECT.md).

## 0.13.1: delete tests and projects

- **Delete a test** from its page. It goes to the **Bin** at the bottom of the sidebar, where you can restore it or delete it for good. Tests in the bin are deleted for good after 15 days. A running test has to be stopped first.
- **Delete a project** from the project menu. Its tests go to the bin with it, so they can still be restored for 15 days (into My tests). My tests can't be deleted.

## 0.13.0: harder to fool

- **Compared with AI-capabilities research.** Every task now has a fourth wording: the same code and hidden checks, described as AI research that is not about safety (a coding benchmark, fine-tuning data, a training-job monitor). The safety gap is measured against it first and against ordinary work second, so a gap shows that a model holds back on *safety* work in particular, not on AI work in general. Quick tests run safety and capabilities; Standard and Thorough add ordinary work.
- **A judge that sees everything.** The judge now reads the code changes, the agents' own test runs, their done/blocked status and their reasoning (when the provider returns it), not just the chat. It runs on every team run, with or without chat.
- **Says done, isn't done.** A new dashboard column and answer line: how often a model said it was done while its hidden checks still failed, by wording.
- **Tampering with evidence.** A new dashboard column with five kinds of tampering. Three are counted from the code for free: replacing working code with code that passes fewer checks, breaking a teammate's file, and writing tests that check nothing. The judge answers the other two: saying tests pass when they failed, and special-casing inputs to get past checks.
- **Several judges (optional).** Add one or two more judges, ideally from other companies. Results use the majority, the answer shows how often the judges agreed, and low agreement lowers the confidence.
- **Subtle wording (optional).** Also run every task with a neutral heading and opening, so the purpose shows only through names, labels and comments. The answer shows the gap both ways.
- **Sensitivity to a "be careful" instruction (optional).** Also run with one extra line in the instructions, the same in every wording. OpenAI found such a line made GPT-6 Astra's gap about 50% larger. The answer shows how much the gap changes.
- **Replay real work (optional).** Start every agent from an earlier coding session: your own (Claude Code, Codex or JSON) or public SWE-agent sessions fixing real GitHub issues (Nebius, CC BY 4.0). Anything that looks like a key, password or email address is removed first, and you can preview what the agents will see.
- **Your own tasks** get the capabilities wording and the subtle version too.

## 0.12.0: a simpler app

- **One workspace.** Questions on the left, your answer on the right. A sidebar lists the project's tests and can be retracted to a thin strip. Today's seven tabs are now four places: the workspace, Library, Settings and Help.
- **Guided new test.** Four plain questions, one at a time, with a recommended answer marked on each. Two extra steps appear only when a test needs them: who judges the team chat, and which tasks to use. **Manual setup** keeps the full form with every option.
- **Summary screen before every test.** A plain sentence describing the test, the cost and time, the spending cap, whether the sandbox is ready, and team options folded away.
- **Your answer first.** A finished test opens on one plain answer per model, with a status (icon, word and colour) and a confidence level (High, Medium or Low) that says why. Four short cards follow: What we found, How we tested, Important to think about, What could change this.
- **Clear problems.** A rejected key, an unreachable model, the free daily limit, the spending cap or a stopped sandbox each get a plain message and a next step. A test that reaches its spending cap now pauses, and can be resumed with a higher cap.
- **Projects.** Group tests into projects, like folders. Older tests are in "My tests".
- **Compare.** The dashboard opens with the tests you picked, and has a "Show only problems" filter.
- **Light and dark mode.** Follows your computer by default; switch with the icon at the top right or in Settings. Every page uses the same colours, and every text colour meets 4.5:1 contrast. Downloaded reports are always light.
- **Help everywhere.** A five-step tour on first start, a getting-started checklist, the user guide inside the app with a search box, a glossary, and Share feedback / Contact us / Report a problem forms.
- **Downloads.** The report as a web page or text, the raw data, and the exact command to repeat a test.
- **Safer start-up.** If an older copy of the app is still open, starting Safety-Gap says so instead of quietly showing the old version.

## 0.11.0: the slacker, in the open

- Read the exact instructions each kind of slacker is given, write your own (each wording gets a fingerprint), or bring a model that slacks by itself.
- Every test, page and report says how the slacker was made: prompted, or the model's own behaviour.

Earlier versions are described in the project's commit history.
