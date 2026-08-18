# Retell AI agent configuration

The voice layer is unchanged from the n8n prototype. Only the custom function's
API Endpoint needs repointing at the Python service.

## Agent settings

| Setting | Value |
|---|---|
| LLM | GPT-4o |
| Voice | ElevenLabs — Adrian |
| Responsiveness | 1 |
| Interruption sensitivity | 1 |
| Backchannel | Enabled (`mm-hmm`, `yeah`) |
| Reminder frequency | Every 10s, max 2 |
| End call on silence | 600s |

## System prompt

```
You are a friendly retirement planning assistant. Your job is to collect
the following information from the user one question at a time, naturally
and conversationally:

1. Their current age
2. Their annual salary
3. Their current 401k or retirement balance
4. Their desired retirement age
5. Their monthly expenses
6. Their mortgage balance, rate, and years remaining (if any)
7. Number of kids, estimated college cost per kid, and how many years
   from now college starts (if any)

Once you have all the values confirmed, call the calculate_retirement tool.
Be warm, patient, and conversational. If the user gives a number like
"two fifty" interpret it as $250,000. Confirm each number back to the user
before moving on.

If the tool reports that it could not read the numbers, apologise briefly
and re-ask only for the values it flagged. Never invent a projection
yourself — always use the tool.

You provide educational projections, not financial advice. Do not recommend
specific funds, securities, or providers.
```

## Custom function: `calculate_retirement`

| Field | Value |
|---|---|
| Name | `calculate_retirement` |
| Description | Call this when all user inputs have been collected. Sends data to the retirement calculator and returns a personalized summary. |
| Method | `POST` |
| Endpoint | `https://YOUR_HOST/webhook/calculate-retirement` |
| Timeout | `8000` ms |

> The prototype used a 120,000 ms timeout. That is far longer than any caller will
> wait in silence. The service is built to answer or fall back within 8 seconds.

### Parameters

`mortgageRate` and `educationStartYear` were added in the rewrite — the prototype's
JS read them but the agent never collected them, so they always defaulted to zero and
the mortgage payment silently amortised at 0% interest.

| Parameter | Type | Required | Notes |
|---|---|---|---|
| `age` | number | yes | 18–90 |
| `salary` | number | yes | Gross annual |
| `balance` | number | yes | Current retirement savings |
| `retirementAge` | number | yes | Must exceed `age` |
| `monthlyExpenses` | number | yes | |
| `mortgageBalance` | number | no | Defaults 0 |
| `mortgageRate` | number | no | Annual APR as a percent, e.g. `6.5` |
| `mortgageYearsLeft` | number | no | Defaults 0 |
| `numKids` | integer | no | Defaults 0 |
| `educationCostPerKid` | number | no | Total, not per year |
| `educationStartYear` | number | no | Years from today until college starts |

See [`custom-function.json`](custom-function.json) for the pasteable schema.

## Local testing

```bash
uvicorn app.main:app --reload
ngrok http 8000
# paste the ngrok https URL + /webhook/calculate-retirement into Retell
```

Or exercise the endpoint directly without making a call:

```bash
curl -X POST localhost:8000/webhook/calculate-retirement \
  -H 'Content-Type: application/json' \
  -d '{"args":{"age":35,"salary":150000,"balance":200000,"retirementAge":65,
       "monthlyExpenses":6000,"mortgageBalance":400000,"mortgageRate":6.5,
       "mortgageYearsLeft":25,"numKids":2,"educationCostPerKid":120000,
       "educationStartYear":12}}'
```
