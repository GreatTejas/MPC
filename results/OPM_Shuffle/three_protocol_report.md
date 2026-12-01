# Three-protocol same-table comparison

Run: `compare_20261201_095923_211142`. Environment: Windows-11-10.0.26300-SP0; Intel64 Family 6 Model 186 Stepping 3, GenuineIntel; 12 logical CPUs; Python 3.12.10.

Each repetition uses one generated graph table and runs all three protocols on that same table. The first two use replicated XOR sharing. Protocol 3 uses additive sharing in Z_(2^32); the controller prepares the OPM matrices and permutation vectors before the timed online phase.

Protocol 3 operates on the three uint32 tuple fields as parallel lanes. It therefore uses twelve OPM instances (four per lane) with the same pi1/pi2 within a lane set. The lanes are batched into one TCP payload per owner/holder message. Matrix generation, disk distribution, and party file loading are outside online timings and reported separately.

## Online metrics

|   elements | protocol     |   repetitions |   mean_wire_bytes |   std_wire_bytes |   mean_payload_bytes |   std_payload_bytes |   mean_messages |   mean_max_party_seconds |   std_max_party_seconds |   mean_sum_computation_seconds | all_correct   |
|-----------:|:-------------|--------------:|------------------:|-----------------:|---------------------:|--------------------:|----------------:|-------------------------:|------------------------:|-------------------------------:|:--------------|
|        128 | shuffle_2r4m |             5 |         6214.0000 |           0.0000 |            6144.0000 |              0.0000 |          4.0000 |                   0.0028 |                  0.0002 |                         0.0000 | True          |
|        128 | shuffle_3r6m |             5 |         9302.0000 |           0.0000 |            9216.0000 |              0.0000 |          6.0000 |                   0.0044 |                  0.0009 |                         0.0094 | True          |
|        128 | shuffle_opm3 |             5 |         6214.0000 |           0.0000 |            6144.0000 |              0.0000 |          4.0000 |                   0.0054 |                  0.0008 |                         0.0031 | True          |
|        256 | shuffle_2r4m |             5 |        12358.0000 |           0.0000 |           12288.0000 |              0.0000 |          4.0000 |                   0.0050 |                  0.0006 |                         0.0063 | True          |
|        256 | shuffle_3r6m |             5 |        18518.0000 |           0.0000 |           18432.0000 |              0.0000 |          6.0000 |                   0.0062 |                  0.0005 |                         0.0187 | True          |
|        256 | shuffle_opm3 |             5 |        12358.0000 |           0.0000 |           12288.0000 |              0.0000 |          4.0000 |                   0.0081 |                  0.0009 |                         0.0125 | True          |
|        512 | shuffle_2r4m |             5 |        24646.0000 |           0.0000 |           24576.0000 |              0.0000 |          4.0000 |                   0.0090 |                  0.0014 |                         0.0094 | True          |
|        512 | shuffle_3r6m |             5 |        36950.0000 |           0.0000 |           36864.0000 |              0.0000 |          6.0000 |                   0.0114 |                  0.0007 |                         0.0125 | True          |
|        512 | shuffle_opm3 |             5 |        24646.0000 |           0.0000 |           24576.0000 |              0.0000 |          4.0000 |                   0.0185 |                  0.0034 |                         0.0250 | True          |
|       1024 | shuffle_2r4m |             5 |        49222.0000 |           0.0000 |           49152.0000 |              0.0000 |          4.0000 |                   0.0169 |                  0.0012 |                         0.0437 | True          |
|       1024 | shuffle_3r6m |             5 |        73814.0000 |           0.0000 |           73728.0000 |              0.0000 |          6.0000 |                   0.0196 |                  0.0013 |                         0.0500 | True          |
|       1024 | shuffle_opm3 |             5 |        49222.0000 |           0.0000 |           49152.0000 |              0.0000 |          4.0000 |                   0.0589 |                  0.0104 |                         0.0750 | True          |

TCP bytes are measured socket API bytes, including framing and protocol synchronization. Table payload bytes and per-party values are in the CSV files. IP and link-layer headers are excluded. Round counts are logical protocol rounds, not individual local send/receive calls.

## OPM preprocessing

`opm_preprocessing.csv` records controller generation time, number of dense matrices, and written bytes. `opm_party_preprocessing.csv` records local matrix loading time. OPM instances contain n-by-n matrices, so their setup and online row/column reductions scale quadratically; small sizes are used for the three-way comparison.

All output checks passed: replicated-share invariant and row multiset for the first two protocols; exact pi2(pi1(T)) reconstruction for the additive protocol. The experiment controller is trusted for input sharing and correctness verification and is not one of the three parties.
