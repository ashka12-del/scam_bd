from hashlib import sha256
import json
from pathlib import Path
import socket

import numpy as np
import pandas as pd
import pytest
import requests

from src.analysis.url_intelligence import analyze_url
from src.ml import train_url, url_inference
from src.ml.evaluate_url import evaluate_models, flip_scheme, load_fitted_forests, scheme_flip_audit
from src.ml.message_inference import PROJECT_ROOT, ModelUnavailable
from src.ml.url_features import (
    BASE_FEATURES, MAX_URL_CHARS, SCHEME_FEATURES, InvalidURL, feature_schema, feature_vector, parse_url,
)


@pytest.mark.parametrize(("url", "registered", "subdomains", "ip"), [
    ("https://login.deep.example.com.bd/a", "example.com.bd", 2, None),
    ("example.org:8080/a", "example.org", 0, None),
    ("//a.b.example.invalid/a", "a.b.example.invalid", 0, None),
    ("http://192.0.2.17:443/", "192.0.2.17", 0, 4),
    ("http://[2001:db8::1]:80/", "2001:db8::1", 0, 6),
    ("https://bücher.example.com/", "example.com", 1, None),
    ("https://xn--bcher-kva.example.com/", "example.com", 1, None),
])
def test_passive_domain_and_ip_parsing(url, registered, subdomains, ip):
    parts = parse_url(url)
    assert (parts.registered_domain, parts.subdomain_count, parts.ip_version) == (registered, subdomains, ip)


@pytest.mark.parametrize(("value", "reason"), [
    (None, "expected_url_string"), (" ", "empty_url"),
    ("ftp://example.com/", "unsupported_or_malformed_scheme"),
    ("https:/example.org/", "unsupported_or_malformed_scheme"),
    ("https:///verify", "missing_hostname"),
    ("http://[2001:db8::1", "malformed_authority_or_port"),
    ("http://[2001:db8::1]oops/", "malformed_authority_or_port"),
    ("https://example.com:99999/", "malformed_authority_or_port"),
    ("https://example.com:/", "malformed_authority_or_port"),
    ("https://365.0.0.1/", "invalid_ip_address"),
    ("https://example.com/a%zz", "invalid_percent_encoding"),
    ("https://exa mple.com/", "invalid_url_character"),
    ("https://example.org/" + "a" * MAX_URL_CHARS, "url_too_long"),
])
def test_parsing_errors_and_public_abstention(value, reason):
    with pytest.raises(InvalidURL, match=reason):
        parse_url(value)
    assessed = analyze_url(value)
    assert assessed["status"] == "abstained"
    assert assessed["validation"] == {
        "valid": False, "reason": reason, "maximum_scheme_free_code_points": MAX_URL_CHARS,
    }
    assert assessed["prediction"]["label"] is None


def test_features_are_ordered_and_scheme_independent():
    body = "fixture:password@A.xn--bcher-kva.example.org:8080/login/a%20b?x=1&&y=2#done"
    http, https = (parse_url(prefix + body) for prefix in ("http://", "https://"))
    assert feature_vector(http) == feature_vector(https)
    a, b = feature_vector(http, include_scheme=True), feature_vector(https, include_scheme=True)
    assert a[:-2] == b[:-2] and a[-2:] == (False, True) and b[-2:] == (True, False)
    assert tuple(feature_schema()["rf_with_scheme"]) == SCHEME_FEATURES
    assert tuple(feature_schema()["rf_no_scheme"]) == BASE_FEATURES
    features = dict(zip(BASE_FEATURES, feature_vector(http), strict=True))
    assert features["body_length"] == len(body)
    assert features["path_depth"] == 2 and features["query_parameter_count"] == 2
    assert features["keyword_hit_count"] == 2  # "password" in userinfo and "login" in path.
    assert features["percent_encoded_count"] == 1
    assert features["has_userinfo"] and features["has_explicit_port"] and features["hostname_has_punycode"]
    assert parse_url("https://bücher.example.org").hostname == "bücher.example.org"
    exact = "example.org/" + "x" * (MAX_URL_CHARS - len("example.org/"))
    assert feature_vector(parse_url("http://" + exact)) == feature_vector(parse_url("https://" + exact))


