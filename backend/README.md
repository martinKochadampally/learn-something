# Learn Something backend

Compile lecture PDFs and PowerPoint decks into a Markdown wiki, then search, ask questions, or study with a tutor that cites your materials.

The browser app opens a course library with topic chats, timed quizzes, and a shared review queue for each course. Use the Python commands below for scripting and maintaining a wiki. [Browser setup](../frontend/README.md)

## Setup

From this directory, install the package with Python 3.12 or later and uv.

```sh
uv sync --no-editable
source .venv/bin/activate
llm-wiki init ./biology
```

For a fresh setup, copy `.env.example` to `.env` in the repository root and fill in your model settings. The browser server and Python commands installed in the project's virtual environment use this file regardless of the working directory. Git ignores `.env`. Exported environment variables take precedence.

```dotenv
PRIMARY_MODEL=deepseek:deepseek-flash
PRIMARY_API_KEY=your-key
PRIMARY_URL=
SECONDARY_MODEL=ollama:mistral:latest
SECONDARY_API_KEY=
SECONDARY_URL=
CHAT_MODEL_ROLE=primary
```

| Role | Tasks |
| --- | --- |
| Primary | Compile cited concepts and split folders that exceed the page limit. |
| Secondary | Route new pages to existing folders, rank search results, and answer study questions. |

Set `CHAT_MODEL_ROLE` to `primary` or `secondary` for topic chats, class chats, review chats, and CLI tutoring. The example uses the primary DeepSeek configuration for chats. Setups without this override use the secondary role.

Set either role to `provider:model` with any compatible chat model ID from DeepSeek, OpenAI, or Ollama. Both roles can use the same provider or model. A bare provider name selects its default model (`deepseek-flash`, `gpt-5-mini`, or `mistral:latest`).

Use `PRIMARY_API_KEY` or `SECONDARY_API_KEY` for a hosted role. If its key is unset, the backend uses `DEEPSEEK_API_KEY` or `OPENAI_API_KEY` for the selected provider. Local Ollama needs no key. If you configure only one role, its model and key handle both sets of tasks. Search and answer prompts go to that provider when it is hosted.

Set `PRIMARY_URL` or `SECONDARY_URL` to override that model's API base URL. Leave them blank to use provider defaults. For Ollama, use the server URL such as `http://localhost:11434`. For a hosted model, use the API base URL, including any required version path such as `/v1`. When you configure only one role, its URL applies to both. `OLLAMA_URL` still works as a shared fallback for Ollama roles.

For the example local model, start Ollama and run `ollama pull mistral:latest`.

Copy any settings you customized in an older `wiki.toml` into `.env`. The backend uses `.env` and the environment for both new and existing wikis.

## Import and study

```sh
llm-wiki ingest ./biology lecture-01.pdf --dry-run
llm-wiki ingest ./biology lecture-01.pdf
llm-wiki ingest ./biology lecture-02.pptx
llm-wiki search ./biology "DNA replication" --limit 3
llm-wiki ask ./biology "What role does helicase play?"
llm-wiki check ./biology
```

`ingest` creates and initializes the wiki directory if it does not exist. A dry run prints the proposed changes and diff while leaving the destination untouched. It can make paid requests to the selected provider. Open `wiki/index.md` inside the project to browse the compiled pages and follow citations back to the archived lectures.

Ingestion sends extracted text and relevant wiki context to the selected provider. It preserves the original in `raw/` and creates or updates cited OKF Study Concept pages. Adjust `MAX_PAGES_PER_FOLDER` in `.env` to change the default limit of 20 content pages. Folder splits run during ingestion. Search starts at the root index and chooses child indexes or cited pages at each step.

The backend uses POSIX filesystem locking on macOS and Linux. Edit `SCHEMA.md` to change the instructions used on future imports.

Search falls back to keyword ranking when its model is unavailable. If answer generation fails, `ask` reports the error and retains the retrieved passages so you can inspect the evidence. After an interrupted ingest, run `check` and inspect any findings before retrying.

