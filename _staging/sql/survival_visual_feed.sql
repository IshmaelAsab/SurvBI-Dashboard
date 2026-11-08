-- Survival Visual Feed: weighted rows for the custom survival visual (window 'All', months of 30.4 days) (prefix: _base.sql).
-- One row per compare-by group x entry month x tenure month x stop flag, with Count. Filter to one GroupDim per visual.
, m AS (
    SELECT Market, Channel, RatePlan, FeeBandKey, StartCohortKey,
           CAST(FLOOR(EntryT / 30.4) AS int) AS EntryMonth, CAST(FLOOR(ExitT / 30.4) AS int) AS TenureMonth,
           CASE WHEN EventType IS NULL THEN 0 ELSE 1 END AS StopFlag
    FROM obs WHERE WindowKey = 'All'
),
g AS (
    SELECT CASE WHEN GROUPING(Market) = 0 THEN 'Market' WHEN GROUPING(Channel) = 0 THEN 'Channel'
                WHEN GROUPING(RatePlan) = 0 THEN 'Rate Plan' WHEN GROUPING(FeeBandKey) = 0 THEN 'Fee Band'
                WHEN GROUPING(StartCohortKey) = 0 THEN 'Start Cohort' ELSE 'All' END AS GroupDim,
           CASE WHEN GROUPING(Market) = 0 THEN Market WHEN GROUPING(Channel) = 0 THEN Channel
                WHEN GROUPING(RatePlan) = 0 THEN RatePlan
                WHEN GROUPING(FeeBandKey) = 0 THEN CHOOSE(FeeBandKey, 'Under $30', '$30-$39', '$40-$49', '$50-$69', '$70-$99', '$100+')
                WHEN GROUPING(StartCohortKey) = 0 THEN CASE StartCohortKey WHEN 1999 THEN 'Before 2000' WHEN 2001 THEN '2000-2001'
                                                        WHEN 2003 THEN '2002-2003' ELSE CAST(StartCohortKey AS varchar(4)) END
                ELSE 'All' END AS GroupMember,
           EntryMonth, TenureMonth, StopFlag, COUNT(*) AS SubscriberCount
    FROM m
    GROUP BY EntryMonth, TenureMonth, StopFlag, GROUPING SETS ((), (Market), (Channel), (RatePlan), (FeeBandKey), (StartCohortKey))
)
SELECT ROW_NUMBER() OVER (ORDER BY GroupDim, GroupMember, EntryMonth, TenureMonth, StopFlag) AS FeedRowId,
       GroupDim, GroupMember, GroupDim + '|' + GroupMember AS GroupKey, EntryMonth, TenureMonth, StopFlag,
       CASE StopFlag WHEN 1 THEN 'Stopped' ELSE 'Active' END AS StopStatus, SubscriberCount
FROM g
