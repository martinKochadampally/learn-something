# Topic chat teaching skill and visuals implementation plan

Teach one objective or a small group of related objectives per round. Start from a problem the student can picture, show how the concept solves it, and give them a new situation to reason through in the quiz. Use the wiki page for the concept and its assumptions, and the study plan, student preferences, and latest feedback to choose the depth.

Use the screenshot as a reference for how to present a worked example. Place the visual between the problem setup and the code so the student sees the algorithm change state before reading the implementation. Use the app’s existing visual style for the cards and controls.

## What a lesson should do

1. **Motivate.** Start with a concrete problem and say what the student will learn to do.
2. **Build intuition.** Show the idea with a small example before introducing the formal rule or implementation.
3. **Work the example.** Make the relevant changes visible. Use a trace table for an algorithm, a small tree for search, or a before-and-after table for an update. Explain why an important step follows from the rule.
4. **Connect the example to the general case.** Introduce vocabulary, pseudocode, Python, or a formula when it helps the student transfer what they learned. Explain an assumption, edge case, or common mistake when relevant.
5. **Practice and assess.** Offer a prediction within the worked example and explain it in the lesson. Use a fresh example in the existing quiz to check whether the student can trace, debug, explain, or apply the idea independently.

Use this sequence for substantial explanations. A follow-up after a missed quiz question can focus on the gap, show a smaller example, and return to practice.

## Example tutor reply

### Why breadth-first search uses a queue

Suppose every hallway takes one move to cross. You want to find an exit in the fewest moves. Check rooms one move away before checking rooms two moves away.

```text
A (start)
├── B
│   └── D
└── C
    └── E (exit)
```

Start with `[A]`. The front of the queue is on the left.

| Room expanded | What gets discovered | Queue after the step |
| --- | --- | --- |
| A | B and C | `[B, C]` |
| B | D | `[C, D]` |
| C | E, the exit | Stop on discovery |

**Pause and predict.** After expanding B, why does C come before D? C is still one move from A. Appending D behind C keeps the queue in order of distance from the start.

This is **first in, first out**. Each room you discover is one move farther away than the room you are expanding. By the time you discover E, breadth-first search has already checked all rooms reachable in fewer moves. The fewest moves also gives the lowest cost when every move has the same cost.

**Separate quiz example.** Start at R, which connects to S and T in that order. S connects to U and V, and T connects to W. With no early stop, write the queue after expanding S and T. A student claims W should come next because it was discovered most recently. Explain where that reasoning goes wrong.

## How the response should look

| Element | What topic chat should show | When to use it |
| --- | --- | --- |
| Algorithm trace | An inline card with a title, a row per step, aligned cells, and a brief outcome. Highlight the item being checked, strike through eliminated items, and label the result. For BFS, show the queue front and the items discovered at each step. | An algorithm changes a small, visible state. |
| Code | A language-labeled block with syntax highlighting, preserved indentation, and a copy action. Place it after the worked example. | The implementation helps explain the concept. |
| Math | Legible inline and display notation, such as the logarithmic running time in the binary search example. | A formula or complexity expression is part of the reasoning. |
| Lesson breakdown | A segmented duration bar with a text legend and labeled times, using the same phase labels in both. | The tutor is presenting an explicitly timed study plan. |
| Comparison | A Markdown table with clear row and column labels. | The student needs to compare techniques, properties, or alternatives. |

The screenshot’s three binary search rows make it possible to compare steps at a glance. Show compact traces together by default. For longer traces, add step controls if the lesson samples show that students would benefit from moving through one state at a time.

## 1. Add the teaching skill to the existing lesson call

- [x] Add a version-controlled Markdown skill beside the backend topic tutor, for example `backend/src/backend/study/topic-teaching.md`. Package it with the backend and verify it loads from an installed build. The application loads this skill directly, so it is available with each configured model provider.
- [x] Keep the JSON schema, wiki-grounding instructions, and quiz rules in `backend/src/backend/study/quiz.py`. Compose the skill into the trusted instructions for `make_lesson`, which generates both opening and follow-up lessons. The wiki page, saved plan, course guidance, student profile, and previous feedback still enter through the existing data payload. Use the existing lesson model call.
- [x] Record the opening visual choice during study planning. When the plan calls for a trace, require its object in the opening generation schema for providers that support schema-guided output. Keep prose fallback available on each provider and for existing plans.
- [x] Put the teaching sequence and a few examples of supported visual formats in the skill. Cover sorted arrays and queues for traces, small trees for search, before-and-after domain tables for constraint propagation, and tables or equations for probability updates. Use the binary search screenshot as the array trace example and the breadth-first search lesson above as the queue example.
- [x] Guide the opening lesson toward a problem, intuition, and one worked example. Guide follow-ups toward the specific gap in `previous_feedback` and `next_step`. Have each quiz assess the same learning objective with a fresh case and keep the existing mastery criteria. Start with the current 4,000-character cap for `explanation` and measure whether it regularly constrains useful lessons.

