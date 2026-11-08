-- Data-quality register: subscribers excluded from all analysis.
SELECT SubscriberId, RatePlan, MonthlyFee, Market, Channel, StartDate, StopDate, StopType, Tenure, IsActive,
       CASE WHEN StartDate IS NULL THEN 'Missing start date' ELSE 'Stop before start (negative tenure)' END AS ExclusionReason
FROM dbo.Subscribers
WHERE StartDate IS NULL OR Tenure < 0
