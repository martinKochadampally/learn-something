# Learn Something browser app

The React and Tailwind CSS frontend opens the course library. Each course has a cited wiki and a shared review queue. Each class tracks its own progress through the wiki topics.

## Build and launch

Install Node.js 22.12 or newer, Python 3.12 or newer, and uv. Run this command from the repository root to install dependencies, build the frontend, and start the local server.

```bash
./run
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). Set up your model providers before creating a course or sending a tutoring message. [Backend and model setup](../backend/README.md)

The app uses the existing study library at `~/.local/share/llm-wiki`. Set `LIBRARY_PATH` in the backend configuration or pass `./run --library /path/to/library` for one run. Use `--port` to choose a different local port.

## Study

1. Choose **New course** and select a PDF or PowerPoint file. Review the wiki changes and edit the course name and teaching instructions before confirming. **Link existing wiki** adds a wiki directory in place.
2. Open a course, select **New class** or open an existing class, then choose a wiki topic. The tutor saves a study plan when you first open the topic. Take each quiz to get feedback and follow-up questions. A tick appears next to the topic when you demonstrate mastery.
3. Use **Upload material** to preview additional lecture files. Find concepts and sources in **Wiki library**, find cited excerpts in **Search wiki**, and practice due concepts in **Reviews**.
4. Open **Study progress** in a topic to see its plan and quiz milestones. The course-level **Study progress** overview is available under **Course settings**, along with teaching instructions and the student profile. **Models & logs** shows configuration, session overrides, and usage.

## Develop

Start the local API with `./frontend/launch --dev`, then run `npm --prefix frontend run dev` in another terminal. Open the URL printed by Vite. Its development server proxies API calls to port 8765.

```sh
npm --prefix frontend run build
PYTHONPATH=backend/src backend/.venv/bin/python -m unittest discover -s backend/tests
```

The browser talks to a loopback-only Python server. The server keeps pending preview plans and session model overrides in memory. React screens live under `src/features/`, shared UI under `src/components/`, and HTTP requests under `src/api/`.
