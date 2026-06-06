# CONVENTIONS.md — 코딩 규칙 (필수 준수)

> 이 문서는 `CLAUDE.md`에서 `@import`되어 **매 세션 항상 로드**된다. 작고 명확하게 유지한다.
> 규칙은 두 층으로 나뉜다: **(A) 플러그인 본체** 와 **(B) 플러그인이 생성하는 코드**. 둘을 혼동하지 말 것.

---

## A. 플러그인 본체 컨벤션 (이 레포에서 우리가 작성하는 코드)

플러그인 본체는 **Kotlin + IntelliJ Platform SDK**다. Spring/MyBatis가 아니다.

- **언어/타깃**: Kotlin, JVM 17(IDE 번들 JBR 기준).
- **빌드**: IntelliJ Platform Gradle Plugin 2.x (`org.jetbrains.intellij.platform`). `sinceBuild`/`untilBuild` 명시.
- **DB 접근**: **순수 JDBC만** 사용. `com.intellij.database`(Ultimate 전용)·internal API **금지**. Community에서 전 기능 동작.
- **렌더링**: **JCEF**(`JBCefBrowser`/`JBCefJSQuery`). yFiles·`com.intellij.diagram` **금지**. `JBCefApp.isSupported()`로 폴백 처리.
- **직렬화**: `kotlinx.serialization`(또는 Jackson). 모델 정본은 텍스트 `*.dbm.json`. **바이너리 직렬화 금지.**
- **자격증명**: JDBC 접속정보는 IntelliJ **`PasswordSafe`** 로만 저장/조회. 평문 설정·모델 파일·로그 저장 **금지**.
- **internal API 회피**: 부득이하면 어댑터로 격리하고 버전 분기 주석을 남긴다.
- **프론트엔드(JCEF 캔버스)**: 신규 도구이므로 **TypeScript + React + elkjs + Vite** 권장. (조직 표준 Polymer 1.x는 *조달 제품* 표준이며, 이 내부 캔버스에 강제하지 않는다 — 팀 결정 사항.) 외부 CDN 금지, 자산은 번들.
- **사용자 노출 텍스트**(에러·검증·UI·로그 메시지 중 사용자가 보는 것): **한국어**.

## B. 플러그인이 "생성"하는 코드의 컨벤션 (코드 생성기 산출물 = 사용자 표준)

코드 생성기(§7.7)가 뽑아내는 **조달 시스템용 산출물**은 아래 사용자 표준을 **하드 제약**으로 따른다.

- **Java 17**, **Spring Framework 6.2 Classic** — **NOT Spring Boot**. 스타터·자동설정 전제 금지.
- **Lombok 금지** — getter/setter/생성자를 명시적으로 작성.
- **`jakarta.*` 네임스페이스** 사용 (`javax.*` 금지).
- **MyBatis XML Mapper** 기반.
  - 파라미터 바인딩은 **`#{}` 전용**. 사용자 입력에 **`${}` 절대 금지**.
  - `#{}` = PreparedStatement 바인딩(SQL Injection 안전). `${}` = 문자열 치환(인젝션 위험). 컬럼/테이블명 동적 치환이 불가피하면 화이트리스트 검증 후에만, 그리고 **위험 주석**을 남긴다.
  - 동적 SQL은 `<if>`/`<where>`/`<foreach>`로 작성하고 인젝션 위험을 주석으로 명시.
- **PostgreSQL** 다이얼렉트.
- **민감정보 = 단가(unit price)·계약금액(contract amount)·협력사 정보(supplier)**:
  - 로그에 **절대 기록 금지**, `toString()`에서 제외 또는 마스킹.
  - 권한(RBAC)별 마스킹 지점을 코드에 표시.
  - 협력사 포털 등 외부 노출 경로로 내부 평가/원가 데이터가 새지 않도록 경고 주석.
  - 모델/요청에 민감정보가 포함되면 사용자에게 **경고**.
- **SAP 연계**(RFC/XI/PO) 코드:
  - 인터페이스 실패 시 **보상 트랜잭션** 경로를 함께 제시.
  - 데이터 정합성 유지 전략(아웃박스/재처리/멱등)을 명시.
- **사용자 노출 메시지·예외 메시지는 한국어.**

### 산출 코드 문서화 규칙
생성기는 단순 코드만 내보내지 않는다. 산출물 주석/문서에 다음을 포함한다: **① 설계 의도 ② 위험 요소 ③ 대안 설계 ④ 성능 고려사항 ⑤ 운영 시 유의점.**

---

## 공통
- 모든 산출 코드·DDL·문서는 **AI 보조 결과물**이다. 운영 반영 전 **코드 리뷰·검증이 전제**다.
- 규칙 충돌 시 우선순위: 안전(보안/정합성) > 사용자 표준(이 문서) > 편의.