def test_lexical_analysis_does_not_use_network(monkeypatch):
    def forbidden(*_, **__):
        pytest.fail("Unexpected network activity")

    monkeypatch.setattr(socket, "getaddrinfo", forbidden)
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(requests.sessions.Session, "request", forbidden)
    result = analyze_url("https://fresh-subdomain.fixture.example.com.bd/verify")
    assert result["parsed"]["registered_domain"] == "example.com.bd"
    assert json.loads(json.dumps(result, allow_nan=False)) == result


def test_invalid_benchmark_row_retained_and_label_order():
    batch = train_url.extract_batch(["https://example.org/a", "http://[broken", "example.org/b"])
    assert batch.errors == {"malformed_authority_or_port": 1}
    assert len(batch.base) == 3 and batch.base[1, -1] == 1 and batch.scheme[1].tolist() == [0, 1]
    metrics = train_url.binary_metrics([1, 1, 0, 0], [1, 0, 1, 0], [0.1, 0.2, 0.9, 0.8])
    assert metrics["confusion_matrix"] == [[1, 1], [1, 1]]
    assert metrics["phishing_f1"] == .5
    assert metrics["average_precision"] == 1.0


def test_fit_receives_only_training_matrices(tmp_path, monkeypatch):
    (tmp_path / train_url.MODELS).mkdir(parents=True)
    seen = []

    class MockForest:
        classes_ = np.asarray([0, 1])

        def fit(self, features, labels):
            seen.append((features.shape, list(labels)))
            self.feature_importances_ = np.zeros(features.shape[1])

        def predict(self, features):
            return np.ones(len(features), dtype=int)

        def predict_proba(self, features):
            return np.tile([.2, .8], (len(features), 1))

        def get_params(self):
            return train_url.FIT_PARAMS

    monkeypatch.setattr(train_url, "RandomForestClassifier", lambda **_: MockForest())
    monkeypatch.setattr(train_url.joblib, "dump", lambda _model, path, **_: path.write_bytes(b"fixture"))
    training = train_url.extract_batch(["example.org", "http://example.com/verify", "https://example.net"])
    validation = train_url.extract_batch(["https://example.org/one", "http://example.net/two"])
    rows = train_url.fit_models(
        training, [1, 0, 1], validation, [1, 0], tmp_path,
    )
    assert seen == [((3, len(BASE_FEATURES)), [1, 0, 1]), ((3, len(SCHEME_FEATURES)), [1, 0, 1])]
    assert rows[0]["constant_label"] == 1
    assert train_url.choose_deployment(rows) is None


def test_holdout_and_counterfactuals_use_predictions_only():
    test = pd.DataFrame({"URL": ["https://example.org/one", "https://example.net/verify",
                                 "http://example.org/one", "http://example.net/verify"], "label": [1, 0, 1, 0]})
    batch = train_url.extract_batch(test.URL)

    class FrozenForest:
        classes_ = np.asarray([1, 0])

        def __init__(self, scheme_enabled):
            self.scheme_enabled = scheme_enabled

        def fit(self, *_):
            pytest.fail("Held-out evaluation attempted fitting")

        def predict(self, features):
            return features[:, -2].astype(int) if self.scheme_enabled else np.ones(len(features), dtype=int)

        def predict_proba(self, features):
            legitimate = self.predict(features)
            return np.column_stack((legitimate, 1 - legitimate))

    forests = {"rf_no_scheme": FrozenForest(False), "rf_with_scheme": FrozenForest(True)}
    full, subset, predictions = evaluate_models(test, batch, 1, forests)
    result = scheme_flip_audit(test, batch, predictions, 1, forests)
    assert len(full) == 4 and subset["rf_with_scheme"]["per_class"]["phishing"]["support"] == 1
    assert result["no_scheme_invariant"]
    assert result["results"]["rf_with_scheme"]["prediction_flip_rate"] == 1.0
    assert flip_scheme("https://example.org/a?x=2") == "http://example.org/a?x=2"


