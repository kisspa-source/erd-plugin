# DBM — DB Modeler for IntelliJ : 설계문서

> **문서 목적**
> 이 문서는 Claude Code가 IntelliJ용 ERD 모델링 플러그인을 **독립적으로 개발**하기 위한 구현 명세서다.
> 상용 도구 eXERD의 핵심 장점을 IntelliJ 생태계에서 재현하되, eXERD의 약점(바이너리 포맷·Git 비호환)을 제거하고
> 사용자의 실제 스택(PostgreSQL / Spring Framework 6.2 Classic / MyBatis)에 특화한 코드 생성 기능으로 차별화한다.
>
> **Claude Code 사용 지침**
> - 본 문서의 "단계별 개발 마일스톤"을 순서대로 진행한다. 마일스톤은 각각 독립 빌드·실행이 가능해야 한다.
> - 플러그인 본체는 **Kotlin + IntelliJ Platform SDK**로 작성한다. (Spring/MyBatis가 아님)
> - 플러그인이 **생성하는** 산출 코드(DDL·Mapper·VO 등)는 사용자의 컨벤션(아래 §10)을 100% 준수해야 한다.
> - 모든 사용자 노출 텍스트(에러·검증 메시지)는 **한국어**로 작성한다.
> - AI가 생성한 코드는 참고용이며, 운영 반영 전 코드 리뷰·검증이 필요하다는 전제를 유지한다.

---

## 1. 프로젝트 개요

| 항목 | 내용 |
|---|---|
| 코드네임 | **DBM** (DB Modeler) |
| 플러그인 ID | `com.example.dbm` (배포 시 조직 도메인으로 교체) |
| 대상 IDE | IntelliJ IDEA Community / Ultimate **공통 동작** (Ultimate 미종속) |
| 구현 언어 | Kotlin (플러그인) + TypeScript/React (JCEF 웹 캔버스) |
| 모델 저장 포맷 | `*.dbm.json` (텍스트, Git 친화) |
| 1차 대상 DBMS | PostgreSQL (단일 다이얼렉트로 시작, 추후 확장 여지) |
| 라이선스 | 사내 전용 / 또는 Apache-2.0 (조직 결정) |

### 1.1 목표
1. IntelliJ 내부에서 ER 모델을 **시각적으로 설계·편집**한다.
2. **논리 모델과 물리 모델을 통합**해 한 화면에서 다룬다.
3. 운영 중인 PostgreSQL을 **리버스 엔지니어링**해 모델로 가져온다.
4. 설계 모델에서 **PostgreSQL DDL을 포워드 생성**한다.
5. (차별화) 모델에서 **MyBatis Mapper / Spring Classic 코드 / VO**를 사용자 컨벤션대로 생성한다.
6. **표준 용어 사전**으로 명명 규칙을 강제하고 준수 여부를 검증한다.
7. 모델을 **텍스트 파일**로 저장해 Git 형상관리·Claude Code 연동을 가능하게 한다.
8. **기존 eXERD(`.exerd`) 파일을 임포트**해 모델·엔티티를 그대로 복원한다(§11 신설). binary-content 손상으로 eXERD가 못 여는 파일도 정본 XML에서 복구한다.

### 1.2 비목표 (명시적 제외)
- **실시간 협업 저장소(eXERD SAM 동등)**: 별도 백엔드 서버·동시편집·RBAC가 필요한 별개 제품. → **Git 기반 협업으로 대체**, 본 플러그인 범위 밖.
- **다중 DBMS 완전 지원**: 1차는 PostgreSQL 전용. 다이얼렉트 추상화 인터페이스만 열어 둔다.
- **eXForm/이클립스 종속 기능**: 이식하지 않는다.
- eXERD 수준의 **세련된 직교 라우팅**: elkjs "수용 가능" 수준을 목표로 하며 완전 동등은 비목표.

---

## 2. 핵심 설계 원칙

1. **Text-first Model** — 모델 정본은 `*.dbm.json` 텍스트다. 바이너리 직렬화를 절대 쓰지 않는다. (eXERD `.exerd` 바이너리 로드 오류의 근본 회피)
2. **DB는 검증·동기화 대상, 모델은 뷰** — 리버스 결과와 DDL 산출물 사이의 정합성은 사용자 워크플로우에서 관리한다. 플러그인은 양방향 변환을 안정적으로 제공할 뿐 "단일 진실원"을 강제하지 않는다.
3. **Ultimate 미종속** — DB 접근은 `com.intellij.database`(Ultimate 전용/내부 API)가 아니라 **순수 JDBC**로 구현한다. Community에서도 전 기능이 동작한다.
4. **JCEF 렌더링** — 다이어그램 캔버스는 `com.intellij.diagram`/yFiles 경로(라이선스·Ultimate 종속·내부 API)를 피하고, **JCEF 임베디드 Chromium**에 웹 캔버스를 얹는다.
5. **오프라인 우선** — 웹 자산(JS/CSS)을 플러그인에 **번들**한다. CDN·외부 의존 없음.
6. **사용자 컨벤션 우선** — 코드 생성기는 사용자 표준(§10)을 하드 제약으로 따른다.

---

## 3. 기술 스택 & 빌드 환경

### 3.1 플러그인 본체
- **Kotlin** (JVM 17 타깃; IDE 번들 JBR 기준)
- **IntelliJ Platform Gradle Plugin 2.x** (`org.jetbrains.intellij.platform`)
- **JCEF** — IntelliJ Platform 제공 `JBCefBrowser` / `JBCefJSQuery` (별도 JavaFX 사용 금지: 3rd-party 플러그인에서 deprecated)
- **PostgreSQL JDBC Driver** — `org.postgresql:postgresql` (런타임 동적 로드 권장, 라이선스 충돌 회피)
- **JSON 직렬화** — `kotlinx.serialization` 또는 Jackson (택1, 본 문서는 kotlinx 기준 예시)

### 3.2 JCEF 웹 캔버스 (프론트엔드)
- **TypeScript + React**
- **레이아웃 엔진**: `elkjs`(Eclipse Layout Kernel WASM/JS) — 자동 배치·직교 라우팅
- **렌더링**: SVG 기반 커스텀 캔버스 (또는 가속이 필요하면 Canvas2D)
- **빌드**: Vite → 단일 번들 산출 → 플러그인 리소스로 복사
- **대안(가속용)**: 초기 부트스트랩을 OSS `@dineug/erd-editor`(MIT) 임베드로 시작하고, 용어사전·검증 통합이 필요한 시점에 커스텀 캔버스로 전환할 수 있다. (마일스톤 M2 분기점 참조)

