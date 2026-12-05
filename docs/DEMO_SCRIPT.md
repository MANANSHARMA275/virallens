# Demo video script (2 minutes)

**Goal:** show in 2 minutes that ViralLens is a real, working and honest product.

**Before recording**
- `docker compose up` running (or the local stack); website open at 1440 px wide in a clean window.
- Two edits of **your own** video on the desktop: one opening on the best moment, one with a slow
  4-second intro. Never use other people's videos.
- Screen recorder at 1080p, notifications off. Rehearse once: an analysis takes about 15-25 s.

| Time | Show | Say (roughly) |
| --- | --- | --- |
| 0:00-0:10 | Hero: "YOU HAVE 3 SECONDS" animates in | "Short videos are won or lost in the first seconds. ViralLens predicts how strong a video's hook is before you post it." |
| 0:10-0:25 | Scroll through "How it works" and the data story | "It learned from 106,000 Snapchat Spotlight videos with real viewer retention. It looks at the frames, the sound levels, the editing pace and the caption." |
| 0:25-0:55 | Analyze: drop your video, press the button; talk over the scan; then the score, the 80% range, the 5 reasons, the tips | "A FastAPI service queues the job and a Celery worker runs exactly the same feature code as training; a parity test checks that. The score comes with an 80% range that held for 82% of test videos, and the reasons come from SHAP." |
| 0:55-1:20 | Compare: drop the two edits | "The most useful question is which edit to post. If the difference is under 12 points, the model can't tell them apart reliably, and it says so." |
| 1:20-1:45 | Results: the ablation chart and the Whisper note | "Each kind of input adds signal: text alone 0.43, then video features and CLIP up to 0.61 Spearman on held-out test videos. I also tried speech; it added almost nothing and couldn't be reproduced for uploads, so I dropped it." |
| 1:45-2:00 | Footer limits, then the GitHub page | "It's a research demo on Snapchat data, not a guarantee and not a per-platform score. Everything, including the honest limits, is on GitHub." |

**Tips:** keep the cursor still while reading numbers; zoom to 110% if text looks small; end on the
GitHub link.
