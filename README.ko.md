# Splunk 스킬

*[English](./README.md) · [Français](./README.fr.md) · [Deutsch](./README.de.md) · [Español](./README.es.md) · [Italiano](./README.it.md) · [日本語](./README.ja.md) · [简体中文](./README.zh-CN.md) · [繁體中文](./README.zh-TW.md)*

Splunk 작업을 위한 [Agent Skills](https://www.anthropic.com/news/skills) 모음입니다. SPL, 정규식 및 필드 추출, 플랫폼 관리, 문제 해결, UCC 프레임워크를 이용한 애드온(TA) 개발, Splunk UI Design System, 실행 중인 인스턴스에 대한 읽기 전용 검색, Dashboard Studio 변환, 설정 페이지가 포함된 커스텀 시각화를 다룹니다.

스킬은 `description`이 요청 내용과 일치하면 자동으로 로드됩니다. 실행할 명령도, 직접 골라야 할 스킬도 없습니다. Splunk 관련 질문을 하면 해당 스킬이 자동으로 실행됩니다.

## 스킬

| 스킬 | 용도 |
|---|---|
| [`splunk-spl`](./skills/splunk-spl) | SPL 검색의 작성, 검토, 디버깅 및 최적화 |
| [`splunk-regex`](./skills/splunk-regex) | `rex`/`regex`, 필드 추출, `props.conf` / `transforms.conf` |
| [`splunk-ops`](./skills/splunk-ops) | 정상 운영 상태의 플랫폼 관리: 배포, 보존, 용량, 인증 |
| [`splunk-troubleshooting`](./skills/splunk-troubleshooting) | 내부 인덱스를 통한 장애 또는 성능 저하 플랫폼 진단 |
| [`splunk-ucc-framework`](./skills/splunk-ucc-framework) | UCC 프레임워크로 Technology Add-on(TA) 구축 |
| [`splunk-ui`](./skills/splunk-ui) | `@splunk/*` Design System으로 React 앱 및 대시보드 구축 |
| [`splunk-live-search`](./skills/splunk-live-search) | API를 통해 실행 중인 인스턴스에 대한 읽기 전용 검색 및 REST 읽기 실행 |
| [`splunk-studio-converter`](./skills/splunk-studio-converter) | Simple XML 대시보드를 Dashboard Studio로 변환하고, 변환되지 않은 항목에 대한 보고서 제공 |
| [`splunk-app-viz-setup`](./skills/splunk-app-viz-setup) | Dashboard Studio 커스텀 시각화와 앱 설정 페이지를 하나의 앱으로 패키징 |
| [`splunk-env-template`](./skills/splunk-env-template) | 고객/환경별로 복사하여 실제 인덱스 이름, 소스타입 및 특이 사항을 문서화하는 템플릿 |

스킬 간의 경계는 의도적으로 설계되어 있으며 [AGENTS.md](./AGENTS.md)에 문서화되어 있습니다. 예를 들어 `rex`는 `splunk-spl`이 아닌 `splunk-regex`에 속하고, "ops"는 정상 운영 상태를, "troubleshooting"은 장애 대응을 다룹니다.

## Claude Code에 설치

이 저장소는 플러그인 마켓플레이스(`.claude-plugin/marketplace.json`)이며, 위의 아홉 개 스킬을 담은 `splunk-skills` 플러그인 하나를 포함합니다(`splunk-env-template`은 포함되지 않습니다. 환경별로 복사해서 사용하세요. 아래 참조).

```bash
claude plugin marketplace add tsnaketech/splunk-skills
claude plugin install splunk-skills@splunk-skills
```

`tsnaketech/splunk-skills`는 GitHub 저장소이며, 미러의 Git URL도 같은 방식으로 사용할 수 있습니다(`claude plugin marketplace add https://<host>/<owner>/splunk-skills.git`). 설치 후 Claude Code를 재시작하세요. 새 버전을 받으려면 다음을 실행합니다.

```bash
claude plugin marketplace update splunk-skills
claude plugin update splunk-skills@splunk-skills
```

claude.ai에 스킬을 업로드하려면 해당 폴더를 압축하세요(예: `skills/splunk-spl/` 폴더를 `splunk-spl.zip`으로, 압축 파일 루트에 `splunk-spl/` 폴더가 오도록).

## 저장소 구조

```
<skill-name>/
├── SKILL.md                Always loaded when the skill triggers. Short, decision rules.
├── references/*.md         Loaded on demand, one file per problem area.
├── scripts/                Executable helpers, if any.
└── evals/evals.json        Test cases.
```

의도적으로 라우터나 인덱스 스킬은 없습니다. 라우팅은 전적으로 각 스킬의 `description`을 통해 이루어집니다.

## 고객 환경 사용하기

`splunk-env-template`은 템플릿이며, 그 자체로는 사용 가능한 스킬이 아닙니다. `splunk-env-<customer>`로 복사한 뒤, `COLLECT.md`를 따라 해당 플랫폼의 실제 인덱스 이름, 소스타입, 필드 및 특이 사항을 수집하고 `SKILL.md`를 채우세요. `splunk-env-template` 자체에는 실제 고객 데이터를 채우거나 커밋하지 마세요.

## 기여하기

먼저 [AGENTS.md](./AGENTS.md)를 읽어 주세요. 스킬의 경계, 작성 규칙, 변경 사항을 제출하기 전에 실행해야 할 검증 및 패키징 단계가 정의되어 있습니다.
