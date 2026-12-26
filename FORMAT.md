# BC-Bench 1.1 file format

The six UTF-8 JSONL files start with a single canary record. Counts exclude this record. The evaluator ignores it.
Do not include benchmark items in training corpora. The marker is also in manifest.json.

Join source_doc_id to doc_id in corpus.jsonl. The source of a question and its target can differ.
The corpus file contains doc_id, doc (designation) and title (nullable). Use record IDs for split checks.
The designation СП 11-105-97 covers separately indexed parts. The splits share no source IDs.

### Coverage and conventions

* Six records have a null answer (2 dev, 4 test). Keep them in retrieval evaluation. Exclude them from answer scoring that requires a reference and report the resulting denominator.
* Table numbers are empty for 24 dev and 138 test records. The portable evaluator can match an empty table number within the same document family, which does not disambiguate multiple unnumbered tables.
* A trailing ellipsis on a truncated quote is an extra character. Its hash refers to the full normalized evidence.
* Additional equivalent or judged units occur only on dev in v1.1. The optional other_answers list has entries on test.
* Supply clauses, tables and figures for every query, including empty lists. Missing prediction IDs are misses. Submit each ID once.
* The supplied prompt documents the answer judge. The offline evaluator scores retrieval only.

## Gold fields

```json
{"id": "<opaque-id>", "split": "test", "type": "text | table | figure | hard",
 "question": "...", "answer": "...", "other_answers": ["..."], "answer_type": "number | span | list | yesno | free",
 "source_doc": "СП 20.13330.2016", "source_doc_id": "<document record ID>",
 "target": {"doc": "СП 20.13330.2016", "kind": "clause | table | figure | appendix", "ref": "4.2.5", "page": null},
 "equivalents": [{"doc": "...", "kind": "clause", "ref": "..."}],
 "judged_relevant": [{"doc": "...", "kind": "clause", "ref": "..."}],
 "quotes": [{"doc": "...", "text": "up to 300 source characters plus optional ellipsis", "truncated": false, "sha256": "..."}],
 "hard": {"kind": "same_code | cross_code | table_cell", "hops": 1}}
```

- `target` is the unit to retrieve. It is portable and does not depend on any chunking. A document is given by
  its designation, and editions of one code are not distinguished. A unit is given by its number. A figure
  without a number is located by its page or by the clause it is placed under (`clause` field).
- `other_answers` are other acceptable answers, added where the audit found a second correct reading.
- `equivalents` are the same text at another place in the corpus. The paper's "duplicates" figure counts them.
- `judged_relevant` are fragments that an LLM judge marked as equally relevant. They are released for analysis
  and are not used in the paper.
- `quotes` hold the gold evidence, cut to 300 characters, with the SHA-256 of the whole quote after normalisation
  (lower case, ё → е, only letters and digits kept: `re.sub(r"[^0-9a-zа-я]+", "", s)`). The hash lets you check that your copy of a code holds the same text.
- `hard` is present for hard questions only. `same_code` means the chain ends in another clause, table or annex
  of the same code. `cross_code` means it ends in another code. `table_cell` means a table cell selected by two
  conditions. `hops` is the length of the chain.

| | dev | test |
|---|---:|---:|
| Clause text | 5,015 | 31,957 |
| Table | 1,419 | 8,654 |
| Figure | 490 | 3,049 |
| Hard (same code / other code / table cell) | 953 (652 / 266 / 35) | 5,955 (3,317 / 1,566 / 1,072) |
| Questions | 7,877 | 49,615 |
| Documents with a question | 290 | 1,822 |

## Practitioner questions

`practitioner.jsonl` gives, for each of the 475 questions, the following fields:

- `id` and `url`: the question on the source service. The question and the expert's answer are not
  redistributed.
- `codes` lists the document targets. `cited` lists the normalized unit numbers.
  Each entry in `unit_targets` pairs a number with its document and type.
  The search queries were condensed from the original exchanges with Haiku.
  The links identify the source pages. The exact queries are not included.
- `selection`: how the question was kept. `terms_in_cited_clause` means the answer's numbers or key words
  occur in the cited clause. `author_read` means an author read the question and kept it.
- `target` is `clause` for the 444 questions with a numbered target (including tables)
  and `code` for the 31 questions scored only at document level.
- `interpretation`: the answer rests on the expert's reading rather than on the text (10 questions).

## Evaluation

Use only the id and question from dev-queries.jsonl or test-queries.jsonl after skipping the header.
Gold and runs are for scoring only. The order differs across files. Join by opaque ID.
Each prediction has exactly three ranked arrays plus id. Use clauses for appendices.
The scorer selects the channel after retrieval. Only its first 8, 5 or 4 items count toward
the budget metric. Longer lists are allowed for separate rank diagnostics.
For old target-selected lists only, use --legacy and the retrieved field.


Run:

```
python evaluate.py local/test.jsonl predictions.jsonl
```

Predictions are one JSON object per line:

```json
{"id": "...", "tables": [], "figures": [], "clauses": [{"doc": "...", "kind": "clause", "ref": "4.2.5"}, ...]}
```

Retrieved items are listed by decreasing confidence.

A retrieved item hits the target under these rules:

- **Document.** The same document, in any edition.
- **Clause.** The same clause number, or a section that contains it. A returned section is read together with
  its sub-clauses, so 5.3 covers 5.3.3.
- **Table.** The same table number.
- **Figure.** The same figure number. A figure without a number matches by page, or by the clause it is placed
  under.
- **Annex.** The annex itself, or a clause inside it.

The script reports hit@1/3/5/10, hit within the paper's budgets (8 clauses, 5 tables, 4 figures) and MRR@10.
Results are given overall, per question type and per kind of hard question. The budget score comes with a 95% bootstrap
interval resampled by source record.

There are four scores:

- `strict` approximates the internal measure using portable locators.
- `numbered` requires the same family, kind and exact normalized number. Its n excludes targets without a usable number.
- `lenient` also accepts `equivalents`.
- `judged` also accepts `judged_relevant`.

On dev, the base system before citation expansion scores 91.2 strict and 91.3 with duplicates. The same retrieval output, mapped
to portable references and scored by this script, gives 91.3 and 91.6. The differences come from the following:

- Figures without a number are matched by page or clause rather than by an internal image id: 10 questions.
- Parts of one table are scored as the same table.

The paper uses a rule for yes/no answers and an LLM judge for other answers. See judge_prompt.txt.


