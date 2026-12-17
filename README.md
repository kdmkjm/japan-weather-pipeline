Open-Meteo의 일본 날씨 데이터를 S3, Glue, Athena로 처리하는 서버리스 데이터 파이프라인입니다.

# 일본 날씨 데이터 파이프라인

Open-Meteo API로 일본 주요 도시의 날씨를 수집해 S3에 저장하고, AWS Glue로 Parquet 정제 후 Athena로 분석하는 작은 서버리스 데이터 파이프라인입니다. Redshift Serverless는 선택적으로 짧게 검증하는 용도로만 사용합니다.

## 아키텍처

```mermaid
flowchart LR
    A[Open-Meteo API] --> B[Python Ingest]
    B --> C[S3 Raw JSON]
    C --> D[AWS Glue]
    D --> E[S3 Parquet]
    E --> F[Athena]
    F --> G[Analysis Result]
```

## 왜 이 구조인가

- Open-Meteo는 API 키 없이 사용할 수 있고 일본 좌표의 일별 날씨를 제공합니다.
- 원본 JSON은 그대로 보관하고, 정제본만 Parquet으로 만들어 재처리가 가능하게 했습니다.
- `date` 파티션으로 Athena의 스캔 범위를 줄였습니다.
- Redshift는 상시 운영이 아니라 Athena 결과와 비교하는 검증용으로만 사용합니다.

## 폴더 구조

```text
.
├── src/ingest.py                 # Open-Meteo 수집 및 S3 업로드
├── glue/weather_transform.py     # Glue Spark 정제 작업
├── athena/create_table.sql       # 외부 테이블 DDL
├── athena/sample_queries.sql     # 분석 쿼리 예시
├── infra/iam-policy.json         # 최소 권한 예시
├── .github/workflows/ingest.yml  # GitHub Actions + OIDC
└── docs/architecture.md          # 설계 메모
```

## 사전 준비

1. AWS 계정과 S3 버킷을 준비합니다.
2. 로컬에 Python 3.11 이상과 AWS CLI를 설치합니다.
3. AWS CLI로 자격 증명을 설정합니다.

```bash
aws configure
pip install -r requirements.txt
```

## 1. 수집 실행

```bash
export WEATHER_BUCKET=your-bucket-name
python src/ingest.py --past-days 7
```

성공하면 다음 경로에 NDJSON 파일이 생성됩니다.

```text
s3://your-bucket-name/raw/weather/date=2026-12-14/weather.json
```

## 2. Glue 작업 생성

AWS Glue 콘솔에서 Spark 작업을 만들고 스크립트 위치에 `glue/weather_transform.py`를 업로드합니다.

- 작업 이름: `weather-transform`
- IAM 역할: S3 읽기/쓰기 및 Glue Data Catalog 권한
- 글루 버전: Glue 4.0 이상
- 작업 파라미터:
  - `--RAW_PATH`: `s3://your-bucket-name/raw/weather/`
  - `--PROCESSED_PATH`: `s3://your-bucket-name/processed/weather/`

작업을 실행하면 `processed/weather/date=.../` 아래에 Parquet 파일이 생성됩니다.

## 3. Athena 테이블 생성

`athena/create_table.sql`의 버킷 이름을 본인 것으로 바꾼 뒤 Athena에서 실행합니다.

```sql
MSCK REPAIR TABLE weather;
```

그 다음 `athena/sample_queries.sql`의 쿼리를 실행합니다.

## 4. Redshift Serverless 단기 검증

Redshift Serverless는 쿼리가 실행될 때만 초당 과금되고 유휴 시 컴퓨팅 비용이 발생하지 않지만, 최소 60초 과금이 적용됩니다. 따라서 아래 순서를 권장합니다.

1. Athena에서 분석 결과를 먼저 확정합니다.
2. Redshift Serverless 워크그룹을 생성합니다.
3. Parquet 정제본을 `COPY`로 적재합니다.
4. 비교 쿼리 2~3개만 실행합니다.
5. 워크그룹을 삭제하거나 비활성화합니다.
6. AWS Budgets에 월 5~10달러 알림을 설정합니다.

