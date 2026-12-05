# SHAP summary: lgbm_tabular+tfidf+minilm|lr=0.02

> **Superseded (5 Dec):** this model used `is_bolt_domain`, removed in the train/serve skew audit. The
> retrained text model is in `results/text_model.json`; the reasons shown in the app come from the Phase E model.

Mean |SHAP| on 3,000 validation videos: the average size of a feature's push on the predicted ECR (up or down).

![SHAP summary](shap_summary.png)

## By feature group

| Group | Sum of mean abs SHAP |
| --- | --- |
| MiniLM text embedding (all 384) | 0.3741 |
| TF-IDF words (all) | 0.0450 |
| title_word_count | 0.0150 |
| is_bolt_domain | 0.0106 |
| description_length | 0.0043 |
| title_length | 0.0042 |
| has_description | 0.0011 |
| hashtag_count | 0.0004 |
| has_title | 0.0003 |

## Top 20 single features

| Feature | Mean abs SHAP |
| --- | --- |
| txt_319 | 0.0177 |
| title_word_count | 0.0150 |
| is_bolt_domain | 0.0106 |
| txt_37 | 0.0094 |
| txt_158 | 0.0080 |
| txt_69 | 0.0075 |
| txt_200 | 0.0068 |
| txt_224 | 0.0051 |
| txt_92 | 0.0046 |
| description_length | 0.0043 |
| title_length | 0.0042 |
| txt_127 | 0.0041 |
| txt_209 | 0.0040 |
| txt_20 | 0.0039 |
| txt_299 | 0.0039 |
| txt_104 | 0.0038 |
| txt_202 | 0.0038 |
| txt_330 | 0.0034 |
| txt_7 | 0.0033 |
| txt_191 | 0.0032 |