### 3.3 빌드 호환 범위
- `sinceBuild` / `untilBuild`를 명시한다. 초기 타깃: 최근 안정 IDE 2개 메이저 버전.
- **internal API 사용 금지.** 부득이한 경우 어댑터로 격리하고 버전 분기 주석을 남긴다.
- JCEF 지원 여부를 런타임에 `JBCefApp.isSupported()`로 확인하고, 미지원 시 안내 패널로 폴백한다.

---

## 4. 전체 아키텍처

```
┌─────────────────────────────────────────────────────────────┐
│                      IntelliJ IDE (JVM)                       │
│                                                               │
│  ┌──────────────┐   open *.dbm.json   ┌────────────────────┐ │
│  │  FileType    ├────────────────────►│  DbmFileEditor      │ │
│  │  (DbmFileType)│                     │  (Split Editor)     │ │
│  └──────────────┘                      │  ┌───────────────┐  │ │
│                                        │  │ JCEF Canvas   │  │ │
│  ┌──────────────────────────┐         │  │ (web ERD UI)  │  │ │
│  │  ModelStore               │◄───────┤  └──────┬────────┘  │ │
│  │  - load/save .dbm.json    │ patch   │         │ bridge    │ │
│  │  - kotlinx.serialization  │────────►│  ┌──────┴────────┐  │ │
│  └──────────────────────────┘         │  │ Swing Side    │  │ │
│                                        │  │ Panel (속성)   │  │ │
│  ┌──────────────────────────┐         │  └───────────────┘  │ │
│  │  Services (Project-level) │         └────────────────────┘ │
│  │  - ReverseEngineerService │                                 │
│  │  - DdlGeneratorService    │   JDBC    ┌────────────────────┐│
│  │  - CodeGeneratorService   ├──────────►│  PostgreSQL (운영/   ││
│  │  - GlossaryService        │           │  임시 컨테이너)      ││
│  │  - ValidationService      │           └────────────────────┘│
│  │  - CredentialService      │                                 │
│  │    (PasswordSafe)         │                                 │
│  └──────────────────────────┘                                 │
└─────────────────────────────────────────────────────────────┘
```

### 4.1 레이어
- **Presentation**: `DbmFileEditor`(분할 편집기) + JCEF 캔버스(웹) + Swing 사이드 패널.
- **Domain/Model**: `DbmModel` 불변 데이터 클래스 트리 + 패치(변경) 적용기.
- **Persistence**: `ModelStore` — `*.dbm.json` 직렬화/역직렬화.
- **Services**: 리버스/포워드/코드생성/용어사전/검증/자격증명. 전부 Project-level 서비스.
- **Bridge**: Kotlin ↔ JS 비동기 메시지 채널.

---

## 5. 프로젝트/패키지 구조

```
dbm-intellij-plugin/
├── build.gradle.kts
├── settings.gradle.kts
├── gradle.properties                 # platformVersion, sinceBuild 등
├── src/main/
│   ├── kotlin/com/example/dbm/
│   │   ├── DbmBundle.kt               # 메시지 번들(i18n, 한국어)
│   │   ├── filetype/
│   │   │   ├── DbmFileType.kt
│   │   │   └── DbmFileTypeFactory.kt
│   │   ├── editor/
│   │   │   ├── DbmFileEditor.kt        # FileEditor 구현(분할)
│   │   │   ├── DbmFileEditorProvider.kt
│   │   │   ├── canvas/
│   │   │   │   ├── CanvasPanel.kt      # JBCefBrowser 래퍼
│   │   │   │   ├── CanvasBridge.kt     # JBCefJSQuery 등록·메시지 라우팅
│   │   │   │   └── BridgeProtocol.kt   # 메시지 타입 정의(직렬화)
│   │   │   └── sidepanel/
│   │   │       └── PropertyPanel.kt    # Swing 속성 편집기
│   │   ├── model/
│   │   │   ├── DbmModel.kt             # 루트 모델 + Table/Column/Relationship/Domain/Glossary
│   │   │   ├── ModelPatch.kt           # 변경 표현(추가/수정/삭제)
│   │   │   └── ModelStore.kt           # load/save + 직렬화
│   │   ├── service/
│   │   │   ├── ReverseEngineerService.kt
│   │   │   ├── DdlGeneratorService.kt
│   │   │   ├── codegen/
│   │   │   │   ├── CodeGeneratorService.kt
│   │   │   │   ├── MyBatisMapperGenerator.kt
│   │   │   │   ├── MapperInterfaceGenerator.kt
│   │   │   │   ├── VoGenerator.kt
│   │   │   │   └── SpringServiceGenerator.kt
│   │   │   ├── GlossaryService.kt
│   │   │   ├── ValidationService.kt
│   │   │   ├── CredentialService.kt    # PasswordSafe 연동
│   │   │   └── importer/               # eXERD(.exerd) 임포트(§11)
│   │   │       ├── ExerdImportService.kt
│   │   │       ├── ExerdContainerReader.kt   # 헤더 skip + raw Inflater(true)
│   │   │       ├── ExerdXmlParser.kt         # XMI(StAX) → 중간모델, xsi:type 분기
│   │   │       ├── DomainResolver.kt         # suggestedDataType 상속 해석
│   │   │       ├── RelationshipResolver.kt   # PK그룹↔테이블, FK 복원
│   │   │       └── DbmModelMapper.kt
│   │   ├── dialect/
│   │   │   ├── SqlDialect.kt           # 인터페이스(추후 확장)
│   │   │   └── PostgreSqlDialect.kt
│   │   ├── jdbc/
│   │   │   ├── JdbcConnectionFactory.kt
│   │   │   └── MetadataReader.kt       # DatabaseMetaData + pg_catalog 조회
│   │   ├── inspection/
│   │   │   └── GlossaryComplianceInspection.kt
│   │   └── action/
│   │       ├── ImportExerdAction.kt
│   │       ├── ReverseEngineerAction.kt
│   │       ├── GenerateDdlAction.kt
│   │       └── GenerateCodeAction.kt
│   └── resources/
│       ├── META-INF/plugin.xml
│       ├── messages/DbmBundle.properties      # ko
│       └── web/                                # Vite 번들 산출물(canvas)
│           ├── index.html
│           └── assets/*.js, *.css
└── canvas-frontend/                            # 별도 TS/React 소스(빌드 후 web/로 복사)
    ├── package.json
    ├── vite.config.ts
    └── src/
        ├── main.tsx
        ├── bridge.ts                            # window.dbm 브리지
        ├── store/modelStore.ts
        ├── layout/elkLayout.ts
        ├── render/Canvas.tsx
        └── components/{TableNode,Relationship,Toolbar}.tsx
```

