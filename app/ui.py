from __future__ import annotations

import io

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from app.normalizer.column_mapper import load_mapping, recommend_mappings, save_mapping
from app.normalizer.engine import normalize_dataframe, suggest_rule_snippet
from app.normalizer.rules_loader import RulesLoader
from app.storage.db import DB

st.set_page_config(page_title="규칙 기반 표준화 앱", layout="wide")
st.title("규칙 기반 데이터 표준화 앱")

db = DB("app_data.sqlite")

SESSION_DEFAULTS = {
    "repo_url": "",
    "clone_path": "rules_repo",
    "rulebook": {},
    "aliases": {},
    "mapping_results": {},
    "final_mapping": {},
    "normalized_df": None,
    "queue_items": [],
    "audit_logs": [],
    "last_run_id": None,
}
for key, value in SESSION_DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = value


def clipboard_button(label: str, text: str, key: str):
    escaped = text.replace("`", "\\`").replace("\\", "\\\\")
    components.html(
        f"""
        <button id='{key}' style='padding:6px 10px;'>{label}</button>
        <script>
            const btn = document.getElementById('{key}');
            btn.onclick = async () => {{
                try {{
                    await navigator.clipboard.writeText(`{escaped}`);
                    btn.innerText = '복사 완료';
                }} catch (e) {{
                    btn.innerText = '복사 실패';
                }}
            }};
        </script>
        """,
        height=45,
    )


tab_rule, tab_norm, tab_queue, tab_history = st.tabs(["A) 룰 관리", "B) 파일 표준화", "C) 확인 큐", "D) 실행 이력"])

with tab_rule:
    st.subheader("룰 관리 (GitHub clone/pull)")
    st.session_state.repo_url = st.text_input("GitHub Repo URL", value=st.session_state.repo_url)
    st.session_state.clone_path = st.text_input("로컬 clone 경로", value=st.session_state.clone_path)
    loader = RulesLoader(st.session_state.repo_url, st.session_state.clone_path)

    if st.button("룰 동기화"):
        ok, msg = loader.sync()
        st.success(msg) if ok else st.error(msg)

    if st.button("로컬 룰 로드"):
        try:
            st.session_state.rulebook = loader.load_rulebook()
            st.session_state.aliases = loader.load_aliases()
            st.success("룰 로드 완료")
        except Exception as exc:
            st.error(str(exc))

    version = st.session_state.rulebook.get("version", "N/A") if st.session_state.rulebook else "N/A"
    st.write(f"현재 룰 version: **{version}**")

with tab_norm:
    st.subheader("파일 표준화")
    uploaded = st.file_uploader("CSV/XLSX 업로드", type=["csv", "xlsx"])
    df = None

    if uploaded:
        if uploaded.name.endswith(".csv"):
            df = pd.read_csv(uploaded)
        else:
            xls = pd.ExcelFile(uploaded)
            sheet = st.selectbox("시트 선택", xls.sheet_names)
            uploaded.seek(0)
            df = pd.read_excel(uploaded, sheet_name=sheet)
        st.dataframe(df.head())

    if df is not None and st.session_state.rulebook:
        std_fields = [f["field"] for f in st.session_state.rulebook.get("fields", [])]
        c1, c2 = st.columns(2)

        with c1:
            if st.button("컬럼 자동 매핑 실행"):
                st.session_state.mapping_results = recommend_mappings(list(df.columns), std_fields, alias_overrides=st.session_state.aliases)
                st.session_state.final_mapping = {
                    v["selected"]: k
                    for k, v in st.session_state.mapping_results.items()
                    if v["selected"] != "미확정"
                }

        with c2:
            map_file = st.text_input("매핑 JSON 경로", value="saved_mapping.json")
            if st.button("매핑 저장"):
                save_mapping(st.session_state.final_mapping, map_file)
                st.success(f"저장됨: {map_file}")
            if st.button("매핑 불러오기"):
                st.session_state.final_mapping = load_mapping(map_file)
                st.success("매핑 로드 완료")

        if st.session_state.mapping_results:
            st.markdown("#### 추천 결과")
            table_rows = []
            for col, info in st.session_state.mapping_results.items():
                top = info["top"]
                table_rows.append(
                    {
                        "입력컬럼": col,
                        "Top1": f"{top[0].field} ({top[0].score})" if len(top) > 0 else "",
                        "Top2": f"{top[1].field} ({top[1].score})" if len(top) > 1 else "",
                        "Top3": f"{top[2].field} ({top[2].score})" if len(top) > 2 else "",
                        "기본선택": info["selected"],
                    }
                )
            st.dataframe(pd.DataFrame(table_rows), use_container_width=True)

            for col, info in st.session_state.mapping_results.items():
                options = ["미확정"] + std_fields
                default = info["selected"] if info["selected"] in options else "미확정"
                selected = st.selectbox(f"입력 컬럼 `{col}` 최종 필드", options=options, index=options.index(default), key=f"map_{col}")
                if selected == "미확정":
                    continue
                st.session_state.final_mapping[selected] = col

        if st.button("표준화 실행"):
            if not st.session_state.final_mapping:
                st.warning("최종 매핑을 먼저 확정해주세요")
            else:
                ndf, queue, audits = normalize_dataframe(df, st.session_state.final_mapping, st.session_state.rulebook)
                st.session_state.normalized_df = ndf
                st.session_state.queue_items = [q.__dict__ for q in queue]
                st.session_state.audit_logs = audits
                run_id = db.insert_run(st.session_state.rulebook.get("version", "unknown"), uploaded.name, len(df), len(queue))
                db.insert_queue_items(run_id, st.session_state.queue_items)
                db.insert_audit_logs(run_id, st.session_state.audit_logs)
                st.session_state.last_run_id = run_id
                st.success(f"실행 완료 run_id={run_id}")

    if st.session_state.normalized_df is not None:
        st.dataframe(st.session_state.normalized_df.head(20))
        csv_data = st.session_state.normalized_df.to_csv(index=False).encode("utf-8-sig")
        st.download_button("결과 CSV 저장", data=csv_data, file_name="normalized_output.csv")

        output = io.BytesIO()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            st.session_state.normalized_df.to_excel(writer, index=False, sheet_name="normalized")
        st.download_button("결과 XLSX 저장", data=output.getvalue(), file_name="normalized_output.xlsx")

