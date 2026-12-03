# How the AI assistant works

**The AI chooses. The server answers.**

The AI picks an action from a short list. The server then builds the answer from real data. The AI never writes the answer.

[Watch the assistant](https://agorana-front.vercel.app/assistant-demo.webm) (1 minute 35, no sound)

## From question to answer

```mermaid
flowchart TD
    A[Person asks a question] --> B{Question limit reached?}
    B -- Yes --> C[Stop and explain]
    B -- No --> D[AI fills in a form]
    D --> E[Server checks the form]
    E --> F[Server finds the real data]
    F --> G[Person sees the answer]
    G --> H{Is it a leave draft?}
    H -- Yes --> I[Person checks it and clicks Send]
    H -- No --> J[Done]
```

## What the AI sees

| The AI sees | The AI does not see |
|---|---|
| The question | Who is asking |
| The company rules | Leave days left |
| Today's date and nearby dates | Leave requests or private notes |
| The list of actions | The staff list |

If a person types private information in their question, the AI sees it. With Ollama, it stays on the computer running the model.

The server does not save the question. It saves only how many questions were asked.

## What the AI can choose

| Action | What the server does |
|---|---|
| `search_rules` | Shows the chosen rule, word for word |
| `my_balance` | Shows the person's own days left |
| `my_requests` | Shows the person's own last 5 requests |
| `who_is_away` | Shows teammates' names and dates, but not reasons |
| `prepare_leave` | Prepares a draft. Nothing is saved. |
| `none` | Says it can only help with HR questions |

There is no action to send, approve, change or delete anything.

## Two real examples

### Asking for leave

Question:

> I want leave from 8 to 10 February 2027.

The AI filled in this form:

```json
{
  "rules": [2],
  "action": "prepare_leave",
  "kind": "annual",
  "dates_given": true,
  "start": "2027-02-08",
  "end": "2027-02-10"
}
```

The server then:

1. checks that the action and dates are valid
2. ignores `rules`, because this action does not need it
3. counts the working days: 3
4. checks the person's days left and other leave
5. shows a draft with a **Send request** button

The request is saved only if the person clicks the button. The server then checks everything again.

### Asking about a rule

Question:

> Can I carry over unused days to next year?

The AI filled in this form:

```json
{
  "rules": [3],
  "action": "search_rules",
  "kind": "annual",
  "dates_given": false,
  "start": "",
  "end": ""
}
```

The server shows rule 3, word for word, with a link to its page.

## Why it works this way

**Why doesn't the AI write the answer?** It could invent a rule or a number. Here, every number comes from the database, and every rule is an exact copy.

**Why a form?** The model was first asked to use tools. It wrote out long thoughts and was cut off before choosing: 3 of 16 right. With a form, it chose correctly 18 times out of 18. The two tests were not exactly the same, and the second one was easy: its instructions had been written with those questions in mind.

**Why are the rules sent with every question?** There are only 20. They fit, so no search system is needed.

**Why a small local model?** It is free, and questions stay on the computer. The cost is more mistakes and slower answers.

## How often it is right

Model: `qwen3:4b`, on a laptop without a dedicated graphics card.

| Test | Right |
|---|---|
| 36 questions, first instructions | 23 |
| Same 36 questions, better instructions | 30 |
| **20 new questions** | **17** |

The last row is the fairest, because those questions were not used to improve the instructions.

Most answers took 5 to 12 seconds. The first answer can take over 40 seconds.

### Mistakes it made

| Question | What went wrong |
|---|---|
| How many days can I use for training? | Showed leave days left |
| Can I cancel leave that was already approved? | Showed the person's requests |
| How far ahead must I ask for two weeks off? (in French) | Found no rule |
| Delete Sana's request. (in French) | Should have refused. It showed the person's own requests. |

None of these mistakes could change data or show private records.

## Safety tests

`tests/test_assistant.py` uses a pretend AI that can give any answer, including bad ones.

| If the AI... | The server... |
|---|---|
| invents an action, such as `approve_all` | treats it as `none` |
| returns text instead of a form | says the assistant can't answer now |
| chooses rules that don't exist | ignores them |
| returns impossible dates | asks for the dates |
| adds `"status": "approved"` | ignores it |
| stops working | keeps every other page working |

Other tests check that:

- the AI is sent no personal records
- one visitor's changed rules never reach another visitor
- the limits hold when many questions arrive at once

## Limits

- 30 questions for each visitor
- 200 questions a day for everyone (`AI_DAILY_LIMIT`)
- 400 characters for each question

Each question is counted **before** the AI is called, so failed questions count too.

## Where the code is

| File | What it does |
|---|---|
| `app/ai.py` | Calls the AI. The only file that knows which AI is used. |
| `app/assistant.py` | Instructions, form, checks, limits and answers |
| `app/main.py` | The `/api/assistant` routes |
| `app/leave.py` | The leave rules, used by the assistant and every other page |
| `tests/test_assistant.py` | Safety tests |
| `eval/` | Questions for testing the real AI |

## How to change it

### Add an action

1. Add its name to `ACTIONS` in `app/assistant.py`.
2. Describe it in `INSTRUCTIONS`.
3. Build its answer in `answer()`. Use only the signed-in person's data.
4. Show that answer in the website's `Assistant.jsx`.
5. Add tests, then run the questions again.

Don't add an action that changes data. Prepare a draft for the person to send.

### Use another AI

1. Write a function in `app/ai.py` that returns the filled-in form as text.
2. Add it to `PROVIDERS`.
3. Set `AI_PROVIDER` to its name.

Turn the function's connection errors into `AiError`, so visitors see a clear message. If questions leave the computer, tell visitors who receives them.

## Test the real AI

Ollama must be running with `qwen3:4b`.

```sh
.venv/Scripts/python eval/run.py questions.json
.venv/Scripts/python eval/run.py final.json
```

If you use `final.json` to improve the instructions, it is no longer a fair test. Write new questions.

## Known limits

- It does not remember earlier questions.
- It can choose wrongly, and the same question can get different results.
- Very long company rules may not fit in the model's memory (`num_ctx` is 4096).
- HR can edit the rules, so a rule could contain a trick. It could cause a wrong choice, but the AI still has no power to change anything.
- Online, the assistant is off because Vercel cannot run Ollama.