---

## 6. 데이터 모델 (`*.dbm.json` 스키마)

루트 객체는 다음 구조를 따른다. **모든 식별자(id)는 UUID 문자열**이며, 관계·매핑은 물리명이 아닌 **id로 연결**한다(리네임 안전성).

```json
{
  "formatVersion": "1.0",
  "meta": {
    "name": "Caidentia Procurement Model",
    "dialect": "postgresql",
    "createdAt": "2026-06-01T00:00:00Z",
    "updatedAt": "2026-06-01T00:00:00Z"
  },
  "domains": [
    {
      "id": "d-amount",
      "name": "금액",
      "dataType": "NUMERIC(18,2)",
      "nullable": false,
      "sensitive": true,
      "description": "계약금액·단가 등 통화 금액"
    }
  ],
  "glossary": [
    {
      "logicalTerm": "협력사",
      "physicalName": "supplier",
      "abbreviation": "SUP",
      "domainId": null,
      "description": "거래 대상 공급업체"
    }
  ],
  "tables": [
    {
      "id": "t-supplier",
      "schema": "procurement",
      "logicalName": "협력사",
      "physicalName": "supplier",
      "comment": "협력사 마스터",
      "columns": [
        {
          "id": "c-supplier-id",
          "logicalName": "협력사ID",
          "physicalName": "supplier_id",
          "domainId": null,
          "dataType": "BIGINT",
          "nullable": false,
          "primaryKey": true,
          "autoIncrement": true,
          "defaultValue": null,
          "comment": "PK",
          "sensitive": false
        },
        {
          "id": "c-supplier-credit",
          "logicalName": "신용한도",
          "physicalName": "credit_limit",
          "domainId": "d-amount",
          "dataType": "NUMERIC(18,2)",
          "nullable": true,
          "primaryKey": false,
          "autoIncrement": false,
          "defaultValue": null,
          "comment": "민감: 로그 금지",
          "sensitive": true
        }
      ],
      "indexes": [
        {
          "id": "i-supplier-bizno",
          "name": "ux_supplier_bizno",
          "unique": true,
          "columnIds": ["c-supplier-bizno"]
        }
      ],
      "tags": ["master"]
    }
  ],
  "relationships": [
    {
      "id": "r-contract-supplier",
      "name": "fk_contract_supplier",
      "parentTableId": "t-supplier",
      "childTableId": "t-contract",
      "identifying": false,
      "cardinality": "ONE_TO_MANY",
      "onDelete": "RESTRICT",
      "onUpdate": "NO_ACTION",
      "columnMappings": [
        { "parentColumnId": "c-supplier-id", "childColumnId": "c-contract-supplier-id" }
      ]
    }
  ],
  "diagrams": [
    {
      "id": "dg-overview",
      "name": "전체 개요",
      "viewport": { "x": 0, "y": 0, "zoom": 1.0 },
      "placements": [
        { "tableId": "t-supplier", "x": 120, "y": 80 },
        { "tableId": "t-contract", "x": 480, "y": 80 }
      ]
    }
  ]
}
```

### 6.1 스키마 규칙
- `sensitive: true`인 컬럼/도메인은 **코드 생성 시 로그 제외·마스킹 대상**으로 처리한다(§7.7).
- `domainId`가 지정되면 `dataType`·`nullable`·`sensitive`의 기본값은 도메인에서 상속하되, 컬럼 레벨 값이 있으면 우선한다.
- `diagrams[*].placements`만 좌표를 가진다. **테이블/관계 정의 자체는 좌표를 갖지 않는다**(논리·물리 분리, 다중 다이어그램 지원).
- 하나의 테이블은 여러 다이어그램에 배치될 수 있다(eXERD "업무영역" 대응).

---

## 7. 컴포넌트 상세 설계

### 7.1 FileType
- 확장자 `dbm.json`을 `DbmFileType`으로 인식. (단순 `.json`과 충돌하지 않도록 `*.dbm.json` 이중 확장자 매칭)
- 아이콘은 자체 제작(eXERD/타사 에셋 복제 금지).

### 7.2 FileEditor (분할 편집기)
- `DbmFileEditorProvider`가 `DbmFileType` 파일에 대해 `DbmFileEditor`를 제공.
- 레이아웃: 좌측 **JCEF 캔버스**(주 편집 영역) + 우측 **Swing 속성 패널**(선택 객체 상세).
- 텍스트 직접 편집을 원할 수 있으므로, 보조 탭으로 **JSON 원문 뷰**(읽기 전용 또는 동기화 편집)를 제공한다.
- 파일 변경 ↔ 모델 동기화: 외부에서 파일이 바뀌면(예: Git pull, Claude Code 수정) `VirtualFile` 변경 리스너로 캔버스를 리로드한다.

### 7.3 JCEF 캔버스 & 브리지 프로토콜
**브리지 메커니즘**
- Kotlin → JS: `browser.cefBrowser.executeJavaScript("window.dbm.receive('<base64-json>')", ...)`
- JS → Kotlin: `JBCefJSQuery` 등록 → `window.dbm.send(payload)`가 Kotlin 콜백 호출.
- 페이로드는 **base64로 인코딩한 JSON**(특수문자·줄바꿈 안전). Mermaid 플러그인 검증 패턴을 따른다.

**메시지 타입 (BridgeProtocol.kt / bridge.ts 공통 정의)**

