# Study wiki CLI implementation plan

> Historical plan. See the [documentation index](../README.md) for the current workspace.

For the next implementation milestone, follow the [concept-only, LangChain, and token logging refactor plan](concept-pages-and-model-refactor.md). It supersedes the source-summary and model-client design below.

Build a Python CLI that turns lecture PDFs and PowerPoint decks into a growing, cited Markdown wiki. DeepSeek helps compile the wiki when a student adds material. Ollama powers local semantic search and answers when the student studies. A future frontend should be able to call the same application functions the CLI uses. The design follows the raw source, wiki, and schema layers in [llm-wiki.md](../references/llm-wiki.md).

## Student workflow

```sh
llm-wiki init ./biology
llm-wiki ingest ./biology lecture-01.pdf --dry-run
llm-wiki ingest ./biology lecture-01.pdf
llm-wiki ingest ./biology lecture-02.pptx
llm-wiki search ./biology "how cells copy their DNA"
llm-wiki ask ./biology "How does replication differ from transcription?"
llm-wiki check ./biology
```

Use `search` to find and inspect material. It starts at `wiki/index.md`, follows relevant subfolder indexes, and returns excerpts from the pages it finds with original page or slide references. Ollama ranks entries by relevance, and keyword matching is available when Ollama is offline. Use `ask` to get a synthesized explanation. It runs the same traversal, then uses an Ollama chat model to write an answer with citations or report insufficient evidence. Both commands run locally.

Ingestion applies validated changes by default. A dry run shows proposed text edits and moves without modifying the wiki. It can still use paid DeepSeek calls. Extraction covers text, including slide notes. If only some slides or pages contain readable text, report what was skipped and keep the original numbering.

## Implementation sequence

Each step ends with an observable acceptance check. The assignments in parentheses map to the development model and reasoning settings below.

### 1. Define the application boundary and initialize a wiki (senior, then standard)

- Extend the existing Python 3.12 package under `src/backend/` and register the `llm-wiki` entry point in `pyproject.toml`. Use the existing uv workflow.
- Make the CLI responsible for parsing arguments, displaying results, and mapping errors to exit codes. Put `init`, `plan_ingest`, `apply_ingest`, `search`, `ask`, and `check` in application code with typed inputs and results. Start with simple functions and dataclasses.
- Initialize the following layout. Keep model names, the Ollama address, and the folder limit in configuration. Read the DeepSeek key from the environment.

```text
biology/
  wiki.toml        # Defaults include max_pages_per_folder = 20
  SCHEMA.md        # Editorial rules, citation format, index conventions
  raw/             # Original documents, identified by content hash
  wiki/index.md    # Root of the OKF bundle
  log.md           # Chronological ingest and reorganization history
  .state/          # Manifest and transaction recovery data
```

**Acceptance** — Initialize a fresh directory and open its root index. Running initialization again preserves existing work. Initialization works without either model provider.

### Wiki page format

Use [Open Knowledge Format v0.3](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md) for the Markdown bundle rooted at `wiki/`. Keep raw documents, editorial rules, the application log, and recovery state alongside the bundle. Declare `okf_version: "0.3"` in the root index frontmatter and preserve it when regenerating the index. Subfolder indexes contain Markdown headings and links.

| Page type | Content |
| --- | --- |
| `Study Concept` | An explanation of one concept, with claim-level citations and links to related concepts. Later lectures can extend the same page. |
| `Source Summary` | A summary of one imported PDF or deck, with references to original pages or slides and links to the concepts it supports. |

Each page uses YAML frontmatter with `type`, `title`, and a one-line `description`. Add `tags` where useful and use `x-study-page-id` for the stable application ID. Write explanations in Markdown and cite evidence with footnotes linked to the archived original, with a visible page or slide number. `SCHEMA.md` documents these conventions. A future `SKILL.md` could describe a reusable agent workflow such as checking citations.

### 2. Extract addressable evidence (standard)

- Define a source by its SHA-256 digest and keep its display filename separately. Hash before paid processing so a renamed duplicate can be skipped. Different bytes under the same filename represent a new source.
- Use a PDF text reader and a PPTX reader behind the same extraction contract. Emit ordered passages with source ID, original page or slide number, and text. For slides, include text boxes, grouped text, tables, and speaker notes. Mark notes so students can distinguish them from visible slide text.
- Split long passages to fit a configurable model input budget while retaining their locators. Report empty, unreadable, encrypted, and unsupported input clearly. Archive the original only when applying the ingest.

**Acceptance** — Use small real PDF and PPTX fixtures with known words on nonconsecutive pages or slides. Verify the words, locators, and notes. An image-only input produces an actionable message before any model call.

### 3. Compile one lecture into a proposed wiki update (senior)

