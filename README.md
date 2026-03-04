# 규칙 기반 데이터 표준화 Streamlit 앱

로컬에서 실행 가능한 규칙 기반 정규화 엔진 + 확인 큐 관리 도구입니다.

## 주요 기능
- CSV/XLSX 입력 + XLSX 시트 선택
- `rules/rulebook.yaml` 기반 필드별 `match -> transform -> validate`
- 결과 confidence 계산 + audit log 저장
- NO_MATCH / AMBIGUOUS / VALIDATION_FAIL / OUTLIER 확인 큐
- SQLite에 실행 이력, 큐, audit 저장
- GitHub 룰 레포 clone/pull 동기화 (실패 시 기존 로컬 룰 유지)
- 컬럼 자동 매핑 추천(Top3 + 점수 + 임계치 미달 미확정)
- 확인 큐 해결 항목에서 룰 스니펫 제안/복사/로컬 yaml 저장

## 프로젝트 구조
```text
app/
  ui.py
  normalizer/
    engine.py
    rules_loader.py
    transforms.py
    validators.py
    scoring.py
    column_mapper.py
  storage/
    db.py
    models.py
rules_repo/
  rules/
    rulebook.yaml
    column_aliases.yaml
tests/
  test_column_mapper.py
  test_engine_basic.py
  test_queue_flow.py
  test_rules_reload_fallback.py
requirements.txt
README.md
```

## 빠른 실행
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app/ui.py
```

## 앱 사용 방법
1. **A) 룰 관리** 탭에서 GitHub repo URL, clone 경로 입력
2. **룰 동기화** 클릭 (없으면 clone, 있으면 pull)
3. **로컬 룰 로드** 클릭 후 version 확인
4. **B) 파일 표준화** 탭에서 CSV/XLSX 업로드
5. **컬럼 자동 매핑 실행** 후 드롭다운으로 최종 매핑 확정
6. **표준화 실행** 후 결과 미리보기/CSV/XLSX 다운로드
7. **C) 확인 큐**에서 OPEN 건 필터링, 해결값 입력 후 처리
8. 해결 항목에 대해 **룰 스니펫 제안**으로 YAML 초안 저장
9. **D) 실행 이력**에서 run 목록/통계/audit 샘플 확인

## 예제 CSV
아래 내용을 `sample_input.csv`로 저장해서 테스트하세요.

```csv
생년월일,휴대폰,금액
19900102,010-1234-5678,"12,000원"
1999/12/30,0111234567,54K
abcd,010999,99999999999
```

## 테스트 실행
```bash
pytest -q
```

## 룰 파일 위치
- 룰북: `<repo>/rules/rulebook.yaml`
- 컬럼 alias 확장: `<repo>/rules/column_aliases.yaml`

## 제약 반영 사항
- 외부 API 미사용
- ML 미사용 (사전 + 문자열 유사도 휴리스틱)
- 시간대 `Asia/Seoul` 사용 (SQLite 기록 시)