Kotlin → JS:
| type | payload | 설명 |
|---|---|---|
| `LOAD_MODEL` | 전체 `DbmModel` | 초기/리로드 |
| `APPLY_PATCH` | `ModelPatch` | 외부 변경 반영 |
| `SET_MODE` | `"LOGICAL"` \| `"PHYSICAL"` | 논리/물리 토글 |
| `RUN_LAYOUT` | `{ diagramId, algorithm }` | 자동 배치 트리거 |
| `HIGHLIGHT` | `{ targets: [{tableId, columnId?, level}] }` | 검증 결과 강조 |

JS → Kotlin:
| type | payload | 설명 |
|---|---|---|
| `MODEL_CHANGED` | `ModelPatch` | 사용자 편집 발생 → ModelStore가 dirty 처리 |
| `REQUEST_SAVE` | `{}` | 저장 요청 |
| `SELECTION_CHANGED` | `{ tableId, columnId? }` | 속성 패널 갱신 |
| `REQUEST_REVERSE` | `{}` | 리버스 마법사 호출 |
| `REQUEST_DDL` | `{ tableIds? }` | DDL 생성 호출 |
| `REQUEST_CODE` | `{ tableIds, targets }` | 코드 생성 호출 |
| `ERROR` | `{ message }` | JS 측 오류 보고(한국어 로깅) |

**동기화 정책**: JS 캔버스가 편집 권위를 갖되, 저장 시 Kotlin `ModelStore`가 정규화하여 파일로 직렬화한다. 충돌 방지를 위해 단일 편집기 인스턴스만 한 파일을 연다.

### 7.4 웹 에디터(프론트엔드)
- **상태 관리**: `modelStore.ts`가 `DbmModel`을 보유. 편집은 패치 단위로 발생→`MODEL_CHANGED` 전송.
- **렌더링**: 테이블 노드(논리/물리명, 컬럼 목록, PK/FK 표식, 민감 컬럼 배지), 관계선(식별/비식별, 카디널리티).
- **모드 토글**: 논리 모드는 `logicalName` 표시, 물리 모드는 `physicalName`+`dataType` 표시. 한 화면에서 즉시 전환.
- **애니메이션**: 노드 추가/삭제·Undo/Redo 시 CSS 트랜지션으로 변경 위치를 강조(eXERD 인터랙티브 효과 대응). 과하지 않게, 접근성 고려(prefers-reduced-motion 존중).
- **자동 배치**: `elkLayout.ts`가 elkjs `layered`/직교 라우팅 옵션으로 좌표 산출→`placements` 갱신.

### 7.5 리버스 엔지니어링 서비스 (PostgreSQL)
`MetadataReader`가 다음을 조회한다.
- 표준 JDBC: `getSchemas`, `getTables`, `getColumns`, `getPrimaryKeys`, `getImportedKeys`(FK), `getIndexInfo`.
- PostgreSQL 보강(pg_catalog/information_schema):
  - 테이블/컬럼 코멘트: `obj_description(oid)`, `col_description(oid, colnum)`
  - 기본값·IDENTITY: `information_schema.columns.column_default`, `is_identity`
  - 정확한 타입 표기: `format_type(atttypid, atttypmod)`

**처리 규칙**
- `jsonb`, 배열(`_int4` → `integer[]`), `GENERATED ... AS IDENTITY`는 가능한 한 원형을 보존하되, 모델이 표현 못 하는 속성은 컬럼 `comment`에 주석으로 남기고 검증 경고를 띄운다.
- 접속 정보는 `CredentialService`(PasswordSafe)에서만 읽는다. **모델 파일·로그에 자격증명을 절대 기록하지 않는다.**
- 대상 스키마 선택 UI 제공(전체 리버스 후 수기 삭제를 강요하지 않음 — eXERD 약점 개선).
- 권장 워크플로우 안내: Claude Code DDL → 임시 PostgreSQL(Podman) 적용 → 본 서비스로 리버스. (직접 텍스트 DDL 임포트는 비신뢰 경로로 보지 않음)

### 7.6 포워드 엔지니어링 (DDL 생성)
`PostgreSqlDialect`가 모델 → DDL 텍스트로 변환. **생성 순서**:
1. (옵션) `CREATE SCHEMA IF NOT EXISTS`
2. 모든 `CREATE TABLE` (컬럼·타입·NOT NULL·DEFAULT·인라인 PK)
3. `ALTER TABLE ... ADD CONSTRAINT ... FOREIGN KEY ...` (모든 테이블 생성 후 일괄 → 순환 참조 안전)
4. `CREATE [UNIQUE] INDEX`
5. `COMMENT ON TABLE/COLUMN`

**규칙**
- 식별자 인용 정책 일관 적용(대소문자·예약어 안전). 기본은 비인용 소문자, 옵션으로 큰따옴표 인용.
- `ON DELETE`/`ON UPDATE`는 관계 정의값을 반영.
- 멱등 옵션(`IF NOT EXISTS`)을 토글로 제공.
- 생성된 DDL은 새 에디터 탭으로 열고, 파일로 저장 가능.

### 7.7 코드 생성기 (차별화 핵심)
모델의 테이블을 선택해 다음 산출물을 생성한다. **사용자 컨벤션(§10)을 하드 제약으로 준수.**

산출물별 규칙:
- **VO (Java)**: `private` 필드 + **명시적 getter/setter**(Lombok 금지). `jakarta.*` 네임스페이스 사용 시 정확히 적용. 클래스/필드 Javadoc은 논리명(한국어) 주석.
- **MyBatis Mapper XML**: `resultMap` + 기본 CRUD(`insert`/`selectById`/`update`/`deleteById`/`selectList`). **모든 파라미터 바인딩은 `#{}` 사용, 사용자 입력에 `${}` 절대 금지.** 동적 SQL은 `<if>`/`<where>`로 작성하고 인젝션 위험 주석을 남긴다.
- **Mapper 인터페이스 (Java)**: XML과 1:1 메서드 시그니처.
- **Service (Spring Framework 6.2 Classic)**: `@Service`/`@Transactional`. **Spring Boot 자동설정·스타터를 전제하지 않는다.** 생성자 주입(명시적 생성자, Lombok 금지).
- **민감 컬럼 처리**: `sensitive: true` 컬럼은 (1) `toString()`에서 제외 또는 마스킹, (2) 로깅 금지 주석, (3) 권한 기반 마스킹 지점 표시. 협력사·단가·계약금액 관련 컬럼은 기본 민감 취급.
- **에러 메시지**: 생성 코드 내 예외 메시지는 한국어.

