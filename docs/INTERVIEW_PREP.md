# Interview prep: ViralLens (40 questions)

Short answers in plain words, with the project's real numbers. Practise saying each one out loud in under
a minute. Grouped by topic; the study guide (docs/learn/STUDY_GUIDE.md) has the background.

## The project and the data

**1. What does ViralLens do, in one sentence?**
It predicts how well a short video's first seconds hold viewers, as "better than about X% of Snapchat
Spotlight videos", with an 80% range, the top reasons and tips, from the video file and its caption.

**2. What is the target, and why is it a hard one?**
ECR (engagement continuation rate) from SnapUGC: how likely a viewer is to watch past the first 5 seconds,
measured over 2,000+ viewers per video and given as a rank (uniform from 0 to 1). It depends on who saw the video and when, not only on the video, so a lot of it can't be predicted.

**3. Where did the data come from, and what went wrong?**
SnapUGC's `train_data.csv` (106,192 labelled videos). 67.5% of the Snapchat links were dead, and more
often for high-ECR videos (60% in the lowest decile, 90% in the highest). Using the survivors would have
biased the data, so I downloaded 4,500 videos (450 per decile) from a Hugging Face mirror.

**4. How did you check the 4,500 videos represent the full set?**
Compared them with all 106k rows: mean ECR 0.497 vs 0.498, a KS distance of 0.005 (chance level 0.020),
and title/description/hashtag shares within 1 point.

**5. Why couldn't you use `val_data.csv` for testing?**
It has no ECR. My test set is a held-out 15% of `train_data.csv`.

**6. How are your numbers different from the 2025 SnapUGC challenge?**
The challenge scored a hidden test set on ECR and NAWP. I only have ECR and my own 15% split, so the numbers
aren't comparable with the leaderboard.

**7. What is survivorship bias here?**
Only videos that were posted and stayed online are in the data. Videos deleted for doing badly are missing,
so the model never saw some of the weakest hooks.

## Splits, metrics and leakage

**8. How did you split the data, and why that way?**
70/15/15 by a hash of the video Id, stratified by ECR decile. A first attempt with
`train_test_split(random_state=42)` put 4,466 of the 4,500 downloaded videos in train, because the subset had
been sampled with the same random sequence. Hash splits don't depend on row order or other random draws.

**9. Why Spearman as the main metric?**
ECR is a rank, and the product says "better than X% of videos". So what matters is ordering videos
correctly, which is exactly what Spearman measures.

**10. What does "0.609 [0.550, 0.659]" mean?**
Test Spearman 0.609 on 680 test videos. The bracket is a 95% bootstrap interval: I resampled the test set
1,000 times and 95% of the scores fell in that range.

**11. What leakage checks did you run?**
Hash splits with no shared Ids; every learned transformation (TF-IDF, PCA, scaling) fitted on train only;
out-of-fold text scores; and a FAISS near-duplicate scan (CLIP cosine > 0.97) that found 7 pairs, 1 across
splits, whose test member is left out of evaluation.

**12. What is the same-creator problem, and how big is it?**
Splits are by video, not by creator, so a creator can appear in train and test. 84 of 680 test videos have a
training video with CLIP cosine of at least 0.90. Without them, test Spearman is 0.581 instead of 0.609:
a small drop, which I list as a limit.

**13. Why was the test set looked at twice, and why is that OK-ish?**
I scored the speech model F on test, then the parity test showed speech couldn't be served, and I switched
to E. The switch was decided on validation (+0.008 below my 0.01 margin) and on the serving problem, not on
test. I report both test numbers.

## Models

**14. What is the final model?**
LightGBM on 51 inputs: 18 hand-made video/audio features, 1 text score and 32 PCA components of CLIP image
embeddings. 336 trees, 15 leaves, at least 50 videos per leaf.

**15. What does each input add?** (validation / test Spearman)
Hand-made only 0.381 / 0.378; + text score 0.487 / 0.508; + CLIP 0.590 / 0.609 (served); + Whisper speech
0.598 / 0.595 (not served); PyTorch fusion of everything 0.555 / 0.585; text only 0.389 / 0.428.

**16. Why does the text model's score go in as one feature instead of all text features?**
TF-IDF has 20,000 sparse columns; the video model has only 3,136 training videos. One stacked score carries
the text signal without drowning the video features.

**17. What is out-of-fold stacking?**
Each train video's text score comes from a text model trained on the other 4 folds, so it never saw that
video's label. Otherwise the scores would be too good on train and the video model would over-trust them.
Check: out-of-fold Spearman 0.374, the same as validation.

**18. Why did LightGBM beat the PyTorch fusion model?**
About 3,000 training videos is small for a neural network with 1,800 inputs; trees handle mixed tabular
features and missing values well with little tuning. The network early-stopped at epoch 3.

**19. Why PCA on CLIP before LightGBM?**
512 numbers per embedding would let the trees find chance patterns with 3,136 videos. 32 components (fitted
on train) keep the main directions and make the model smaller and steadier.

**20. How did you tune hyperparameters without overfitting validation?**
A small grid (2 x 2 for LightGBM, 3 settings for the network), chosen on validation; test only once at the
end. Features moved the score far more than tuning: the best of 9 settings added only 0.006.

