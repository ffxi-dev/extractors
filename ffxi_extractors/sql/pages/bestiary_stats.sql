-- A mob page's Estimated stats block (mob_stats): a row per level, stat, and method, with its label (exact
-- fit, model fit, statistical range, bound), the estimate or the range, the samples and captures behind it,
-- the bar it needs (sufficient false: the page says insufficient data), what it assumes, and up to 3
-- packets in Lens; then the captures that would settle a stat (mob_stats_wanted), kind wanted, the method
-- in name, the advice in assumes.
SELECT * FROM (
SELECT 'stat' AS kind, stat, method, label, level, est, lo, hi, n, captures, bar, sufficient, assumes, proofs
FROM mob_stats WHERE zone_id = {zone:Int64} AND mob_name = {name:String}
UNION ALL
SELECT 'wanted', stat, method, kind, level, NULL, NULL, NULL, have, 0, bar, false, capture, []
FROM mob_stats_wanted WHERE zone_id = {zone:Int64} AND mob_name = {name:String})
ORDER BY kind, stat, sufficient DESC, method, level