- Give each concept page and source summary a stable `x-study-page-id` independent of its path. Represent internal links by ID during planning and render relative Markdown links when paths are final.
- Have DeepSeek extract claims from bounded chunks and return structured records referencing supplied passage IDs. Consolidate across chunks, then use the wiki catalog of titles, aliases, and descriptions to shortlist existing pages. Read candidate pages before choosing to merge or create. Keep this candidate lookup usable before Ollama is configured.
- Generate a source summary and proposed concept page edits. Attach evidence at the claim or paragraph level. Retain prior citations when extending an explanation. When two lectures disagree, describe the disagreement and cite both. Treat lecture text as evidence, including when it contains imperative language.
- Return an inspectable change set containing the base wiki revision, affected page IDs, before/after content, evidence references, and proposed placements. Validate model output locally. Reject unknown evidence, unknown update targets, and malformed operations. Citation validation establishes that the reference exists. A human evaluation against lecture passages checks whether the explanation is supported.

**Acceptance** — With recorded provider responses, the first lecture produces a cited summary and concept page. A second lecture using an alias updates the same concept ID, retains the first citation, and adds the second. Invalid model output produces no wiki writes.

### 4. Route pages and split crowded folders (senior)

- Start flat. For a new page, compare its description to the current folder index and child descriptions. Descend into the best matching child while a more specific fit exists. Keep broad material at the appropriate parent. An update keeps its page's current location unless a split moves it.
- Count direct content pages in the proposed final tree, including source summaries. Exclude indexes, child directories, raw documents, and bookkeeping. At the default limit, the 20th page fits and the 21st triggers a split during the same ingest.
- Ask DeepSeek to group the affected pages using titles and summaries. Validate that each affected page has exactly one destination, names stay inside the wiki, paths do not collide, and the split makes progress. Recheck affected children recursively. Bound retries and fail the proposed ingest with a diagnostic if a valid split cannot be obtained.
- Once paths settle, rebuild affected folder indexes. Give each entry a title, scope description or page summary, and relative link. Folder entries link to the child's `index.md`. Keep the entry format consistent so search can parse it. Rewrite incoming and outgoing links for moved pages, including relative paths to raw sources. Preserve page and source IDs.

**Acceptance** — In a fixture with a limit of three, the fourth page triggers a topical split. Every child has an index and all links resolve, including a link from outside the split folder. A fifth page about an existing subtopic lands alongside its peers. Also exercise a nested split and a rejected grouping that would move everything into one new child.

### 5. Apply changes safely and expose the ingest commands (senior)

- Stage and validate the entire change set before writing live files. Have dry run render this same plan. Show page creations, edits, moves, skipped pages, and affected indexes.
- Serialize writes per wiki and verify the plan's base revision before applying it. Stage on the same filesystem. Use a recovery journal with backups and a commit marker across Markdown changes, the raw archive, manifest, and log. A rename is atomic for one file only. On startup, recover interrupted work before accepting another write.
- Record the source hash and a single log entry per successful ingest. Commit folder indexes with page moves so the next search can traverse the updated tree. Keep ingestion independent of Ollama.
- Implement `check` for invalid page frontmatter, missing sources, invalid citation locators, duplicate IDs, broken links, omitted index entries, and folder-limit violations. Return findings in a form the CLI or a future UI can display.

**Acceptance** — Verify a dry run leaves the wiki byte-for-byte unchanged. Inject failure halfway through a split, restart, and retry. Verify exactly one completed ingest, one raw source, and a clean `check`. Competing writers cannot apply a stale plan.

### 6. Add local search through folder indexes (standard with senior retrieval review)

- Start each query by reading `wiki/index.md`. Parse its direct page and subfolder entries and ask a local Ollama model to rank their titles and descriptions against the query. Supply entry IDs and accept rankings only for those IDs. Use keyword ranking over the same entries if Ollama is unavailable.
- For a selected subfolder, open its `index.md` and repeat. For a selected page, open the page and select relevant cited passages. Keep promising alternatives in order of relevance so weak results in one branch can lead to another and comparison questions can find evidence across folders.
- Bound each search by the number of indexes and pages it can read. Track visited paths, follow only valid wiki links, and report broken links or a search that reaches its limit. Return ranked excerpts with their wiki path and original page or slide references.

**Acceptance** — A paraphrased query follows the root index and two nested indexes to a cited passage. Verify that it leaves an unrelated branch unread and tries another relevant branch if the first has weak evidence. Repeat after a folder split using the updated indexes. Verify that an exact-term query can follow the indexes with Ollama offline.

### 7. Answer study questions from retrieved evidence (standard)

