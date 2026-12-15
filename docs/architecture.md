# 설계 메모

## 레이어

- Raw: Open-Meteo 응답을 손대지 않고 NDJSON으로 보관
- Processed: Glue가 도시/날짜 단위로 평탄화한 Parquet
- Serving: Athena 외부 테이블, 필요 시 Redshift Serverless

## 파티션

`date=YYYY-MM-DD` 형식의 Hive 스타일 파티션을 사용한다. Athena에서 날짜 조건을 주면 해당 파티션만 스캔한다.

## 장애 대응

- 도시별 수집 실패는 경고만 남기고 나머지 도시는 계속 진행
- 전체 도시가 실패하면 작업을 실패시켜 GitHub Actions에서 알 수 있게 함
- Glue 작업은 `date`가 null인 행을 제거

## 보안

- GitHub Actions는 OIDC로 IAM 역할을 assume
- 액세스 키를 리포지토리에 저장하지 않음
- S3 버킷은 퍼블릭 액세스 차단