with tab_queue:
    st.subheader("확인 큐")
    status = st.selectbox("상태", ["ALL", "OPEN", "RESOLVED"])
    reason = st.selectbox("사유", ["ALL", "NO_MATCH", "AMBIGUOUS", "VALIDATION_FAIL", "OUTLIER"])
    queue_rows = db.list_queue(status=status, reason=reason)
    st.write(f"총 {len(queue_rows)}건")

    for item in queue_rows[:200]:
        with st.expander(f"#{item['id']} run={item['run_id']} row={item['row_idx']} field={item['field_name']} [{item['status']}]"):
            st.write(
                {
                    "reason": item["reason"],
                    "raw": item["raw_value"],
                    "cleaned": item["cleaned_value"],
                    "candidates": item["candidates"],
                    "fail_reason": item["fail_reason"],
                    "recommended": item["recommended_value"],
                }
            )
            chosen = st.text_input(
                f"chosen_value_{item['id']}",
                value=item.get("chosen_value") or item.get("recommended_value") or "",
            )
            candidate_pick = st.selectbox(f"후보 선택_{item['id']}", options=["(없음)"] + item["candidates"], index=0)
            final = chosen if candidate_pick == "(없음)" else candidate_pick

            if st.button(f"해결 처리 #{item['id']}"):
                db.resolve_queue_item(item["id"], final)
                st.success("해결 완료")

            if st.button(f"룰 스니펫 제안 #{item['id']}"):
                snippet = suggest_rule_snippet({**item, "chosen_value": final})
                st.code(snippet, language="yaml")
                clipboard_button("스니펫 클립보드 복사", snippet, key=f"copy_{item['id']}")
                st.download_button(
                    f"스니펫 저장 #{item['id']}",
                    data=snippet.encode("utf-8"),
                    file_name=f"rule_suggestion_{item['id']}.yaml",
                )

with tab_history:
    st.subheader("실행 이력")
    runs = db.list_runs()
    if runs:
        hist_df = pd.DataFrame(runs, columns=["id", "created_at", "rule_version", "file_name", "total_rows", "queue_count"])
        st.metric("총 실행 수", len(hist_df))
        st.metric("누적 큐 건수", int(hist_df["queue_count"].sum()))
        st.dataframe(hist_df)
        run_ids = hist_df["id"].tolist()
        selected_run = st.selectbox("audit 샘플 run 선택", run_ids)
        audit_rows = db.sample_audit(int(selected_run), limit=30)
        if audit_rows:
            st.dataframe(
                pd.DataFrame(
                    audit_rows,
                    columns=["row_idx", "field_name", "rule_id", "raw_value", "cleaned_value", "out", "score"],
                )
            )
    else:
        st.info("아직 실행 이력이 없습니다.")
