"""LaTeX cells that keep sign, true zero, and missing results distinct."""

import math


MISSING = r'\textemdash{}'


def quantity(value, *, scale=1, places=2, signed=False):
    """Return a LaTeX math cell for a finite value, or a dash for explicit None.

    ``scale`` converts to the units printed in the column header. A nonzero
    value that would round to zero uses visible scientific notation instead.
    ``places`` is decimal places, not significant digits.
    """
    if value is None:
        return MISSING
    if scale <= 0 or not math.isfinite(scale) or places < 0:
        raise ValueError('scale must be positive and finite; places nonnegative')
    unscaled = float(value)
    scaled = unscaled * scale
    if not math.isfinite(scaled) or (unscaled != 0 and scaled == 0):
        raise ValueError('expected a finite, representable number or explicit None')
    if scaled == 0:
        return '$' + f'{0:.{places}f}' + '$'
    sign = '-' if scaled < 0 else '+' if signed else ''
    fixed = f'{abs(scaled):.{places}f}'
    if float(fixed) == 0:
        mantissa, exponent = f'{abs(scaled):.2e}'.split('e')
        fixed = rf'{mantissa}\times 10^{{{int(exponent)}}}'
    return f'${sign}{fixed}$'


def bounds(lower, upper, **kwargs):
    """Return a closed interval (pointwise MC or other type named in header)."""
    if lower is None and upper is None:
        return MISSING
    if lower is None or upper is None or lower > upper:
        raise ValueError('interval requires an ordered pair or two missing bounds')
    low, high = (quantity(x, **kwargs)[1:-1] for x in (lower, upper))
    return f'$[{low},\,{high}]$'