> ⚠️ **민감정보 경고**: 단가·계약금액·협력사 정보는 민감정보다. 코드 생성기는 해당 컬럼을 로그·`toString`에서 자동 제외하지만, 운영 반영 전 마스킹 정책과 권한(RBAC) 적용을 반드시 코드 리뷰로 확인하라.

### 7.8 표준 용어 사전 & 검증
- `GlossaryService`가 `glossary` 항목을 관리(논리어 ↔ 물리명 ↔ 약어 ↔ 도메인).
- **검증(ValidationService + Inspection)**:
  - 물리명이 용어사전 표준과 불일치 → 경고 + 표준 물리명 제안(Quick Fix).
  - 동일 논리명에 상이한 물리명 사용 → 경고.
  - 도메인 미적용 금액/일시 컬럼 → 정보성 경고.
- `GlossaryComplianceInspection`으로 IDE Problems 뷰에 노출하고, 캔버스에는 `HIGHLIGHT` 메시지로 강조.

### 7.9 모델 검토 / 자동 수정
규칙 엔진(`ValidationService`)이 논리·물리 정합성을 검사한다.
- PK 누락 테이블, 고립 테이블, 명명 규칙 위반, FK 컬럼 타입 불일치, 순환 식별관계, 미사용 도메인.
- 각 규칙은 **자동 수정(Quick Fix)** 제공 가능 시 함께 등록.

### 7.10 보안 (자격증명·민감정보)
- `CredentialService`는 IntelliJ **`PasswordSafe` API**로 JDBC 자격증명을 저장/조회한다. 평문 설정 저장 금지.
- 모델 파일에는 **접속정보·실데이터를 절대 저장하지 않는다**(스키마 구조만).
- 리버스 임시 DB 접속 가이드: `127.0.0.1` 바인딩 권장, 작업 후 컨테이너 폐기.

---

## 8. plugin.xml 확장 포인트 (요지)

```xml
<idea-plugin>
  <id>com.example.dbm</id>
  <name>DBM — DB Modeler</name>
  <vendor>YourOrg</vendor>
  <!-- Community/Ultimate 공통 → 코어 모듈만 의존. database 플러그인 의존 금지 -->
  <depends>com.intellij.modules.platform</depends>

  <resource-bundle>messages.DbmBundle</resource-bundle>

  <extensions defaultExtensionNs="com.intellij">
    <fileType name="DBM Model" implementationClass="com.example.dbm.filetype.DbmFileType"
              fieldName="INSTANCE" language="" extensions="dbm.json"/>
    <fileEditorProvider implementation="com.example.dbm.editor.DbmFileEditorProvider"/>

    <projectService serviceImplementation="com.example.dbm.service.ReverseEngineerService"/>
    <projectService serviceImplementation="com.example.dbm.service.DdlGeneratorService"/>
    <projectService serviceImplementation="com.example.dbm.service.codegen.CodeGeneratorService"/>
    <projectService serviceImplementation="com.example.dbm.service.GlossaryService"/>
    <projectService serviceImplementation="com.example.dbm.service.ValidationService"/>

    <localInspection language="" shortName="DbmGlossaryCompliance"
                     displayName="표준 용어 준수"
                     implementationClass="com.example.dbm.inspection.GlossaryComplianceInspection"
                     enabledByDefault="true" level="WARNING"/>
  </extensions>

  <actions>
    <action id="Dbm.ImportExerd" class="com.example.dbm.action.ImportExerdAction"
            text="eXERD 파일 가져오기(.exerd)"/>
    <action id="Dbm.ReverseEngineer" class="com.example.dbm.action.ReverseEngineerAction"
            text="DB에서 모델 가져오기(리버스)"/>
    <action id="Dbm.GenerateDdl" class="com.example.dbm.action.GenerateDdlAction"
            text="DDL 생성(포워드)"/>
    <action id="Dbm.GenerateCode" class="com.example.dbm.action.GenerateCodeAction"
            text="코드 생성(MyBatis/Spring/VO)"/>
  </actions>
</idea-plugin>
```

---

## 9. 빌드 / 배포

- `build.gradle.kts`에 IntelliJ Platform Gradle Plugin 2.x 설정. `runIde` 태스크로 개발 IDE 실행.
- `canvas-frontend`는 `npm run build`(Vite) → 산출물을 `src/main/resources/web/`로 복사하는 Gradle 태스크를 연결(빌드 의존성 명시).
- 배포: `buildPlugin` → zip. 사내 배포 시 커스텀 리포지토리 또는 디스크 설치.
- `pluginVerifier`로 대상 IDE 버전 호환성 검증을 CI에 포함.

---

## 10. 사용자 컨벤션 (코드 생성기 하드 제약)

> Claude Code는 코드 생성기(§7.7) 구현 시 아래를 **반드시** 준수한다.

- **Java 17**, **Spring Framework 6.2 Classic** (NOT Spring Boot). 스타터·자동설정 전제 금지.
- **Lombok 사용 금지** — getter/setter/생성자 명시적 작성.
- **`jakarta.*` 네임스페이스** 사용 (javax 금지).
- **MyBatis XML Mapper** 기반. 파라미터 바인딩은 `#{}` 전용. 사용자 입력에 `${}` 금지. 동적 SQL 위험 주석 필수.
- **PostgreSQL** 다이얼렉트.
- 단가·계약금액·협력사 정보 = **민감정보**: 로그 금지, 권한별 마스킹, `toString` 제외.
- **에러·검증 메시지는 한국어.**
- 협력사 포털 등 외부 노출 산출물에 내부 평가/원가 데이터가 새지 않도록 생성 코드에 경고 주석.

---

## 11. eXERD(.exerd) 임포트 기능 — `.exerd` → 모델 → 엔티티

> **이 절은 실제 `.exerd` 파일을 분석·검증한 결과를 근거로 작성됐다.** 참조 구현(`tools/exerd_to_dbm.py`)이 동봉되며,
> Kotlin `ExerdImportService`는 이 알고리즘을 1:1 포팅한다. 단순 코드 생성이 아니라 아래 5요소를 포함한다.

