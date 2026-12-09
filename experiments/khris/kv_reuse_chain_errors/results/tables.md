Reference (Phase A, FULL): success 47/60 = 0.783, Wilson [0.6638, 0.8688], own degenerate 0.3086, cost/episode 10828.8

### 2×2 per method

| Method | Cell | Task success [Wilson] | McNemar p vs ref (T→F / F→T) | Clean call match [cluster CI] | Degenerate: of all decisions; of mismatches · clean: of mismatches | Own degenerate rate after 1st call | Cost (per decision or per episode) |
|---|---|---|---|---|---|---|---|
| PC_H | TF-EXACT | — (replay) | — | 158/186 = 0.849 [0.8137, 0.8844] | 26/269 = 0.097; 26/53 = 0.491 · clean 26/28 = 0.929 | — | 454.4 / decision |
| PC_H | TF-CHAIN | — (replay) | — | 153/186 = 0.823 [0.7755, 0.866] | 34/269 = 0.126; 34/59 = 0.576 · clean 31/33 = 0.939 | — | 454.4 / decision |
| PC_H | OWN-EXACT | 47/60 = 0.783 [0.6638, 0.8688] | 1.0 (5 / 5) | — | — | 0.4559 | 4476.9 / episode (+11346.8 harness) |
| PC_H | OWN-CHAIN | 33/60 = 0.550 [0.4249, 0.6691] | 0.0001 (14 / 0) | — | — | 0.5047 | 4338.0 / episode |
| CB15_H | TF-EXACT | — (replay) | — | 158/186 = 0.849 [0.8155, 0.8837] | 27/269 = 0.100; 27/45 = 0.600 · clean 27/28 = 0.964 | — | 553.1 / decision |
| CB15_H | TF-CHAIN | — (replay) | — | 157/186 = 0.844 [0.7935, 0.8933] | 32/269 = 0.119; 32/52 = 0.615 · clean 28/29 = 0.966 | — | 553.1 / decision |
| CB15_H | OWN-EXACT | 47/60 = 0.783 [0.6638, 0.8688] | 1.0 (5 / 5) | — | — | 0.4156 | 4878.9 / episode (+10649.7 harness) |
| CB15_H | OWN-CHAIN | 39/60 = 0.650 [0.5236, 0.7583] | 0.0215 (9 / 1) | — | — | 0.4335 | 4806.6 / episode |
| EPIC128_H | TF-EXACT | — (replay) | — | 168/186 = 0.903 [0.866, 0.9372] | 15/269 = 0.056; 15/34 = 0.441 · clean 15/18 = 0.833 | — | 582.4 / decision |
| EPIC128_H | TF-CHAIN | — (replay) | — | 165/186 = 0.887 [0.8438, 0.9267] | 20/269 = 0.074; 20/45 = 0.444 · clean 18/21 = 0.857 | — | 582.4 / decision |
| EPIC128_H | OWN-EXACT | 51/60 = 0.850 [0.7389, 0.919] | 0.2188 (1 / 5) | — | — | 0.3322 | 4706.9 / episode (+9758.8 harness) |
| EPIC128_H | OWN-CHAIN | 44/60 = 0.733 [0.6099, 0.8287] | 0.4531 (5 / 2) | — | — | 0.3511 | 4572.2 / episode |

### Attribution (success-rate differences, paired bootstrap over 60 episodes)

| Method | Δ_prop = ref − OWN-EXACT | Δ_comp = OWN-EXACT − OWN-CHAIN | TF-CHAIN − TF-EXACT (clean match) | Decision |
|---|---|---|---|---|
| PC_H | +0.000 [-0.100, +0.100] | +0.233 [+0.117, +0.350] | -0.027 [-0.058, +0.005] | other: report as observed, claim neither |
| CB15_H | +0.000 [-0.100, +0.100] | +0.133 [+0.033, +0.233] | -0.005 [-0.041, +0.029] | other: report as observed, claim neither |
| EPIC128_H | -0.067 [-0.150, +0.000] | +0.117 [+0.017, +0.217] | -0.016 [-0.040, +0.005] | other: report as observed, claim neither |
| pooled | -0.022 [-0.111, +0.056] | +0.161 [+0.078, +0.250] | -0.016 [-0.040, +0.007] | other: report as observed, claim neither |

### TF-CHAIN clean match by staleness depth (TF-EXACT in parentheses)

