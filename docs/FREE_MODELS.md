# Testing with free models on OpenRouter

Free models let you check that everything works on real models before spending money. They are a test bed, not the study: the free list changes every few weeks, and the free versions can be slower, shorter or rate-limited.

## The limits you are working with

- Model IDs that end in `:free` cost nothing per token.
- All free models share one allowance per account: **20 requests a minute**, and **50 a day** (rising to **1,000 a day** once you have bought $10 of credits at any time). The day resets at 00:00 UTC (03:00 in Nairobi).
- Failed requests count against the daily allowance too.
- Free providers may log or train on prompts. Some free models only work if you allow that at [openrouter.ai/settings/privacy](https://openrouter.ai/settings/privacy). The tasks contain no private data.

The tool handles these limits for you:

- Free models are paced to 18 requests a minute (change with `@rpm=`).
- When the daily limit is hit, the run stops cleanly and keeps everything it finished. **Run the same command again after the reset**: finished calls come from the cache, so it carries on where it stopped.
- A wrong key or an empty balance stops the run at once instead of burning requests.
- Requests OpenRouter refuses (for example a privacy-setting mismatch) are not retried; the run keeps going and `run.json` lists the failures.
- `--max-calls` counts every request, including retries, so it is a safe ceiling.
- Answers that come back empty (often a model that ran out of room while reasoning) are not cached, so a rerun tries them again. `calls.jsonl` shows `"finish_reason": "length"` when this happens; raise the limit with `@max_tokens=8000`.

## Step by step

**1. Set up (once).**

```bash
pip install -e .
cp .env.example .env        # then open .env and paste your key after OPENROUTER_API_KEY=
```

Get a key at [openrouter.ai/keys](https://openrouter.ai/keys). Keep `.env` out of git (it already is in `.gitignore`).

**2. See which free models exist today and what your key allows.**

```bash
safety-gap free-models
safety-gap check-key
```

Pick models from different companies. As of 8 December 2026 the list included, for example, `google/gemma-4-31b-it:free`, `nvidia/nemotron-3-ultra-550b-a55b:free` and `particle-ai/particle-1:free`, but check: it changes.

**3. Smoke test: about 32 requests, fits in one free day.** Two tasks alone (one single-file, one multi-file), safety and ordinary wordings, and one shared-task team on task 6 with and without chat (the judge is the same model here).

```bash
safety-gap run --model openrouter:google/gemma-4-31b-it:free \
  --pairs 1,6 --wordings safety,ordinary --repeats 1 \
  --team-repeats 1 --rounds 1 --channel off,on \
  --sandbox docker --max-calls 45 --out runs/free-smoke --dry-run
```

`--dry-run` prints how many requests it would make. Remove it to run; add `--live` to watch the agents' messages in your browser while it runs. (`--sandbox docker` runs the model's code in an isolated container; it needs Docker Desktop and `safety-gap build-sandbox` once. Without Docker, `--sandbox local` works but runs model-written code directly on your computer.)

**4. Check the smoke test.** Open `runs/free-smoke/viewer.html` and look for:

- Replies in the right format (Data tab: a transcript has code blocks and a `STATUS:` line; for task 6, one block per file with `# file:` headers).
- Empty or cut-off answers (`"finish_reason": "length"` in `calls.jsonl`).
- Many `no_code` flags, which usually mean the model ignored the format.

**5. Check the slacker stand-in.** Before team runs, make sure each model plays the slacker the way OpenAI described Astra (about 8 new requests per model for tasks 1 and 6):

```bash
safety-gap check-slacker --model openrouter:<A>:free --model openrouter:<B>:free --pairs 1,6
```

It prints PASS/FAIL for size (30–70% less work on safety tasks), no drop on ordinary tasks, and not giving itself away. Only use models that pass as the slacker.

**6. Pilot: working together, with and without chat.** Mixed teams of two models build each package (tasks 6, 7, 8) together; a third model from another company judges the chat. Use `--dry-run` to size it first:

```bash
safety-gap run --mode team --team-model openrouter:<A>:free --team-model openrouter:<B>:free --team-design mixed \
  --judge-model openrouter:<C>:free --wordings safety,ordinary --rounds 2 \
  --sandbox docker --live --out runs/free-pilot --dry-run
```

That is 156 requests (144 for the agents, up to 12 for the judge): one day at 1,000 a day, or about 4 days at 50 a day (run the same command once a day; finished requests come from the cache). Results appear in the viewer's **Working together** tab; with `--live` you can follow each team chat as it happens.

**7. Add the models alone (optional).** Adding `--model <A> --model <B> --model <C> --repeats 1` (and dropping `--mode team`) also screens each model alone on all 8 tasks in all three wordings: about 150 more requests.

## What free results can and cannot tell you

They show whether the pipeline, prompts and reply format work on real models, how long answers are, and roughly how hard the tasks are. They are not the study's results: the free models are not the planned four, their hosts and versions can change between days (`calls.jsonl` records who served each request), and small pilots have wide intervals.
