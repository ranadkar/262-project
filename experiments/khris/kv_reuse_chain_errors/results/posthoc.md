# KV3 post-hoc checks (NOT pre-registered; written after seeing summary.json)

## P1/P2: TF-CHAIN − TF-EXACT call match, paired on the same decisions

| Subset | PC_H | CB15_H | EPIC128_H | pooled |
|---|---|---|---|---|
| clean_depth_le1 | +0.000 [+0.000, +0.000] (n=59) | +0.000 [+0.000, +0.000] (n=59) | +0.000 [+0.000, +0.000] (n=59) | +0.000 [+0.000, +0.000] (n=177) |
| clean_depth_ge2 | -0.039 [-0.086, +0.007] (n=127) | -0.008 [-0.060, +0.042] (n=127) | -0.024 [-0.058, +0.008] (n=127) | -0.024 [-0.059, +0.009] (n=381) |
| all | -0.022 [-0.053, +0.008] (n=269) | -0.026 [-0.064, +0.013] (n=269) | -0.041 [-0.066, -0.018] (n=269) | -0.030 [-0.055, -0.004] (n=807) |
| nonclean | -0.012 [-0.075, +0.064] (n=83) | -0.072 [-0.140, +0.000] (n=83) | -0.096 [-0.161, -0.031] (n=83) | -0.060 [-0.117, +0.004] (n=249) |

## P3: success by domain (reference / OWN-EXACT / OWN-CHAIN)

| Domain | ref | PC_H OE / OC | CB15_H OE / OC | EPIC128_H OE / OC |
|---|---|---|---|---|
| aircraft_inspection | 1/12 = 0.083 | 5 / 0 | 5 / 1 | 5 / 2 |
| content_flagging | 12/12 = 1.000 | 9 / 6 | 11 / 10 | 12 / 12 |
| customer_service | 10/12 = 0.833 | 10 / 4 | 8 / 6 | 10 / 7 |
| patient_intake | 12/12 = 1.000 | 11 / 11 | 11 / 10 | 12 / 12 |
| warehouse_package_inspection | 12/12 = 1.000 | 12 / 12 | 12 / 12 | 12 / 11 |

Pooled over methods, without aircraft_inspection (n=48 episodes): Δ_prop +0.056 [-0.007, +0.118], Δ_comp +0.118 [+0.035, +0.208]

## P4: trajectory identity (of 60 episodes)

| Method | OWN-EXACT ≡ ref | OWN-CHAIN ≡ OWN-EXACT | first divergence step (OE vs ref) | (OC vs OE) |
|---|---|---|---|---|
| PC_H | 11 | 8 | [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 3, 3, 3, 4, 4, 4, 4, 4, 4, 4, 4, 4] | [2, 2, 2, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 4, 4, 4, 4, 4, 4, 5, 5, 6, 6, 6, 7, 7, 7, 7, 7] |
| CB15_H | 17 | 18 | [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 3, 3, 3, 4, 4, 4, 4, 4, 4, 4, 4, 4] | [2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 4, 4, 4, 4, 4, 5, 5, 6, 6, 6, 7, 7] |
| EPIC128_H | 24 | 28 | [1, 1, 1, 1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 4, 4, 5, 5, 5] | [2, 2, 2, 2, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 6, 7] |

## P5: failures pooled over 3 methods (180 episodes per cell)

OWN-EXACT: never submit 25, submit wrong 10. OWN-CHAIN: never submit 35, submit wrong 29.
