# Backtest report for haldia

Selected model `forward-A-wall-auto+shallow-side-trend-mlp-level0.5-time0-height0.5`

Settings were selected using one-year forecasts through 2013. Selection scores use matched harmonic events. Final scoring includes missed and extra events. Each annual forecast uses only earlier gauge years, including for QC of the training record and calibration of error ranges. Level and height calibration uses forecasts issued from 2014. For timing, earlier model choices were replayed using only the observations available at each origin. The timing radius is the larger absolute-error quantile for target years through 2013 and later years. All intervals use a 90% absolute-error rank plus one standard error. Heights and levels use a year-block jackknife. Timing uses a stratified bootstrap of complete target years with 2000 draws. Within each season and tide state the three timing radii including their allowances are averaged. Each horizon is scored separately. If an early year lacks a full lead, the closest shorter lead is used. Coverage is empirical. Interval methods were revised after reviewing historical coverage. Final target years span 2020–2024. Later fits can use earlier completed years. The same tide may be forecast at multiple horizons. These years have been evaluated in earlier experiments. A fresh prospective check requires new gauge measurements.

A hit is within ±30 min and ±0.30 m of an event derived from QC-passed gauge readings.

## Final set, all horizons

```text
                                                          candidate  observed  joint_pct  time_mae_min  time_p95_min  time_bias_min  height_mae_m  height_p95_m  height_bias_m  missed  extra  hourly_rmse_m
forward-A-wall-auto+shallow-side-trend-mlp-level0.5-time0-height0.5     21156     90.717         8.896        23.467         -0.635         0.135         0.332         -0.007       0      0          0.195
                                                   current_pipeline     21156     87.285         9.439        24.586          0.418         0.148         0.367         -0.012       0      0          0.209
                                                         utide_only     21156     85.418        11.776        28.788         -6.707         0.151         0.364         -0.005       0      0          0.209
                                     A-wall-auto+shallow-side-trend     21156     88.429        10.381        26.459         -3.933         0.143         0.349         -0.003       0      0          0.201
```

## Final set by horizon

```text
 horizon                                                           candidate  observed  joint_pct  time_mae_min  time_p95_min  time_bias_min  height_mae_m  height_p95_m  height_bias_m  missed  extra  hourly_rmse_m
       1 forward-A-wall-auto+shallow-side-trend-mlp-level0.5-time0-height0.5      7052     90.457         8.829        23.260         -0.572         0.135         0.337         -0.006       0      0          0.195
       2 forward-A-wall-auto+shallow-side-trend-mlp-level0.5-time0-height0.5      7052     90.272         8.915        23.459         -0.654         0.137         0.337         -0.006       0      0          0.197
       3 forward-A-wall-auto+shallow-side-trend-mlp-level0.5-time0-height0.5      7052     91.421         8.944        23.625         -0.679         0.133         0.321         -0.008       0      0          0.192
       1                                                    current_pipeline      7052     87.748         9.334        24.241          1.389         0.144         0.361         -0.017       0      0          0.210
       2                                                    current_pipeline      7052     85.465         9.433        24.922          0.390         0.154         0.383         -0.007       0      0          0.210
       3                                                    current_pipeline      7052     88.642         9.551        24.644         -0.526         0.146         0.355         -0.011       0      0          0.207
       1                                                          utide_only      7052     85.224        11.746        28.789         -6.654         0.152         0.367         -0.006       0      0          0.210
       2                                                          utide_only      7052     85.111        11.786        28.759         -6.711         0.153         0.366         -0.005       0      0          0.210
       3                                                          utide_only      7052     85.919        11.798        28.780         -6.756         0.149         0.360         -0.006       0      0          0.207
       1                                      A-wall-auto+shallow-side-trend      7052     88.103        10.359        26.470         -3.896         0.143         0.351         -0.004       0      0          0.202
       2                                      A-wall-auto+shallow-side-trend      7052     88.188        10.385        26.418         -3.938         0.144         0.351         -0.003       0      0          0.202
       3                                      A-wall-auto+shallow-side-trend      7052     88.996        10.399        26.539         -3.966         0.141         0.343         -0.004       0      0          0.199
```

## Final set by season

