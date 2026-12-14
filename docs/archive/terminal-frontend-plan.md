# Study wiki terminal frontend implementation plan

> Historical plan. See the [documentation index](../README.md) for the current workspace.

Build a C++20 terminal frontend with FTXUI and CMake for macOS and Linux. The app opens to Courses, then Classes, then Chat. Each course owns a wiki and one spaced-review queue. Each class is a separate chat with its own transcript and tutor state. Python remains responsible for study behavior, model calls, and persistence. The existing `llm-wiki` commands continue to use the same backend. [FTXUI documentation](https://arthursonzogni.github.io/FTXUI/) · [Current backend workflow](../../backend/README.md)

## Student workflow

1. **Courses.** Open a course, create a course from a local PDF or PPTX, or link an existing wiki. Home always leads back to this list.
2. **New course.** Ask for the first file path and use the primary model to draft short teaching instructions based on the lecture material. Let the student enter the course name and edit the instructions alongside the import preview. Confirming saves both fields and applies the exact previewed import. Open the Classes menu after saving.
3. **Classes.** Create an automatically named class chat or reopen one at its latest turn. Show the most recent activity and the course’s due-review count. Provide entry points to Course settings, the wiki library, and reviews.
4. **Chat.** Provide a scrollable transcript, multiline composer, slash-command completion, and a shortcut back to Classes. Route plain text by tutor state. An idle tutor accepts a topic, a clarification accepts a revised request, and an active lesson accepts replies and hints. `/topic` starts a new topic within the current class. `/upload` prompts for a path or accepts one inline, then previews changes to the course wiki. A successful import becomes available from every class. An existing lesson retains its selected evidence until the student starts a new topic.
5. **Course settings and reviews.** Let students view and edit both the generated name and teaching instructions. Apply saved instructions on the next tutor turn in every class. Reviews show due and upcoming concepts and open the next due question in a course review chat so an unfinished class lesson remains resumable.

## Boundaries and design patterns

| Boundary | Implementation |
|---|---|
| C++ terminal app | Put the frontend under `frontend/`. Keep FTXUI components focused on rendering and input. Compose them around a small application state that tracks the active screen, selection, drafts, pending request, and displayed result. Use one UI thread and post worker results back as events. |
| Command pattern | Use one table of command names, argument rules, help text, availability, and handlers. The slash menu, shortcuts, and buttons dispatch the same typed actions. Store action data and handler functions without a subclass per command. |
| Adapter pattern | Use one C++ backend client to translate typed actions and results to and from the worker protocol. Keep subprocess and wire details behind this boundary. A fake backend client can drive the screens during tests. |
| Python application operations | Add a local worker entry point that calls the same application operations as the CLI. Extract shared dispatch and run finalization from `cli.py` where needed. Reuse `service`, `storage`, `search`, `teaching`, `models`, `settings`, and `telemetry`. Keep CLI parsing, printing, and exit-code mapping at the CLI entry point. |
| Resource ownership | Use C++ RAII for pipes, child lifetime, and terminal restoration. Pin frontend dependencies in CMake. Keep credentials in Python’s existing configuration and export only display-safe settings. |

Use composition, typed values, and plain functions for the remaining boundaries. [Adapter pattern](https://refactoring.guru/design-patterns/adapter) · [Command pattern](https://refactoring.guru/design-patterns/command) · [Backend conventions](../../backend/AGENTS.md)

### Worker protocol

- Launch one Python child per frontend process with an argument vector. Exchange versioned, newline-delimited UTF-8 JSON over pipes. The handshake reports the protocol version. A request carries an ID, operation, and typed parameters. A response carries the same ID, a typed result or error, and usage, warnings, and a run ID when available. Reserve stdout for protocol messages and drain stderr separately.
- Group operations around course and class lookup and edits, course and upload preview/confirm/discard, tutor open/turn, review list/start, search/ask, library and study files, integrity checks, and settings and logs. Keep schemas explicit in Python and C++. Commit shared wire fixtures when implementing the protocol.
- Start with one in-flight backend request. Keep keyboard input and scrolling responsive and show which operation is running. Route a result to the course and class captured at submission. Keep the current provider behavior of complete, validated responses. Add cancellation only when the worker can distinguish a cancelled operation from one that has already committed.
- Use bounded frames and paginate transcript and log reads. Keep large diffs in the worker and fetch them by file or section. On worker failure, reload persisted state before offering a retry. Never replay a write automatically after a lost response. Pending previews expire when their worker exits and can be generated again on request.

## Persistence and consistency

| Scope | Data and invariants |
|---|---|
| Course | Stable ID, editable name and teaching instructions, wiki and archived sources, student profile, progress, and review queue. Use a configurable library directory. Keep course metadata under the wiki root so settings and tutoring can use the same locking boundary. A linked course stores a reference to the existing canonical wiki root. Reject a duplicate registration for the same root. |
| Class | Stable ID, display name, timestamps, transcript, tutor session, and topic strategy. Keep class data in `study/classes/<class-id>/` under the course’s wiki root. Use backend-generated IDs for directories so renaming never moves data. Save the public transcript independently of the bounded history passed to the model. |
| Review | Keep one record per stable concept ID across classes, using the existing scheduling intervals. Persist the active course review session separately from class sessions. Keep the review pending through hints and unassessed turns, then refresh the course queue after an assessment. |
| Existing wikis | Keep existing wiki and source files in place. Expose the existing single tutor session as a default class backed by the legacy layout. This lets its existing CLI callers and the frontend continue that session without copying or resetting it. The archive, progress, and existing reviews stay available when linking. |

Use the existing wiki lock and journal to commit a tutor turn with its class transcript, progress update, and review update. Extend the tutor’s snapshot checks to include class state and the teaching instructions used for that turn. When shared study data changes concurrently, surface a conflict and reload the current state. A reopened chat renders its saved view without contacting a provider. Return public lesson data from Python so pending multiple-choice answers stay server-side. [Storage locking](../../backend/src/backend/persistence/storage.py#L203) · [Tutor turn and persistence](../../backend/src/backend/study/teaching.py#L372)

### First upload and subsequent uploads

- For a new course, initialize a staging wiki on the same filesystem as the library. Run the existing planner once and derive a bounded course brief from the material already processed. Ask the primary model for short teaching instructions and use the student's course name. Keep the import preview available if instruction generation fails so the student can retry that step alone. Treat the editable instructions as teaching guidance within the tutor’s citation and assessment rules. Keep them separate from the class-specific strategy.
- Keep preview plans in the Python worker and return opaque IDs to C++. Bind each ID to the target wiki and plan revision. On confirmation, use the planned writes and file snapshot, even if the original upload path now contains different bytes. Revalidate the revision and the files used as preconditions, including the schema, so a manual edit while the preview is open produces a conflict. Take the lock during validation and apply, with no lock held while the student reads the preview.
- Confirm course creation by applying the plan and saving metadata in staging, then publishing the complete directory under the stable course ID. The course list includes only published entries. Discard removes staging. Keep abandoned staging directories outside the course list and clean them up without touching active drafts. If the source yields no updates, show the reason and let the student choose another first file.
- For `/upload`, reuse the same preview and confirm path against the active course. Surface duplicates, no updates, extraction warnings, creates, updates, moves, and deletions. Applying uses zero additional model calls. Refresh the library and source lists after a successful apply. [Current import planner and apply](../../backend/src/backend/wiki/ingestion.py#L177)

## Backend coverage

| Area | Frontend behavior |
|---|---|
| Wiki setup and import | New course or link existing wiki. `/upload` from chat, with diff preview, apply, and discard. |
| Browse, search, and ask | Browse the index, concept pages, and source archive. `/search` accepts a result limit and shows fallback and truncation. `/ask` shows numbered citations and retains evidence if answer generation fails. Resolve citation targets within the active wiki and show the exact slide or PDF page number. |
| Tutor and review | Show cited lessons, clarifications, hints, short answers, multiple-choice practice, and assessment. `/review` opens the course queue and its next due question. |
| Course and study files | Edit course settings, the student profile, and the wiki schema. View progress and the active class strategy. |
| Models and diagnostics | Show effective primary and secondary roles, configured provider and model, and credential presence. Offer validated session-only model overrides. `/check` shows integrity findings. Show operation logs, import history, run IDs, per-model usage, and incomplete counts. |

## Implementation sequence

| Milestone | Work and acceptance |
|---|---|
| 1. Establish the boundary | Scaffold the CMake target and FTXUI menus with a fake client. Add the Python worker, handshake, and an existing read operation. Verify terminal restoration, malformed responses, and that existing CLI JSON and exit codes pass their tests. |
| 2. Create and open courses | Add the library and linking flow, staged first import, primary-model metadata draft, editable preview, and Course settings. Create a course from a fixture. Verify discard, metadata retry, rename, and that confirmation applies the reviewed content without another compilation. |
| 3. Resume classes and take reviews | Add class persistence, chat and transcript rendering, teaching instruction composition, and the course review chat. Interleave two classes, restart the app, and resume both pending questions. Verify both classes use edited course instructions on their next turns and share the schedule for the same concept. |
| 4. Finish backend coverage | Wire `/upload`, search, ask, citation browsing, study files, schema, integrity checks, model status, and logs. Verify uploads are visible across classes and that search evidence remains visible after answer-generation failure. |
| 5. Verify and package | Run the backend suite and C++ build and protocol checks. Smoke-test keyboard navigation, focus, resize, and terminal recovery in a real terminal. Walk through course creation, two class chats, `/upload`, one review, and a restart. Document installation, launch, the library directory, and supported platforms. |

Use temporary wikis and fake model responses for reproducible checks. Target regressions the existing suite cannot see, including resuming two independent chats, competing reviews of the same concept, saving settings during a tutor turn, stale import previews, and a worker disconnect immediately after a commit. Verify CLI and frontend behavior for the legacy session and confirm logs omit lecture content, student messages, and credentials. When the effective provider is hosted, show which provider will receive lecture or student context near the relevant action.