### 11.0 설계 의도
기존 자산(레거시 `.exerd` 모델)을 신규 플러그인으로 끌어와 **그대로 엔티티/DDL/Mapper로 재생성**한다.
부수 효과로, eXERD가 자체 캐시(binary-content) 손상으로 **파일을 못 여는 상황에서도 정본 XML로 모델을 복구**한다.

### 11.1 `.exerd` 컨테이너 포맷 (검증됨)
`.exerd`는 단일 바이너리가 아니라 **"작은 헤더 + 표준 ZIP 아카이브"** 구조다.

```
[ "eXERD File" 헤더(가변, 실측 약 47바이트, 모델버전 문자열 포함) ]
[ 표준 PKZIP 아카이브 ]
    ├ xml-content.xml   ← XMI 2.0 모델 정본 (이것만으로 모델 100% 복원)
    └ binary-content    ← EMF 직렬화 캐시(로딩 속도용). 손상 시 eXERD 로드 실패의 원인.
```

**파싱 주의 (실측 기반)**
- ZIP가 **streaming 모드(general-purpose bit flag bit 3 = 0x08)** 로 기록되어 local file header의 압축/원본 크기가 `0`이다. 이 때문에 표준 `java.util.zip.ZipInputStream`/Python `zipfile`이 **거부**한다.
- 해결: `PK\x03\x04` 시그니처를 찾아 local header(30B 고정) + filename + extra를 건너뛴 뒤, **raw DEFLATE**로 직접 해제한다. DEFLATE 스트림은 자체 종료되므로 크기 정보가 없어도 정확히 풀린다.
  - Kotlin: `java.util.zip.Inflater(/* nowrap = */ true)` 로 raw inflate. (`nowrap=true`가 -15 wbits에 해당)
- 파일명 인코딩 플래그(bit 11, UTF-8)도 세팅되어 있으므로 파일명은 UTF-8로 디코딩.

### 11.2 XMI 모델 스키마 (검증됨)
- 루트: `Document` (ns `http://exerd.tomato.com/model`), 주요 속성 `productId`(예: `com.tomato.db.postgresql`), `databaseVersion`, `modelVersion`.
- **타입 판별 속성은 `xsi:type`** (`{http://www.w3.org/2001/XMLSchema-instance}type`) — `xmi:type`이 아님에 주의(실측에서 흔한 함정).

| eXERD XML 요소 | 매핑 → DbmModel | 비고 |
|---|---|---|
| `databaseModel > schema` (`physicalName`) | `table.schema` | 예: `SRM10QA` |
| `tables` (`UUID/logicalName/physicalName/comment`) | `DbmTable` | UUID를 `table.id`로 사용 |
| `columns` (`UUID/logicalName/physicalName/comment/domain/notNull`) | `DbmColumn` | `notNull=="TRUE"` → `nullable=false` |
| `columns/@domain` (도메인 UUID 참조) | `column.dataType` | **도메인 트리에서 상속 해석**(§11.3) |
| `columnGroups xsi:type=e:PrimaryKeyColumnGroup` | PK 그룹 | 소속 테이블의 PK |
| `memberships/value xsi:type=e:PrimaryKeyMembership` | `column.primaryKey=true` | `entryIndex`로 PK 컬럼 순서 |
| `columnGroups xsi:type=e:ForeignKeyColumnGroup` (`parentColumnGroup`) | `Relationship` | `parentColumnGroup` → 부모 PK 그룹 → 부모 테이블 |
| `memberships/value xsi:type=e:ColumnReference` (`parentColumn`) | `relationship.columnMappings[]` | 자식↔부모 컬럼 매핑 |
| `columnGroups xsi:type=e:InversionEntryColumnGroup` | `table.indexes[]` (비유니크) | 인덱스 구성 컬럼은 `e:InversionEntryMembership` |
| `domainDefinition > domain*` (중첩) | 타입 사전 | `suggestedDataType`/`suggestedDefaultValue` |
| `businessAreas` (`logicalName/physicalName/tables`) | `businessArea`(업무영역) | eXERD 관심영역 → 다이어그램 분할 힌트 |
| `diagrams > diagramEntry` | `diagram.placements`(선택) | 좌표 보존 시 사용 |

### 11.3 도메인 타입 상속 해석 (핵심 위험 요소)
컬럼은 데이터타입을 **직접 갖지 않고 도메인 UUID를 참조**한다. 그리고 `suggestedDataType`은 **부모 도메인에서 상속**된다.
> 실측 예: `ITEM_CD` → 도메인 `ItemCode`(타입 없음) → 부모 `Code18`(VARCHAR(18)) → 부모 `string`(없음). 결과 타입은 `VARCHAR(18)`.

해석 알고리즘(반드시 조상으로 climb):
```
resolveType(domainUuid):
    visited = {}
    while domainUuid != null and domainUuid not in visited:
        visited.add(domainUuid)
        dt = domains[domainUuid].suggestedDataType
        if dt != null: return dt
        domainUuid = domains[domainUuid].parent
    return "VARCHAR"   // 안전 폴백(반드시 검증 경고와 함께)
```
- 도메인 트리는 `domain` 요소의 **중첩 구조**로 부모-자식이 표현된다(별도 parentRef 속성 없음). 파싱 시 부모 링크를 직접 구성한다.
- 폴백(`VARCHAR`)이 발동한 컬럼은 **검증 경고 목록**에 남겨 사용자가 확인하게 한다(임의 타입 은폐 금지).

### 11.4 관계(FK) 복원
1. 모든 `PrimaryKeyColumnGroup`의 UUID → 소속 테이블 UUID 맵을 만든다.
2. 각 `ForeignKeyColumnGroup`의 `parentColumnGroup`으로 부모 PK 그룹 → 부모 테이블을 찾는다.
3. 그룹 내 컬럼들의 `e:ColumnReference.parentColumn`으로 자식↔부모 컬럼 매핑을 만든다(다중 컬럼 FK 지원).
> 실측: 15개 FK 전부 복원됨(예: `ITEM --FK_ITEMCAT_TO_ITEM--> ITEMCAT`, 다중 컬럼 FK는 최대 5개 컬럼).

