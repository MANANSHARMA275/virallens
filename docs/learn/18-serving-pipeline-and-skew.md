# 18. The serving pipeline, and training–serving skew

`serving/pipeline.py` has one main function: `analyze_video(path, title, description)`. It turns an
uploaded file into the result the app shows.

```
video file ─┬─ video_features + audio_features (cuts, motion, loudness, silence ...)   ← features/video.py, audio.py
            ├─ 8 frames → CLIP → clip_all                                              ← features/embeddings.py
            └─ title, description → ingest.clean → tabular.build + MiniLM               ← data/ingest.py, features/*
                       ↓
            the PCAs fitted in training (512/384 numbers → 32)                          ← features/pca.py
                       ↓
            LightGBM: point prediction + 10th/90th percentile models (+ conformal widening)
                       ↓
            percentile, 80% range, top 5 SHAP reasons in words, 5 look-alike videos as stats
```

## Training–serving skew (the bug this design prevents)

**Skew** = the model sees features computed one way in training and a slightly different way in the app.
The model has never seen the "app version" of the features, so its predictions quietly get worse, and
nothing crashes to warn you. Classic causes: re-writing feature code for the app, a different library
version, a different default (e.g. missing values as 0 vs NaN), or text cleaned differently.

How we avoid it:
1. **One implementation.** The app imports the exact functions training used. Nothing is re-written.
2. **The same text path.** SnapUGC replaced every `#` with a space. The app does the same to the user's
   text before cleaning it with `ingest.clean`, so the hashtag counter sees the same pattern.
3. **The same fitted objects.** The PCAs are fitted once (train rows only) and saved in the bundle.
4. **Only features an upload can have.** The training data has a link-domain flag (which Snapchat CDN
   served the file). An upload has no link, so the app could never compute it. The video models are
   trained without it. Using it would have been skew by design.
5. **A test that proves it** (`tests/test_serving_skew.py`): take a known video, run the app's
   pipeline, and compare every feature with the stored training features: hand-made features equal,
   text features equal, CLIP vectors with cosine > 0.999, and the final model input row within 0.002.

## The pieces of the answer

- **Hook percentile**: ECR is already a percentile (it was rank-normalised), so the predicted ECR × 100
  reads as "better than about X% of videos in our dataset".
- **80% range**: two extra LightGBM models predict the 10th and 90th percentile. On the validation set we
  measure how often the truth falls outside, and widen every range by the amount needed to reach 80%
  (**conformal calibration**). The guarantee comes from the data, not from trusting the model.
- **Reasons**: LightGBM's built-in TreeSHAP splits the prediction into one push per feature. The 32 PCA
  parts of one embedding are summed into one reason ("what the video looks like overall"), because
  "CLIP component 7" means nothing to a person.
- **Look-alikes**: a FAISS search over the CLIP vectors of the 4,500 videos. Only their stats are returned
  (hook decile, length, cuts in the first 3 s, sound): never a frame, title, link or Id.

## Questions you should be able to answer

1. Give two ways training–serving skew can happen without any error message.
2. Why can't the app use the link-domain feature, even though it helped the text model?
3. What does conformal calibration change about the 80% range, and what data does it use?
