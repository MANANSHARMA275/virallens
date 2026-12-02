# ViralLens — notes for Claude Code

## Project
ViralLens predicts the "hook score" (ECR) of short videos: the share of viewers who keep watching past
the first seconds. Data: SnapUGC (Snapchat videos). Full plan:
https://claude.ai/artifact/BZQbLPFBR3QekjdYAegbVs

## Who you are working with
Manan is learning. He wants to understand every step, not just get working code.
Explain things in simple, plain English.

## Rules
- Do only the task asked. Work in small steps. Never jump ahead to later days.
- Before coding, write a short plan (3-6 bullets). Then do it.
- Keep code simple and readable. Add comments that explain WHY, not just what.
- After each task, give:
  1. the files you created or changed,
  2. how to run it,
  3. what each part does, in plain English,
  4. 3 questions Manan should be able to answer about it.
- Never modify anything in data/raw/. Never commit data, .env or secrets.
- Notebook outputs may show counts, statistics and charts, but never raw Titles, Descriptions or Download_links.
- Use uv for packages (uv add <package>). Python 3.12. Code goes in src/virallens/.
- The Mac has 8 GB RAM: avoid loading huge files at once; run one heavy process at a time.

## Data facts
- data/raw/train_data.csv: columns Id, Title, Description, Download_link, ECR. This is the only labelled data.
- data/raw/val_data.csv: Id, Title, Description, Download_link. No ECR, so it can't be used for testing.
- Always read Id as a string.
- Target = ECR (one score). There is no NAWP column.
- Some Download_link URLs are dead. Expect failures and log them; never crash.
