"""Open-Meteo에서 일본 주요 도시 날씨를 수집해 S3에 NDJSON으로 저장한다."""

import argparse
import json
import os
from datetime import datetime, timezone, timedelta
from typing import Any

import boto3
import requests
from botocore.exceptions import BotoCoreError, ClientError

CITIES = {
    "tokyo": (35.6762, 139.6503),
    "osaka": (34.6937, 135.5023),
    "sapporo": (43.0618, 141.3545),
    "fukuoka": (33.5904, 130.4017),
    "naha": (26.2124, 127.6809),
    "sendai": (38.2682, 140.8694),
    "hiroshima": (34.3853, 132.4553),
}

API_URL = "https://api.open-meteo.com/v1/forecast"
JST = timezone(timedelta(hours=9))


def fetch_city(name: str, lat: float, lon: float, past_days: int) -> dict[str, Any]:
    params = {
        "latitude": lat,
        "longitude": lon,
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
        "timezone": "Asia/Tokyo",
        "past_days": past_days,
        "forecast_days": 1,
    }
    response = requests.get(API_URL, params=params, timeout=30)
    response.raise_for_status()
    return {
        "city": name,
        "latitude": lat,
        "longitude": lon,
        "fetched_at": datetime.now(JST).isoformat(),
        "payload": response.json(),
    }


def to_ndjson(records: list[dict[str, Any]]) -> bytes:
    lines = [json.dumps(record, ensure_ascii=False) for record in records]
    return ("\n".join(lines) + "\n").encode("utf-8")


def upload(bucket: str, key: str, body: bytes) -> None:
    s3 = boto3.client("s3")
    s3.put_object(
        Bucket=bucket,
        Key=key,
        Body=body,
        ContentType="application/x-ndjson",
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bucket", default=os.getenv("WEATHER_BUCKET"))
    parser.add_argument("--past-days", type=int, default=7)
    parser.add_argument("--prefix", default="raw/weather")
    args = parser.parse_args()

    if not args.bucket:
        raise SystemExit("S3 버킷을 지정하세요: --bucket 또는 WEATHER_BUCKET 환경 변수")

    records = []
    for name, (lat, lon) in CITIES.items():
        try:
            records.append(fetch_city(name, lat, lon, args.past_days))
        except requests.RequestException as exc:
            print(f"[WARN] {name} 수집 실패: {exc}")

    if not records:
        raise SystemExit("수집된 데이터가 없습니다.")

    today = datetime.now(JST).date().isoformat()
    key = f"{args.prefix}/date={today}/weather.json"

    try:
        upload(args.bucket, key, to_ndjson(records))
    except (BotoCoreError, ClientError) as exc:
        raise SystemExit(f"S3 업로드 실패: {exc}") from exc

    print(f"uploaded s3://{args.bucket}/{key} ({len(records)} cities)")


if __name__ == "__main__":
    main()