## 2. Ship an inline trace card with the skill

- [x] Keep `explanation` as Markdown and add an optional `trace` to the lesson response. Give it a title, labeled steps, each step’s ordered cells and their states, and a brief outcome. Support plain-text values and a small set of states such as default, active, eliminated, and result. For variable-width sequences such as queues, explain the front of the queue in a caption or step label.
- [x] Choose one placement marker on its own line outside code fences. Validate reasonable row and cell limits, known states, and marker placement. Ask the tutor to give enough context in the surrounding prose for the lesson to work on its own. If a trace is missing, invalid, or has unusable placement, remove the marker and continue with the explanation and valid quiz. Apply the existing retry behavior to malformed lesson text or quiz data.
- [x] Wire the optional trace through `backend/src/backend/study/topic_sessions.py` and save it with the tutor transcript entry when installing the initial or follow-up lesson. Keep optional data compatible with existing text-only entries. Confirm that reopening a chat restores the trace through the existing topic response.
- [x] Render the trace in `frontend/src/features/study/TopicChat.jsx` with a React component between the relevant Markdown sections. Keep short traces visible together and align repeated array positions. Give active, eliminated, and result states readable text or labels as well as color. Keep overflow inside the visual on narrow screens. Render model text through the existing sanitized Markdown path and trace labels as text.

## 3. Add code, math, and timed breakdowns

- [x] Give fenced code a language label, syntax highlighting, and a copy action that copies the original indentation and line breaks. Place implementation code after the worked example when a lesson includes both. Use a readable plain code block for unknown languages.
- [x] Render inline and display math in topic lessons, including complexity notation and probability updates. Verify that math delimiters inside code remain literal, that malformed notation stays readable, and that long equations scroll within the chat.
- [x] Add a segmented duration bar for explicitly timed study plans. Drive both the bar and its text legend from the same labeled durations. Keep quiz countdowns and accommodations tied to their existing quiz state.
- [ ] Compare longer traces in the browser before adding **Previous** and **Next**. Add those controls when a trace benefits from replay or takes too much space to scan, while keeping a readable overview.

## 4. Verify and roll out

- [x] Capture baseline and revised opening lessons and missed-answer follow-ups for breadth-first search, forward checking, and HMM filtering. Include binary search as a rendering fixture for the screenshot’s three-row example. Review whether the lessons explain the rule and the quizzes ask students to apply it to a different case.
- [x] Exercise the topic opening and quiz submission paths with fake model outputs containing a valid trace, no trace, an invalid trace, and invalid placement. Verify reopen behavior for new and old transcripts, and run the existing backend topic-study tests for mastery, saved timers, retries, and answer-key privacy.
- [x] Run `npm --prefix frontend run build` and check desktop and narrow-screen rendering in the browser. Verify trace alignment, readable state labels, keyboard access, code copying, math alongside code, and a timed plan whose displayed durations match its total.
- [x] Compare explanation length, provider latency, and validation retries on the same examples.

The six synthetic DeepSeek samples produced six structured traces with the teaching skill, compared with zero using the original prompt. Median explanation length rose from about 1,214 to 3,088 characters, and median generation time rose from 6.2 to 8.0 seconds. The baseline required two validation retries and the revised samples required three. A later breadth-first search recheck confirmed a fresh quiz graph and exercised the prose fallback in one follow-up.

## Definition of done

A topic lesson shows why the concept matters, demonstrates it with a consistent worked example, and prepares the student for a fresh quiz problem. A missed answer produces focused feedback and a targeted next example. Visuals remain readable without color, survive reload, and have a text fallback. Existing topic chats continue through their saved quiz and mastery flow.
