"""The website shows a COPY of MODEL_CARD.md (it builds from web/ only). This fails if the copy is stale."""

from virallens.serving.web_data import MODEL_CARD, MODEL_CARD_COPY


def test_model_card_copy_matches():
    assert MODEL_CARD_COPY.exists(), "run: uv run python -m virallens.serving.web_data --model-card"
    assert MODEL_CARD_COPY.read_text() == MODEL_CARD.read_text(), (
        "web/src/data/model-card.md is out of date; run: uv run python -m virallens.serving.web_data --model-card"
    )
