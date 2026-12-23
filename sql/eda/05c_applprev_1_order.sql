-- Is num_group1 = 0 the most recent previous application?
-- Window functions:
--   latest_date:      the latest creation date of the row's case
--   next_record_date: the creation date of the case's next record (num_group1 + 1)

WITH ordered AS (
    SELECT case_id,
           num_group1,
           creationdate_885d,
           MAX(creationdate_885d)  OVER (PARTITION BY case_id)                    AS latest_date,
           LEAD(creationdate_885d) OVER (PARTITION BY case_id ORDER BY num_group1) AS next_record_date
    FROM raw.applprev_1
)
SELECT
    -- among record 0 rows with a date: share that hold their case's latest date
    AVG((creationdate_885d = latest_date)::int)
        FILTER (WHERE num_group1 = 0 AND creationdate_885d IS NOT NULL)::double precision
                                                                AS share_record_0_is_latest,
    -- among consecutive pairs with dates: share where the date does not increase
    AVG((creationdate_885d >= next_record_date)::int)
        FILTER (WHERE creationdate_885d IS NOT NULL
                  AND next_record_date IS NOT NULL)::double precision
                                                                AS share_dates_not_increasing
FROM ordered;