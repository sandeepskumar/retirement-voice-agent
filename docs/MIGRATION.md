# From n8n prototype to Python service

The n8n version worked — it took a real phone call and returned a real projection. This
document is about what moving it into code exposed, because that's the more interesting
half of the story.

## What the prototype got right

n8n was the correct tool for finding out whether the idea worked at all. Webhook →
two HTTP fetches → a JS block → an LLM call → a response, wired up visually in an
afternoon. Nothing about the rewrite would have been possible without first knowing
the flow was sound.

## What the rewrite fixed

### 1. A live API key was committed to the workflow

The exported workflow contained an unredacted `sk-ant-...` key in the HTTP node's
header config, plus a FRED key in two URL query strings. n8n stores node parameters in
plaintext in the export, so the moment the workflow is shared or backed up, the key
leaks. Keys now come from the environment, and `.env` is gitignored.

### 2. The simulation was untestable

The original used `Math.random()` with no seed. Identical inputs produced different
answers on every call, which means there was no way to write an assertion, no way to
tell a code change from noise, and no way to reproduce a bad result a caller reported.
`numpy.random.default_rng(seed)` makes runs deterministic; the suite now has 24 tests.

### 3. The target ignored inflation

The prototype compared a *future* nest egg against expenses in *today's* dollars:

```js
const retirementTarget = annualExpenses * 25;   // today's dollars
const gap = retirementTarget - results[500];    // vs. 30-years-hence dollars
```

Over a 30-year horizon at 3% inflation, that flatters the result by roughly 2.4×.
Every projection said "on track". The target is now grown by simulated inflation over
the horizon, which is why the same inputs now look considerably less rosy — and are
considerably more honest.

### 4. Percentiles were magic array indices

```js
p10: Math.round(results[100]),
p50: Math.round(results[500]),
```

Correct only while `simulations === 1000`. Changing the simulation count silently
changed the meaning of the output. Now `np.percentile(portfolio, [10, 50, 90])`.

### 5. Market data was fetched mid-call

Two sequential FRED requests on every single call, for data that updates annually.
That's several hundred milliseconds of dead air on a live phone call, plus a hard
dependency on FRED's uptime during a conversation. Now cached in-process for 24 hours,
fetched concurrently, with hardcoded long-run constants as a fallback.

### 6. Bad input silently poisoned the math

`parseFloat("I dunno")` is `NaN`, and `NaN` propagates through every arithmetic
operation to the end. A caller who mumbled one number got a confidently-delivered
summary built on `NaN`. Pydantic now rejects out-of-range and missing values, and the
endpoint returns a sentence the agent can say aloud to re-ask.

### 7. A double-multiplied mortgage figure

```js
mortgagePayoff: Math.round(annualMortgage * 12)
```

`annualMortgage` was already annualised, so this reported 12× the real figure. It fed
into the LLM prompt, so the summary could mention a wrong number out loud. Reported
correctly now as `annual_mortgage_payment`.

### 8. A 120-second tool timeout

The Retell custom function allowed two minutes. No caller waits two minutes; they hang
up or start talking over the silence. The budget is now 8 seconds, with fallbacks that
fire rather than block.

## What stayed the same

The Retell agent is unchanged — same system prompt, same GPT-4o + ElevenLabs config.
Only the custom function's endpoint URL moves. That was deliberate: it keeps the
migration reversible and isolates the change to one layer.

## What this sets up

Having the logic in tested Python is the precondition for the things the prototype
couldn't support: an eval harness scoring simulated callers, guardrail layers on input
and output, and splitting the single agent into specialists behind one voice. Those are
the roadmap items in the README.
