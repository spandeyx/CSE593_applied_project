# ChatGPT labelling run: notes (PROTOCOL_v1_1.md section 7)

Recorded on 2026-12-04, after the replies were received and before any checker evaluation.

| Item | Value |
|---|---|
| Date of the chats | 2026-12-04 |
| Model | "GPT-6.2 Astra Max", the name shown by ChatGPT, as reported by the student |
| Order | The student's 40 labels were saved first (2026-12-04 22:37 UTC, `checker_labels_student_v1_0.json`), then the batches were sent |
| Messages | The five batch files, unchanged, as pasted by the student |
| Replies | `replies/reply_0N_of_05.md`, unchanged; all five passed the strict check on the first attempt; no batch was sent again |

## Deviation from the protocol

Protocol v1.1 says that each batch goes to a new temporary chat (no memory). In this run, all five
batches were sent in **one new normal chat**. Consequences:

- Batches 2-5 were labelled with the earlier batches and replies in the context, so the labels are
  not fully independent between batches.
- In a normal chat, ChatGPT's memory can be on. Its content was not checked, so earlier
  conversations may have influenced the labels.
- The messages hold only the rules (sections 1-3) and the items; no key, pairs file, checker score
  or student label was given in this chat.

Decision, taken before any evaluation: keep these labels and report the deviation. The labels were
not run again, so there is no second set to choose from.

## Observation

Three items (L036, L097, L107) have an empty claim. Both labellers' instructions cover this case
(NOT A CLAIM); none is in the student subset. The cause is in Sources v2's sentence splitting:
marker-only fragments such as "[E2] [E4] [E6]" become claims with no words.
