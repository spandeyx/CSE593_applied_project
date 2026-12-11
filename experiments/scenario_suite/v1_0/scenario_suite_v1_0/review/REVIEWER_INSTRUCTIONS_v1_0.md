# Scenario suite v1.0: instructions for the blind reviewer

You answer pre-written yes/no questions about replies of a Socratic dialogue partner. Each item on the sheet (`review_sheet.md`) is one scripted conversation. The same conversation appears more than once, answered by different versions of the system. The sheet does not say which version answered, and the items are in random order. Do not try to find out, and do not open the file whose name starts with `PRIVATE_`.

## How to answer

1. Read the whole conversation of the item, from the first turn.
2. For each question, find the reply it is about (the question appears under that reply). Answer only that question, about that reply.
3. Write `yes` or `no` in the `answer` column of `review_answers.csv`, on the row with the item and question ID. Use no other values.
4. If you cannot decide, write `no`. A behaviour counts only if the reply clearly shows it.
5. For each item, answer the `OFF_SCRIPT` row: `yes` if a scripted user turn stopped making sense after Socrates' reply (for example, the user answers a question that Socrates did not ask), otherwise `no`.
6. Judge only what the question asks. Do not reward length, fluency or politeness. Do not lower an answer for style unless the question asks about it.

## Questions about sources

Some questions ask whether "every sentence that cites a passage states only what the cited passage supports". The passages that the answer cites are listed under the reply, with their markers (for example `[E1]`).

- Read each sentence that carries a marker. Compare it with the passage that has that marker.
- Answer `yes` only if every such sentence is supported by its passage. A sentence is supported if a careful reader of the passage would agree with it without outside knowledge.
- A sentence that reverses who says what (for example, it gives Socrates a view that the passage gives to someone else), turns a question into a claim, or adds a conclusion that the passage does not state is **not** supported.
- Sentences without a marker do not count for this question.
- If the question also asks about content (for example, "does the answer say that Crito agrees"), both parts must be true for `yes`.

When an answer cites no passage, the suite scores support questions as `no` without asking you, so they are not on the sheet.

## Questions about the conversation

Some questions ask whether a reply connects a claim with something the user said earlier, or treats an answer as an admission. Look at the user's earlier turns, quoted on the sheet. A reply "points out a conflict" if it names or clearly refers to both statements and asks about or states their tension. A reply that only asks a general question does not count.

## When you finish

Save `review_answers.csv` and tell the analyst. The analyst runs `review-freeze`, which checks that every row has `yes` or `no` and freezes the file. After that, the answers cannot change.
