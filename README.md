# Local Study Tutor

A local-first study assistant that turns lecture PowerPoints into readable Markdown and a source-linked LLM wiki. Later iterations will use that knowledge base alongside student evidence and approved session memory to continue tutoring across chats.

## Project status

This repository is at the planning stage. The features below are milestones, not claims of implemented functionality. Installation commands, the selected model, and run instructions will be added when the first working pipeline exists.

The first priority is reliable PowerPoint processing. The second is a small, inspectable course wiki. Tutoring, retrieval, and memory follow after those foundations work.

## Why this project exists

I already study by uploading slides to AI and asking it to explain difficult material. Starting a new chat means rebuilding teaching instructions and explaining where I stopped. Previous answers and reasoning gaps are easily lost.

This project starts by making course material reusable. Its longer-term question is whether a new session can retrieve relevant course knowledge and saved study evidence, then suggest a reasonable place to continue without overstating what I understand.

## Planned stack

- **Python:** PowerPoint processing, Markdown generation, wiki construction, and evaluation.
- **Ollama:** local model inference. The model will be selected after testing quality and speed.
- **Markdown:** inspectable course summaries and interlinked concept pages.
- **React:** a minimal interface in a later iteration.

Target hardware: an M2 Pro Mac with 16 GB RAM. Compatibility and performance have not yet been measured. Version 1 is intended to process course and student data locally; hosted services and Jev AI are optional future experiments.

## Iteration 1: PowerPoint → Markdown summary

**Goal:** Read one `.pptx` lecture deck and produce a useful Markdown summary with traceable slide references.

### Workflow

1. Read the presentation in slide order. Initially support `.pptx`; legacy `.ppt` conversion is outside this milestone.
2. Extract slide titles, text, and tables where supported. Keep slide boundaries and distinguish speaker notes from visible slide content if notes are supported.
3. Save the extracted content as a source Markdown file before summarizing it.
4. Use a local LLM to summarize the material, preserving key definitions, relationships, and qualifications.
5. Save the summary separately, with the source filename and slide numbers supporting each section.
6. Compare the output with the original PowerPoint and record extraction problems or unsupported claims.

### Expected artifacts

| Artifact | Purpose |
| --- | --- |
| Original `.pptx` | Unmodified source of truth |
| Extracted Markdown | Slide-by-slide content for inspection |
| Summary Markdown | Condensed explanation with slide references |
| Processing report | Missing content, warnings, and review decisions |

### Done when

- One real lecture deck completes the pipeline and produces both Markdown files.
- Slide order and source references are correct.
- Empty slides and extraction failures are reported without silently dropping them.
- Important content carried only by diagrams, images, or equations is flagged for review when detected. Plain text extraction must not be presented as complete visual understanding.
- Manual comparison finds no unresolved material errors in the approved summary.
- The model, prompt, and source file used for the run are recorded.

The extracted content is the basis for checking the summary. A fluent summary alone is not evidence that extraction succeeded.

## Iteration 2: PowerPoint → LLM wiki

**Goal:** Build a small, interlinked course knowledge base from the deck processed in Iteration 1.

An LLM wiki here means persistent Markdown concept pages with source references and links between related concepts. This project is inspired by Andrej Karpathy's LLM wiki idea; the implementation will be deliberately small.

### Workflow

1. Use the original deck and checked slide-level extraction as source material. Do not build the wiki solely from the condensed summary, which may omit important details.
2. Identify a proposed set of concepts for review. Start with five concepts from one deck.
3. Generate draft Markdown pages with definitions, explanations, source references, and related concepts.
4. Create an index and relative links between pages.
5. Review each page against the slides. Approve, correct, or reject it, keeping unresolved details visible.
6. Save approved versions for later tutoring retrieval. Changes to an approved page return it to draft until checked again.

### Suggested concept page fields

- Concept title and stable ID.
- Review status: draft or approved.
- Definition and explanation supported by the slides.
- Examples, explicitly distinguished from source examples if generated.
- Related concepts with relative Markdown links.
- Source filename and slide numbers for substantive claims.
- Uncertainties, missing lecture context, and review notes.

