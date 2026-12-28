import joblib
import numpy as np
import pytest
from scipy.sparse import issparse
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from src.ml.text_features import make_features, normalize_message


def test_unicode_and_invalid_input():
    assert normalize_message("  CAFÉ！ ") == "café！"
    assert normalize_message("   ") == ""
    with pytest.raises(TypeError):
        normalize_message(42)
    with pytest.raises(ValueError):
        make_features("unknown")


@pytest.mark.parametrize("kind", ["word", "char", "combined"])
def test_features_stay_sparse_and_transform_unseen_without_fitting(kind):
    features = make_features(kind)
    fitted = features.fit_transform(["meeting today!", "meeting today!", "winner prize!", "winner prize!"])
    parts = features.transformer_list if kind == "combined" else [(kind, features)]
    before = [dict(vec.vocabulary_) for _, vec in parts]
    after = features.transform(["zzzzzz", "", "another unseen"])
    assert issparse(fitted) and issparse(after)
    assert after.shape == (3, fitted.shape[1])
    assert after[0].nnz == after[1].nnz == 0
    assert [vec.vocabulary_ for _, vec in parts] == before
    assert all("zzz" not in vocab and "zzzzzz" not in vocab for vocab in before)


def test_model_save_load_consistency(tmp_path):
    texts = ["meeting today!"] * 2 + ["winner prize!"] * 2
    labels = ["ham"] * 2 + ["spam"] * 2
    pipeline = Pipeline([("features", make_features("combined")),
                         ("classifier", LogisticRegression(random_state=42))])
    pipeline.fit(texts, labels)
    path = tmp_path / "local.joblib"
    joblib.dump(pipeline, path)
    restored = joblib.load(path)
    np.testing.assert_array_equal(restored.predict(texts), pipeline.predict(texts))
    np.testing.assert_allclose(restored.decision_function(texts), pipeline.decision_function(texts))
