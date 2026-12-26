# BC-Bench 1.1

**57,492 public Russian-language questions** over **3,037 building codes and standards**.
The task is to retrieve the clause, annex, table or figure that answers a question.
A question can begin in one code and require evidence in another.

| Collection | Records | Purpose |
| --- | ---: | --- |
| dev | 7,877 | Development and tuning, 290 source records |
| test | 49,615 | Evaluation, 1,822 source records |
| corpus | 3,037 | Document inventory for building a search index |
| practitioner | 475 | NormaCS links and citation annotations only |

The full benchmark counts 82,197 synthetic questions. The 24,705 held-out questions are excluded (see below).
The 475 practitioner records form a separate study and contain neither the questions nor the expert answers.

NormaCS annotation revision 2 includes 444 records with numbered targets and 31 scored only by document.
Each `unit_targets` entry pairs the code, unit type and normalized number. All 475 records contribute to
document retrieval. Haiku condensed source exchanges into standalone queries, which are excluded from this
release along with the expert answers. Source links alone do not reproduce the exact queries.

No training split is supplied. Please keep benchmark items out of training corpora.

## Browse

On Anonymous GitHub, open `viewer.html`, press **JS off** above the page to turn scripts on and wait a few seconds. Or download the
repository as a ZIP file, unpack it and open `viewer.html` in a browser. No installation or network access is needed.

The page shows the retrieval results and all 49,615 test questions with their answers, evidence, per-rule hits and the returned lists before
and after Sequential RACE (`questions/`). For 220 questions it shows the answers of the eleven models (`answers.js`). 14 questions have an
English gloss.

## Local evaluation

Download or clone this repository. From its root, verify and unpack the JSONL files with Python 3.8+ (standard library only).

~~~sh
python verify.py --unpack
~~~

Use only local/dev-queries.jsonl or local/test-queries.jsonl as input after skipping the canary header. Join by opaque id, never by position. Retrieve from your own copy of the listed standards using the question text. Reserve the reference answers, targets, metadata and evidence quotes for scoring. Write one JSON object per line to predictions.jsonl, with a question id and three ordered arrays (clauses, tables and figures), even when empty. The following illustrates the format only.

~~~json
{"id":"question-id","tables":[],"figures":[],"clauses":[{"doc":"СП 20.13330.2016","kind":"clause","ref":"4.2.5"}]}
~~~

~~~sh
python evaluate.py local/dev.jsonl predictions.jsonl
~~~

See [the schema and scoring guide](FORMAT.md) for target matching, optional fields, missing answers and differences from the internal scorer. The release includes the standalone scorer and the judge prompt. It does not include a live judge, a search service, the original index or model weights.

## Reproducing Table 3

`runs/test-hits.csv` gives, for each of the 49,615 test questions, whether each retrieval rule of the
paper hits the target within the budget of 8 clauses, 5 tables and 4 figures (1 or 0): No hop, Direct (3),
Direct (5), CE (5), SAR (5), RACE (5), RACE + seeds, BM25 retry, Unified and Sequential RACE. The columns `source_doc_id` and `cluster` (the code
family, editions grouped) identify the source document. Hits use the paper's internal matching; see
[FORMAT.md](FORMAT.md) for how it differs from `evaluate.py`.

~~~sh
python reproduce_table3.py runs/test-hits.csv
python reproduce_paths.py
~~~

The first script (standard library only) prints hit@k on all, hard and other questions, gains and losses against
No hop, exact McNemar p-values (unadjusted; the paper applies Holm's correction) and 95% bootstrap intervals that
resample code families. The paired test decisions include both stages. Use python compare.py for comparisons against retry and unified selection. For the sequential comparisons in the paper run python paired_intervals.py (NumPy required). It resamples source records 5,000 times with seed 42. The source_order column fixes the cluster enumeration for exact replication. The rankings themselves, the index and the model weights are not included.

The second script joins test IDs to their annotated paths and reproduces the test columns of Table 17.
It counts recoveries and losses for RACE + seeds against No hop. The breakdown is exploratory.
The path describes the benchmark question. It does not record how the retriever found the target.

The same script checks the replacement ablations in Appendix L using `runs/test-ablation.csv`.
The fixed threshold (0.01) and risk-based admission in reverse rank order both use the five original seeds.
The final column uses additional seeds and doubles the loss penalty. These files contain binary test hits only.

## Held-out questions

The 24,705 held-out questions (897 source documents) are not released. For the paper they were divided by
source document into two halves. Half A (12,351 questions) was used for a prespecified comparison and subsequent exploratory analyses. The prespecified primary comparison was RACE + seeds
against No hop on all questions in A. Its intervals resample source records. Half B has not been evaluated. Both are kept for future
evaluation of submitted systems.

## Collection and limitations

Claude Haiku 5.5 generated questions from source evidence. Automatic checks included quote and answer checks. One author marked 288 of 300 stratified examples valid. Labels may still be ambiguous. The generator saw document titles, which may favor title-aware retrieval. The practitioner sample was selected for explicit citations and evidence alignment. It is not a representative survey of engineering queries.

The dev and test split uses source document records. They share no source IDs, but references can cross documents and designations can recur. The portable metric groups editions. It cannot verify current regulatory applicability. The document inventory alone cannot reproduce the original rankings.

## Rights and citation

The benchmark annotations are provided under CC BY 4.0 and the evaluation code under MIT. See [LICENSE](LICENSE). Rights in quoted material remain with the respective rights holders. Full standards, figures and their generated descriptions are excluded. Use the benchmark for research. Consult applicable standards for engineering decisions.

Please cite **BC-Bench: Evaluating Evidence Retrieval across Interlinked Building Codes**, dataset version 1.1. See [CITATION.cff](CITATION.cff).
