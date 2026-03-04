import pytest
pd = pytest.importorskip("pandas")
yaml = pytest.importorskip("yaml")

from app.normalizer.engine import normalize_dataframe


def test_engine_basic_normalization():
    rulebook = yaml.safe_load(open("rules_repo/rules/rulebook.yaml", encoding="utf-8"))
    df = pd.DataFrame(
        {
            "생년월일": ["19900102"],
            "휴대폰": ["010-1234-5678"],
            "금액": ["12,000원"],
        }
    )
    mapping = {"birth_date": "생년월일", "phone_e164": "휴대폰", "amount_krw": "금액"}
    out, queue, audits = normalize_dataframe(df, mapping, rulebook)
    assert out.loc[0, "birth_date"] == "1990-01-02"
    assert out.loc[0, "phone_e164"].startswith("+82")
    assert out.loc[0, "amount_krw"] == "12000"
    assert len(audits) > 0
    assert isinstance(queue, list)