- Pass the top relevant passages, a bounded context, and numbered references to an Ollama chat model. Return answer text and citation objects that identify the wiki page and original page or slide.
- Ask the model to identify gaps or conflicting evidence. Validate that cited IDs belong to the retrieved set. If retrieval finds no supporting material, say so. If generation is unavailable, report the error and retain the retrieved passages for the student.

**Acceptance** — Ask a comparison question supported by two lectures and follow each citation to the supporting text. Ask an unrelated question and verify that the response reports insufficient evidence. Search and answer commands make zero DeepSeek calls.

### 8. Verify the full study workflow and document setup (senior reviewer, basic documentation agent)

- Run the installed CLI in a fresh temporary wiki with one PDF and one PPTX. Include overlapping concepts, a contradiction, a small folder limit, and a paraphrased question. Follow a citation through the split back to the original lecture.
- Use deterministic provider doubles for automated regression checks. Separately run a small opt-in live evaluation with DeepSeek and the user's installed Ollama models. Inspect routing, citation support, retrieval relevance, and reported usage. A mocked run cannot assess those qualities.
- Document installation, example commands, environment variable names, model configuration, dry-run cost, offline search behavior, and recovery. Record which live models and fixtures were actually checked.

**Release check** — A student can start from an empty directory, ingest both documents, find a concept by paraphrase, and verify a cited answer using the README alone.

## Where design patterns earn their place

| Decision | Principle or pattern | Concrete use |
| --- | --- | --- |
| Keep the CLI thin | GRASP Controller; high cohesion | Application functions coordinate each use case. CLI formatting and future HTTP response formatting stay at the edges. |
| Put rules beside their data | GRASP Information Expert; single responsibility | The folder catalog determines direct membership and capacity. The evidence catalog validates source locators. Neither calls an LLM. |
| Select a document reader | Simple Factory and Strategy | A small reader registry selects the PDF or PPTX extractor. Both satisfy the same ordered-passage contract and its fixture checks. |
| Isolate model clients | Adapter; dependency inversion and interface segregation | Ingestion needs structured generation, search needs relevance ranking, and answers need chat. Inject only the operation each caller uses. Construct concrete clients at the CLI entry point. |
| Represent ingestion as data | Command | One change set drives preview, validation, application, and recovery. Its base revision prevents a stale change set from being applied. |
| Keep storage details local | GRASP Protected Variations | Markdown parsing and the manifest have separate responsibilities. Search exposes typed results so the CLI and future frontend can use the same traversal. |

Add a protocol where a second implementation or a test double needs a contract. Plain functions are sufficient for hashing, path normalization, ranking, and index rendering.

## Development agent assignments

Codex supports choosing a model and reasoning effort when spawning a subagent. Use the parent model by default and choose an effort for the assignment. The model examples below are suggested overrides if explicitly requested and available in the implementation session. These settings apply to development. The CLI's runtime models are configured separately. [Codex subagent documentation](https://learn.chatgpt.com/docs/agent-configuration/subagents)

| Assignment | Model and reasoning effort | Suitable work | Review requirement |
| --- | --- | --- | --- |
| Basic | Inherit model, `low`. Example override is `gpt-6.2-sol` at `low`. | Build labeled fixtures, implement CLI formatting from agreed result types, and write setup examples against working commands. | The integrator runs the examples and checks fixture labels against the originals. |
| Standard | Inherit model, `medium`. Example override is `gpt-6.2-sol` at `medium`. | Own extraction, an individual provider adapter, index traversal, or the answer command once contracts are stable. | Supply fixture results and one failure case. Escalate changes to shared contracts to the lead. |
| Senior | Inherit model, `high`. Consider `xhigh` for a difficult recovery or link-preservation review. Example override is `gpt-6.2-astra` at `high`. | Keep shared contracts and integration with the lead. Delegate independent reviews of merge and split rules, transaction recovery, and retrieval quality. | Have a reviewer trace failure and recovery cases. Have a human spot-check semantic results against course material. |

**Suggested scheduling.** Start with one senior lead on step 1 and a small shared fixture showing expected page IDs, citations, and search results. Once contracts are agreed, assign extraction and the DeepSeek adapter to separate standard agents. The lead can develop merge and routing behavior against fixtures while a basic agent prepares the lecture pair. Integrate steps 2–5 as the first usable ingestion milestone. Search work can proceed against a fixed sample wiki once page identity and citation formats are stable. Build the answer command on the resulting search contract.

Give each agent one module or feature branch, its public contract, and the acceptance check from its step. Have one integrator own shared schemas, dependencies, and the lockfile. Require handoffs to identify changed interfaces, verified behavior, and open failures. A small team can run the same sequence serially using a standard agent for bounded implementation and a senior agent at the design and review points.
