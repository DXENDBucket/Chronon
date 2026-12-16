"""Exact sign randomization for paired blocks and partially observed event counts.

One fair, independent sign per block. All observations in a block switch together.
The test statistic is the absolute sum of the signed block differences. Work in
integer units to keep boundary ties exact. See experiments/28/proof.md.
"""
from fractions import Fraction


def tail(differences):
    """Two-sided probability under all sign flips, including the original assignment."""
    values=tuple(differences)
    if not values or any(type(d) is not int for d in values):
        raise ValueError("expected integer block differences")
    observed=abs(sum(values))
    if not observed:
        return Fraction(1)
    # Zero blocks multiply both counts by two. Symmetry lets us fix the first
    # nonzero sign, and use one subset sum for each remaining set of flips.
    nonzero=[d for d in values if d]
    totals=[sum(values)]
    for d in nonzero[1:]:
        totals+=[x-2*d for x in totals]
    return Fraction(sum(abs(x)>=observed for x in totals),len(totals))


def bounds(lower,upper):
    """Sharp min and max of tail() over a product of inclusive integer intervals.

    For positive observed sums, tail is twice the fraction of subsets with
    nonpositive sum. Raising any coordinate cannot increase that fraction.
    For negative sums the order reverses. Crossing zero permits a total of
    exactly zero because every intermediate integer is feasible.
    """
    lo,hi=tuple(lower),tuple(upper)
    if not lo or len(lo)!=len(hi) or any(type(a) is not int or type(b) is not int or a>b for a,b in zip(lo,hi)):
        raise ValueError("expected one integer interval per block")
    left,right=tail(lo),tail(hi)
    return min(left,right),Fraction(1) if sum(lo)<=0<=sum(hi) else max(left,right)
