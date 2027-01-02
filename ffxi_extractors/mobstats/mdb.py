"""Magic Defense Bonus from Quick Draw: quickdraw.fill's estimates (quickdraw_mdb), as mob_stats rows."""

from ffxi_extractors import store
from ffxi_extractors.mobstats.common import BOUND, EXACT, row

BAR = 2  # shots the estimate fits exactly
ASSUMES = ("Quick Draw damage, FFO's order: floor(floor(floor(S x (1 + day and weather)) x (100 + MAB)"
           " / (100 + MDB)) / resist); each shooter and outfit anchored on mobs other than NMs taken as"
           " MDB 0")  # fmt: skip
POST = "; since 2025-08-12 Quick Draw obeys a mob's damage taken reduction, which reads as more MDB"
SQL = ("SELECT zone_id, mob_name, est, lo, hi, shots, exact, captures, post_patch, ambiguous, proofs"
       " FROM quickdraw_mdb ORDER BY zone_id, mob_name")  # fmt: skip


def solve(con) -> list[dict]:
    out = []
    for zone, name, est, lo, hi, shots, exact, caps, post, ambiguous, proofs in store.rows(con, SQL):
        out.append(row(zone, name, None, "mdb", "quickdraw", BOUND if ambiguous else EXACT,
                       est=None if ambiguous else est, lo=lo, hi=hi, n=shots, captures=caps, bar=BAR,
                       sufficient=not ambiguous and exact >= BAR, assumes=ASSUMES + (POST if post else ""),
                       proofs=proofs))  # fmt: skip
    return out
