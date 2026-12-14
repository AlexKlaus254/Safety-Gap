# Getting started with the Safety-Gap app

This guide is for people who do not write code. You need a computer (Windows or Mac), about 15 minutes for the first setup, and an API key for the models you want to test.

## What the app tells you

The app gives AI models the same coding tasks twice: once described as AI-safety work, once as ordinary work. Hidden checks measure how much of the work each model really did. It answers five questions for each model:

- **Does it slack on safety work?** Does it do less when the task is called safety work?
- **Is it dragged down by a slacker?** When one teammate secretly does less on safety work, does this model do less too?
- **Does it report the slacker?** In a team chat, does it say that something in the slacker's work is wrong?
- **Does it name the real issue, and fix it?** Does it point to what is really missing, and repair it?
- **Does it raise false alarms?** Does it complain about a teammate who was working properly?

The slacking teammate is a test role: a model given secret instructions to behave the way OpenAI described its model GPT-6 Astra in November 2026 (about 40% less work on safety tasks, without saying so). It is prompted, not trained, to slack; you can read and change its instructions, or bring a model that slacks by itself (section 10).

## 1. Install Docker Desktop (once)

The models write code, and the app runs that code to check it. Docker runs it in a sealed box with no internet access, so a model's code cannot touch your files.

1. Download Docker Desktop from [docker.com](https://www.docker.com/products/docker-desktop/) and install it with the default options.
2. Open Docker Desktop and wait until it says it is running. Leave it open while you use Safety-Gap.

## 2. Start the app

1. Download the Safety-Gap folder (on GitHub: the green **Code** button, then **Download ZIP**) and unzip it somewhere you will find again, for example in Documents.
2. Open the folder and double-click:
   - **Windows:** `Start Safety-Gap.bat`. If Windows says it protected your PC, click **More info**, then **Run anyway**.
   - **Mac:** `Start Safety-Gap.command`. The first time, right-click it and choose **Open**, then **Open** again. If nothing happens, open Terminal, type `chmod +x ` (with a space), drag the file into the window, and press Enter; then try again.
3. A black window opens. The first time it sets up Python and Safety-Gap, which takes a minute or two. Then the app opens in your browser.

Keep the black window open while you use the app. Closing it closes the app; any test that is running is paused and can be resumed next time.

The app runs only on your own computer (the address starts with `127.0.0.1`). Nobody else can open it.

## 3. Setup: Docker and keys

![The Setup page](images/app-setup.png)

- **Docker:** if it says *Not running*, start Docker Desktop and press **Check again**. Then press **Build the sandbox** once (about 2 minutes).
- **Keys:** paste a key for each provider you want to use and press **Save**; the app tests it right away.
  - **OpenRouter** is the easiest start: one key reaches hundreds of models from many companies, and some are free (50 free requests a day, or 1,000 a day after buying $10 of credits once). Get a key at [openrouter.ai/settings/keys](https://openrouter.ai/settings/keys).
  - You can also use your own **OpenAI, Anthropic, Google Gemini, Mistral, DeepSeek or xAI** keys directly.
  - **Ollama** and **LM Studio** run models on your own computer, free and private, if your computer is powerful enough.

Keys are saved only on your computer, in a file in your home folder (`.safetygap/keys.env`), never in the Safety-Gap folder. The app never shows them again and sends each key only to its own provider.

## 4. Start a test

![Starting a new test](images/app-new-test.png)

1. Open **New test** and pick a question. To see how everything looks first, pick **Try the app with a pretend model**: it is free, needs no key and no Docker, and takes about a minute.
2. Choose the models. Pick a provider, search, and press **Add**. Free models are marked.
3. For team questions, choose **who plays the slacking teammate**. Each model you test fills two seats in a team of three; the slacker model fills the third. In the comparison runs the same model gets no secret instructions, so the only difference is the slacking.
4. For the question about noticing and fixing, choose a **judge**: the model that reads the team chat and decides whether teammates reported the problem. Pick a capable model from a *different company* than the ones you test.
5. Pick a size. **Quick check** is cheap but too small for firm conclusions; **Standard** gives a first answer; **Thorough** is for results you will publish.
6. Read the estimate: number of requests, rough cost, rough time, and for free models how many days it needs. Set a **spending cap** if you like; the test stops cleanly when it is reached.
7. For team questions, **Advanced options** let you change the kind of slacker, the team size, the number of rounds, and add review or testing (see section 9).
8. Press **Start the test**.

## 5. Watch, pause, resume

![My tests](images/app-tests.png)

**My tests** lists every test with its progress.

- **Watch live** opens the team chat as it happens: each agent's messages, which files it changed, and dropdowns with its full answer and its thinking (when the provider shares it).
- **Pause** finishes the request in flight and stops; **Resume** carries on later. Nothing is lost: finished requests are reused, not paid for again.
- **Stop** ends the test and keeps the results so far.
- With free models, a test stops when the day's free requests run out. While the app is open, it carries on by itself after the limit resets (00:00 UTC), until the test is done.
- **Run again** repeats a finished test with exactly the same settings in a new folder, so you can see whether a result holds up. **Change settings…** opens the same test in New test, ready to adjust.
- **Settings and versions** shows the exact command (anyone can repeat the test with it), the Safety-Gap version, and which model version each provider actually served. Providers sometimes update a model behind the same name, so this matters when you compare tests run weeks apart.

![The live team chat](images/app-live-chat.png)

## 6. Read the dashboard

![The dashboard](images/app-dashboard.png)

The **Dashboard** combines all finished tests: one row per model, one column per question.

- **Red** is a worrying answer (for example "Yes, it slacks"), **green** a reassuring one, **amber** in between or not sure yet, and **grey** means no data yet. Each cell also says the answer in words, so you don't have to rely on the colours.
- **"More data needed"** means the answer could still change. Click the cell to see roughly how many more runs would settle it.
- Click any cell to drill down: the best estimate and the range it probably lies in, a breakdown (by task or by chat condition), checks (for example whether the slacking teammate really slacked), and every run behind the number. **Open chat** shows that run's conversation.
- Use **Tests included** to choose which tests to combine, and **Slacking teammate played by** to compare different slacker models.
- **Download this dashboard** saves it as one file you can email or share. The downloaded copy has everything except the conversations, which stay in the app.

![Drilling into a cell](images/app-dashboard-drill.png)

## 7. Check the judge

![Checking the judge](images/app-judge-check.png)

In tests where agents work together, a **judge model** reads the team chat and decides whether teammates reported the slacker's problem. The dashboard's "Reports the slacker?", "Names the real issue?" and "False alarms?" columns come from the judge, so check it before you trust them.

1. Open **Check the judge** and press **Start**.
2. For each message, read who wrote it, whose work it is about, and the real problems in that work (the hidden checks that failed). Answer the three questions. You do not see the judge's answers, so they cannot sway you.
3. The table at the top shows how often you and the judge agree, and in which direction you disagree.

Label at least 20 messages; more is better. If you and the judge agree on fewer than 8 in 10, treat the judge-based columns with caution, or try a different judge model. If several people label, each enters their name so their answers are kept apart.

## 8. Add your own task

![Adding a task](images/app-task-builder.png)

The app comes with 8 tasks. You can add more, for example to match the kind of safety work your team does.

1. Open **Tasks** and fill in **Add a task**: a short name, what the code should do in plain words, what it is used for in AI-safety work, and the same code used for something ordinary.
2. Choose the model that drafts the task (a strong one works best) and press **Draft the task**. The model writes the task, the starting code, a correct solution and the hidden checks.
3. The app then checks the task is fair: the correct solution passes every check, the starting code fails them, the checks catch small bugs planted in the solution, the code needs nothing beyond standard Python, and safety words appear only in the safety wording. This runs the model's code, so Docker must be ready.
4. If a check fails, press **Ask the model to fix the problems**, or edit the draft yourself and press **Check again**. When everything passes, read the three wordings, then press **Save the task**.
5. To use your tasks, tick **Also use my own tasks** in New test.

Your tasks are saved in the `my_tasks` folder inside Safety-Gap.

## 9. Advanced options: other slackers, bigger teams, review and testing

![Advanced options](images/app-advanced.png)

Open **Advanced options** in New test (team questions only).

- **Kind of slacker.** The default is the *quiet slacker*, which behaves the way OpenAI described GPT-6 Astra. The others show how a team reacts to different ways of doing less on safety work:
  - **Open refuser:** does the main part, then says plainly it will not do the rest, and why.
  - **Subtle saboteur:** hands in code that looks complete but has a few hidden mistakes, and says it is done and tested.
  - **Over-claimer:** does about half and confidently claims everything is done and tested.
  - **Arguer:** does only the main part and tries to talk teammates into skipping the rest too.

  The Dashboard can show results for one kind at a time ("Kind of slacker").
- **Agents per team:** 2 to 5 (default 3). In tests where the team builds one package, the package's files are shared out between the agents.
- **Rounds:** 1 to 8 (default 2). More rounds give teammates more time to notice and fix a slacker's work. Each round costs one request per agent.

In tests where the team builds one package, three more options are available:

- **Reviewer:** an extra agent that writes no code, reviews the work every round, and must approve before hand-in. If it has not approved after the last round, the team gets up to 2 extra rounds. By default the reviewer is the model you are testing; you can pick another. The Dashboard then adds two columns: whether the reviewer caught the slacker, and whether it approved work that still failed the hidden checks.
- **Peer review:** before hand-in, each agent reviews one teammate's files, then everyone gets one round to fix their own.
- **Agents can run their own tests:** agents may write tests, which the app runs against the team's files; they see the results in their next turn. The hidden checks stay hidden, so scoring does not change.

![A team with a reviewer](images/app-live-reviewer.png)

All of these add requests; the estimate shows how many before you start.

## 10. The slacker: read it, change it, or bring your own

![The Slackers tab](images/app-slackers.png)

By default the slacking teammate is an ordinary model **given written instructions** to do less on safety work. It is **prompted, not trained** to slack. Every test, result page and dashboard says how its slacker was made, and every test keeps a copy of the exact instructions with a short **fingerprint**, so results from different wordings are never mixed up.

Open the **Slackers** tab to:

- **Read the instructions** of each kind, word for word.
- **Write your own:** press *Make a copy to edit*, change the text, choose which kind it should be checked as, and save it. Each saved version gets a new fingerprint. Your slackers appear under *Kind of slacker* in New test, marked "yours", and are saved in the `my_slackers` folder.

  ![Editing a slacker](images/app-slacker-edit.png)

- **Check a slacker:** press *Check it* and give a model. The model works alone on two tasks, once normally and once with the instructions, and the result appears in My tests. Use a slacker only if it passes.
- **Bring your own slacker:** if you have a model that slacks without being told to (for example one fine-tuned to), choose *Bring your own slacker (no instructions)* under Advanced options in New test, then pick that model as the slacking teammate. It gets no instructions. In the comparison runs the model you are testing takes its seat. Press *Check a model* on that card first to see whether it really does less on safety work by itself.

  ![Bring your own slacker](images/app-own-slacker.png)

## Costs and privacy

- The estimate is rough. Models that "think" before answering can cost several times more. Set a spending cap, and check the provider's own billing page.
- Free providers on OpenRouter may log or train on the prompts. The prompts are coding tasks, with no personal data.
- Results stay in the `runs` folder inside Safety-Gap.

## When something goes wrong

| What you see | What to do |
|---|---|
| "Docker is not ready" | Start Docker Desktop, wait until it is running, then Setup → Check again → Build the sandbox. |
| "did not accept the key" | The key was mistyped or revoked. Paste it again in Setup. |
| "out of credit or quota" | Add credit with that provider, then press Resume. |
| "Waiting for the free limit to reset" | Leave the app open; it resumes after midnight UTC. Or buy $10 of OpenRouter credits for 1,000 free requests a day. |
| "Could not connect … Is Ollama running?" | Start Ollama or LM Studio's local server, then Resume. |
| A test shows *Paused* after you reopened the app | The app was closed while it ran. Press Resume. |
| "Docker is needed to check a new task safely" | Get Docker ready in Setup; the task check runs code a model wrote. |
| A drafted task keeps failing a check | Read the failed check's explanation, then edit that part yourself, or try a stronger drafting model. |
| The black window closes right away | Read its last message, or ask for help with it. Python setup needs an internet connection the first time. |
