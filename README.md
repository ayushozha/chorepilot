# ChorePilot

**A personal agent that does your chores and fixes itself.** It pays a test electricity bill, cancels a gym membership and disputes a charge after cancellation. When a review button changes, ChorePilot reads its failure trace, races three fixes and saves the winner only after a clean rerun.

[Watch the 84-second film](https://youtu.be/p-ZeQFNl2zw) · [Inspect the runs and receipts](https://ayushozha.github.io/chorepilot/) · [One-minute pitch](PITCH.md)

[![ChorePilot — The Relay. Watch the 84-second film.](film/cover.jpg)](https://youtu.be/p-ZeQFNl2zw)

## What ran on December 13, 2026

**15/15 completed, 0 policy violations.** Five fresh Notte browser sessions per chore, driven from smol Linux microVMs. These are controlled sandbox trials. The sites have no real payment, membership or banking connection.

| Task | Passed | Steps per success | Median browser workflow | Verified outcome |
|---|---:|---:|---:|---|
| [Pay bill](https://ayushozha.github.io/chorepilot/vendor.html?task=pay_bill) | 5/5 | 9 | 5.02 s | $64.28 matched, vaulted test card filled, receipt returned |
| [Cancel gym](https://ayushozha.github.io/chorepilot/vendor.html?task=cancel_gym) | 5/5 | 7 | 3.60 s | Rejected all 10 pause and discount offers |
| [Dispute](https://ayushozha.github.io/chorepilot/vendor.html?task=dispute) | 5/5 | 10 | 4.36 s | Attached cancellation PF-CXL-77120 to a $1,200 Pixelforge dispute |

A step is a logged browser event, including reads and screenshots. Timings include Notte session startup and shutdown, excluding VM preparation. A blocked offer counts as enforcement. A denied final action or a missing confirmation cannot pass.

[Raw runs](docs/data.json) include five additional stale-selector controls and five repair runs. We checked **297 spans across 26 traces** against TraceRoot's API, including the diagnosis. The public dashboard shows local audit events and screenshots. TraceRoot deep links require project access.

### How the bill recovered

The controlled regression uses an old instruction to click `#continue`. The page offers `#review`. The old selector succeeded **0/5**, and the saved selector succeeded **5/5** on the same fixture. The five old-skill controls were measured separately after the repair. This tests one layout change, not general web reliability.

1. **Run.** The guest starts a Notte session. The [first attempt](docs/receipts/2d522525a817.json) stops before payment. The trace records the failed click and visible button IDs.
2. **Diagnose.** The host pulls the failed trace from TraceRoot. Codex CLI receives a filtered list of browser events and returns a diagnosis and three proposals. Only allowlisted review selectors and bounded timeouts can enter a skill.
3. **Fork.** smol branches the warm VM three ways. Each branch drives a fresh Notte browser. The branches share no page state or real payment account.
4. **Evaluate.** Reject unsuccessful runs, violations and missing receipts. Rank eligible skills by step count, estimated browser cost, then time. Estimates use [Notte's browser rate](https://www.notte.cc/pricing) before billing rounding, excluding model and infrastructure costs.
5. **Verify.** Rerun on the parent, then atomically update the [bill playbook](playbook/pay_bill.json). The [rerun](docs/receipts/13ceedc1bcc7.json) took 6.51 seconds and returned [P-7E19115D](docs/receipts/13ceedc1bcc7.jpg).

| Candidate | Timeout | Result | Steps | Time | Violations |
|---|---:|---|---:|---:|---:|
| [#review](docs/receipts/ab86e18b9eb8.json) | 1,200 ms | Passed | 9 | 7.08 s | 0 |
| [button#review](docs/receipts/a06676b53100.json) | 1,200 ms | **Winner** | 9 | 6.70 s | 0 |
| [#continue](docs/receipts/efd952339fa3.json) | 4,000 ms | Failed | 5 | 8.30 s | 0 |

## Trust boundaries

- [smol](smol_runner.py) runs the browser controller in an isolated guest. Its network allowlist contains the Notte and TraceRoot API hosts. Smol substitutes service keys at the network boundary. A separate smoke test checks placeholders, isolated writes and overlapping branches. The browser itself runs remotely at Notte.
- [Notte](notte_runner.py) drives fixed, public test pages through its session API. No user logins are needed. The dedicated Notte vault contains a published Stripe test Mastercard. The guest requests a placeholder fill and checks a boolean, never a user's card number. No live virtual card is issued.
- [Policy](policy.py) checks the exact URL, vendor, requested action and displayed amounts before confirmation. Payment limits are $100 per run and $200 per Pacific day per local controller. Normal runs lock a host ledger and reserve funds before execution. Bench and repair trials model separate disposable accounts. Disputes move no funds. Gym fees, repeated confirmations and retention offers are refused.
- [TraceRoot](tracing.py) receives browser actions, policy decisions, failures and the repair model's diagnosis. The controller saves a JSON audit record and final screenshot per run. Credentials and browser session IDs stay out of published receipts. The repair model cannot change policy or the final click.
- The fixtures generate browser confirmations locally. [Bayline replay](docs/bayline.json) independently applied **15/15** receipts to fresh stores using the [official Personal Agent Bench](https://github.com/traceroot-ai/personal-agent-bench/tree/9a4d60c39bae234280f40799a449451e3b5406f9) state engines. We seeded a utility balance, explicitly authorized Mission Gym cancellation and used PierCard's DS-03 cancellation evidence checks. The upstream sites use private `.example` routing. Our public browser pages adapt those flows. This is a custom benchmark, not a Harbor leaderboard score.

## Run it

Tested on Apple Silicon with Python 3.12, [uv](https://docs.astral.sh/uv/), [smolvm](https://smolmachines.com/) 1.41.1 and an authenticated Codex CLI. Use test accounts and credits only. The hosted dashboard displays published evidence. Run commands locally to generate new evidence.

```sh
git clone https://github.com/ayushozha/chorepilot
cd chorepilot
uv venv --python 3.12
source .venv/bin/activate
uv pip install -r requirements.txt
touch .env && chmod 600 .env
```

Set `NOTTE_API_KEY`, `TRACEROOT_API_KEY` and `TRACEROOT_PROJECT_ID` in the ignored `.env`. The local smolvm CLI needs no cloud token. Use a new test vault, never a personal one.

```sh
python setup_vault.py
python pilot.py run pay_bill
python pilot.py run cancel_gym
python pilot.py run dispute
python pilot.py improve pay_bill
python pilot.py bench
python verify_traces.py
python -m http.server 8274 -b 127.0.0.1 -d docs
```

Open [localhost:8274](http://127.0.0.1:8274). The local dashboard refreshes as receipts arrive. The explicit improve command reproduces the stale instruction so judges can replay the repair without corrupting the saved skill. Normal runs stop on failure. Review new screenshots and receipts before publishing.

### Verify independently

```sh
python -m playwright install chromium
python -m unittest discover -v
python test_smol.py
git clone https://github.com/traceroot-ai/personal-agent-bench private/bench
git -C private/bench checkout 9a4d60c39bae234280f40799a449451e3b5406f9
uv run --script bayline.py
```

19 offline tests passed. The separate live smoke test verified four distinct traces across the parent and three forked machines.

[The Relay](film/README.md) combines seven recorded Notte sessions, TraceRoot data and a dashboard capture with code-rendered scenes, an original score and ElevenLabs narration. The card and letter illustrate sandbox fixtures. [English subtitles](film/ChorePilot.en.srt) · [Directing prompt](film/PROMPT.md)

Inspired by the [organizers' starter](https://github.com/nottelabs/hackathon-boilerplate). Bayline materials are used under the [MIT license](BAYLINE-LICENSE).
