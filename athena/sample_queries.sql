-- 1. 도시별 평균 최고기온
SELECT city,
       round(avg(temp_max), 1) AS avg_temp_max,
       round(avg(temp_min), 1) AS avg_temp_min
FROM weather
WHERE date >= '2026-01-01'
GROUP BY city
ORDER BY avg_temp_max DESC;

-- 2. 비가 가장 많이 온 날
SELECT date, city, round(precipitation, 1) AS precipitation
FROM weather
WHERE precipitation IS NOT NULL
ORDER BY precipitation DESC
LIMIT 10;

-- 3. 도시별 강수일 비율
SELECT city,
       round(100.0 * sum(CASE WHEN precipitation > 0 THEN 1 ELSE 0 END) / count(*), 1) AS rainy_day_pct
FROM weather
GROUP BY city
ORDER BY rainy_day_pct DESC;
