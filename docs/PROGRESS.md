# PROGRESS.md — 마일스톤 진행 현황

> 세션 간 진척을 잇는 살아있는 문서. **각 마일스톤 완료 시 Claude Code가 체크박스와 메모를 갱신**한다.
> 각 마일스톤은 독립 실행 가능한 빌드를 산출한다. 상세 설계는 `docs/DESIGN.md` 참조.

## 현재 상태
- **진행 단계: M0 대기 (미착수)**
- 최근 업데이트: (Claude Code가 갱신)
- 다음 할 일: M0 스캐폴딩

---

## 마일스톤 체크리스트

- [ ] **M0 — 스캐폴딩**
  - 산출: `build.gradle.kts`, `plugin.xml`, 빈 `DbmFileType`/`DbmFileEditor`.
  - 완료 기준: `*.dbm.json` 파일을 열면 (빈) 전용 에디터가 뜬다. `./gradlew runIde` 정상.
  - 메모:

- [ ] **M1 — 모델·영속화·브리지**
  - 산출: `DbmModel`·`ModelStore`(직렬화), JCEF 캔버스 부트스트랩, Kotlin↔JS 브리지 양방향.
  - 완료 기준: 모델 로드→캔버스 표시, 캔버스 편집→`*.dbm.json` 저장 왕복. 직렬화 왕복 단위테스트 통과.
  - 메모:

- [ ] **M2 — 웹 에디터 기본**
  - 산출: 테이블/컬럼/관계 CRUD, 수동 배치, 논리/물리 토글.
  - 완료 기준: 빈 모델에서 테이블·FK를 그려 저장·재로드.
  - 메모:

- [ ] **M3 — 리버스(PostgreSQL)**
  - 산출: `MetadataReader`·`ReverseEngineerService`, `CredentialService`(PasswordSafe), 스키마 선택 UI.
  - 완료 기준: 운영/임시 PG 접속 → 모델 자동 생성. 자격증명은 PasswordSafe에만.
  - 메모:

- [ ] **M4 — 포워드(DDL)**
  - 산출: `PostgreSqlDialect` DDL 생성(CREATE→ALTER FK→INDEX→COMMENT).
  - 완료 기준: 모델 → 유효한 PostgreSQL DDL, 임시 PG에 적용 성공.
  - 메모:

- [ ] **M4.5 — eXERD(.exerd) 임포트**  *(M1 직후 선행 착수 가능)*
  - 산출: `service/importer/*` 일체 + `ImportExerdAction`. 알고리즘 정본은 `tools/exerd_to_dbm.py`.
  - 완료 기준: `.exerd` → `*.dbm.json`. 첨부 CMS 파일에서 **18테이블·306컬럼·15FK** 복원(단위테스트). 도메인 타입 상속·`xsi:type` 분기·raw DEFLATE 처리 확인.
  - 참조: `docs/DESIGN.md` §11.
  - 메모:

- [ ] **M5 — 코드 생성기**
  - 산출: VO / Mapper XML / Mapper IF / Spring Service 생성 (§7.7, `CONVENTIONS.md` B절 준수).
  - 완료 기준: 테이블 선택 → 4종 산출물 생성. `#{}` 전용, 민감 컬럼 로그/`toString` 제외 확인.
  - 메모:

- [ ] **M6 — 용어사전·검증**
  - 산출: `GlossaryService` + `GlossaryComplianceInspection` + Quick Fix.
  - 완료 기준: 표준 위반 물리명 경고·자동수정 동작.
  - 메모:

- [ ] **M7 — 자동배치·애니메이션**
  - 산출: elkjs 레이아웃 + 캔버스 트랜지션.
  - 완료 기준: "자동 배치" 1클릭, Undo/Redo 시 변경 강조.
  - 메모:

- [ ] **M8 — 대규모 최적화·폴리싱**
  - 산출: 업무영역별 다이어그램 분할, 증분 저장, 렌더 성능.
  - 완료 기준: 300+ 테이블 모델에서 사용성 확보.
  - 메모:

- [ ] **(연기) 협업 저장소(eXERD SAM 동등)** — 별도 백엔드 프로젝트. 본 플러그인 범위 밖.

---

## 검증 기록 (선택)
| 마일스톤 | 빌드/테스트 | runIde 육안 확인 | 일자 | 비고 |
|---|---|---|---|---|
|  |  |  |  |  |
