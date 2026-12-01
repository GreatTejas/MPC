# Local laptop shuffle benchmark

Run directory: `run_20261130_171649_397270`

Environment: Windows-11-10.0.26300-SP0; processor `Intel64 Family 6 Model 186 Stepping 3, GenuineIntel`; logical CPUs 12; Python 3.12.10.

Graph generator: exactly 20% node tuples and 80% directed edge tuples; each record is three uint32 fields (12 bytes). Maximum outdegree cap: 32. Five independent graph/share repetitions were run for each size.

## Results

|   elements | protocol     |   repetitions |   mean_wire_bytes |   std_wire_bytes |   mean_payload_bytes |   std_payload_bytes |   mean_messages |   mean_max_party_seconds |   std_max_party_seconds |   mean_sum_computation_seconds | all_correct   |
|-----------:|:-------------|--------------:|------------------:|-----------------:|---------------------:|--------------------:|----------------:|-------------------------:|------------------------:|-------------------------------:|:--------------|
|      10000 | shuffle_2r4m |             5 |       480070.0000 |           0.0000 |          480000.0000 |              0.0000 |          4.0000 |                   0.1088 |                  0.0039 |                         0.2313 | True          |
|      10000 | shuffle_3r6m |             5 |       720086.0000 |           0.0000 |          720000.0000 |              0.0000 |          6.0000 |                   0.1201 |                  0.0109 |                         0.2625 | True          |
|      25000 | shuffle_2r4m |             5 |      1200070.0000 |           0.0000 |         1200000.0000 |              0.0000 |          4.0000 |                   0.2547 |                  0.0090 |                         0.6188 | True          |
|      25000 | shuffle_3r6m |             5 |      1800086.0000 |           0.0000 |         1800000.0000 |              0.0000 |          6.0000 |                   0.2691 |                  0.0141 |                         0.6656 | True          |
|      50000 | shuffle_2r4m |             5 |      2400070.0000 |           0.0000 |         2400000.0000 |              0.0000 |          4.0000 |                   0.5109 |                  0.0315 |                         1.2156 | True          |
|      50000 | shuffle_3r6m |             5 |      3600086.0000 |           0.0000 |         3600000.0000 |              0.0000 |          6.0000 |                   0.5626 |                  0.0333 |                         1.4219 | True          |

The `wire_bytes_total` values are the sum of bytes actually submitted to TCP across all party processes, including the project's fixed-length message framing and small synchronization barrier. `payload_bytes_total` is the measured table payload only. TCP/IP headers and link-layer traffic are not available through Python's socket API and are not included. Standard deviations of byte and message counts are zero because message shapes are fixed by protocol and input size.

## Per-party means