### 11.5 민감정보 자동 표시 (사용자 규정 연동)
도메인 이름(또는 조상 도메인 이름)에 `UnitPrice/Amount/Price/Cost/Salary/Account` 등이 포함되면 해당 컬럼을 `sensitive=true`로 표시한다. 이후 코드 생성기(§7.7)가 로그 제외·`toString` 제외·마스킹 지점 표시를 적용한다.
> ⚠️ 자동 표시는 **보조 수단**이다. 단가·계약금액·협력사 식별정보는 임포트 후 사람이 최종 확인해야 한다. (예: 첨부된 CMS 품목 스키마는 가격 컬럼이 없어 자동표시 0건이 정상)

### 11.6 처리 흐름 & UI
```
[.exerd 선택] → ExerdContainerReader (헤더 skip + raw inflate) → xml-content.xml
   → ExerdXmlParser (XMI → 중간모델)
   → DomainResolver (타입 상속) + RelationshipResolver (FK 복원)
   → DbmModelMapper → *.dbm.json 저장
   → (사용자 선택) DdlGeneratorService / CodeGeneratorService 로 엔티티·Mapper·DDL 생성
```
- 진입점: `Action` "eXERD 파일 가져오기(.exerd)" → 파일 선택 → 미리보기(테이블/컬럼/FK 수, 폴백 타입 경고) → 모델 저장 위치 지정.
- 임포트 결과는 즉시 캔버스에 로드되고, 이어서 코드 생성 마법사로 연결 가능.

### 11.7 대안 설계
- **A안(권장): 직접 XML 파싱** — 위 알고리즘. 빠르고 외부 의존 없음.
- **B안: 임시 PG 경유 리버스** — `.exerd`로 DDL을 만들 수 없으니 부적합하지만, 반대로 임포트 결과 검증용으로 §7.5 리버스와 **교차 비교**(임포트 모델 vs 실제 DB)에 쓸 수 있다.
- **C안: binary-content 파싱** — EMF 직렬화 포맷이라 불안정·비공개. **비채택**(XML로 충분).

### 11.8 성능 고려사항
- XML 135KB/테이블 18개 규모는 즉시 처리. 수백 테이블·수 MB XML도 SAX/StAX(Kotlin: `XMLStreamReader`)로 단일 패스 처리하면 부담 없음. 단, 도메인 상속·FK 복원을 위해 **2패스**(① 도메인·PK그룹 인덱스 구축 → ② 컬럼·FK 매핑)가 자연스럽다.
- raw inflate는 스트리밍으로 수행해 전체 파일을 메모리에 중복 적재하지 않는다.

### 11.9 운영 시 유의점
- 임포트는 **자신이 소유한 모델 파일**에 대해 수행한다(§16 참조).
- 폴백 타입(`VARCHAR`)·미해결 FK는 임포트 리포트에 명시하고, 운영 반영 전 검토한다.
- 임포트 산출물(엔티티/DDL)은 AI 보조 결과물이며 코드 리뷰·검증이 전제다.

### 11.10 클래스 구성 (Kotlin)
```
service/importer/
  ├ ExerdImportService.kt      # 오케스트레이션(파일→모델→저장)
  ├ ExerdContainerReader.kt    # 헤더 skip + raw Inflater(true)로 xml-content.xml 추출
  ├ ExerdXmlParser.kt          # XMI(StAX) → 중간모델. xsi:type 분기
  ├ DomainResolver.kt          # 도메인 트리 + suggestedDataType 상속 해석
  ├ RelationshipResolver.kt    # PK그룹↔테이블, FK parentColumnGroup/parentColumn 복원
  └ DbmModelMapper.kt          # 중간모델 → DbmModel(§6)
action/
  └ ImportExerdAction.kt
```

---

## 12. 단계별 개발 마일스톤

각 마일스톤은 **독립 실행 가능한 빌드**를 산출한다.

| 단계 | 산출물 | 완료 기준 |
|---|---|---|
| **M0 스캐폴딩** | Gradle + plugin.xml + 빈 `DbmFileType`/`DbmFileEditor` | `*.dbm.json`을 열면 빈 에디터가 뜬다 |
| **M1 모델·영속화·브리지** | `DbmModel`·`ModelStore`(직렬화) + JCEF 캔버스 부트스트랩 + 브리지 양방향 통신 | 모델 로드→캔버스 표시, 캔버스 편집→파일 저장 왕복 |
| **M2 웹 에디터 기본** | 테이블/컬럼/관계 CRUD, 수동 배치, 논리/물리 토글 | 빈 모델에서 테이블·FK를 그려 저장·재로드 |
| **M3 리버스(PostgreSQL)** | `MetadataReader`·`ReverseEngineerService` + `CredentialService`(PasswordSafe) + 스키마 선택 UI | 운영/임시 PG 접속→모델 자동 생성 |
| **M4 포워드(DDL)** | `PostgreSqlDialect` DDL 생성 | 모델→유효한 PostgreSQL DDL, 임시 PG에 적용 성공 |
| **M4.5 eXERD 임포트(§11)** | `ExerdImportService` 일체 + `ImportExerdAction` | `.exerd`→`*.dbm.json`, 첨부 CMS 파일에서 18테이블·306컬럼·15FK 복원 |
| **M5 코드 생성기** | VO/Mapper XML/Mapper IF/Service 생성(§7.7, §10 준수) | 테이블 선택→4종 산출물 생성, 민감 컬럼 처리 확인 |
| **M6 용어사전·검증** | `GlossaryService` + `GlossaryComplianceInspection` + 자동수정 | 표준 위반 물리명 경고·Quick Fix 동작 |
| **M7 자동배치·애니메이션** | elkjs 레이아웃 + 캔버스 트랜지션 | "자동 배치" 1클릭, Undo/Redo 강조 |
| **M8 대규모 최적화·폴리싱** | 다이어그램 분할(업무영역), 증분 저장, 렌더 성능 | 300+ 테이블 모델에서 사용성 확보 |
| **(연기) 협업 저장소** | — | 본 플러그인 범위 밖(별도 백엔드 프로젝트) |

> **권장 착수 순서 조정**: eXERD 임포트(M4.5)는 의존성이 적고(컨테이너 해제 + XML 파싱 + 기존 모델/DDL 재사용) 즉시 실무 가치가 크므로, M1(모델·영속화) 직후 **선행 착수**해도 좋다. 참조 구현 `tools/exerd_to_dbm.py`가 알고리즘을 모두 검증해 두었다.

---

## 13. 테스트 전략

