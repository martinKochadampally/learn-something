# Learn Something

Learn Something turns lecture PDFs and PowerPoint decks into a cited Markdown wiki. Study each topic in the browser with worked examples, inline algorithm traces, and timed quizzes. The tutor uses your answers to shape the next explanation and saves progress in your course library.

## Run locally

Install Python 3.12 or newer, uv, and Node.js 22.12 or newer. Run this command from the repository root.

```bash
./run
```

The script installs the locked backend and frontend dependencies, builds the browser app, and starts the local web server. Open the app at the address below. In a fresh setup, configure a model provider before importing a lecture or starting a chat. Use **New course** to import a lecture or **Link existing wiki** to open a course you already have. [Open Learn Something](http://127.0.0.1:8765) · [Model configuration](backend/README.md#setup)

Pass `--port 8766` to use a different port or `--library /path/to/library` to use a different course library for that run. Press **Ctrl+C** to stop the server.

## Topic chats and wiki access

Each topic chat reads the selected wiki page and can receive excerpts from up to four completed topics in the same class for recall. This context is supplied when the tutor prepares a lesson. For on-demand lookup across the course, open **Search wiki** and use **Search** or **Ask wiki**. The older class chat also searches the wiki when it starts a lesson.

## Possible future feature

- **On-demand wiki search in topic chats.** Give the tutor access to the existing wiki search so it can look up prerequisites, definitions, or related concepts when the selected page leaves a gap. The lesson could link to the pages it used while staying focused on the selected topic.

## Project guides

- [Browser setup and development](frontend/README.md)
- [Backend configuration and scriptable commands](backend/README.md)
- [Project plans and historical documentation](docs/README.md)