def test_eval_rejects_tampered_artifact_before_joblib(tmp_path, monkeypatch):
    artifact = tmp_path / train_url.MODELS / "rf_no_scheme.joblib"
    artifact.parent.mkdir(parents=True)
    artifact.write_bytes(b"invalid fixture")
    monkeypatch.setattr(url_inference.joblib, "load", lambda *_: pytest.fail("Deserialized unverified bytes"))
    with pytest.raises(ValueError, match="SHA-256"):
        load_fitted_forests(tmp_path, {"models": {"rf_no_scheme": {
            "artifact": artifact.relative_to(tmp_path).as_posix(), "artifact_sha256": "0" * 64,
        }}})


def _fake_deployment(root: Path, monkeypatch) -> Path:
    for relative in (url_inference.MODEL_FILE, url_inference.LOCK_FILE, url_inference.MANIFEST):
        (root / relative).parent.mkdir(parents=True, exist_ok=True)
    fake = root / url_inference.MODEL_FILE
    fake.write_bytes(b"trusted placeholder bytes")
    manifest = (PROJECT_ROOT / url_inference.MANIFEST).read_bytes()
    (root / url_inference.MANIFEST).write_bytes(manifest)
    lock = {
        "selected_deployment": "rf_no_scheme", "feature_schema_sha256": train_url.schema_sha256(),
        "dataset_manifest_sha256": sha256(manifest).hexdigest(), "feature_code_sha256": {},
        "versions": train_url.installed_versions(),
        "models": {"rf_no_scheme": {"artifact": url_inference.MODEL_FILE.as_posix(),
                                    "artifact_sha256": sha256(fake.read_bytes()).hexdigest()}},
    }
    data = json.dumps(lock).encode()
    (root / url_inference.LOCK_FILE).write_bytes(data)
    monkeypatch.setattr(url_inference, "APPROVED_LOCK_SHA256", sha256(data).hexdigest())
    url_inference.load_url_model.cache_clear()
    return fake


def test_inference_reuses_verified_bytes_and_maps_original_labels(tmp_path, monkeypatch):
    fake = _fake_deployment(tmp_path, monkeypatch)
    calls = []

    class FakeForest:
        classes_ = [1, 0]
        n_features_in_ = len(BASE_FEATURES)

        def predict(self, features):
            assert features.shape == (1, len(BASE_FEATURES))
            return [0]

        def predict_proba(self, _features):
            return [[.25, .75]]

    def load(handle):
        calls.append(handle.read())
        return FakeForest()

    monkeypatch.setattr(url_inference.joblib, "load", load)
    for scheme in ("http", "https"):
        result = analyze_url(f"{scheme}://fixture:secret@example.com/verify", model_root=tmp_path)
        assert result["prediction"]["scores"] == {"1": .25, "0": .75}
        assert result["prediction"]["label_name"] == "phishing"
        assert result["prediction"]["label"] == 0
        assert {row["kind"] for row in result["observations"]} == {"authority_has_userinfo", "keyword_substrings"}
        assert all("secret" not in str(row) for row in result["observations"])
    assert calls == [fake.read_bytes()]
    url_inference.load_url_model.cache_clear()


@pytest.mark.parametrize(("issue", "reason"), [
    ("missing", "url_model_artifact_or_dependency_unavailable"),
    ("tampered", "url_model_artifact_integrity_failed"),
])
def test_inference_artifact_failure_has_no_prediction(tmp_path, monkeypatch, issue, reason):
    artifact = _fake_deployment(tmp_path, monkeypatch)
    if issue == "missing":
        artifact.unlink()
    else:
        artifact.write_bytes(b"modified")
    monkeypatch.setattr(url_inference.joblib, "load", lambda *_: pytest.fail("Unexpected deserialize"))
    result = analyze_url("http://192.0.2.1/verify", model_root=tmp_path)
    assert result["prediction"]["reason"] == reason
    assert result["prediction"]["label"] is None
    assert result["validation"]["valid"]


def test_real_lock_preserves_deployment_abstention(monkeypatch):
    monkeypatch.setattr(url_inference.joblib, "load", lambda *_: pytest.fail("The rejected forest was loaded"))
    result = analyze_url("https://example.org/login")
    assert result["prediction"]["reason"] == "url_deployment_abstained"
    assert result["prediction"]["scores"] is None
    with pytest.raises(ModelUnavailable, match="deployment_abstained"):
        url_inference.load_url_model()
