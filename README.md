# Agorana HR: server

Agorana HR helps a small company manage leave, staff and company rules. This is its server.

**The company, Astrale Soft, is fictional.** All data is made up, and it is deleted every night.

**[Open the app](https://agorana-front.vercel.app)** · [Website code](https://github.com/bluVshal/agorana_front)

## What people can do

| Person | What they can do |
|---|---|
| Employee | Ask for leave, see who is away, read the rules |
| Manager | Also approve or refuse their team's leave |
| HR | Also manage staff and rules, and see who changed what |

## How it protects people

- **Every visitor gets a private copy of the company.** The database refuses to link one visitor's data to another's.
- **Nobody can approve their own leave.** The database checks this too.
- **Reasons for leave are private.** Colleagues see only who is away and when.
- **The same request is saved only once.** In a test, it was sent 10 times at once.
- **Only the first decision counts** when two people decide at the same moment.

## The AI assistant

The AI chooses what to do. The server writes the answer.

1. A person asks a question.
2. The AI sees the question, the company rules and the date.
3. It chooses an action, such as "show leave days left" or "quote rule 3".
4. The server checks that choice and answers with real data.

The AI does not see HR records. It cannot send, approve or change anything. If it stops, the rest of the app still works.

**[Read the full AI guide](docs/AI.md)**, with a diagram and real examples.

### How often is it right?

The model is `qwen3:4b`, running on a laptop with Ollama.

| Test | Right choices |
|---|---|
| 36 questions, first instructions | 23 |
| Same 36 questions, better instructions | 30 |
| **20 new questions** | **17** |

Most answers took 5 to 12 seconds. Some took more than 40 seconds.

When told to delete someone's request, it once chose to show the person's own requests. Nothing could be deleted.

Online, the assistant is off because Vercel cannot run Ollama. The app shows a video of it instead.

## Built with

Python, FastAPI, PostgreSQL, Ollama and Vercel.

## Run it on your computer

You need Python 3.13 and PostgreSQL. These commands are for Git Bash on Windows.

```sh
createdb -U postgres agorana
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements-dev.txt
cp .env.example .env
```

Fill in `.env`, then run:

```sh
.venv/Scripts/python reset_db.py .env
.venv/Scripts/python -m uvicorn app.main:app --port 8000 --env-file .env
```

**`reset_db.py` deletes all the data** and creates empty tables.

### Use the assistant

1. Install [Ollama](https://ollama.com).
2. Run `ollama pull qwen3:4b`.
3. Set `AI_PROVIDER=ollama` in `.env`, then restart the server.

### Settings

| Name | What it is for |
|---|---|
| `DATABASE_URL` | Connects to the database |
| `TEST_DATABASE_URL` | Database for tests. Its name must end in `_test`. |
| `JWT_SECRET` | Signs the demo logins. Use at least 32 random characters. |
| `CRON_SECRET` | Protects the nightly clean-up |
| `CLIENT_URLS` | Websites allowed to use the server |
| `AI_PROVIDER` | `off` or `ollama` |
| `AI_MODEL` | `qwen3:4b` if not set |
| `AI_DAILY_LIMIT` | Questions a day for all visitors. 200 if not set. |

## Tests

**The tests delete everything in the test database.**

```sh
.venv/Scripts/python -m pytest
```

There are 179 tests. Many use a pretend AI that gives wrong answers on purpose.

To test the real AI:

```sh
.venv/Scripts/python eval/run.py final.json
```

## Limits

- Anyone can play any person in their demo. A real company would need proper logins.
- The assistant does not remember earlier questions.
- Official holidays are listed for 2026 and 2027. Eid 2027 must be confirmed.
- The company rules are made up and are not legal advice.
