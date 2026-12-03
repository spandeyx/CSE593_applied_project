# Normalization Boundary Review v0.1

This review does **not** alter the raw corpus. It prepares explicit, source-by-source normalization decisions before any primary text is cleaned.

## Review status

### Plato — Apology

- Source ID: `plato_apology_jowett_gutenberg_1656`
- Gutenberg markers: START=yes, END=yes
- Body lines: **1,423**
- Audit editorial flags: `contents; introduction`
- First heuristic primary-text line: `not detected`
- Front excerpt: `excerpts/plato_apology_jowett_gutenberg_1656__front.txt`
- Back excerpt: `excerpts/plato_apology_jowett_gutenberg_1656__back.txt`

### Plato — Euthyphro

- Source ID: `plato_euthyphro_jowett_gutenberg_1642`
- Gutenberg markers: START=yes, END=yes
- Body lines: **1,118**
- Audit editorial flags: `none detected`
- First heuristic primary-text line: `250`
- Front excerpt: `excerpts/plato_euthyphro_jowett_gutenberg_1642__front.txt`
- Back excerpt: `excerpts/plato_euthyphro_jowett_gutenberg_1642__back.txt`

### Plato — Crito

- Source ID: `plato_crito_jowett_gutenberg_1657`
- Gutenberg markers: START=yes, END=yes
- Body lines: **684**
- Audit editorial flags: `none detected`
- First heuristic primary-text line: `144`
- Front excerpt: `excerpts/plato_crito_jowett_gutenberg_1657__front.txt`
- Back excerpt: `excerpts/plato_crito_jowett_gutenberg_1657__back.txt`

### Plato — Laches

- Source ID: `plato_laches_jowett_gutenberg_1584`
- Gutenberg markers: START=yes, END=yes
- Body lines: **1,374**
- Audit editorial flags: `none detected`
- First heuristic primary-text line: `269`
- Front excerpt: `excerpts/plato_laches_jowett_gutenberg_1584__front.txt`
- Back excerpt: `excerpts/plato_laches_jowett_gutenberg_1584__back.txt`

### Plato — Charmides

- Source ID: `plato_charmides_jowett_gutenberg_1580`
- Gutenberg markers: START=yes, END=yes
- Body lines: **2,432**
- Audit editorial flags: `none detected`
- First heuristic primary-text line: `not detected`
- Front excerpt: `excerpts/plato_charmides_jowett_gutenberg_1580__front.txt`
- Back excerpt: `excerpts/plato_charmides_jowett_gutenberg_1580__back.txt`

### Plato — Lysis

- Source ID: `plato_lysis_jowett_gutenberg_1579`
- Gutenberg markers: START=yes, END=yes
- Body lines: **1,606**
- Audit editorial flags: `none detected`
- First heuristic primary-text line: `not detected`
- Front excerpt: `excerpts/plato_lysis_jowett_gutenberg_1579__front.txt`
- Back excerpt: `excerpts/plato_lysis_jowett_gutenberg_1579__back.txt`

### Plato — Ion

- Source ID: `plato_ion_jowett_gutenberg_1635`
- Gutenberg markers: START=yes, END=yes
- Body lines: **810**
- Audit editorial flags: `none detected`
- First heuristic primary-text line: `150`
- Front excerpt: `excerpts/plato_ion_jowett_gutenberg_1635__front.txt`
- Back excerpt: `excerpts/plato_ion_jowett_gutenberg_1635__back.txt`

### Plato — Protagoras

- Source ID: `plato_protagoras_jowett_gutenberg_1591`
- Gutenberg markers: START=yes, END=yes
- Body lines: **2,942**
- Audit editorial flags: `none detected`
- First heuristic primary-text line: `349`
- Front excerpt: `excerpts/plato_protagoras_jowett_gutenberg_1591__front.txt`
- Back excerpt: `excerpts/plato_protagoras_jowett_gutenberg_1591__back.txt`

### Plato — Gorgias

- Source ID: `plato_gorgias_jowett_gutenberg_1672`
- Gutenberg markers: START=yes, END=yes
- Body lines: **6,640**
- Audit editorial flags: `contents; introduction`
- First heuristic primary-text line: `324`
- Front excerpt: `excerpts/plato_gorgias_jowett_gutenberg_1672__front.txt`
- Back excerpt: `excerpts/plato_gorgias_jowett_gutenberg_1672__back.txt`

### Plato — Meno

- Source ID: `plato_meno_jowett_gutenberg_1643`
- Gutenberg markers: START=yes, END=yes
- Body lines: **2,719**
- Audit editorial flags: `none detected`
- First heuristic primary-text line: `137`
- Front excerpt: `excerpts/plato_meno_jowett_gutenberg_1643__front.txt`
- Back excerpt: `excerpts/plato_meno_jowett_gutenberg_1643__back.txt`

### Xenophon — Memorabilia

- Source ID: `xenophon_memorabilia_dakyns_gutenberg_1177`
- Gutenberg markers: START=yes, END=yes
- Body lines: **8,457**
- Audit editorial flags: `none detected`
- First heuristic primary-text line: `not detected`
- Front excerpt: `excerpts/xenophon_memorabilia_dakyns_gutenberg_1177__front.txt`
- Back excerpt: `excerpts/xenophon_memorabilia_dakyns_gutenberg_1177__back.txt`

### Xenophon — Symposium

- Source ID: `xenophon_symposium_dakyns_gutenberg_1181`
- Gutenberg markers: START=yes, END=yes
- Body lines: **2,996**
- Audit editorial flags: `none detected`
- First heuristic primary-text line: `not detected`
- Front excerpt: `excerpts/xenophon_symposium_dakyns_gutenberg_1181__front.txt`
- Back excerpt: `excerpts/xenophon_symposium_dakyns_gutenberg_1181__back.txt`

### Xenophon — Apology

- Source ID: `xenophon_apology_dakyns_gutenberg_1171`
- Gutenberg markers: START=yes, END=yes
- Body lines: **562**
- Audit editorial flags: `none detected`
- First heuristic primary-text line: `not detected`
- Front excerpt: `excerpts/xenophon_apology_dakyns_gutenberg_1171__front.txt`
- Back excerpt: `excerpts/xenophon_apology_dakyns_gutenberg_1171__back.txt`

## What must be decided manually

For each source, inspect the front/back excerpts and decide:

1. Where the actual philosophical work begins.
2. Where the actual philosophical work ends.
3. Which translator/editorial introductions, contents pages, notes, or appendices should be excluded.
4. Which titles, dramatic-personae lists, section headings, speaker labels, and footnotes should be preserved.
5. Whether any source needs a source-specific normalization rule.

Do **not** edit the raw files. Approved decisions belong in the manifest; normalization will later create new files under `data/sources/normalized/`.
