# Study wiki CLI

Compile lecture PDFs and PowerPoint decks into a Markdown wiki, then search the wiki for passages or ask questions with page and slide citations.

## Setup

From this directory, install the package with Python 3.12 or later and uv.

```sh
uv sync --no-editable
source .venv/bin/activate
llm-wiki init ./biology
```

Set `LLM_PROVIDER` and the matching credential in a Git-ignored `.env` in the directory where you run the CLI. Exported environment variables take precedence. To use OpenAI, for example, set:

```dotenv
LLM_PROVIDER=openai
OPENAI_API_KEY=your-key
```

| Ingestion provider | Credential | Default model | Model override in `wiki.toml` |
| --- | --- | --- | --- |
| `deepseek` (default) | `DEEPSEEK_API_KEY` | `deepseek-flash` | `model` |
| `openai` | `OPENAI_API_KEY` | `gpt-5-mini` | `openai_model` |

The selected provider compiles the lecture, routes new pages, and proposes folder splits. Existing wikis can switch providers by changing `LLM_PROVIDER` and supplying its key. Custom models must support Chat Completions with JSON object output.

For local ranking and answers, start Ollama and run `ollama pull mistral:latest`. Edit `ollama_url` and `ollama_model` in the project's `wiki.toml` to select another Ollama instance or model.

## Import and study

```sh
llm-wiki ingest ./biology lecture-01.pdf --dry-run
llm-wiki ingest ./biology lecture-01.pdf
llm-wiki ingest ./biology lecture-02.pptx
llm-wiki search ./biology "DNA replication" --limit 3
llm-wiki ask ./biology "What role does helicase play?"
llm-wiki check ./biology
```

A dry run prints the proposed changes and diff. It can make paid requests to the selected provider. Omit `--dry-run` to apply the ingest. Open `wiki/index.md` inside the project to browse the compiled pages and follow citations back to the archived lectures.

Ingestion sends extracted text and relevant wiki context to the selected provider. It preserves the original in `raw/` and generates OKF Study Concept and Source Summary pages. Adjust `max_pages_per_folder` in `wiki.toml` to change the default limit of 20 content pages. Folder splits run during ingestion. Search starts at the root index and chooses child indexes or cited pages at each step.

This version uses POSIX filesystem locking on macOS and Linux. Wiki pages are managed by the CLI. Edit `SCHEMA.md` to change the instructions used on future imports.

Search falls back to keyword ranking when Ollama is unavailable. If answer generation fails, `ask` reports the error and retains the retrieved passages so you can inspect the evidence. After an interrupted ingest, run `check` and inspect any findings before retrying.

## Output and exit codes

Both `llm-wiki` and `backend` invoke the same CLI. Output defaults to human-readable text. Pass `--json` before or after the subcommand to emit one JSON object on stdout.

```sh
llm-wiki search ./biology "helicase" --json
llm-wiki --json check ./biology
```

Ingest reports `status`, `changes`, and `warnings`, with the preview in `diff` for a dry run. Search returns ranked `results` with excerpts and citations. Ask also returns the `answer` and its numbered `citations`. Check returns a `findings` list. Command exceptions produce an `error` field in JSON mode or a diagnostic on stderr in human mode.

Exit status is 0 on success, 1 for an operation error or integrity findings, and 2 for argument parsing errors.