예시 적재 명령은 다음과 같습니다.

```sql
COPY weather
FROM 's3://your-bucket-name/processed/weather/'
IAM_ROLE 'arn:aws:iam::123456789012:role/RedshiftCopyRole'
FORMAT AS PARQUET;
```

## 5. GitHub Actions

리포지토리 Settings > Secrets and variables > Actions에 다음 값을 추가합니다.

- `AWS_ROLE_ARN`: GitHub OIDC로 assume할 IAM 역할 ARN
- `WEATHER_BUCKET`: S3 버킷 이름

워크플로는 액세스 키를 저장하지 않고 OIDC로 임시 자격 증명을 받습니다.

## 비용 가드레일

- S3 수명 주기 규칙으로 원본 JSON을 30일 후 Glacier Instant Retrieval 등으로 이동
- Athena는 Parquet와 파티션 덕분에 스캔량이 작지만, 쿼리 전 `LIMIT`으로 확인
- Redshift Serverless는 검증 후 즉시 중지 또는 삭제
- AWS Budgets 알림 필수

## 면접에서 설명할 포인트

- 레거시 배치 작업을 클라우드의 원본/정제/서빙 계층으로 분리한 경험
- Parquet와 파티셔닝을 통한 스캔 비용 최적화
- Airflow 대신 EventBridge/GitHub Actions로 시작한 이유와 확장 계획
- Redshift를 상시 운영하지 않고 검증 목적으로만 사용한 비용 판단

## 다음 확장 아이디어

- EventBridge Scheduler로 매일 자동 수집
- Great Expectations 또는 dbt tests로 데이터 품질 검사
- CloudWatch 알람과 Slack 알림
- Terraform으로 S3, Glue, Athena 인프라 코드화

![Athena query result](docs/athena-result.png)

| 도시 | 평균 최고기온 | 평균 최저기온 |
|---|---:|---:|
| Naha | 25.2 | 22.1 |
| fukuoka | 16.7 | 13.0 |
| hiroshima | 15.8 | 10.9 |
| osaka | 15.3 | 10.3 |
| tokyo | 12.4 | 7.5 |
| sendai | 7.9 | 3.0 |
| sapporo | -0.9 | -7.8 |

# Design Decisions

- 원본 JSON은 재처리를 위해 그대로 보관
- Parquet와 date 파티션으로 Athena 스캔 비용 절감
- Redshift는 상시 운영 대신 단기 검증용으로만 사용
- GitHub Actions는 OIDC로 액세스 키 없이 인증

## Limitations

- 도시 목록이 코드에 하드코딩되어 있음
- 스키마 변경 감지와 데이터 품질 테스트가 없음
- 현재는 수동 실행 또는 GitHub Actions 스케줄에 의존

## Authentication

- 실습 환경에서 IAM OIDC provider 생성이 제한되어, GitHub Actions는
S3 업로드 권한만 가진 전용 IAM 사용자의 액세스 키를 GitHub Secrets로 주입한다.
- 운영 환경이라면 OIDC 기반 역할 assume으로 전환하는 것이 권장된다.

## Automation

GitHub Actions가 매일 00:00 UTC에 Open-Meteo 데이터를 수집해 S3에 업로드합니다.
수동 실행은 Actions 탭에서 `Run workflow`로 가능합니다.

![GitHub Actions success](docs/actions-success.png)

## Limitations

- IAM OIDC provider 생성이 제한된 실습 환경이라 GitHub Actions는
  S3 업로드 전용 IAM 사용자의 액세스 키를 GitHub Secrets로 사용합니다.
- 운영 환경에서는 OIDC 기반 역할 assume으로 전환해야 합니다.
- 도시 목록과 수집 기간이 코드에 하드코딩되어 있습니다.