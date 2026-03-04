from app.normalizer.column_mapper import recommend_mappings


def test_column_mapper_recommends_birth_date():
    cols = ["생년월일", "휴대폰번호", "금액(원)"]
    std = ["birth_date", "phone_e164", "amount_krw"]
    rec = recommend_mappings(cols, std)
    assert rec["생년월일"]["top"][0].field == "birth_date"
    assert rec["금액(원)"]["top"][0].field == "amount_krw"
