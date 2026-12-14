# Topic chats, quizzes, and study progress

## Class and topic structure

Learn Something organizes study as **Course → Class → Topic chat**. Each class lists one topic chat for every content Markdown page registered in its course wiki. Generated navigation indexes stay in the wiki library. Topic entries appear without a model call, and the app generates a study plan only when the student starts a topic. A new registered wiki page adds a topic to each class. Renaming or moving a page preserves the chat through its stable wiki page ID.

Each class has independent transcripts and completion status, even when two classes use the same wiki page. Existing class conversations remain accessible as readable history. The course’s spaced-review queue continues to operate alongside topic chats.

## Start a topic and save its study plan

Register each started chat in a course-local SQLite database at `study/topic-chats.sqlite3`. The registry stores `chat_id`, `class_id`, `wiki_page_id`, `progress_path`, and the setup status. Use `chat_id` as the primary key, enforce uniqueness for `(class_id, wiki_page_id)`, and give each chat a unique course-relative progress path. For example, `study/classes/<class_id>/topics/<chat_id>/progress.md` identifies the correct file even though every topic file is named `progress.md`.

On first start, reserve the chat ID and path in SQLite. Ask the tutor to generate a structured study plan grounded in the selected wiki page and informed by the course instructions and `student.md`. Save the validated plan under `## Study plan` in the topic’s `progress.md` before delivering the first lesson. The plan includes the learning objectives, the teaching sequence, and the evidence the student should demonstrate for each objective.

Write the progress file atomically and mark the registry entry ready after the file is saved. If setup is interrupted, reuse the reserved ID and any plan already saved. Serialize setup for the same chat so simultaneous opens cannot create duplicate plans or replace a saved one. A ready chat opens its existing plan, transcript, and quiz state.

## Teach, assess, and adapt

1. **Teach the selected topic.** The tutor uses the topic’s saved plan and wiki page. A teaching segment can cover one objective or several closely related objectives from that page.
2. **Require a quiz after each teaching segment.** The model returns validated JSON with the objectives covered, questions, and a recommended time allowance in seconds. A multiple-choice question includes its options and correct answer. A short-answer question includes a grading rubric. The browser receives the prompts, choices, and timing information. The backend retains the answer keys and rubrics.
3. **Open the quiz in a dialog.** While a quiz is pending, disable the chat composer and offer a **Take quiz** button. The backend also rejects chat messages for that topic until the quiz is submitted. Show the time allowance before starting and calculate the countdown from a saved server timestamp. Restore the deadline and draft answers after reopening or reloading. At zero, show **Extra time** and let the student finish every question and submit.
4. **Send every submission to the tutor model.** Include the student’s answers, the questions, the rubrics, the relevant wiki material, and the backend’s scores for multiple-choice answers. The model returns structured short-answer grades, feedback, evidence against the topic’s objectives, and the next teaching step. If the student needs more practice, use that evidence to give a targeted explanation and fresh questions. The chat queues the next round automatically.
5. **End the chat at mastery.** The student demonstrates each core objective and answers every current-topic question in the final quiz correctly, including a fresh, unassisted short-answer application. The backend checks that the result meets the rule before recording completion. The topic list shows a tick with an accessible **Completed** label. Reopening a completed chat shows the transcript and final feedback. Time spent in overtime does not affect mastery.

Use the model’s time estimate as the baseline for each quiz. Adjust it using recent completion times and any explicit timing preferences in `student.md`. Repeated overtime increases the allowance. Several comfortable completions can gradually reduce an inferred increase. Measure through submission so grading latency does not count against the student. Update a dedicated quiz-pacing section in `student.md` while preserving the student’s own notes.

## Recall questions from earlier topics

A topic quiz may include a brief recall question from a topic already completed in the same class. Label the question with its source topic and score it separately. Use a missed recall question to offer a refresher. The current topic’s mastery decision uses its own objectives, and the earlier topic retains its completion tick.

## Progress files and saved state

| Record | Contents |
| --- | --- |
| Topic `progress.md` | The original study plan, followed by a concise entry for each graded quiz round. Entries record objectives demonstrated, gaps, recall results when applicable, and the tutor’s next step. The final entry records mastery. |
| Course `progress.md` | Major milestones grouped by class, with links to topic progress files. The existing **Study progress** view presents this overview, and the topic chat links to its own plan and progress. |
| Course `student.md` | Student-authored preferences and the evidence-based timing adjustment, including whether extra time appears helpful. |
| SQLite chat registry | The chat’s stable identity, class and wiki page association, progress file path, and setup status. |
| Structured topic state | The transcript, pending quiz and timing, accepted submissions, objective evidence, and completion status. The backend reads this state to enforce the chat gate and render the completion tick. |

Give the tutor the saved plan, recent progress for the active topic, and relevant milestones from completed topics in the same class. Use the existing storage lock and journal to commit each graded round with its structured state and progress updates. Identify submissions by quiz ID so retries cannot duplicate progress entries, pacing updates, or completion. If grading or follow-up generation fails, preserve the accepted answers so the student can resume without taking the quiz again.

## Implementation and verification

1. Add the SQLite registry, class topic list, and resumable first-start flow. Verify that wiki moves preserve existing chats, new pages appear automatically, and different classes keep independent state.
2. Add the quiz JSON contract, backend chat gate, timed dialog, and grading loop. Test both question types, reloads, overtime, stale tabs, private answer keys, and model failures with fake responses and a controllable clock.
3. Add mastery, same-class recall, and progress updates. Walk through a topic where the student misses an objective, gets targeted follow-up questions, demonstrates mastery, and sees a completion tick after reload. Verify that missed recall does not change the topic’s mastery result, retried submissions produce one progress entry, and `student.md` retains its hand-written content.