## Scripted tutoring and reviews

```sh
llm-wiki teach ./biology "Help me understand DNA replication for my exam"
llm-wiki teach ./biology --reply "I think each new molecule uses one original strand."
llm-wiki teach ./biology
llm-wiki review ./biology
llm-wiki review ./biology --start
```

`teach` handles one turn at a time. Use `--reply` for an answer, a clarifying question, or a hint request. For multiple choice, send the option letter. Add `--json` to use the result in a script.

The first practice question adds the cited concept to the review queue. Successful practice on schedule rechecks the same concept after one day, two weeks, and 30 days from the first successful attempt, then every 30 days. An incorrect attempt schedules another try the following day. Late completions shift the later reviews to preserve spacing. Reviews start with a fresh question before showing explanations. Asking for a hint leaves the review due.

Use a course name, topic, or study goal to start. The tutor retrieves cited wiki passages and asks a model how to teach the topic. If it needs a narrower scope, pass an updated study request. A lesson gives a short explanation or feedback, cites the source material, and asks one question at a time.

Scripted tutoring uses a standalone session for each wiki. Running `teach` with just the wiki path redisplays its last turn without a model call. A new study request replaces that standalone session and can draw on recent progress. A linked wiki with a standalone session displays it as **Existing chat** in the browser.

- **`student.md`** is an editable profile created after the first successful lesson. Add goals, deadlines, prior knowledge, difficult topics, examples that work for you, pacing or accessibility needs, and how you prefer to receive hints and feedback. You can create the file before the first lesson to personalize it.
- **`progress.md`** keeps dated entries with the topic, observed understanding or gaps, the next learning goal, and the scheduled review date.
- **`study/teaching-prompt.md`** holds the active topic’s system prompt. **`study/session.json`** stores the latest turn, recent chat, and source excerpts. **`study/reviews.json`** keeps the review queue and recent questions across sessions.

CLI tutoring sends the request, recent conversation, selected excerpts, up to 3,000 characters of the profile, and the latest 4,000 characters of progress to the configured chat model. For a hosted model, that context goes to the provider.

## Token usage and logs

Every CLI command reports its run ID in JSON and a usage summary in both output modes. For example, to see what a trial compilation used:

```sh
llm-wiki --json ingest ./biology lecture-01.pdf --dry-run
```

The `usage` object contains known `input_tokens`, `output_tokens`, `total_tokens`, `attempts`, `incomplete_calls`, and a `by_model` breakdown. An answer includes both local retrieval and answer generation. A duplicate import makes zero calls. A timeout can leave the number of tokens unknown. In that case the attempt still counts, and the totals represent only known usage. Cached and reasoning counts, when present, are part of the totals.

Successful ingests add a usage line to the wiki's `log.md`. The CLI writes operational events to `~/.local/state/llm-wiki/usage.jsonl` by default. The browser writes to `usage.jsonl` in its selected study folder. Set `USAGE_LOG_PATH` in the environment or the root dotenv file to override either default. Each JSON line carries a UTC timestamp and a run ID. Model attempts record their operation, provider, model, duration and reported usage. Diagnostics reference the original attempt. Dry runs and failed operations are logged even when no wiki changes are committed.

## Output and exit codes

Both `llm-wiki` and `backend` invoke the same CLI. Output defaults to human-readable text. Pass `--json` before or after the subcommand to emit one JSON object on stdout.

```sh
llm-wiki search ./biology "helicase" --json
llm-wiki --json check ./biology
```

Ingest reports `status`, `changes`, and `warnings`, with the preview in `diff` for a dry run. Search returns ranked `results` with excerpts and citations. Ask also returns the `answer` and its numbered `citations`. A teach turn includes cited `blocks`, an optional `question` with its format and choices, an `assessment`, and a `next_step`. Review returns scheduled concepts and their dates. Check returns a `findings` list. Command exceptions produce an `error` field in JSON mode or a diagnostic on stderr in human mode.

Exit status is 0 on success, 1 for an operation error or integrity findings, and 2 for argument parsing errors.