**21. What was the most important lesson about features?**
Ask of every feature: "can the app compute this from an upload, in the same way?" The link-domain flag was
a top-5 feature but describes hosting, not the video; removing it cost 0.014 Spearman.

## Uncertainty and explanations

**22. How do you produce the 80% range?**
Two LightGBM quantile models (10% and 90%). On their own they covered only 75% of validation videos, so I
widened them with split-conformal calibration (+0.034, measured on validation). Test coverage: 82.2%
[79.4%, 84.7%].

**23. What does "too close to call" mean, and how did you set it?**
I took all 232,893 pairs of validation videos, grouped them by predicted difference, and found where pairs are
ordered correctly at least 65% of the time: 12 points. Below that, the compare page says it can't tell.

**24. How are the reasons computed?**
TreeSHAP from LightGBM (`pred_contrib`): each feature's push on the prediction, in points. The 32 CLIP parts
are summed into one "visual content" reason, so users see 5 plain-language reasons.

**25. Can SHAP values be trusted as causes?**
No. They say what the model used, not what would change viewers' behaviour. The UI says "pushed the score",
not "caused".

## Train/serve skew and testing

**26. What is train/serve skew, and how did you look for it?**
When the app computes features differently from training. I audited every feature (DECISIONS.md), removed
hosting and encoding features, converted uploads to the training format, and wrote a parity test.

**27. What does the parity test check?**
On 10 validation videos, the app's own pipeline vs the stored training features: hand-made features within
1e-4, CLIP cosine at least 0.999, the same text score, and predictions within a mean of 0.005 (seen: 0.0047,
max 0.022, from GPU batch-size noise in CLIP).

**28. What did the parity test catch?**
Three things: the test fed cleaned text (one hashtag lost: hashtags are counted before whitespace is
stripped); Whisper giving different transcripts (random fallback on about 38% of videos); and small CLIP
differences between a batch of 32 videos and a batch of 1.

**29. What does the robustness test check?**
20 validation videos re-exported like a phone (1080 px, H.264 High, 48 kHz audio). The app converts them
back and scores them: Spearman 0.991 with the originals' predictions, mean difference 0.015 (limits 0.9 and
0.05). Cut detection moved most (0.15 SD).

**30. Why did you drop Whisper?**
It added +0.008 validation Spearman, below my 0.01 margin; its transcripts couldn't be reproduced (random
fallback); and the Mac-only Whisper library can't run on a Linux server, which would have meant "no speech"
for every upload in production.

## Engineering

**31. Walk me through one upload.**
The browser posts the file to FastAPI, which checks type, size (100 MB) and length (5-90 s), applies the
per-IP rate limit, saves the file and creates a job row in Postgres, then queues a Celery task in Redis. The
worker converts the video to the training format, computes features, runs the model and tips, writes the
result, and deletes the file. The browser polls the job.

**32. Why a queue and a separate worker?**
An analysis takes 15-25 s and about 1.5 GB of memory. In the request it would block other users and time
out; the worker keeps the models loaded once and runs one video at a time (concurrency 1).

**33. How do you protect the service?**
Checks on type, size and length; a per-IP rate limit (10 analyses an hour, a compare counts 2); a CORS
allow-list; uploads deleted after each job plus a cleanup of anything older than an hour; models only in the
worker; and an honest error message without internal details.

**34. How do you stop the LLM from inventing things?**
It sees only the analysis JSON; every number in its tips must appear in that JSON, and tips with field names
or JSON syntax are rejected. Otherwise rule-based tips are used.

**35. What was the hardest bug?**
A silent crash (exit 139) when training LightGBM: on macOS, FAISS and LightGBM each load their own OpenMP
library. `faulthandler` showed the crash inside LightGBM. Later PyTorch + LightGBM hung forever with 0% CPU
for the same reason. Fix: never load them in one process (child processes, NumPy search in the app).

**36. Another debugging story?**
The robustness test "hung": ffmpeg sat at 100% CPU on a 5-second clip. I split the command into parts until
only one combination failed: ffmpeg 9.1's built-in AAC encoder at 48 kHz/192k looped forever on some files.
Switching to the Mac's AudioToolbox encoder made each export take about 1 second.

**37. How is it deployed?**
Docker Compose: Postgres, Redis, API, worker, website; Caddy in front for HTTPS. The models are mounted from
a folder, not baked into images. The plan: the backend on an EC2 instance, the website on Vercel.

**38. What does CI do?**
On every push: ruff lint and format checks, the fast pytest suite (slow tests need data and models), and the
website's lint, typecheck and production build. The production build refuses placeholder numbers.

**39. What would you do with more time?**
Split by creator to measure generalisation properly; re-run Whisper deterministically (fixed seed) on all
videos and add a Linux Whisper to test speech fairly; collect more silent and non-Snapchat videos; and keep
rate limits in Redis if the API runs more than one process.

**40. What are you most proud of?**
That the numbers are honest: chosen on validation, tested on held-out videos with intervals, with parity and
robustness tests, and with the limits written next to the results, including the ones that make the
project look less impressive.
