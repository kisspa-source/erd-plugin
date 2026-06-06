# CLAUDE.md — DBM (DB Modeler for IntelliJ)

이 파일은 Claude Code가 매 세션 자동으로 읽는 **행동 계약서**다. 간결하게 유지한다(가급적 80줄 내외).
상세 설계는 `docs/DESIGN.md`에 있으며, 작업과 관련된 부분만 그때그때 읽는다.

## 프로젝트 한 줄 정의
IntelliJ(Community/Ultimate 공통)용 **ER 모델링 플러그인**. eXERD의 장점(논리·물리 통합, 리버스/포워드, 용어사전)을 재현하되,
모델을 **텍스트(`*.dbm.json`)** 로 저장(Git 친화)하고, **MyBatis/Spring Classic 코드 생성**으로 차별화한다. 1차 대상 DBMS는 PostgreSQL.

## 절대 원칙 (위반 금지)
- **플러그인 본체 = Kotlin + IntelliJ Platform SDK.** Spring/MyBatis 아님. (혼동 주의)
- **플러그인이 생성하는 코드 = 사용자 표준**(Java 17 / Spring 6.2 Classic / MyBatis / jakarta …). → 반드시 `docs/CONVENTIONS.md` 준수.
- DB 접근은 **순수 JDBC** (Ultimate 전용 `com.intellij.database`/내부 API 금지). Community에서도 동작해야 한다.
- 캔버스 렌더링은 **JCEF**(yFiles/`com.intellij.diagram` 금지). 웹 자산은 **번들**(CDN/외부 의존 금지).
- 모델 정본은 **텍스트 `*.dbm.json`**. 바이너리 직렬화 금지.
- 사용자 노출 텍스트(에러·검증·UI)는 **한국어**.
- 산출 코드는 **AI 보조 결과물**이다. 커밋 전 항상 빌드·테스트로 검증한다.

## 코딩 규칙(필수 준수)
@docs/CONVENTIONS.md

## 빌드 · 실행 · 역할 분담
@docs/BUILD_AND_RUN.md

요약: **Claude Code = 코드 작성 + `./gradlew build` + 단위 테스트**, **사람 = `./gradlew runIde`로 띄운 IDE에서 캔버스·동작을 육안·클릭 검증.**
Claude Code는 렌더된 캔버스를 보거나 클릭할 수 없으므로, 시각/상호작용 검증은 반드시 사람이 한다.

## 상세 설계 (작업 시 해당 부분만 읽을 것 — 통째로 로드하지 말 것)
- 전체 설계·아키텍처·데이터 모델·컴포넌트: `docs/DESIGN.md`
- `*.dbm.json` 스키마: `docs/DESIGN.md` §6
- 컴포넌트별 상세(에디터/브리지/리버스/포워드/코드생성/용어사전): `docs/DESIGN.md` §7
- plugin.xml 확장 포인트: `docs/DESIGN.md` §8
- **eXERD(.exerd) 임포트(M4.5)**: `docs/DESIGN.md` §11 — 알고리즘 **정본은 `tools/exerd_to_dbm.py`**(실파일로 검증 완료). Kotlin으로 1:1 포팅.
- 마일스톤·완료 기준·진행 현황: `docs/PROGRESS.md`

## 작업 순서
`docs/PROGRESS.md`의 마일스톤(M0 → M8)을 순서대로 진행한다. 각 마일스톤은 **독립 실행 가능한 빌드**를 산출하고,
완료 시 `docs/PROGRESS.md`의 체크박스와 메모를 갱신한다. eXERD 임포트(M4.5)는 의존성이 적어 M1 직후 선행 착수해도 된다.

## 환경 주의
- 개발은 **이 PC의 로컬 환경**에서 한다(JDK 17/JBR + Gradle + IntelliJ 필요).
- 플러그인은 `./gradlew runIde` 없이는 실제 검증이 안 된다. 매 마일스톤마다 `runIde`로 확인한다.
- 패키지 ID는 현재 `com.example.dbm` placeholder다. 실제 배포 전 조직 도메인(예: `com.emro.dbm`)으로 교체한다.
