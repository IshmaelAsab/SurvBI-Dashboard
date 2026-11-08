-- Survival Curve: life table per window x compare-by group x tenure day (prefix: _base.sql).
-- Per-row terms are accumulated in DAX (running sums over tenure) into survival, Greenwood CI,
-- Nelson-Aalen cumulative hazard and cumulative incidence by stop reason.
, si AS (   -- aggregate to segment x tenure first (about 2M rows) so the grouping sets stay cheap
    SELECT WindowKey, Market, Channel, RatePlan, FeeBandKey, StartCohortKey, Tenure,
           SUM(Entries) AS Entries, SUM(StopsV) AS StopsV, SUM(StopsI) AS StopsI, SUM(StopsM) AS StopsM, SUM(Censored) AS Censored
    FROM ev
    GROUP BY WindowKey, Market, Channel, RatePlan, FeeBandKey, StartCohortKey, Tenure
),
agg AS (
    SELECT WindowKey, Tenure,
           CASE WHEN GROUPING(Market) = 0 AND GROUPING(Channel) = 0 THEN 'Market x Channel'
                WHEN GROUPING(Market) = 0 THEN 'Market' WHEN GROUPING(Channel) = 0 THEN 'Channel'
                WHEN GROUPING(RatePlan) = 0 THEN 'Rate Plan' WHEN GROUPING(FeeBandKey) = 0 THEN 'Fee Band'
                WHEN GROUPING(StartCohortKey) = 0 THEN 'Start Cohort' ELSE 'All' END AS GroupDim,
           CASE WHEN GROUPING(Market) = 0 AND GROUPING(Channel) = 0 THEN Market + ' | ' + Channel
                WHEN GROUPING(Market) = 0 THEN Market WHEN GROUPING(Channel) = 0 THEN Channel
                WHEN GROUPING(RatePlan) = 0 THEN RatePlan
                WHEN GROUPING(FeeBandKey) = 0 THEN CHOOSE(FeeBandKey, 'Under $30', '$30-$39', '$40-$49', '$50-$69', '$70-$99', '$100+')
                WHEN GROUPING(StartCohortKey) = 0 THEN CASE StartCohortKey WHEN 1999 THEN 'Before 2000' WHEN 2001 THEN '2000-2001'
                                                        WHEN 2003 THEN '2002-2003' ELSE CAST(StartCohortKey AS varchar(4)) END
                ELSE 'All' END AS GroupMember,
           SUM(Entries) AS Entries, SUM(StopsV) AS StopsV, SUM(StopsI) AS StopsI, SUM(StopsM) AS StopsM,
           SUM(StopsV + StopsI + StopsM) AS Stops, SUM(Censored) AS Censored
    FROM si
    GROUP BY WindowKey, Tenure, GROUPING SETS ((), (Market), (Channel), (RatePlan), (FeeBandKey), (StartCohortKey), (Market, Channel))
),
r AS (
    SELECT *, GroupDim + '|' + GroupMember AS GroupKey,
           SUM(Entries) OVER (PARTITION BY WindowKey, GroupDim, GroupMember ORDER BY Tenure ROWS UNBOUNDED PRECEDING)
         - SUM(Stops + Censored) OVER (PARTITION BY WindowKey, GroupDim, GroupMember ORDER BY Tenure ROWS UNBOUNDED PRECEDING)
         + Stops + Censored AS AtRisk
    FROM agg
),
hz AS (
    SELECT *,
           -- float division (decimal division would truncate the hazard to 12 decimals; defect D-03)
           CASE WHEN AtRisk > 0 THEN CAST(Stops AS float) / AtRisk END AS Hazard,
           CASE WHEN AtRisk > Stops THEN LOG(1e0 - CAST(Stops AS float) / AtRisk) END AS LogSurvTerm,
           CASE WHEN AtRisk > 0 AND Stops >= AtRisk THEN 1 ELSE 0 END AS ZeroFlag,
           CASE WHEN AtRisk > Stops THEN CAST(Stops AS float) / (CAST(AtRisk AS float) * (AtRisk - Stops)) END AS GreenwoodTerm
    FROM r
),
sv AS (
    SELECT *,
           CASE WHEN SUM(ZeroFlag) OVER (PARTITION BY WindowKey, GroupKey ORDER BY Tenure ROWS UNBOUNDED PRECEDING) > 0 THEN 0e0
                ELSE EXP(SUM(ISNULL(LogSurvTerm, 0)) OVER (PARTITION BY WindowKey, GroupKey ORDER BY Tenure ROWS UNBOUNDED PRECEDING)) END AS Survival
    FROM hz
),
fin AS (
    SELECT *,
           LAG(Survival, 1, 1e0) OVER (PARTITION BY WindowKey, GroupKey ORDER BY Tenure) AS SurvivalPrior,
           LEAD(Tenure) OVER (PARTITION BY WindowKey, GroupKey ORDER BY Tenure) AS NextTenure
    FROM sv
),
ci AS (
    SELECT *,
           CASE WHEN AtRisk > 0 THEN SurvivalPrior * StopsV / AtRisk ELSE 0e0 END AS CifTermV,
           CASE WHEN AtRisk > 0 THEN SurvivalPrior * StopsI / AtRisk ELSE 0e0 END AS CifTermI,
           CASE WHEN AtRisk > 0 THEN SurvivalPrior * StopsM / AtRisk ELSE 0e0 END AS CifTermM
    FROM fin
)
-- Running totals (ROWS, not RANGE: one row per tenure) so report visuals read values directly instead of re-summing in DAX.
SELECT WindowKey, GroupDim, GroupMember, GroupKey, Tenure, NextTenure, Entries, AtRisk, Stops, StopsV, StopsI, StopsM, Censored,
       Hazard, LogSurvTerm, ZeroFlag, GreenwoodTerm, Survival, SurvivalPrior, CifTermV, CifTermI, CifTermM,
       SUM(ISNULL(Hazard, 0)) OVER (PARTITION BY WindowKey, GroupKey ORDER BY Tenure ROWS UNBOUNDED PRECEDING) AS CumHazard,
       SUM(ISNULL(GreenwoodTerm, 0)) OVER (PARTITION BY WindowKey, GroupKey ORDER BY Tenure ROWS UNBOUNDED PRECEDING) AS CumGreenwood,
       SUM(CifTermV) OVER (PARTITION BY WindowKey, GroupKey ORDER BY Tenure ROWS UNBOUNDED PRECEDING) AS CifV,
       SUM(CifTermI) OVER (PARTITION BY WindowKey, GroupKey ORDER BY Tenure ROWS UNBOUNDED PRECEDING) AS CifI,
       SUM(CifTermM) OVER (PARTITION BY WindowKey, GroupKey ORDER BY Tenure ROWS UNBOUNDED PRECEDING) AS CifM
FROM ci
