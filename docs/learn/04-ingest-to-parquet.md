# 04 — Clean Parquet tables (ingest)

## 1. What we did
We wrote `src/virallens/data/ingest.py`, which reads the two raw CSV files, cleans the text,
adds a few simple columns, and saves the result as `data/parquet/train.parquet` and `val.parquet`.
We ran it twice and showed the output is identical both times (same rows, same checksums).
Every later step (EDA, the warehouse, the model) reads these clean tables instead of the raw CSVs.

## 2. Why we did it
Raw files are messy: text has stray spaces, "empty" can mean missing or just blanks,
and CSV has no types, so each reader has to guess. Cleaning once, in one place, means every later
step sees the same data. Parquet stores the types with the data and is much faster to read.

## 3. How it works
1. **`read_raw()`** reads a CSV with an explicit `dtype` for every column (`SCHEMA`).
   Id is `string`, ECR is `float64`. It then checks that the columns are exactly what we expect.
2. **`clean()`**:
   - Counts hashtags *first*, on the raw text (see below).
   - Strips leading and trailing spaces from Title, Description and Download_link, and turns
     empty text into a real null (`<NA>`) with `.mask(stripped == "")`.
   - Adds `has_title` and `has_description` (True/False), `title_length` (characters, 0 if no title),
     `link_domain` (the server name from the link), and for train, `ecr_decile` (0-9, using `pd.qcut`,
     the same method the downloader used, so deciles match everywhere).
3. **`main()`** writes each table with `to_parquet(index=False)`, overwriting the old file, then prints
   the row count and two checksums: one of the file's bytes and one of the values.

**The hashtag puzzle.** No title contains a `#`. But titles look like ` beach  diving  summer`:
the `#` was replaced by a space, so `#beach #diving` became ` beach  diving`. The regex
`(?:^ | {2,})(?=\S)` counts "a space at the very start, or 2+ spaces, followed by a word".
That is an estimate: someone who typed two spaces by accident would also count.

## 4. New concepts
- **Ingest**: the step that brings raw data into the project in a clean, standard form. Example: CSV to Parquet.
- **Schema**: the list of columns and their types. Example: `Id: string, ECR: float64`.
- **Parquet**: a column-based file format that keeps types and compresses well. Example: `train.parquet`.
- **Null (`<NA>`)**: "no value". Example: a Title that was only spaces becomes `<NA>`.
- **Derived column (feature)**: a new column computed from existing ones. Example: `title_length`.
- **Regular expression (regex)**: a pattern for matching text. Example: `(?:^ | {2,})(?=\S)` for hashtags.
- **Idempotent**: running it again gives the same result. Example: two runs, same checksum `4cbe06d2...`.
- **Checksum (hash)**: a short fingerprint of data; any change gives a different fingerprint. Example: `sha256` of the Parquet file.

## 5. What could go wrong, and how the code handles it
| Problem | How it's handled |
| --- | --- |
| Pandas turns an Id like `1e10` into a number | Every column has an explicit type; Id is `string`. |
| The raw file gains or loses a column | The `assert` stops the run with a clear message. |
| "Empty" text that is only spaces | Stripped, then turned into null. |
| Hashtags destroyed by cleaning | Counted before stripping. |
| Running twice appends duplicate rows | Each run overwrites the file instead of adding to it. |
| A library update changes the file layout | The content checksum still proves the values are identical. |
| Changing raw data | Raw files are only read, never written. |

## 6. Interview questions
1. **Why give pandas an explicit schema?**
   So types never depend on guessing. Hex Ids could be read as numbers and lose their exact text.
2. **Why Parquet instead of CSV?**
   It keeps column types, compresses well and reads faster, especially when you only need some columns.
3. **How did you prove the ingest is idempotent?**
   Ran it twice and compared row counts plus SHA-256 checksums of the files and of the values. All matched.
4. **Why count hashtags before stripping spaces?**
   The `#` signs were replaced by spaces, so the spaces *are* the signal. Stripping first would erase it.
5. **Why compute `ecr_decile` with the same method as the downloader?**
   So decile 7 means the same thing in the subset, the tables and the warehouse; otherwise comparisons would be wrong.
