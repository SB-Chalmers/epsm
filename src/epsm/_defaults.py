# SPDX-License-Identifier: MIT
"""Defaults shared by ``evaluate`` and ``Portfolio.evaluate``."""

#: First and last calendar year of the assessment when ``period`` is not given: 50 years
#: from 2027. A period given as a number of years starts in the same first year. It is a
#: fixed year, not "next year", so the same call gives the same rows whenever it is run.
DEFAULT_PERIOD = (2027, 2076)
