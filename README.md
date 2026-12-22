# Learn Something

Learn Something is a locally run study application that turns lecture PDFs and PowerPoint decks into searchable Markdown wikis. Students can trace concepts back to their source materials, work through topics with an AI tutor, and track their progress across study sessions.

## Current capabilities

- **Course library.** Import lecture materials to create a course or link an existing wiki. Preview wiki changes before adding new materials.
- **Topic tutoring.** Work through examples, inline algorithm traces, and timed quizzes. The tutor adapts its explanations based on student answers and saves progress in the course library.
- **Search and review.** Find cited passages with **Search**, ask course questions with **Ask wiki**, and practice due concepts in **Reviews**.

Topic chats use the selected wiki page and can draw on excerpts from up to four completed topics in the same class when preparing a lesson. Use **Search wiki** for course-wide lookup. Class chat also searches the wiki when it starts a lesson.

## Local setup

**Prerequisites** · Python 3.12 or newer, uv, and Node.js 22.12 or newer.

From the repository root, run the following command to install the locked dependencies, build the browser app, and start the local server.

```bash
./run
```

1. Open the app. On first launch, choose a folder for your study files or accept the default app data folder. [Open Learn Something on port 8765](http://127.0.0.1:8765) · [Storage and browser setup](frontend/README.md#build-and-launch)
2. Configure a model provider before importing a lecture or starting a chat. Use the root `.env.example` as the template for your local `.env` file. [Model configuration](backend/README.md#setup)
3. Choose **New course** to import a lecture or **Link existing wiki** to open an existing course. [Browser study guide](frontend/README.md#study)

Use `./run --port 8766` to change the port or `./run --library /path/to/library` to select a different course library for one run. Press **Ctrl+C** to stop the server.

## Repository structure

- `frontend/` contains the React browser app. [Frontend development guide](frontend/README.md#develop)
- `backend/` contains the Python API, wiki compiler, tutoring logic, and CLI. [Backend and CLI guide](backend/README.md)
- `docs/` contains feature plans, design references, and archived project documentation. [Documentation index](docs/README.md)

## Next version

The proposed topic chat experience uses shorter explanations, student-led follow-up, and optional checks for understanding. [Adaptive topic teaching inception brief](docs/adaptive-topic-teaching-inception.md)

On-demand wiki search in topic chats is also under consideration. It would let the tutor retrieve and cite prerequisites, definitions, and related concepts when the selected topic page leaves a gap.
