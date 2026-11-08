-- Survival Input: exact risk-set counts by window x segment x tenure day (prefix: _base.sql).
-- In DAX: AtRisk(t) = SUM(Entries, tenure <= t) - SUM(Stops + Censored, tenure < t); Hazard(t) = Stops(t) / AtRisk(t).
SELECT WindowKey, Market, Channel, RatePlan, FeeBandKey, StartCohortKey, Tenure,
       SUM(Entries) AS Entries, SUM(StopsV) AS StopsV, SUM(StopsI) AS StopsI, SUM(StopsM) AS StopsM,
       SUM(StopsV + StopsI + StopsM) AS Stops, SUM(Censored) AS Censored,
       SUM(FeeEntries) AS FeeEntries, SUM(FeeSqEntries) AS FeeSqEntries, SUM(FeeExits) AS FeeExits,
       SUM(FeeSqExits) AS FeeSqExits, SUM(FeeStops) AS FeeStops, SUM(FeeSqStops) AS FeeSqStops
FROM ev
GROUP BY WindowKey, Market, Channel, RatePlan, FeeBandKey, StartCohortKey, Tenure