- **단위 테스트**: 직렬화 왕복(모델→JSON→모델 동일성), DDL 생성 스냅샷, 코드 생성 스냅샷, 용어 검증 규칙.
- **JDBC 통합 테스트**: Testcontainers(PostgreSQL)로 리버스→모델→DDL→재적용 라운드트립 검증.
- **플러그인 테스트**: `BasePlatformTestCase` 기반 FileType/Editor/Inspection 등록 검증.
- **수동 시나리오**: JCEF 캔버스는 자동화가 어려우므로, 핵심 시나리오 체크리스트로 회귀 점검.

---

## 14. 위험 요소 & 완화

| 위험 | 영향 | 완화책 |
|---|---|---|
| JCEF 미지원 환경/크래시(특히 오프스크린·Linux) | 캔버스 미동작 | `JBCefApp.isSupported()` 폴백, 오프스크린 렌더링 회피 |
| IntelliJ Platform API 변경 | 빌드 파손 | sinceBuild/untilBuild 관리, internal API 회피, pluginVerifier CI |
| 자동 라우팅 품질이 eXERD에 못 미침 | 사용성 불만 | elkjs "수용 가능" 목표로 기대치 설정, 수동 보정 허용 |
| PostgreSQL 고유 타입의 모델 표현 한계 | 정보 손실 | comment 보존 + 검증 경고, 정본은 DDL 텍스트 |
| JDBC 자격증명 노출 | 보안 사고 | PasswordSafe 전용 저장, 모델/로그 기록 금지 |
| 협업 범위 확장 압박 | 일정 폭증 | Git 기반 협업으로 한정, 별도 제품으로 분리 결정 |

---

## 15. 성능 고려사항

- 대규모 스키마(수백 테이블)에서 전체 단일 다이어그램 렌더링은 피하고 **업무영역별 다이어그램 분할**을 기본 전제로 한다.
- 모델 저장은 **증분/지연(debounced)** 으로 — 매 편집마다 전체 JSON 재기록 금지.
- JCEF↔Kotlin 메시지는 패치 단위로 최소화. 전체 모델 재전송은 로드/리로드 시에만.
- elkjs 레이아웃은 워커/비동기로 수행해 UI 블로킹 방지. 대형 그래프는 부분 레이아웃 옵션 고려.

---

## 16. 운영 시 유의점

- 플러그인은 **팀 자산**이다. 소유 주체·업그레이드 정책·IDE 버전 추종 계획을 사전에 정한다. 단일 담당자 의존은 부채가 된다.
- 리버스용 임시 PostgreSQL에는 **구조(DDL)만** 넣고 실데이터를 넣지 않는다.
- 생성 산출물(코드·DDL)은 **AI 보조 결과물**이며 운영 반영 전 코드 리뷰·검증이 전제다.
- 모델 정본은 `*.dbm.json`이며 Git에서 관리한다. eXERD `.exerd` 바이너리를 정본으로 삼지 않는다.

---

## 17. 법적 / 라이선스 유의점

- eXERD의 **소스 코드·아이콘·브랜딩·UI를 복제하지 않는다.** 기능·아이디어(논리·물리 통합, 용어사전 등)는 자유롭게 독립 구현한다.
- **`.exerd` 임포트(§11)에 대한 정정**: `.exerd`는 독자 바이너리가 아니라 *작은 헤더 + 표준 ZIP* 컨테이너이며, 모델 정본은 그 안의 **평문 XML(XMI 2.0, `xml-content.xml`)** 이다. 따라서 **사용자 본인이 소유한 모델 파일의 XML을 읽어 임포트하는 것은 디컴파일/역설계가 아니라 데이터 상호운용(interoperability)** 에 해당한다. 우리는 eXERD 프로그램 코드를 해부하는 것이 아니라, 사용자가 만든 데이터 파일을 읽을 뿐이다. (앞선 논의에서 이 포맷을 "바이너리/디컴파일 대상"으로 표현한 것은 실제 파일 분석 결과 부정확했음 — 정정한다.)
- 다만 다음은 선을 지킨다: ① 임포트 대상은 **사용자/조직이 정당하게 보유한** `.exerd` 파일에 한한다. ② eXERD의 캐시 포맷(`binary-content`, EMF 직렬화)은 비공개·불안정이므로 **파싱하지 않고 XML만** 사용한다. ③ eXERD의 상표·로고·문서를 산출물에 포함하지 않는다. ④ 조직에 eXERD 라이선스(EULA)가 있다면, 호환 도구 사용에 관한 사내 정책을 한 번 확인하는 것을 권장한다(법적 판단이 아니라 절차적 확인).
- 번들 OSS(elkjs 등, `@dineug/erd-editor` 사용 시)의 라이선스 고지를 포함한다.
- PostgreSQL JDBC 드라이버 라이선스 고지를 준수한다.
- 본 문서·산출물은 법률 자문이 아니다. 라이선스 해석이 필요하면 조직의 법무 검토를 거친다.

---

## 부록 A. 핵심 클래스 책임 요약

- `DbmModel` : 불변 모델 루트. 모든 변경은 새 인스턴스 또는 패치로.
- `ModelStore` : `VirtualFile` ↔ `DbmModel` 직렬화/역직렬화, dirty/저장 관리.
- `CanvasBridge` : `JBCefJSQuery` 등록, JS 메시지 라우팅, base64 인코딩.
- `BridgeProtocol` : Kotlin↔JS 메시지 타입(직렬화 가능)의 단일 정의처.
- `MetadataReader` : JDBC `DatabaseMetaData` + pg_catalog 조회.
- `PostgreSqlDialect` : 타입 매핑·DDL 생성 규칙 캡슐화(`SqlDialect` 구현).
- `CodeGeneratorService` : 산출물 오케스트레이션, 개별 Generator 위임.
- `GlossaryService` / `ValidationService` : 표준·검증 규칙.
- `CredentialService` : PasswordSafe 연동.

## 부록 B. 용어
- **리버스 엔지니어링**: 운영 DB → 모델.
- **포워드 엔지니어링**: 모델 → DDL.
- **식별 관계(identifying)**: 부모 PK가 자식 PK의 일부가 되는 관계.
- **업무영역 다이어그램**: 전체 모델의 부분 뷰(eXERD "관심영역" 대응).