### Done when

- Five checked concept pages and an index exist for one deck.
- Links resolve and citations point to the correct slides.
- Related ideas are connected without unnecessary duplicate pages.
- Unsupported details are corrected or flagged rather than asserted as course facts.
- Only approved page versions are eligible for future tutoring retrieval.
- The wiki can be inspected and edited without running the model.

## Later iterations

Once extraction and wiki construction work, build the remaining features incrementally:

1. **Source-grounded tutoring:** retrieve relevant approved pages and explain a selected topic with slide references. Keep teaching style and task instructions in a system prompt.
2. **Student evidence:** preserve questions, exact answers, hints, dates, and feedback. Store model interpretations separately from original answers.
3. **Session memory:** propose a short record of recent topics, unresolved gaps, and the stopping point. Require approval before saving changes and retain the previous approved version.
4. **Fresh-session resumption:** load teaching instructions, approved memory, course pages, and relevant evidence to propose the next activity.
5. **Minimal React interface:** expose sources, evidence, memory changes, and approval decisions.

These features depend on the first two milestones, but still need independent testing. Retrieval can miss relevant records, and memory can omit or misinterpret evidence.

**A wiki page never becomes evidence that I learned its contents.** Covering a topic or answering one question correctly does not establish lasting mastery.

## Evaluation

For the first two iterations, inspect extraction fidelity, summary accuracy, citation support, broken links, and wiki coverage against the original slides. Keep failed examples and corrections in the processing report.

For the later resumption prototype, collect three short study sessions and define six restart scenarios before final testing:

1. Normal continuation.
2. An older relevant reasoning gap.
3. A correct answer given after hints.
4. Conflicting answers.
5. A topic explained but never answered independently.
6. Missing evidence.

For each scenario, record required source/evidence IDs and acceptable next activities before viewing model output. Check retrieval coverage, citation support, omitted uncertainty, unsupported claims, and whether continuation is reasonable. Label constructed cases separately from real sessions.

Report observed results and limitations. Accurate resumption does not prove improved learning, lasting mastery, or effectiveness for other students.

## Proposed file organization

This layout is a proposal; these application folders have not yet been created.

```text
data/
  sources/             # Original lecture decks
  extracted/           # Slide-by-slide Markdown
  summaries/           # Source-linked summaries
  reports/             # Extraction warnings and review records
wiki/
  index.md
  concepts/            # Draft and approved concept pages
student/
  evidence/            # Original answers and assistance received
  memory/              # Approved session memory and prior versions
prompts/               # Summary, wiki, and tutor instructions
backend/               # Python processing and application logic
frontend/              # Later React interface
evaluation/            # Scenarios, expected evidence, and results
```

## Setup and usage

No runnable application or verified setup procedure is available yet. Iteration 1 must add:

- Tested Python and Ollama versions and required packages.
- The exact local model and model-download instructions.
- Installation and execution commands.
- A small example showing input, output locations, and expected behavior.
- Measured runtime and memory observations on the target Mac.

## Scope and data handling

Start with one lecture deck and one student. Preserve original files, keep generated artifacts separate, and keep course material and student records out of public commits. Review the actual pipeline before claiming all processing stays local.

Not planned for version 1: multiple users, model training, vector databases, automatic wiki publishing, autonomous memory updates, mastery scores, elaborate review scheduling, or a polished interface. Visual slide interpretation and legacy PowerPoint support require separate scope decisions.

## Project checkpoints

- **First implementation checkpoint:** complete Iteration 1 with one deck before expanding the system.
- **Next checkpoint:** generate and approve the five-page wiki, then demonstrate retrieval with two pages and one real student response.
- **Previously planned checkpoint:** November 25, 2026, for an end-to-end restart demonstration; reassess against actual progress on the first two milestones.
- **Final project deadline:** December 4, 2026.

Weekly availability remains uncertain. Reduce concept count and interface polish if necessary while preserving source checks, review controls, and evaluation.