|   elements | protocol     |   party |   repetitions |   mean_wire_bytes_sent |   std_wire_bytes_sent |   mean_wire_bytes_received |   mean_compute_seconds |   std_compute_seconds |   mean_permutation_seconds |   mean_masking_seconds |   mean_permutation_apply_seconds |   mean_xor_seconds |
|-----------:|:-------------|--------:|--------------:|-----------------------:|----------------------:|---------------------------:|-----------------------:|----------------------:|---------------------------:|-----------------------:|---------------------------------:|-------------------:|
|      10000 | shuffle_2r4m |       1 |             5 |            120028.0000 |                0.0000 |                    18.0000 |                 0.0938 |                0.0110 |                     0.0284 |                 0.0745 |                           0.0012 |             0.0001 |
|      10000 | shuffle_2r4m |       2 |             5 |            240025.0000 |                0.0000 |                240026.0000 |                 0.0813 |                0.0131 |                     0.0263 |                 0.0591 |                           0.0007 |             0.0008 |
|      10000 | shuffle_2r4m |       3 |             5 |            120017.0000 |                0.0000 |                240026.0000 |                 0.0563 |                0.0140 |                     0.0238 |                 0.0475 |                           0.0011 |             0.0001 |
|      10000 | shuffle_3r6m |       1 |             5 |            240036.0000 |                0.0000 |                240034.0000 |                 0.0969 |                0.0171 |                     0.0281 |                 0.0768 |                           0.0027 |             0.0003 |
|      10000 | shuffle_3r6m |       2 |             5 |            240025.0000 |                0.0000 |                240026.0000 |                 0.0875 |                0.0178 |                     0.0263 |                 0.0712 |                           0.0028 |             0.0002 |
|      10000 | shuffle_3r6m |       3 |             5 |            240025.0000 |                0.0000 |                240026.0000 |                 0.0781 |                0.0156 |                     0.0212 |                 0.0601 |                           0.0025 |             0.0002 |
|      25000 | shuffle_2r4m |       1 |             5 |            300028.0000 |                0.0000 |                    18.0000 |                 0.2344 |                0.0110 |                     0.0666 |                 0.1720 |                           0.0026 |             0.0002 |
|      25000 | shuffle_2r4m |       2 |             5 |            600025.0000 |                0.0000 |                600026.0000 |                 0.2125 |                0.0140 |                     0.0736 |                 0.1408 |                           0.0019 |             0.0019 |
|      25000 | shuffle_2r4m |       3 |             5 |            300017.0000 |                0.0000 |                600026.0000 |                 0.1719 |                0.0247 |                     0.0594 |                 0.1231 |                           0.0025 |             0.0003 |
|      25000 | shuffle_3r6m |       1 |             5 |            600036.0000 |                0.0000 |                600034.0000 |                 0.2437 |                0.0140 |                     0.0790 |                 0.1659 |                           0.0069 |             0.0007 |
|      25000 | shuffle_3r6m |       2 |             5 |            600025.0000 |                0.0000 |                600026.0000 |                 0.2375 |                0.0257 |                     0.0668 |                 0.1703 |                           0.0062 |             0.0006 |
|      25000 | shuffle_3r6m |       3 |             5 |            600025.0000 |                0.0000 |                600026.0000 |                 0.1844 |                0.0204 |                     0.0538 |                 0.1395 |                           0.0067 |             0.0007 |
|      50000 | shuffle_2r4m |       1 |             5 |            600028.0000 |                0.0000 |                    18.0000 |                 0.4625 |                0.0324 |                     0.1663 |                 0.3234 |                           0.0049 |             0.0005 |
|      50000 | shuffle_2r4m |       2 |             5 |           1200025.0000 |                0.0000 |               1200026.0000 |                 0.3969 |                0.0284 |                     0.1588 |                 0.2588 |                           0.0037 |             0.0046 |
|      50000 | shuffle_2r4m |       3 |             5 |            600017.0000 |                0.0000 |               1200026.0000 |                 0.3563 |                0.0339 |                     0.1523 |                 0.2212 |                           0.0056 |             0.0006 |
|      50000 | shuffle_3r6m |       1 |             5 |           1200036.0000 |                0.0000 |               1200034.0000 |                 0.4875 |                0.0339 |                     0.1677 |                 0.3460 |                           0.0157 |             0.0018 |
|      50000 | shuffle_3r6m |       2 |             5 |           1200025.0000 |                0.0000 |               1200026.0000 |                 0.4875 |                0.0534 |                     0.1730 |                 0.3397 |                           0.0139 |             0.0017 |
|      50000 | shuffle_3r6m |       3 |             5 |           1200025.0000 |                0.0000 |               1200026.0000 |                 0.4469 |                0.0284 |                     0.1393 |                 0.3173 |                           0.0145 |             0.0016 |

## Correctness

The experiment controller checked that duplicate copies of each replicated share agree and that opening the three output shares yields exactly the input row multiset. It also records whether each output order is non-identity. No party process opens the graph. The controller is the trusted local test harness and retains the plaintext reference outside the party input directories.

## Scope

These are local single-laptop results, not a reproduction of the authors' hardware. This benchmark run covers both shuffle protocols only. Secure sorting, the secure logarithmic-depth scatter/gather circuits, BFS message passing, and BFS output comparison have not been implemented in this artifact; no plaintext substitute is reported as MPC.
