# Learn Something repository refactor

Make the browser the supported student interface and organize the code around the features it serves. Move source files in small stages that preserve the browser API and existing study data. Store project plans under `docs/` so the setup guides describe how the app works today.

## Frontend structure

Move the React code from `frontend/src/web/` into `frontend/src/`. Once the terminal sources are removed, the extra `web/` directory has no purpose.

```text
frontend/
  index.html
  launch
  src/
    main.jsx
    app/          # App shell, sidebar, hash routes, and course navigation
    components/   # Shared buttons, dialogs, Markdown, and loading/error states
    hooks/        # useOperation and useAction
    api/          # Operation requests, uploads, and source URLs
    features/
      courses/    # Course library, class list, and class topics
      imports/    # Create, link, and upload workflows
      study/      # Topic chat, quiz dialog, countdown, and progress
      reviews/    # Review queue and conversation views
      wiki/       # Wiki library, page viewer, search, and citations
      settings/   # Course settings, study files, and model logs
    utils/        # Shared formatting helpers
    styles.css
```

- Make `main.jsx` mount the React app and load CSS. Move route parsing and navigation from the current `main.jsx` into `app/`. Preserve existing hash URLs, including class history links and topic deep links.
- Split `ui.jsx` by responsibility. Shared visual components belong in `components/`, request hooks in `hooks/`, and date formatting in `utils/`. Keep quiz draft keys, timer formatting, and quiz-specific state next to the study feature. Reuse the existing Markdown sanitizer for tutor replies, wiki pages, and progress files.
- Split `topic.jsx` into the topic chat, quiz dialog, and progress viewer. Move the class list out of `chat.jsx` and keep shared conversation rendering available to reviews and read-only history. Move citation rendering into the wiki feature so search and conversation views can import it without importing each other. Expose the topic progress viewer directly to course settings.
- Update `index.html` to load the new entry point. Preserve the Vite proxy, browser launch commands, API request shapes, and current styling. Group related UI into small files where it makes the feature easier to follow.

## Backend structure

Keep `backend` as the Python package name. Organize subpackages by workflow, then give transport code a narrow interface to call.

```text
backend/src/backend/
  web.py           # Stable module entry point for frontend/launch
  cli.py           # Backend maintenance and scriptable commands
  settings.py
  http/            # Loopback server, static files, uploads, HTTP parsing
  application/     # Operation dispatch, validation, and response envelopes
  courses/         # Catalog, class records, and import previews
  study/           # Topic sessions, quiz schemas and grading, progress, reviews
  wiki/            # Extraction, ingestion, page rendering, search, integrity
  persistence/     # Filesystem journal and course-local SQLite topic registry
  models/          # Provider adapters and structured-response handling
  telemetry.py
```

- Split `worker.py` first. The browser calls `Worker.request()` directly from `web.py`; extract that request dispatch and its response envelope into `application/`. Keep request IDs, operation names, error codes, usage fields, and state lifetimes for previews and model overrides. Keep JSON Lines framing separate so it can be removed without changing the HTTP route. Group handlers by feature where it reduces the size of the dispatcher.
- Split `courses.py` into catalog and class records, plus import preview orchestration. Give the registry a supported way to validate class identity so it stops reaching into private course helpers. Keep preview and confirmation behavior together at the application boundary that owns a pending preview.
- Split `topic_study.py` into quiz contracts and model interaction, session transitions, and progress/pacing writes. Move review and legacy transcript handling from `teaching.py` into `study/` alongside topic sessions. Move shared structured-response validation out of `teaching.py` so topic study and reviews can use it independently. Keep the first-quiz regression for required grading guidance and the normalization of reference answers.
- Group `extract.py`, `compiler.py`, `search.py`, `service.py`, and wiki page rendering under `wiki/`. Give `service.py` a name that identifies its import and integrity responsibilities. Use existing journal and SQLite logic under `persistence/`. The HTTP layer calls application operations, which call feature modules. Feature modules use storage and model interfaces without importing HTTP or the dispatcher.
- Preserve on-disk paths, IDs, and formats for the wiki manifest, linked courses, class history, topic registry, `progress.md`, `student.md`, and active quizzes. Preserve the operation that saves a graded round, lesson state, and progress together. Internal package moves need no study-data migration.

