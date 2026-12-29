# References and use of AI

## Is the weather correction a published model?

No single published model was followed. The correction combines established methods and known physics, listed below. The
locations, averaging periods and settings were chosen for this project by testing on 2013–2019.

## References

**Method**

- Hoerl, A. E., and Kennard, R. W. (1970). Ridge regression: Biased estimation for nonorthogonal problems. *Technometrics*, 12,
  55–67. [doi:10.1080/00401706.1970.10488634](https://doi.org/10.1080/00401706.1970.10488634)
- Tadesse, M., Wahl, T., and Cid, A. (2020). Data-driven modeling of global storm surges. *Frontiers in Marine Science*, 7.
  [doi:10.3389/fmars.2020.00260](https://doi.org/10.3389/fmars.2020.00260). An example of predicting surge from wind and
  pressure with statistical models.
- Codiga, D. L. (2011). *Unified tidal analysis and prediction using the UTide Matlab functions*. Technical Report 2011-01,
  Graduate School of Oceanography, University of Rhode Island. The tide model uses the Python version of UTide.

**Weather, sea level and tide times**

- Clarke, A. J., and Liu, X. (1994). Interannual sea level in the northern and eastern Indian Ocean. *Journal of Physical
  Oceanography*, 24, 1224–1235.
- Han, W., and Webster, P. J. (2002). Forcing mechanisms of sea level interannual variability in the Bay of Bengal. *Journal of
  Physical Oceanography*, 32, 216–239.
- Horsburgh, K. J., and Wilson, C. (2007). Tide-surge interaction and its role in the distribution of surge residuals in the
  North Sea. *Journal of Geophysical Research: Oceans*, 112.
  [doi:10.1029/2006JC004033](https://doi.org/10.1029/2006JC004033)
- Vialard, J., and others (2009). Intraseasonal response of the northern Indian Ocean coastal waveguide to the Madden-Julian
  Oscillation. *Geophysical Research Letters*, 36. [doi:10.1029/2009GL038450](https://doi.org/10.1029/2009GL038450)
- Wunsch, C., and Stammer, D. (1997). Atmospheric loading and the oceanic "inverted barometer" effect. *Reviews of Geophysics*,
  35, 79–107. [doi:10.1029/96RG03037](https://doi.org/10.1029/96RG03037)

**Data**

- Hersbach, H., and others (2020). The ERA5 global reanalysis. *Quarterly Journal of the Royal Meteorological Society*, 146,
  1999–2049. [doi:10.1002/qj.3803](https://doi.org/10.1002/qj.3803)
- Zhou, X., and others (2022). The development of the NCEP Global Ensemble Forecast System version 12. *Weather and Forecasting*,
  37, 1069–1084. [doi:10.1175/WAF-D-21-0112.1](https://doi.org/10.1175/WAF-D-21-0112.1)

These papers support the general method and physics. They do not test this forecast, and their results are not evidence of its
accuracy at Haldia. That evidence is in [Testing and results](03-testing-and-results.md).

## Use of AI

An AI assistant was used in this work. It suggested the weather correction and other approaches, wrote code, ran the tests, and
drafted this report. The references were collected after the method was built, to show the published work behind it.

The accuracy figures come from running the code in this repository on real gauge readings. They can be checked with the commands
in [Running and reproducing](06-running-and-reproducing.md).
