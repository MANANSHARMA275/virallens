# 20. LLM tips, with a safety net

After the model scores a video, `serving/explain.py` turns the result into **3 short tips** in plain
English. A language model (LLM) writes them when one is available; otherwise rules do.

## Where the tips come from (`LLM_PROVIDER` in `.env`)

| Setting | What runs | Cost / privacy |
| --- | --- | --- |
| `ollama` (default) | A small open model (Llama 3.2, 3 billion parameters) on your own computer through Ollama | Free; nothing leaves the machine |
| `api` | Any OpenAI-compatible chat API (URL, key and model name in `.env`) | Paid per use; text goes to the provider |
| `template` | Rule-based sentences built from the top reasons | Free, instant, always works |

## The safety net (why the tips can be trusted)

LLMs write fluent text, and fluent text can be confidently wrong. So every LLM answer must pass four checks,
or the app quietly uses the template instead:

1. **Small, safe input.** The LLM only sees a compact JSON: the percentile, the range, the top reasons in
   words with their values and points, the video's own stats, and the look-alike stats. No video, no
   titles, no other people's data.
2. **A strict format.** It must answer with JSON `{"tips": [three strings]}`; Pydantic checks there are
   exactly 3 tips, each one sentence of 15–240 characters.
3. **The number check.** Every number in the tips must appear in the input JSON (allowing normal rounding,
   like 3.4 → 3, or 0.6 → 60%). "Videos with 3 hashtags get 40% more views" fails: the 40 isn't in the
   input, so it was made up.
4. **Any failure** (Ollama not running, timeout, bad JSON, a made-up number) → the template. The app
   always works.

The result says which one you got (`"source": "llm:ollama/llama3.2:3b"` or `"template"`), and the website
shows it ("written by a local language model; every number checked").

## Prompting choices

- A **system prompt** sets the role and rules: 3 tips, one sentence each, tied to a reason in the JSON,
  numbers only from the JSON, no other platforms.
- **`temperature 0.2`**: little randomness, because we want grounded tips, not creative writing.
- **JSON mode** (`"format": "json"` in Ollama): the model is constrained to produce valid JSON.

## Questions you should be able to answer

1. Why check the numbers instead of trusting the prompt's "use only numbers from the JSON"?
2. What happens when Ollama isn't running, and how does the user know?
3. Why give the LLM the reasons and stats rather than the video itself?
