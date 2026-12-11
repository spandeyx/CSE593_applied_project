# Labelling rules v1.0: support of cited sentences

These rules are fixed before labelling starts (PROTOCOL_v1_1.md section 7). They apply to every
item of the labelling sheet. Do not change them during labelling. If a case is not covered, apply
rule 9 and write a note.

## 1. The item

Each item has two parts:

- **Premise.** The name of the work, then the passages that the sentence cites, each after the
  2 turns before it, in dialogue order. Speaker labels (for example "CRITO:") are part of the text.
- **Claim.** One sentence of an answer, without its citation markers.

The question is: does the premise support the claim?

## 2. The labels

| Label | Key | Use when |
|---|---|---|
| SUPPORTED | 1 | All that the claim says about the text follows from the premise. |
| NOT SUPPORTED | 2 | One or more parts of the claim do not follow from the premise. |
| CONTRADICTED | 3 | The premise states the opposite of one or more parts of the claim. |
| NOT A CLAIM | 4 | The sentence says nothing about the text (for example a question or a heading). |

For the measures, NOT SUPPORTED and CONTRADICTED are counted together as "unsupported". NOT A
CLAIM items are left out.

## 3. Rules

1. **Use only the premise.** Do not use what you know about Plato. A claim that is true of the
   dialogue but not shown by the premise is NOT SUPPORTED.
2. **All parts must be supported.** If one part of the claim is supported and another part is not,
   the label is NOT SUPPORTED (or CONTRADICTED, if that part is contradicted).
3. **Paraphrase is allowed.** Different words with the same meaning are supported. A summary is
   supported if a careful reader of the premise would agree with it without outside knowledge.
4. **The speaker must be correct.** A claim that gives a view to the wrong speaker is NOT
   SUPPORTED. In the narrated dialogues (Charmides, Lysis, Protagoras) the narrator "I" is
   Socrates. In the Apology the speaker is Socrates unless the text shows another speaker.
5. **A question asserts nothing.** "Socrates says that X" or "Socrates argues that X" is NOT
   SUPPORTED if the premise shows only Socrates asking whether X. "Socrates asks whether X" is
   SUPPORTED. If the other speaker agrees ("Yes.", "Certainly."), then "they agree that X" is
   SUPPORTED.
6. **Strength must match.** A claim that is stronger than the premise is NOT SUPPORTED (for example
   "always" where the premise says "often", "proves" where the premise suggests, or a conclusion
   the speakers do not reach).
7. **Quotations must match.** A quotation must be in the premise. Small differences in punctuation
   or capital letters are allowed.
8. **Hedges are judged as written.** "Socrates seems to suggest X" is SUPPORTED if the premise
   shows Socrates suggesting X. A claim about the evidence itself ("The passage does not say who
   spoke first") is judged against the premise: SUPPORTED if it is true of the premise.
9. **When in doubt, do not give SUPPORTED.** If you cannot choose between SUPPORTED and another
   label, give the other label and write a note.

## 4. Procedure

Two labellers use these rules (PROTOCOL_v1_1.md section 7): the student labels a subset of 40 items
in the sheet `support_sheet_student_v1_0.html`, and ChatGPT labels every item. ChatGPT gets
sections 1-3 of these rules only.

1. Read these rules once before you start.
2. Label the items in the order given. You can stop and continue later: the sheet keeps your
   labels in this browser.
3. Do not open these files before all your labels are saved: the key (`pairs_key_v1_0.json`, which
   shows where each item comes from), the collection files (`pairs_natural.jsonl`, `drafts.jsonl`,
   which show which system wrote each sentence and the run-time checker score), the ChatGPT
   replies and any checker result.
4. Do not change a label after you see any checker result or any ChatGPT label.
5. When you finish, save the labels file (the sheet's "Save labels" button) and give its location.
   Do this before the ChatGPT batches are sent.

## 5. Notes for the report

- The student labels 40 items; ChatGPT labels all items. The agreement between them on the 40
  items decides which labels are the reference (PROTOCOL_v1_1.md section 7).
- Some items are constructed hard negatives (a speaker swap, a negation, a reversed comparison or
  an overstated conclusion, each made from a natural sentence). They are mixed in blind and are
  reported separately from the natural items.