## Retire terminal frontends

- Remove the C++/FTXUI app sources from `frontend/src/`, `frontend/CMakeLists.txt`, and `frontend/tests/pty_smoke.py`. Remove the CMake entry from `.vscode/settings.json` and active setup instructions for building the binary. Continue ignoring local build output from older checkouts.
- Remove `llm-wiki tui` and its binary launcher. The Python `llm-wiki chat` REPL is also an interactive student interface. Retire it when the browser’s read-only legacy history and review workflows are verified. Keep the Python maintenance commands `init`, `ingest`, `search`, `ask`, and `check`, along with scriptable `teach` and `review` calls and their JSON output. Existing CLI-created study records stay readable.
- Audit callers of `llm-wiki-worker`. The in-repo runtime caller is the terminal frontend. Once the browser uses the extracted dispatcher and the caller audit passes, remove the worker’s JSON Lines entry point, console script, framing tests, and terminal handshake. Move tests for shared request validation and feature behavior to the application or HTTP boundary.
- Keep `./frontend/launch`, `./frontend/launch --dev`, and the `backend.web` module entry point working. Check a clean installation using only the existing Python and Node toolchains.

## Consolidate planning docs

| Current location | Planned location |
| --- | --- |
| `FRONTEND_IMPLEMENTATION_PLAN.md` | `docs/archive/terminal-frontend-plan.md` |
| `backend/IMPLEMENTATION_PLAN.md` | `docs/archive/wiki-cli-implementation-plan.md` |
| `backend/REFACTOR_PLAN.md` | `docs/archive/concept-pages-and-model-refactor.md` |
| Original roadmap, iterations, and checkpoints embedded in `README.md` | `docs/archive/original-project-roadmap.md` |
| `backend/llm-wiki.md` | `docs/references/llm-wiki.md` |
| `docs/topic-chat-study-plan.md` | `docs/topic-chat-study-plan.md` |

Add a `docs/README.md` linking to active plans, archived plans, and references. Mark the moved terminal and backend plans as historical and repair their relative links. Make the root README a short project overview with setup and links. Keep the browser setup guide in `frontend/README.md`, the backend configuration and maintenance guide in `backend/README.md`, and coding conventions in `backend/AGENTS.md`.

## Implementation order and verification

1. **Establish the baseline.** Run the backend suite and frontend production build. Capture a browser smoke flow with a temporary course and a fake model. Cover import preview and confirmation, a class and topic chat, quiz retry and mastery, progress links, and a scheduled review. Include pre-existing legacy history plus an active timed quiz in the persistence checks.
2. **Extract the browser’s backend boundary.** Separate application dispatch from JSON Lines framing while keeping the HTTP route and operation contract stable. Move the HTTP adapter and verify uploads, source downloads, validation errors, and model-status responses.
3. **Reorganize both sides.** The frontend feature moves and backend package moves can proceed in parallel after the API boundary is stable. Move a feature or package at a time, update imports and test patch targets in the same change, and run the relevant checks before moving on. The documentation moves can run alongside these code changes.
4. **Remove the terminal code.** Verify legacy conversations in the browser and retained Python commands before removing interactive entry points. Delete the terminal sources and unused transport together with their build and package references. Check that active project docs and editor settings point to supported workflows.
5. **Verify from a clean checkout.** Sync the locked backend dependencies, install frontend dependencies, build, and start the browser using `./frontend/launch`. Run the backend suite and browser smoke flow against the refactored code. Reopen an existing course and confirm that active quiz deadlines, drafts, completion ticks, relative progress links, and the same-class recall boundary survive the refactor.