```text
      season                                                           candidate  observed  joint_pct  time_mae_min  time_p95_min  time_bias_min  height_mae_m  height_p95_m  height_bias_m  missed  extra  hourly_rmse_m
         dry forward-A-wall-auto+shallow-side-trend-mlp-level0.5-time0-height0.5      5235     95.530         8.142        21.595         -1.072         0.108         0.274          0.003       0      0          0.155
     monsoon forward-A-wall-auto+shallow-side-trend-mlp-level0.5-time0-height0.5      7074     90.303         8.889        23.528         -0.648         0.132         0.344         -0.002       0      0          0.191
post_monsoon forward-A-wall-auto+shallow-side-trend-mlp-level0.5-time0-height0.5      5310     87.928         8.821        22.053         -0.089         0.158         0.360         -0.046       0      0          0.217
 pre_monsoon forward-A-wall-auto+shallow-side-trend-mlp-level0.5-time0-height0.5      3537     88.606        10.138        27.120         -0.779         0.147         0.337          0.030       0      0          0.219
         dry                                                    current_pipeline      5235     94.460         8.307        21.954          0.908         0.115         0.284         -0.007       0      0          0.178
     monsoon                                                    current_pipeline      7074     87.800         9.178        24.082          0.617         0.143         0.372         -0.007       0      0          0.205
post_monsoon                                                    current_pipeline      5310     80.377         9.485        23.495          0.124         0.182         0.415         -0.038       0      0          0.227
 pre_monsoon                                                    current_pipeline      3537     86.005        11.569        30.409         -0.265         0.156         0.353          0.013       0      0          0.230
         dry                                                          utide_only      5235     89.074        12.708        28.391         -9.273         0.130         0.332         -0.038       0      0          0.178
     monsoon                                                          utide_only      7074     87.348         9.883        26.000         -2.943         0.148         0.359          0.030       0      0          0.205
post_monsoon                                                          utide_only      5310     82.279        11.933        27.940         -8.431         0.169         0.402         -0.050       0      0          0.227
 pre_monsoon                                                          utide_only      3537     80.859        13.949        34.648         -7.850         0.163         0.363          0.038       0      0          0.230
         dry                                      A-wall-auto+shallow-side-trend      5235     92.455        10.625        26.162         -5.895         0.121         0.301         -0.001       0      0          0.163
     monsoon                                      A-wall-auto+shallow-side-trend      7074     88.945         9.559        25.124         -1.902         0.137         0.349         -0.002       0      0          0.197
post_monsoon                                      A-wall-auto+shallow-side-trend      5310     85.989        10.308        25.000         -4.721         0.161         0.384         -0.039       0      0          0.222
 pre_monsoon                                      A-wall-auto+shallow-side-trend      3537     85.100        11.774        31.150         -3.910         0.158         0.354          0.044       0      0          0.226
```

## Against the official tables (one year ahead)

```text
 test_year                                                           candidate  observed  joint_pct  time_mae_min  time_p95_min  time_bias_min  height_mae_m  height_p95_m  height_bias_m  missed  extra  hourly_rmse_m
      2024                                                     official_tables      1413     79.335        16.580        33.477         15.900         0.161         0.400         -0.119       0      0            NaN
      2024 forward-A-wall-auto+shallow-side-trend-mlp-level0.5-time0-height0.5      1414     91.938         7.778        20.711          0.631         0.135         0.330          0.019       0      0          0.194
      2024                                                    current_pipeline      1414     87.199         9.519        23.760          5.342         0.143         0.363         -0.044       0      0          0.205
      2024                                                          utide_only      1414     87.199         9.788        23.894         -5.112         0.148         0.372          0.021       0      0          0.205
      2024                                      A-wall-auto+shallow-side-trend      1414     89.887         8.766        22.954         -2.738         0.142         0.347          0.023       0      0          0.197
```

## Error-range coverage on the final set (%)

The target for 90% ranges is 88–92% coverage overall. Columns show all forecasts, each horizon and each season.

```text
                1     2     3   all   dry  monsoon  post_monsoon  pre_monsoon
output                                                                       
high_height  90.1  90.6  91.7  90.8  92.5     90.2          90.1         90.2
high_time    89.1  88.5  88.2  88.6  92.4     86.3          87.3         89.7
level        89.1  89.0  89.4  89.1  89.7     89.3          88.5         88.9
low_height   90.9  90.9  91.8  91.2  88.4     93.9          87.9         94.9
low_time     91.8  91.6  91.7  91.7  92.4     90.9          91.9         92.1
```

## Promotion checks against the current pipeline

- joint_better: PASS
- time_mae_not_worse: PASS
- height_mae_not_worse: PASS
- no_season_worse_than_1pp: PASS
- coverage_88_92: PASS
- beats_tables: PASS

Joint share difference: +3.43 points (95% interval +2.32 to +4.56).
Season differences (points): dry +1.1, pre_monsoon +2.6, monsoon +2.5, post_monsoon +7.6.
Against the official tables (points): 2024 +12.6.
Publishable horizons: [1, 2, 3].
Overall: PASSED.
