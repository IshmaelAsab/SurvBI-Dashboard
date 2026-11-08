-- Subscribers fact with helper columns; excludes data-quality rows (see dq_exclusions.sql).
SELECT SubscriberId, RatePlan, CAST(MonthlyFee AS decimal(10, 2)) AS MonthlyFee, Market, Channel,
       StartDate, StopDate, StopType, Tenure, IsActive,
       1 - IsActive AS StopFlag,
       CASE WHEN StartDate >= '2004-01-01' THEN 0 ELSE DATEDIFF(day, StartDate, '2004-01-01') END AS EntryTenure,
       CASE WHEN StartDate < '2004-01-01' THEN 1 ELSE 0 END AS IsLeftTruncated,
       YEAR(StartDate) AS StartYear,
       CASE WHEN YEAR(StartDate) < 2000 THEN 1999 WHEN YEAR(StartDate) < 2002 THEN 2001
            WHEN YEAR(StartDate) < 2004 THEN 2003 ELSE YEAR(StartDate) END AS StartCohortKey,
       CASE WHEN MonthlyFee < 30 THEN 1 WHEN MonthlyFee < 40 THEN 2 WHEN MonthlyFee < 50 THEN 3
            WHEN MonthlyFee < 70 THEN 4 WHEN MonthlyFee < 100 THEN 5 ELSE 6 END AS FeeBandKey,
       CAST(FLOOR(Tenure / 30.4) AS int) AS TenureMonth,
       CASE StopType WHEN 'V' THEN 'Voluntary' WHEN 'I' THEN 'Involuntary' WHEN 'M' THEN 'Migration' ELSE 'Active' END AS StopTypeName
FROM dbo.Subscribers
WHERE StartDate IS NOT NULL AND Tenure >= 0