| Method | depth 0 | depth 1 | depth 2 | depth 3 | depth >=4 | depth≥2 − depth≤1 [CI] |
|---|---|---|---|---|---|---|
| PC_H | n/a (n=0) (36/36 = 1.000) | 54/59 = 0.915 (122/150 = 0.813) | 35/46 = 0.761 (n/a (n=0)) | 26/32 = 0.812 (n/a (n=0)) | 38/49 = 0.776 (n/a (n=0)) | -0.136 [-0.221, -0.041] |
| CB15_H | n/a (n=0) (36/36 = 1.000) | 54/59 = 0.915 (122/150 = 0.813) | 35/46 = 0.761 (n/a (n=0)) | 26/32 = 0.812 (n/a (n=0)) | 42/49 = 0.857 (n/a (n=0)) | -0.104 [-0.190, -0.011] |
| EPIC128_H | n/a (n=0) (36/36 = 1.000) | 54/59 = 0.915 (132/150 = 0.880) | 37/46 = 0.804 (n/a (n=0)) | 29/32 = 0.906 (n/a (n=0)) | 45/49 = 0.918 (n/a (n=0)) | -0.041 [-0.130, +0.058] |

### TF-CHAIN clean match by step index (TF-EXACT in parentheses)

| Method | i=1 | i=2 | i=3 | i=4 | i=>=5 |
|---|---|---|---|---|---|
| PC_H | 37/42 = 0.881 (37/42 = 0.881) | 32/43 = 0.744 (32/43 = 0.744) | 39/45 = 0.867 (42/45 = 0.933) | 15/20 = 0.750 (17/20 = 0.850) | 30/36 = 0.833 (30/36 = 0.833) |
| CB15_H | 37/42 = 0.881 (37/42 = 0.881) | 32/43 = 0.744 (32/43 = 0.744) | 39/45 = 0.867 (42/45 = 0.933) | 18/20 = 0.900 (17/20 = 0.850) | 31/36 = 0.861 (30/36 = 0.833) |
| EPIC128_H | 37/42 = 0.881 (37/42 = 0.881) | 34/43 = 0.791 (35/43 = 0.814) | 42/45 = 0.933 (42/45 = 0.933) | 20/20 = 1.000 (20/20 = 1.000) | 32/36 = 0.889 (34/36 = 0.944) |

### OWN cells: failure detail

| Method | Cell | never submit | submit wrong | blocked | calls/episode | proc_clean | fallbacks | by domain |
|---|---|---|---|---|---|---|---|---|
| — | reference | 9 | 4 | 1 | 5.48 | 60 | — | {'aircraft_inspection': '1/12 = 0.083', 'content_flagging': '12/12 = 1.000', 'customer_service': '10/12 = 0.833', 'patient_intake': '12/12 = 1.000', 'warehouse_package_inspection': '12/12 = 1.000'} |
| PC_H | OWN-EXACT | 9 | 4 | 19 | 6.67 | 60 | 0 | {'aircraft_inspection': '5/12 = 0.417', 'content_flagging': '9/12 = 0.750', 'customer_service': '10/12 = 0.833', 'patient_intake': '11/12 = 0.917', 'warehouse_package_inspection': '12/12 = 1.000'} |
| PC_H | OWN-CHAIN | 15 | 12 | 19 | 6.35 | 60 | 0 | {'aircraft_inspection': '0/12 = 0.000', 'content_flagging': '6/12 = 0.500', 'customer_service': '4/12 = 0.333', 'patient_intake': '11/12 = 0.917', 'warehouse_package_inspection': '12/12 = 1.000'} |
| CB15_H | OWN-EXACT | 9 | 4 | 10 | 6.33 | 60 | 0 | {'aircraft_inspection': '5/12 = 0.417', 'content_flagging': '11/12 = 0.917', 'customer_service': '8/12 = 0.667', 'patient_intake': '11/12 = 0.917', 'warehouse_package_inspection': '12/12 = 1.000'} |
| CB15_H | OWN-CHAIN | 11 | 10 | 9 | 6.27 | 60 | 0 | {'aircraft_inspection': '1/12 = 0.083', 'content_flagging': '10/12 = 0.833', 'customer_service': '6/12 = 0.500', 'patient_intake': '10/12 = 0.833', 'warehouse_package_inspection': '12/12 = 1.000'} |
| EPIC128_H | OWN-EXACT | 7 | 2 | 3 | 5.92 | 60 | 0 | {'aircraft_inspection': '5/12 = 0.417', 'content_flagging': '12/12 = 1.000', 'customer_service': '10/12 = 0.833', 'patient_intake': '12/12 = 1.000', 'warehouse_package_inspection': '12/12 = 1.000'} |
| EPIC128_H | OWN-CHAIN | 9 | 7 | 5 | 5.7 | 60 | 0 | {'aircraft_inspection': '2/12 = 0.167', 'content_flagging': '12/12 = 1.000', 'customer_service': '7/12 = 0.583', 'patient_intake': '12/12 = 1.000', 'warehouse_package_inspection': '11/12 = 0.917'} |
