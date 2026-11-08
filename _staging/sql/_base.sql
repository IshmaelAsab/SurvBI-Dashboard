-- Shared CTEs: valid subscribers, observation windows and one entry + one exit event per subscriber per window.
-- Window [W0, W1]: subscriber observed from tenure EntryT = max(0, W0 - StartDate) to ExitT = min(Tenure, W1 - StartDate).
-- A stop is an event only when StopDate falls inside the window; otherwise the subscriber is censored at ExitT.
-- 'Naive' ignores left truncation (everyone observed from tenure 0) and exists only for bias comparison.
-- Risk-set convention: a subscriber is at risk at tenure t when EntryT <= t <= ExitT.
WITH w AS (
    SELECT * FROM (VALUES
        ('All',   CAST('2004-01-01' AS date), CAST('2006-12-28' AS date)),
        ('2004',  CAST('2004-01-01' AS date), CAST('2004-12-31' AS date)),
        ('2005',  CAST('2005-01-01' AS date), CAST('2005-12-31' AS date)),
        ('2006',  CAST('2006-01-01' AS date), CAST('2006-12-28' AS date)),
        ('Naive', CAST('1900-01-01' AS date), CAST('2006-12-28' AS date))
    ) v (WindowKey, W0, W1)
),
s AS (
    SELECT SubscriberId, Market, Channel, RatePlan, StartDate, StopDate, StopType, Tenure,
           CAST(MonthlyFee AS float) AS Fee,
           CASE WHEN MonthlyFee < 30 THEN 1 WHEN MonthlyFee < 40 THEN 2 WHEN MonthlyFee < 50 THEN 3
                WHEN MonthlyFee < 70 THEN 4 WHEN MonthlyFee < 100 THEN 5 ELSE 6 END AS FeeBandKey,
           CASE WHEN YEAR(StartDate) < 2000 THEN 1999 WHEN YEAR(StartDate) < 2002 THEN 2001
                WHEN YEAR(StartDate) < 2004 THEN 2003 ELSE YEAR(StartDate) END AS StartCohortKey
    FROM dbo.Subscribers
    WHERE StartDate IS NOT NULL AND Tenure >= 0
),
obs AS (
    SELECT w.WindowKey, s.Market, s.Channel, s.RatePlan, s.FeeBandKey, s.StartCohortKey, s.Fee,
           CASE WHEN s.StartDate >= w.W0 THEN 0 ELSE DATEDIFF(day, s.StartDate, w.W0) END AS EntryT,
           CASE WHEN s.StopDate IS NOT NULL AND s.StopDate <= w.W1 THEN s.Tenure
                ELSE DATEDIFF(day, s.StartDate, w.W1) END AS ExitT,
           CASE WHEN s.StopDate IS NOT NULL AND s.StopDate <= w.W1 THEN s.StopType END AS EventType
    FROM s CROSS JOIN w
    WHERE s.StartDate <= w.W1 AND (s.StopDate IS NULL OR s.StopDate >= w.W0)
),
ev AS (
    SELECT WindowKey, Market, Channel, RatePlan, FeeBandKey, StartCohortKey, EntryT AS Tenure,
           1 AS Entries, 0 AS StopsV, 0 AS StopsI, 0 AS StopsM, 0 AS Censored,
           Fee AS FeeEntries, Fee * Fee AS FeeSqEntries, 0e0 AS FeeExits, 0e0 AS FeeSqExits, 0e0 AS FeeStops, 0e0 AS FeeSqStops
    FROM obs
    UNION ALL
    SELECT WindowKey, Market, Channel, RatePlan, FeeBandKey, StartCohortKey, ExitT,
           0, CASE WHEN EventType = 'V' THEN 1 ELSE 0 END, CASE WHEN EventType = 'I' THEN 1 ELSE 0 END,
           CASE WHEN EventType = 'M' THEN 1 ELSE 0 END, CASE WHEN EventType IS NULL THEN 1 ELSE 0 END,
           0e0, 0e0, Fee, Fee * Fee,
           CASE WHEN EventType IS NOT NULL THEN Fee ELSE 0e0 END, CASE WHEN EventType IS NOT NULL THEN Fee * Fee ELSE 0e0 END
    FROM obs
)
