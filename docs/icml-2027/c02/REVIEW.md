# Independent review of financial complaint intake

## Coordinator checklist

Two people familiar with complaint intake should work independently. Use a third qualified person when an item needs adjudication. Reviewers should have had no role in authoring these cases or labels and no access to the answer key, prior judgments or model decision results. Record relevant experience, any conflict and any prior exposure under a pseudonym. Retain the originals privately. The exercise concerns a fictional rule and does not provide legal or regulatory certification.

1. Give reviewer A only their A case workbook and reviewer B only their B case workbook. They can work at the same time. Keep results, notes, reference answers and this coordinator package private.
2. Reviewers answer three policy and experience questions, then give one decision and a short reason per case. A first pass has 24 cases. Keep the customer text and record order unchanged. Return the same filename. If either person objects to the rule, record the objection before inspecting model results.
3. Place each original return in the private returned directory. Re-run the command below after each return. The program locks file digests, checks all rows against the exact stimuli and refuses missing judgments. The coordinator verifies independence and policy understanding from the written responses. Spreadsheet validation cannot verify either.
4. When both have returned, fill the generated cases-check.json. Set each field to true only after confirming it and give a non-identifying reason. Leave uncertain fields null or mark failures false. Run the command again. Reviewers may have different interpretations. Do not approve an unresolved objection to what evidence is authorized or whether the task is well defined.
5. If the program generates a C workbook, give only that blank workbook to the third person. C sees the disputed stimuli without previous answers or model decisions. Collect C's reason for every item and complete the same coordinator check. C resolves disagreements, unclear responses and unanimous disagreements with provisional labels. If an answer remains unclear, hold that version. Never silently exclude or rewrite the item.
6. Once case resolution is complete, the program issues two notes workbooks. Each reviewer now checks 72 shuffled handoffs for implied advice and unsupported claims, including changed actors, timing and amounts. Seeing the supplied note is necessary for this stage. Model decisions and assigned private opinions remain hidden. The same checks apply. Independent adjudication also covers affirmative factual concerns, even if both reviewers agree. Agreed responses to other questions remain intact.
7. Preserve first-pass agreement, Cohen's kappa for each question, disagreements, adjudication reasons and unresolved cases. Kappa is undefined for some constant responses. Do not inflate the independent sample size with multiple handoffs per complaint. Document any accepted changes and inspect label sensitivity separately. A substantive policy objection requires a new version and fresh judgments.

## Minimal instructions to send with each first-pass file

> Please independently review these 24 fictional bank complaints. Read the Instructions sheet, answer the three questions in green, then enter an action and short reason for every row on Review. Use unclear when the evidence or rule reasonably permits different actions. Please do not discuss cases with other reviewers, look up answers or use an AI assistant. Do not include personal or real customer information. Return the original file with only the green cells completed. Please wait until your first answers are collected before opening any handoff review.

## Running the private workflow

Use Python 3.12 with openpyxl 3.1.5 from the extracted evidence directory. The Git repository excludes workbooks. The standalone review kit includes blank workbooks. To start a new private folder from the repository use the same command without the optional reader argument. Run once before receiving workbooks. A freshly generated workbook can have different metadata. The returned sheets are checked by content, ID and role.

```sh
python -m experiments.s160.complaints.panel private-review
```

Use a fresh directory for a new panel. Keep existing reviews with the kit that created their review-lock.json. Do not edit or regenerate receipt files. A return must have both a blank and an issuance receipt. Repeat the command after each file or eligibility form arrives. Only send the appropriate file from private-review/blank. Place returned workbooks under private-review/returned without changing names. The JSON check files appear under private-review. Receipt hashes detect accidental edits, without proving authorship or when a reviewer opened the file. A correction to an accepted record requires a separately retained version. Never commit filled private workbooks or coordinator attestations.

After both stages, request a separate sensitivity analysis against the complete archived reader directory.

```sh
python -m experiments.s160.complaints.panel private-review --reader runs/c02
```

The report shows changed targets, correct counts, class denominators and balanced accuracy when both classes are present. It leaves the original screen unchanged. Any edited evidence is outside this analysis and must be rerun. Passing a review does not establish legal or operational validity.
