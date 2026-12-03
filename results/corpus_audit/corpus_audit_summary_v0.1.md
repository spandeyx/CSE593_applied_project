# Raw Corpus Audit Summary v0.1

- Generated (UTC): `2026-09-20T02:30:49.282176+00:00`
- Audit script version: `0.1`
- Inventory: `data/sources/manifests/source_inventory_v0.1.csv`
- Raw corpus root: `data/sources/raw`
- Acquisition manifest: `data/sources/manifests/acquisition_manifest_v0.1.csv`

## Integrity overview

- Expected sources: **13**
- Source files found: **13**
- PASS: **13**
- WARN: **0**
- FAIL: **0**
- Extra/unregistered `.txt` files: **0**
- Exact duplicate-content groups: **0**

## Corpus volume

- Raw bytes: **1,909,210**
- Raw words: **334,136**
- Gutenberg-body words: **293,445**
- Estimated body tokens (characters ÷ 4): **412,478**
- Estimated body tokens (words × 1.33): **390,288**

> **Token-count warning:** these are model-agnostic estimates, not exact tokenizer counts. Exact counts must be produced after the model family/tokenizer is selected.

## Volume by source tradition

| Tradition | Sources | Body words | Token est. chars/4 | Token est. words×1.33 |
|---|---:|---:|---:|---:|
| Platonic | 10 | 195,137 | 272,033 | 259,537 |
| Xenophontic | 3 | 98,308 | 140,445 | 130,751 |

## Per-source audit

| Source | Work | Tradition | Integrity | Body words | Token est. chars/4 | Gutenberg markers | Speaker structure | Stephanus refs | Editorial flags |
|---|---|---|---|---:|---:|---|---|---:|---|
| `plato_apology_jowett_gutenberg_1656` | Apology | Platonic | **PASS** | 16,196 | 21,804 | START✓ / END✓ | not_detected | 0 | contents; introduction |
| `plato_euthyphro_jowett_gutenberg_1642` | Euthyphro | Platonic | **PASS** | 9,232 | 12,877 | START✓ / END✓ | strong | 0 | — |
| `plato_crito_jowett_gutenberg_1657` | Crito | Platonic | **PASS** | 6,624 | 9,094 | START✓ / END✓ | strong | 0 | — |
| `plato_laches_jowett_gutenberg_1584` | Laches | Platonic | **PASS** | 12,279 | 16,999 | START✓ / END✓ | strong | 0 | — |
| `plato_charmides_jowett_gutenberg_1580` | Charmides | Platonic | **PASS** | 21,804 | 31,005 | START✓ / END✓ | strong | 0 | — |
| `plato_lysis_jowett_gutenberg_1579` | Lysis | Platonic | **PASS** | 12,542 | 17,024 | START✓ / END✓ | strong | 0 | — |
| `plato_ion_jowett_gutenberg_1635` | Ion | Platonic | **PASS** | 6,551 | 9,060 | START✓ / END✓ | strong | 0 | — |
| `plato_protagoras_jowett_gutenberg_1591` | Protagoras | Platonic | **PASS** | 28,083 | 39,100 | START✓ / END✓ | strong | 0 | — |
| `plato_gorgias_jowett_gutenberg_1672` | Gorgias | Platonic | **PASS** | 59,582 | 83,651 | START✓ / END✓ | strong | 0 | contents; introduction |
| `plato_meno_jowett_gutenberg_1643` | Meno | Platonic | **PASS** | 22,244 | 31,419 | START✓ / END✓ | strong | 0 | — |
| `xenophon_memorabilia_dakyns_gutenberg_1177` | Memorabilia | Xenophontic | **PASS** | 70,583 | 100,281 | START✓ / END✓ | strong | 0 | — |
| `xenophon_symposium_dakyns_gutenberg_1181` | Symposium | Xenophontic | **PASS** | 22,898 | 33,106 | START✓ / END✓ | strong | 0 | — |
| `xenophon_apology_dakyns_gutenberg_1171` | Apology | Xenophontic | **PASS** | 4,827 | 7,058 | START✓ / END✓ | not_detected | 0 | — |

## Interpretation rules

- This audit is **read-only** with respect to `data/sources/raw/`.
- Gutenberg START/END detection defines a *diagnostic body region* only; no material is deleted automatically.
- Editorial headings are flags for manual normalization review, not proof that the associated material should be removed.
- Speaker-label detection is heuristic and is not yet a reliable speaker annotation.
- Stephanus-style references are diagnostic signals only. Absence here does not mean canonical alignment is impossible; alignment can later use Perseus/Scaife.
- DAPT sufficiency must **not** be decided from file count alone. Use corpus volume, quality, held-out design, and later exact tokenizer counts.

## Gate to the next stage

**READY FOR NORMALIZATION REVIEW:** no critical integrity failure was detected. Review WARN items and editorial/structure diagnostics before creating normalized copies.
