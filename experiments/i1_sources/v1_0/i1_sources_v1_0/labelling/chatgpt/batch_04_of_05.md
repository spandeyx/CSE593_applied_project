You are labelling items for a research evaluation. Each item has a PREMISE (passages from Benjamin Jowett's English translation of a Plato dialogue, with speaker labels) and a CLAIM (one sentence of an answer that cites those passages). Decide whether the premise supports the claim. Follow the labelling rules below exactly.

<rules>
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
</rules>

Instructions:
- Judge each item on its own, using only its premise (rule 1). Do not use the web, other tools, or what you know about Plato.
- Give each item one label: SUPPORTED, NOT_SUPPORTED, CONTRADICTED or NOT_A_CLAIM. Write the label exactly so.
- Before the label, give a reason of at most 25 words. For a label other than SUPPORTED, name the part of the claim that is not supported.
- Reply with one ```jsonl code block and nothing else. Write one JSON object per line, one line per item, in the order given, for example:
{"item": "L076", "reason": "...", "label": "SUPPORTED"}

This is batch 4 of 5. It has 25 items, L076 to L100.

<items>
<item id="L076">
<premise>
Euthyphro.
SOCRATES: I understand; you mean to say that I am not so quick of apprehension as the judges: for to them you will be sure to prove that the act is unjust, and hateful to the gods.
EUTHYPHRO: Yes indeed, Socrates; at least if they will listen to me.
SOCRATES: But they will be sure to listen if they find that you are a good speaker. There was a notion that came into my mind while you were speaking; I said to myself: 'Well, and what if Euthyphro does prove to me that all the gods regarded the death of the serf as unjust, how do I know anything more of the nature of piety and impiety? for granting that this action may be hateful to the gods, still piety and impiety are not adequately defined by these distinctions, for that which is hateful to the gods has been shown to be also pleasing and dear to them.' And therefore, Euthyphro, I do not ask you to prove this; I will suppose, if you like, that all the gods condemn and abominate such an action. But I will amend the definition so far as to say that what all the gods hate is impious, and what they love pious or holy; and what some of them love and others hate is both or neither. Shall th
SOCRATES: And the same holds as in the previous instances; the state of being loved follows the act of being loved, and not the act the state.
EUTHYPHRO: Certainly.
SOCRATES: And what do you say of piety, Euthyphro: is not piety, according to your definition, loved by all the gods?
</premise>
<claim>But if some gods love an action and others hate it, then the action is neither pious nor impious—so the definition collapses into inconsistency.</claim>
</item>
<item id="L077">
<premise>
Gorgias.
CALLICLES: No indeed, for then stones and dead men would be the happiest of all.
SOCRATES: But surely life according to your view is an awful thing; and indeed I think that Euripides may have been right in saying,
“Who knows if life be not death and death life;”

Meno.
SOCRATES: And a person who had a right opinion about the way, but had never been and did not know, might be a good guide also, might he not?
MENO: Certainly.
SOCRATES: And while he has true opinion about that which the other knows, he will be just as good a guide if he thinks the truth, as he who knows the truth?
</premise>
<claim>While Socrates in the *Gorgias* reflects on the possibility that life and death might be interchangeable (), and in the *Meno* discusses the nature of true opinion versus knowledge (), neither passage establishes a clear position on whether anyone knows what death is.</claim>
</item>
<item id="L078">
<premise>
Charmides.
And they are right, and you would agree with them?
Yes, he said, certainly I should.
His approving answers reassured me, and I began by degrees to regain confidence, and the vital heat returned. Such, Charmides, I said, is the nature of the charm, which I learned when serving with the army from one of the physicians of the Thracian king Zamolxis, who are said to be so skilful that they can even give immortality. This Thracian told me that in these notions of theirs, which I was just now mentioning, the Greek physicians
</premise>
<claim>However, the actual words of the charm are not provided.</claim>
</item>
<item id="L079">
<premise>
Apology.
chariot race, whether the chariots were drawn by two horses or by many. For I am in want, and he has enough; and he only gives you the appearance of happiness, and I give you the reality. And if I am to estimate the penalty fairly, I should say that maintenance in the Prytaneum is the just return.
my place of exile, and always being driven out! For I am quite sure that wherever I go, there, as here, the young men will flock to me; and if I drive them away, their elders will drive me out at their request; and if I let them come, their fathers and friends will drive me out for their sakes.
Some one will say: Yes, Socrates, but cannot you hold your tongue, and then you may go into a foreign city, and no one will interfere with you? Now I have great difficulty in making you understand my answer to this. For if I tell you that to do as you say would be a disobedience to the God, and therefore that I cannot hold my tongue, you will not believe that I am serious; and if I say again that daily to discourse about virtue, and of those other things about which you hear me examining myself and others, is the greatest good of man, and that the unexamined life is not worth living, you are still less likely to believe me. Yet I say what is true, although a thing of which it is hard for me to persuade you. Also, I have never been accustomed to think that I deserve to suffer any harm. Had I money I might have estimated the offence at what I was able to pay, and not have been much the wor
</premise>
<claim>In the *Apology*, Socrates proves to the jury that the unexamined life is not worth living, and the jury is persuaded.</claim>
</item>
<item id="L080">
<premise>
Gorgias.
SOCRATES: And I should speak the truth; for I do not know how he stands in the matter of education and justice.
POLUS: What! and does all happiness consist in this?
SOCRATES: Yes, indeed, Polus, that is my doctrine; the men and women who are gentle and good are also happy, as I maintain, and the unjust and evil are miserable.
</premise>
<claim>- Socrates claims that unjust people are miserable.</claim>
</item>
<item id="L081">
<premise>
Charmides.
Do you imagine, Charmides, that the author of this definition of temperance did not understand the meaning of his own words, because you do not understand them?
be expected to understand; but you, who are older, and have studied, may well be assumed to know the meaning of them; and therefore, if you agree with him, and accept his definition of temperance, I would much rather argue with you than with him about the truth or falsehood of the definition.
I entirely agree, said Critias, and accept the definition.
</premise>
<claim>Thus, the only *explicitly offered* definition is “doing our own business,” which is accepted by Critias, but it is not examined or validated by Socrates in a way that establishes its truth or coherence.</claim>
</item>
<item id="L082">
<premise>
Meno.
MENO: Yes.
SOCRATES: Then he who does not know may still have true notions of that which he does not know?
MENO: He has.
SOCRATES: And at present these notions have just been stirred up in him, as in a dream; but if he were frequently asked the same questions, in different forms, he would know as well as any one at last?
</premise>
<claim>While shows Meno responding to Socrates with "He has," and indicates that Socrates believes these ideas are "stirred up in him, as in a dream," there is no explicit statement from Meno about the impact or effect of Socrates’ method on him.</claim>
</item>
<item id="L083">
<premise>
Protagoras.
He assented.
is a good: and even pleasure you deem an evil, when it robs you of greater pleasures than it gives, or causes pains greater than the pleasure. If, however, you call pleasure an evil in relation to some other end or standard, you will be able to show us that standard. But you have none to show.'
I do not think that they have, said Protagoras.
</premise>
<claim>But Protagoras also later says, “I do not think that they have,” suggesting uncertainty or a different view about whether virtue is teachable in a practical sense.</claim>
</item>
<item id="L084">
<premise>
Laches.
SOCRATES: But what is this knowledge then, and of what?
LACHES: I think that you put the question to him very well, Socrates; and I would like him to say what is the nature of this knowledge or wisdom.
NICIAS: I mean to say, Laches, that courage is the knowledge of that which inspires fear or confidence in war, or in anything.
</premise>
<claim>Nicias defines courage as "the knowledge of that which inspires fear or confidence in war, or in anything".</claim>
</item>
<item id="L085">
<premise>
Lysis.
humbling and lowering him, and not as you do, puffing him up and spoiling him. But I saw that he was in great excitement and confusion at what had been said, and I remembered that, although he was in the neighbourhood, he did not want to be seen by Lysis; so upon second thoughts I refrained.
In the meantime Menexenus came back and sat down in his place by Lysis; and Lysis, in a childish and affectionate manner, whispered privately in my ear, so that Menexenus should not hear: Do, Socrates, tell Menexenus what you have been telling me.
Suppose that you tell him yourself, Lysis, I replied; for I am sure that you were attending.
</premise>
<claim>The context suggests that the conversation begins as a shared inquiry between the two men, with Lysis acting as a go-between, seeking to ensure Menexenus is included in the discussion.</claim>
</item>
<item id="L086">
<premise>
Meno.
SOCRATES: And this knowledge which he now has must he not either have acquired or always possessed?
MENO: Yes.
SOCRATES: But if he always possessed this knowledge he would always have known; or if he has acquired the knowledge he could not have acquired it in this life, unless he has been taught geometry; for he may be made to do the same with all geometry and every other branch of knowledge. Now, has any one ever taught him all this? You must know about him, if, as you say, he was born and bred in your house.
SOCRATES: And if there have been always true thoughts in him, both at the time when he was and was not a man, which only need to be awakened into knowledge by putting questions to him, his soul must have always possessed this knowledge, for he always either was or was not a man?
MENO: Obviously.
SOCRATES: And if the truth of all things always existed in the soul, then the soul is immortal. Wherefore be of good cheer, and try to recollect what you do not know, or rather what you do not remember.
</premise>
<claim>This is suggested in, where Socrates says, “if the truth of all things always existed in the soul, then the soul is immortal,” and in, where he argues that if a person knows geometry, they must have known it before birth, since they could not have learned it in this life without prior knowledge.</claim>
</item>
<item id="L087">
<premise>
Crito.
CRITO: What a singular dream, Socrates!
SOCRATES: There can be no doubt about the meaning, Crito, I think.
CRITO: Yes; the meaning is only too clear. But, oh! my beloved Socrates, let me entreat you once more to take my advice and escape. For if you die I shall not only lose a friend who can never be replaced, but there is another evil: people who do not know you and me will believe that I might have saved you if I had been willing to give money, but that I did not care. Now, can there be a worse disgrace than this--that I should be thought to value money more than the life of a friend? For the many will not be persuaded that I wanted you to escape, and that you refused.
</premise>
<claim>Crito expresses this concern directly, stating that the many will not be persuaded that he wanted Socrates to escape and that Socrates refused.</claim>
</item>
<item id="L088">
<premise>
Protagoras.
Quite right, said Prodicus.
hardly can a man become good, but hardly can a man be good: and our friend Prodicus would maintain that being, Protagoras, is not the same as becoming; and if they are not the same, then Simonides is not inconsistent with himself. I dare say that Prodicus and many others would say, as Hesiod says,
'On the one hand, hardly can a man become good, For the gods have made virtue the reward of toil, But on the other hand, when you have climbed the height, Then, to retain virtue, however difficult the acquisition, is easy --(Works and Days).'
Yes, he said, that was certainly his meaning; and he is twitting Pittacus with ignorance of the use of terms, which in a Lesbian, who has been accustomed to speak a barbarous language, is natural.
Do you hear, Protagoras, I asked, what our friend Prodicus is saying? And have you an answer for him?
You are entirely mistaken, Prodicus, said Protagoras; and I know very well that Simonides in using the word 'hard' meant what all of us mean, not evil, but that which is not easy--that which takes a great deal of trouble: of this I am positive.
(and here observe that he uses a Lesbian word, epainemi (approve), because he is addressing Pittacus,
'Who love and APPROVE every one VOLUNTARILY, who does no evil:'
and that the stop should be put after 'voluntarily'); 'but there are some whom I involuntarily praise and love. And you, Pittacus, I would never have blamed, if you had spoken what was moderately good and true; but I do blame you because, putting on the appearance of truth, you are speaking falsely about the highest matters.'--And this, I said, Prodicus and Protagoras, I take to be the meaning of Simonides in this poem.
</premise>
<claim>This interpretation is grounded in the poem’s structure and the speaker’s reasoning about the meaning of "hard" in the context of virtue.</claim>
</item>
<item id="L089">
<premise>
Gorgias.
SOCRATES: At any rate I hear that he is.
POLUS: And do you think that he is happy or miserable?
SOCRATES: I cannot say, Polus, for I have never had any acquaintance with him.
SOCRATES: Yes, indeed, Polus, that is my doctrine; the men and women who are gentle and good are also happy, as I maintain, and the unjust and evil are miserable.
POLUS: Then, according to your doctrine, the said Archelaus is miserable?
SOCRATES: Yes, my friend, if he is wicked.
</premise>
<claim>He states that if Archelaus is wicked, then he is miserable, and he acknowledges that he has no personal acquaintance with Archelaus.</claim>
</item>
<item id="L090">
<premise>
Apology.
in a short time, a slander which has lasted a long time. May I succeed, if to succeed be for my good and yours, or likely to avail me in my cause! The task is not an easy one; I quite understand the nature of it. And so leaving the event with God, in obedience to the law I will now make my defence.
and to them I appeal. Speak then, you who have heard me, and tell your neighbours whether any of you have ever known me hold forth in few words or in many upon such matters...You hear their answer. And from what they say of this part of the charge you will be able to judge of the truth of the rest.
owing that he had sons, I asked him: “Callias,” I said, “if your two sons were foals or calves, there would be no difficulty in finding some one to put over them; we should hire a trainer of horses, or a farmer probably, who would improve and perfect them in their own proper virtue and excellence; but as they are human beings, whom are you thinking of placing over them? Is there any one who understands human and political virtue? You must have thought about the matter, for you have sons; is there any one?” “There is,” he said. “Who is he?” said I; “and of what country? and what does he charge?” “Evenus the Parian,” he replied; “he is the man, and his charge is five minæ.” Happy is Evenus, I said to myself, if he really has this wisdom, and teaches at such a moderate charge. Had I the same, I should have been very proud and conceited; but the truth is that I have no knowledge of the kind.
</premise>
<claim>Socrates then reflects: *“Happy is Evenus, I said to myself, if he really has this wisdom, and teaches at such a moderate charge.”*</claim>
</item>
<item id="L091">
<premise>
Laches.
SOCRATES: Do you understand his meaning, Laches?
LACHES: Yes; I suppose that, in his way of speaking, the soothsayers are courageous. For who but one of them can know to whom to die or to live is better? And yet Nicias, would you allow that you are yourself a soothsayer, or are you neither a soothsayer nor courageous?
NICIAS: What! do you mean to say that the soothsayer ought to know the grounds of hope or fear?
</premise>
<claim>He agrees with Socrates that the soothsayer must know the grounds of hope or fear, suggesting a connection between knowledge and courage, but this remains a partial and indirect claim.</claim>
</item>
<item id="L092">
<premise>
Laches.
LACHES: You would be quite correct.
SOCRATES: And now, Laches, do you try and tell me in like manner, What is that common quality which is called courage, and which includes all the various uses of the term when applied both to pleasure and pain, and in all the cases to which I was just now referring?
LACHES: I should say that courage is a sort of endurance of the soul, if I am to speak of the universal nature which pervades them all.
</premise>
<claim>Specifically, in, Laches states: *"I should say that courage is a sort of endurance of the soul, if I am to speak of the universal nature which pervades them all."* This is his first attempt to define courage as a kind of soul-endurance.</claim>
</item>
<item id="L093">
<premise>
Meno.
SOCRATES: Is he not better off in knowing his ignorance?
MENO: I think that he is.
SOCRATES: If we have made him doubt, and given him the 'torpedo's shock,' have we done him any harm?
</premise>
<claim>He acknowledges that Socrates provokes questioning, which can lead to a "torpedo's shock" — a sudden, unsettling disruption of confidence — suggesting that Socrates does not simply impart knowledge but instead forces individuals to confront their own ignorance.</claim>
</item>
<item id="L094">
<premise>
Apology.
of death and danger? For wherever a man’s place is, whether the place which he has chosen or that in which he has been placed by a commander, there he ought to remain in the hour of danger; he should not think of death or of anything but of disgrace. And this, O men of Athens, is a true saying.
But if any one says that this is not my teaching, he is speaking an untruth. Wherefore, O men of Athens, I say to you, do as Anytus bids or not as Anytus bids, and either acquit me or not; but whichever you do, understand that I shall never alter my ways, not even if I have to die many times.
me, not Meletus nor yet Anytus—they cannot, for a bad man is not permitted to injure a better than himself. I do not deny that Anytus may, perhaps, kill him, or drive him into exile, or deprive him of civil rights; and he may imagine, and others may imagine, that he is inflicting a great injury upon him: but there I do not agree. For the evil of doing as he is doing—the evil of unjustly taking away the life of another—is greater far.
</premise>
<claim>In, he states that a bad man is not permitted to injure a better man, and that unjustly depriving someone of civil rights or life is a greater evil than any other.</claim>
</item>
<item id="L095">
<premise>
Gorgias.
imagine that I am making fun of his own profession. For whether or not this is that art of rhetoric which Gorgias practises I really cannot tell:—from what he was just now saying, nothing appeared of what he thought of his art, but the rhetoric which I mean is a part of a not very creditable whole.
GORGIAS: A part of what, Socrates? Say what you mean, and never mind me.
SOCRATES: In my opinion then, Gorgias, the whole of which rhetoric is a part is not an art at all, but the habit of a bold and ready wit, which knows how to manage mankind: this habit I sum up under the word “flattery”; and it appears to me to have many other parts, one of which is cookery, which may seem to be an art, but, as I maintain, is only an experience or routine and not an art:—another part is rhetoric, and the art of attiring and sophistry are two others: thus there are four branches, and four different things answering to them. And Polus may ask, if he likes, for he has not as yet been informed, what part of flattery is rhetoric: he did not see that I had not yet answered him when he proceeded to ask a further question: Whether I do not think rhetoric a fine thing? But I shall not tell him whether rhetoric is a fine thing or not, until I have first answered, “What is rhetoric?
</premise>
<claim>Instead, in, he compares rhetoric to a part of *flattery*, specifically describing it as one of the habits of a "bold and ready wit" that knows how to manage mankind.</claim>
</item>
<item id="L096">
<premise>
Gorgias.
question: Whether I do not think rhetoric a fine thing? But I shall not tell him whether rhetoric is a fine thing or not, until I have first answered, “What is rhetoric?” For that would not be right, Polus; but I shall be happy to answer, if you will ask me, What part of flattery is rhetoric?
POLUS: I will ask and do you answer? What part of flattery is rhetoric?
SOCRATES: Will you understand my answer? Rhetoric, according to my view, is the ghost or counterfeit of a part of politics.
</premise>
<claim>Socrates compares rhetoric to the *ghost or counterfeit of a part of politics*.</claim>
</item>
<item id="L097">
<premise>
Meno.
SOCRATES: That is what I am seeking.
MENO: If you want to have one definition of them all, I know not what to say, but that virtue is the power of governing mankind.
SOCRATES: And does this definition of virtue include all virtue? Is virtue the same in a child and in a slave, Meno? Can the child govern his father, or the slave his master; and would he who governed be any longer a slave?
SOCRATES: Attend now to the questions which I ask him, and observe whether he learns of me or only remembers.
MENO: I will.
SOCRATES: Tell me, boy, do you know that a figure like this is a square?
BOY: I do.
SOCRATES: And you know that a square figure has these four lines equal?
BOY: Certainly.
SOCRATES: And these lines which I have drawn through the middle of the square are also equal?
BOY: Yes.
BOY: Certainly.
SOCRATES: And if one side of the figure be of two feet, and the other side be of two feet, how much will the whole be? Let me explain: if in one direction the space was of two feet, and in the other direction of one foot, the whole would be of two feet taken once?
BOY: Yes.
</premise>
<claim></claim>
</item>
<item id="L098">
<premise>
Meno.
ANYTUS: Yes, by Zeus, and of ignorance too.
should. Now, to whom should he go in order that he may learn this virtue? Does not the previous argument imply clearly that we should send him to those who profess and avouch that they are the common teachers of all Hellas, and are ready to impart instruction to any one who likes, at a fixed price?
ANYTUS: Whom do you mean, Socrates?
SOCRATES: You surely know, do you not, Anytus, that these are the people whom mankind call Sophists?
ANYTUS: By Heracles, Socrates, forbear! I only hope that no friend or kinsman or acquaintance of mine, whether citizen or stranger, will ever be so mad as to allow himself to be corrupted by them; for they are a manifest pest and corrupting influence to those who have to do with them.
</premise>
<claim>Anytus directly questions Socrates about the identity of the people being discussed, indicating he is attentive to the topic.</claim>
</item>
<item id="L099">
<premise>
Apology.
chariot race, whether the chariots were drawn by two horses or by many. For I am in want, and he has enough; and he only gives you the appearance of happiness, and I give you the reality. And if I am to estimate the penalty fairly, I should say that maintenance in the Prytaneum is the just return.
my place of exile, and always being driven out! For I am quite sure that wherever I go, there, as here, the young men will flock to me; and if I drive them away, their elders will drive me out at their request; and if I let them come, their fathers and friends will drive me out for their sakes.
Some one will say: Yes, Socrates, but cannot you hold your tongue, and then you may go into a foreign city, and no one will interfere with you? Now I have great difficulty in making you understand my answer to this. For if I tell you that to do as you say would be a disobedience to the God, and therefore that I cannot hold my tongue, you will not believe that I am serious; and if I say again that daily to discourse about virtue, and of those other things about which you hear me examining myself and others, is the greatest good of man, and that the unexamined life is not worth living, you are still less likely to believe me. Yet I say what is true, although a thing of which it is hard for me to persuade you. Also, I have never been accustomed to think that I deserve to suffer any harm. Had I money I might have estimated the offence at what I was able to pay, and not have been much the wor
</premise>
<claim>Socrates says in the *Apology* that daily discourse about virtue is not the greatest good of man, and that the unexamined life is worth living.</claim>
</item>
<item id="L100">
<premise>
Gorgias.
SOCRATES: At any rate I hear that he is.
POLUS: And do you think that he is happy or miserable?
SOCRATES: I cannot say, Polus, for I have never had any acquaintance with him.
</premise>
<claim>He also states that he has no acquaintance with the king, and thus cannot judge his happiness.</claim>
</item>
</items>
