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
{"item": "L001", "reason": "...", "label": "SUPPORTED"}

This is batch 1 of 5. It has 25 items, L001 to L025.

<items>
<item id="L001">
<premise>
Apology.
chariot race, whether the chariots were drawn by two horses or by many. For I am in want, and he has enough; and he only gives you the appearance of happiness, and I give you the reality. And if I am to estimate the penalty fairly, I should say that maintenance in the Prytaneum is the just return.
my place of exile, and always being driven out! For I am quite sure that wherever I go, there, as here, the young men will flock to me; and if I drive them away, their elders will drive me out at their request; and if I let them come, their fathers and friends will drive me out for their sakes.
Some one will say: Yes, Socrates, but cannot you hold your tongue, and then you may go into a foreign city, and no one will interfere with you? Now I have great difficulty in making you understand my answer to this. For if I tell you that to do as you say would be a disobedience to the God, and therefore that I cannot hold my tongue, you will not believe that I am serious; and if I say again that daily to discourse about virtue, and of those other things about which you hear me examining myself and others, is the greatest good of man, and that the unexamined life is not worth living, you are still less likely to believe me. Yet I say what is true, although a thing of which it is hard for me to persuade you. Also, I have never been accustomed to think that I deserve to suffer any harm. Had I money I might have estimated the offence at what I was able to pay, and not have been much the wor
</premise>
<claim>Thus, the statement “the unexamined life is not worth living” is a direct assertion made by Socrates in the *Apology*, as recorded in.</claim>
</item>
<item id="L002">
<premise>
Euthyphro.
SOCRATES: I should not say that where there is fear there is also reverence; for I am sure that many persons fear poverty and disease, and the like evils, but I do not perceive that they reverence the objects of their fear.
EUTHYPHRO: Very true.
SOCRATES: But where reverence is, there is fear; for he who has a feeling of reverence and shame about the commission of any action, fears and is afraid of an ill reputation.
</premise>
<claim>Euthyphro argues that where reverence exists, fear also exists, because reverence involves a sense of shame and dread about moral actions.</claim>
</item>
<item id="L003">
<premise>
Apology.
in a short time, a slander which has lasted a long time. May I succeed, if to succeed be for my good and yours, or likely to avail me in my cause! The task is not an easy one; I quite understand the nature of it. And so leaving the event with God, in obedience to the law I will now make my defence.
and to them I appeal. Speak then, you who have heard me, and tell your neighbours whether any of you have ever known me hold forth in few words or in many upon such matters...You hear their answer. And from what they say of this part of the charge you will be able to judge of the truth of the rest.
owing that he had sons, I asked him: “Callias,” I said, “if your two sons were foals or calves, there would be no difficulty in finding some one to put over them; we should hire a trainer of horses, or a farmer probably, who would improve and perfect them in their own proper virtue and excellence; but as they are human beings, whom are you thinking of placing over them? Is there any one who understands human and political virtue? You must have thought about the matter, for you have sons; is there any one?” “There is,” he said. “Who is he?” said I; “and of what country? and what does he charge?” “Evenus the Parian,” he replied; “he is the man, and his charge is five minæ.” Happy is Evenus, I said to myself, if he really has this wisdom, and teaches at such a moderate charge. Had I the same, I should have been very proud and conceited; but the truth is that I have no knowledge of the kind.
</premise>
<claim>He extends this to human affairs, suggesting that just as we hire a trainer for horses, we should look for someone who understands human and political virtue to guide youth.</claim>
</item>
<item id="L004">
<premise>
Gorgias.
question: Whether I do not think rhetoric a fine thing? But I shall not tell him whether rhetoric is a fine thing or not, until I have first answered, “What is rhetoric?” For that would not be right, Polus; but I shall be happy to answer, if you will ask me, What part of flattery is rhetoric?
POLUS: I will ask and do you answer? What part of flattery is rhetoric?
SOCRATES: Will you understand my answer? Rhetoric, according to my view, is the ghost or counterfeit of a part of politics.
</premise>
<claim>Therefore, the closest Socratic characterization is that politics is the *ghost or counterfeit of a part of rhetoric*.</claim>
</item>
<item id="L005">
<premise>
Crito.
CRITO: What a singular dream, Socrates!
SOCRATES: There can be no doubt about the meaning, Crito, I think.
CRITO: Yes; the meaning is only too clear. But, oh! my beloved Socrates, let me entreat you once more to take my advice and escape. For if you die I shall not only lose a friend who can never be replaced, but there is another evil: people who do not know you and me will believe that I might have saved you if I had been willing to give money, but that I did not care. Now, can there be a worse disgrace than this--that I should be thought to value money more than the life of a friend? For the many will not be persuaded that I wanted you to escape, and that you refused.
</premise>
<claim>He does not claim that this is what will actually happen, but rather that it is what people *might* think — a belief that could damage his reputation.</claim>
</item>
<item id="L006">
<premise>
Meno.
ANYTUS: Whom do you mean, Socrates?
SOCRATES: You surely know, do you not, Anytus, that these are the people whom mankind call Sophists?
ANYTUS: By Heracles, Socrates, forbear! I only hope that no friend or kinsman or acquaintance of mine, whether citizen or stranger, will ever be so mad as to allow himself to be corrupted by them; for they are a manifest pest and corrupting influence to those who have to do with them.
</premise>
<claim>> "I only hope that no friend or kinsman or acquaintance of mine, whether citizen or stranger, will ever be so mad as to allow himself to be corrupted by them; for they are a manifest pest and corrupting influence to those who have to do with them."</claim>
</item>
<item id="L007">
<premise>
Apology.
Then every Athenian improves and elevates them; all with the exception of myself; and I alone am their corrupter? Is that what you affirm?
That is what I stoutly affirm.
I am very unfortunate if you are right. But suppose I ask you a question: How about horses? Does one man do them harm and all the world good? Is not the exact opposite the truth? One man is able to do them good, or at least not many;—the trainer of horses, that is to say, does them good, and others who have to do with them rather injure them? Is not that true, Meletus, of horses, or of any other animals? Most assuredly it is; whether you and Anytus say yes or no. Happy indeed would be the condition of youth if they had one corrupter only, and all the rest of the world were their improvers. But you, Meletus, have sufficiently shown that you never had a thought about the young: your carelessness is seen in your not caring about the very things which you bring against me.
</premise>
<claim>In the passage, Socrates asks whether one man can do harm to horses while the rest of the world benefits—then argues that the opposite is true: a trainer of horses improves them, while others who handle them injure them.</claim>
</item>
<item id="L008">
<premise>
Apology.
Yes, the senators improve them.
But perhaps the members of the assembly corrupt them?—or do they too improve them?
They improve them.
</premise>
<claim>The claim that “they improve them” refers to the general public or audience, not a particular person.</claim>
</item>
<item id="L009">
<premise>
Charmides.
And is temperance a good?
Yes.
Then, in reference to the body, not quietness, but quickness will be the higher degree of temperance, if temperance is a good?
</premise>
<claim>For instance, he challenges whether temperance could be linked to quietness or quickness in the body, suggesting a possible contradiction if temperance is a good.</claim>
</item>
<item id="L010">
<premise>
Gorgias.
SOCRATES: At any rate I hear that he is.
POLUS: And do you think that he is happy or miserable?
SOCRATES: I cannot say, Polus, for I have never had any acquaintance with him.
</premise>
<claim>Additionally, states: *"I cannot say, Polus, for I have never had any acquaintance with him."* This shows Socrates lacks personal knowledge of the king, but again, it does not speak to his own happiness.</claim>
</item>
<item id="L011">
<premise>
Gorgias.
SOCRATES: I cannot say, Polus, for I have never had any acquaintance with him.
POLUS: And cannot you tell at once, and without having an acquaintance with him, whether a man is happy?
SOCRATES: Most certainly not.
</premise>
<claim>The only relevant passage is, where Socrates says: *"Most certainly not"* — in response to a question about whether a man (the great king) is happy.</claim>
</item>
<item id="L012">
<premise>
Meno.
MENO: True.
SOCRATES: Then right opinion is not less useful than knowledge?
MENO: The difference, Socrates, is only that he who has knowledge will always be right; but he who has right opinion will sometimes be right, and sometimes not.
</premise>
<claim>In, Socrates states that the difference between someone with knowledge and someone with right opinion is that the former is always right, while the latter is sometimes right and sometimes not.</claim>
</item>
<item id="L013">
<premise>
Laches.
LACHES: How strangely he is talking, Socrates.
SOCRATES: Why do you say so, Laches?
LACHES: Why, surely courage is one thing, and wisdom another.
</premise>
<claim>Laches later distinguishes courage from wisdom, saying, *“courage is one thing, and wisdom another”*, suggesting he sees them as distinct, though he does not define courage in a more conceptual or internal way.</claim>
</item>
<item id="L014">
<premise>
Gorgias.
SOCRATES: Most certainly not.
POLUS: Then clearly, Socrates, you would say that you did not even know whether the great king was a happy man?
SOCRATES: And I should speak the truth; for I do not know how he stands in the matter of education and justice.
</premise>
<claim>Socrates explicitly denies that he knows whether the king is happy, and he denies that he knows how he stands in matters of education and justice.</claim>
</item>
<item id="L015">
<premise>
Charmides.
Yes.
Then, in reference to the body, not quietness, but quickness will be the higher degree of temperance, if temperance is a good?
True, he said.
Then once more, Charmides, I said, fix your attention, and look within; consider the effect which temperance has upon yourself, and the nature of that which has the effect. Think over all this, and, like a brave youth, tell me--What is temperance?
After a moment's pause, in which he made a real manly effort to think, he said: My opinion is, Socrates, that temperance makes a man ashamed or modest, and that temperance is the same as modesty.
Very good, I said; and did you not admit, just now, that temperance is noble?
Yes, certainly, he said.
And the inference is that temperance cannot be modesty--if temperance is a good, and if modesty is as much an evil as a good?
All that, Socrates, appears to me to be true; but I should like to know what you think about another definition of temperance, which I just now remember to have heard from some one, who said, 'That temperance is doing our own business.' Was he right who affirmed that?
You monster! I said; this is what Critias, or some philosopher has told you.
make Critias answer, tried to stir him up. He went on pointing out that he had been refuted, at which Critias grew angry, and appeared, as I thought, inclined to quarrel with him; just as a poet might quarrel with an actor who spoiled his poems in repeating them; so he looked hard at him and said--
Do you imagine, Charmides, that the author of this definition of temperance did not understand the meaning of his own words, because you do not understand them?
Why, at his age, I said, most excellent Critias, he can hardly be expected to understand; but you, who are older, and have studied, may well be assumed to know the meaning of them; and therefore, if you agree with him, and accept his definition of temperance, I would much rather argue with you than with him about the truth or falsehood of the definition.
</premise>
<claim>He also questions whether temperance is noble, to which Critias assents.</claim>
</item>
<item id="L016">
<premise>
Laches.
LACHES: Yes, certainly.
SOCRATES: Then, Laches, suppose that we first set about determining the nature of courage, and in the second place proceed to enquire how the young men may attain this quality by the help of studies and pursuits. Tell me, if you can, what is courage.
LACHES: Indeed, Socrates, I see no difficulty in answering; he is a man of courage who does not run away, but remains at his post and fights against the enemy; there can be no mistake about that.
</premise>
<claim>In response to Socrates’ request, he initially offers a practical, behavioral definition: *“a man of courage who does not run away, but remains at his post and fights against the enemy”*.</claim>
</item>
<item id="L017">
<premise>
Gorgias.
SOCRATES: Why, did you not say just now that the rhetoricians are like tyrants, and that they kill and despoil or exile any one whom they please?
POLUS: I did.
SOCRATES: Well then, I say to you that here are two questions in one, and I will answer both of them. And I tell you, Polus, that rhetoricians and tyrants have the least possible power in states, as I was just now saying; for they do literally nothing which they will, but only what they think best.
POLUS: Yes, Socrates, and I need not go far or appeal to antiquity; events which happened only a few days ago are enough to refute you, and to prove that many men who do wrong are happy.
SOCRATES: What events?
POLUS: You see, I presume, that Archelaus the son of Perdiccas is now the ruler of Macedonia?
</premise>
<claim>Instead, Polus refers to Archelaus as a ruler—specifically, the son of Perdiccas who rules Macedonia —and Socrates responds by noting that tyrants and rhetoricians have little real power, only what they think best.</claim>
</item>
<item id="L018">
<premise>
Charmides.
And is temperance a good?
Yes.
Then, in reference to the body, not quietness, but quickness will be the higher degree of temperance, if temperance is a good?
</premise>
<claim>Another line of inquiry considers whether temperance is related to quietness or quickness in the body, suggesting a physical dimension to temperance.</claim>
</item>
<item id="L019">
<premise>
Charmides.
youth, he warns some one 'not to bring the fawn in the sight of the lion to be devoured by him,' for I felt that I had been overcome by a sort of wild-beast appetite. But I controlled myself, and when he asked me if I knew the cure of the headache, I answered, but with an effort, that I did know.
And what is it? he said.
I replied that it was a kind of leaf, which required to be accompanied by a charm, and if a person would repeat the charm at the same time that he used the cure, he would be made whole; but that without the charm the leaf would be of no avail.
</premise>
<claim>states that Socrates says the remedy is “a kind of leaf, which required to be accompanied by a charm,” and that the charm must be repeated at the same time as using the leaf.</claim>
</item>
<item id="L020">
<premise>
Gorgias.
SOCRATES: Yes, indeed, Polus, that is my doctrine; the men and women who are gentle and good are also happy, as I maintain, and the unjust and evil are miserable.
POLUS: Then, according to your doctrine, the said Archelaus is miserable?
SOCRATES: Yes, my friend, if he is wicked.
</premise>
<claim>- Socrates suggests Archelaus is unjust and evil.</claim>
</item>
<item id="L021">
<premise>
Lysis.
Indeed, Socrates, I think not.
humbling and lowering him, and not as you do, puffing him up and spoiling him. But I saw that he was in great excitement and confusion at what had been said, and I remembered that, although he was in the neighbourhood, he did not want to be seen by Lysis; so upon second thoughts I refrained.
In the meantime Menexenus came back and sat down in his place by Lysis; and Lysis, in a childish and affectionate manner, whispered privately in my ear, so that Menexenus should not hear: Do, Socrates, tell Menexenus what you have been telling me.
</premise>
<claim>This occurs when Menexenus returns and sits beside Lysis, and Menexenus whispers to Socrates, urging him to share the dialogue with Lysis.</claim>
</item>
<item id="L022">
<premise>
Apology.
have been acquitted. And I may say, I think, that I have escaped Meletus. I may say more; for without the assistance of Anytus and Lycon, any one may see that he would not have had a fifth part of the votes, as the law requires, in which case he would have incurred a fine of a thousand drachmae.
chariot race, whether the chariots were drawn by two horses or by many. For I am in want, and he has enough; and he only gives you the appearance of happiness, and I give you the reality. And if I am to estimate the penalty fairly, I should say that maintenance in the Prytaneum is the just return.
ed another, I will assuredly not wrong myself. I will not say of myself that I deserve any evil, or propose any penalty. Why should I? because I am afraid of the penalty of death which Meletus proposes? When I do not know whether death is a good or an evil, why should I propose a penalty which would certainly be an evil? Shall I say imprisonment? And why should I live in prison, and be the slave of the magistrates of the year—of the Eleven? Or shall the penalty be a fine, and imprisonment until the fine is paid? There is the same objection. I should have to lie in prison, for money I have none, and cannot pay. And if I say exile (and this may possibly be the penalty which you will affix), I must indeed be blinded by the love of life, if I am so irrational as to expect that when you, who are my own citizens, cannot endure my discourses and words, and have found them so grievous and odious
</premise>
<claim>In particular, he says: *“I must indeed be blinded by the love of life, if I am so irrational as to expect that when you, who are my own citizens, cannot endure my discourses and words, and have found them so grievous and odious”*.</claim>
</item>
<item id="L023">
<premise>
Meno.
MENO: True.
SOCRATES: Then right opinion is not less useful than knowledge?
MENO: The difference, Socrates, is only that he who has knowledge will always be right; but he who has right opinion will sometimes be right, and sometimes not.
</premise>
<claim>In, Meno states that someone with knowledge is not always right, while someone with right opinion is sometimes right and sometimes not.</claim>
</item>
<item id="L024">
<premise>
Apology.
convict myself of the charge of not believing in them. But that is not so—far otherwise. For I do believe that there are gods, and in a sense higher than that in which any of my accusers believe in them. And to you and to God I commit my cause, to be determined by you as is best for you and me.
have been acquitted. And I may say, I think, that I have escaped Meletus. I may say more; for without the assistance of Anytus and Lycon, any one may see that he would not have had a fifth part of the votes, as the law requires, in which case he would have incurred a fine of a thousand drachmae.
And so he proposes death as the penalty. And what shall I propose on my part, O men of Athens? Clearly that which is my due. And what is my due? What return shall be made to the man who has never had the wit to be idle during his whole life; but has been careless of what the many care for—wealth, and family interests, and military offices, and speaking in the assembly, and magistracies, and plots, and parties. Reflecting that I was really too honest a man to be a politician and live, I did not go where I could do no good to you or to myself; but where I could do the greatest good privately to every one of you, thither I went, and sought to persuade every man among you that he must look to himself, and seek virtue and wisdom before he looks to his private interests, and look to the state before he looks to the interests of the state; and that this should be the order which he observes in
</premise>
<claim>Specifically, in, he states that he avoided public life—wealth, military offices, political positions—because he believed such pursuits were driven by private interest.</claim>
</item>
<item id="L025">
<premise>
Euthyphro.
EUTHYPHRO: To be sure, Socrates.
SOCRATES: And what is piety, and what is impiety?
EUTHYPHRO: Piety is doing as I am doing; that is to say, prosecuting any one who is guilty of murder, sacrilege, or of any similar crime--whether he be your father or mother, or whoever he may be--that makes no difference; and not to prosecute them is impiety. And please to consider, Socrates, what a notable proof I will give you of the truth of my words, a proof which I have already given to others:--of the principle, I mean, that the
</premise>
<claim>Euthyphro’s first definition of piety is that *piety is doing as I am doing*—that is, prosecuting anyone who has committed murder, sacrilege, or similar crimes, regardless of their relationship to the person being prosecuted, and not prosecuting them is impiety.</claim>
</item>
</items>
