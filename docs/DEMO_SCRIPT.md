# Demo video script (2–3 minutes)

**Goal**: show that ViralLens is a real, working, honest product in under 3 minutes.
**Setup before recording**
- `docker compose up` running; open http://localhost:3000 in a clean browser window at 1440 px wide.
- Ollama running with the 3B model (so the tips come from the LLM), or note that the tips are templates.
- Two edits of one of **your own** videos ready on the desktop (for example: one that opens on the best
  moment, one with a slow 4-second intro). Never use other people's videos.
- Screen recorder at 1080p or higher, system sound off, notifications off.

| Time | Show | Say (roughly) |
| --- | --- | --- |
| 0:00–0:15 | The hero: let "YOU HAVE 3 SECONDS" animate in; move the mouse so the phone follows | "Short videos are won or lost in the opening seconds. ViralLens predicts how strong a video's hook is before you post it." |
| 0:15–0:30 | Scroll slowly through "The problem" (phones falling away) and "How it works" | "It looks at the frames, the sound and the caption, the way a model trained on real viewer data learned to." |
| 0:30–0:50 | "The data" section: counters and the dead-link chart drawing itself | "The labels come from 106,000 Snapchat videos. Two thirds of the original links were dead, and the strongest hooks died most, so I used a full mirror instead of the survivors." |
| 0:50–1:35 | Analyze: drop your video, add a title, press the button. Let the scan run; then the big percentile, the range, the reasons, the tips, the look-alike stats | "This is the live app: a FastAPI service queues the job, a Celery worker runs the same feature code used in training, and the result comes back with an 80% range and the top reasons. The tips come from a small local LLM, and every number in them is checked against the analysis." |
| 1:35–2:05 | Compare: drop the two edits; show the winner rising, or "too close to call" | "Comparing two edits of the same video is the most useful question. When the difference is inside the model's uncertainty, it says so." |
| 2:05–2:30 | Results: the metrics with confidence intervals, the ablation chart, the architecture diagram | "These are honest numbers on videos the model never saw, with confidence intervals. The ablation shows which signals matter." |
| 2:30–2:45 | Footer: honest limits | "It's trained on Snapchat data, it's a research demo, and it gives no per-platform scores." |
| 2:45–3:00 | Terminal: `docker compose ps` (all healthy) and the GitHub page with the green CI badge | "The whole stack starts with one command, and CI runs the linter and tests on every push." |

**Tips**
- Rehearse once; the Analyze step takes about 10–30 seconds on a laptop: keep talking over the scan.
- Keep the cursor still while reading numbers; zoom the browser to 110% if the text is small in the recording.
- End on the GitHub link.
