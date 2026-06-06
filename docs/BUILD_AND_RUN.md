# BUILD_AND_RUN.md — 빌드 · 실행 · 검증 · 역할 분담

> `CLAUDE.md`에서 `@import`되어 항상 로드된다. 운영 명령과 검증 루프의 단일 기준.

## 사전 요구
- **JDK 17** (IntelliJ 번들 **JBR** 권장).
- **IntelliJ IDEA** (Community/Ultimate 모두 가능 — 본 플러그인은 Ultimate 미종속).
- **Git**.
- 프론트엔드 작업 시: **Node.js + npm**(`canvas-frontend`용).
- **네트워크**: Gradle이 JetBrains 저장소/Maven Central/Gradle 배포 서버에 접근 가능해야 한다. 사내망/프록시 환경이면 `~/.gradle/gradle.properties` 또는 미러 저장소를 먼저 설정한다.

## 핵심 명령
```bash
# 컴파일 + 정적 점검
./gradlew build

# 단위 테스트
./gradlew test

# 개발용 샌드박스 IDE 실행(플러그인이 설치된 IntelliJ가 새로 뜬다) — 검증의 핵심
./gradlew runIde

# 배포용 플러그인 zip
./gradlew buildPlugin           # build/distributions/*.zip

# 대상 IDE 버전 호환성 검증
./gradlew verifyPlugin
```

## 프론트엔드(JCEF 캔버스) 빌드
```bash
cd canvas-frontend
npm install
npm run build                   # Vite 번들 산출
```
- 산출물은 `src/main/resources/web/`로 복사된다. 이 복사를 **Gradle 태스크로 연결**해 `build`/`runIde` 전에 자동 수행되도록 의존성을 건다(매뉴얼 복사 금지).

## 검증 루프 (마일스톤마다 반복)
1. Claude Code가 코드를 작성/수정한다.
2. `./gradlew build` + `./gradlew test` 통과 확인 (Claude Code 수행).
3. **사람**이 `./gradlew runIde` 실행 → 뜬 IDE에서 해당 마일스톤 완료 기준(`docs/PROGRESS.md`)을 **육안·클릭**으로 확인.
4. 통과하면 `docs/PROGRESS.md` 체크/메모 갱신 후 다음 마일스톤.

## 역할 분담 (중요)
| 주체 | 담당 |
|---|---|
| **Claude Code** | 코드 작성·수정, `./gradlew build`·`test` 실행, 단위 테스트 작성(직렬화 왕복/DDL 스냅샷/임포트 스냅샷), `docs/PROGRESS.md` 갱신 |
| **사람(개발자)** | `./gradlew runIde`로 캔버스·다이어그램·동작을 **육안/상호작용** 검증, JCEF 렌더 확인, 최종 코드 리뷰·머지 |

> Claude Code는 **렌더된 캔버스를 볼 수 없고 클릭도 못 한다.** 시각/상호작용 품질은 반드시 사람이 확인한다.
> 마찬가지로 `runIde`는 GUI가 필요하므로 헤드리스/원격 빌드만으로는 캔버스 검증이 불가능하다.

## 단위 테스트 권장 범위 (GUI 불필요 → Claude Code가 자동 검증 가능)
- 모델 직렬화/역직렬화 왕복 동일성(`*.dbm.json`).
- DDL 생성 스냅샷, 코드 생성(VO/Mapper/Service) 스냅샷.
- **eXERD 임포트**: `tools/exerd_to_dbm.py`가 검증한 기준값(첨부 CMS 파일 = 18테이블·306컬럼·15FK)을 Kotlin 임포터로 재현.
- 리버스 라운드트립은 Testcontainers(PostgreSQL)로 검증(도커 가능 시).

## 주의
이 문서와 모든 AI 산출물은 참고용이며, 운영 반영 전 검증이 전제다.
