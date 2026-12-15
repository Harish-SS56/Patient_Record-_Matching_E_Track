# Preprocessing audit

Every raw file read through its adapter and the normaliser, no labels used (`backend/experiments/preprocessing_audit.py`). `present` = the adapter produced a non-blank value; `kept` = it survived normalisation; `dropped` = present but normalised to missing. A drop is correct when the value is a placeholder or cannot be valid (a system default date, an all-zero phone number, a number a digit short); the last column gives the cause and the count.

## HOSP (63,691 rows)

Duplicate record keys: 0. Rows with the wrong number of columns: 0. Rows with a value padded by spaces: 68. Date of birth present in the file but not parsed by the adapter: 0.

| field | present | kept | dropped | why (cause: count) |
|---|---|---|---|---|
| given | 63,691 | 63,685 | 6 (0.0%) | `x`: 6 |
| family | 63,691 | 63,691 | 0 (0.0%) | - |
| middle | 17,463 | 17,463 | 0 (0.0%) | - |
| dob | 63,449 | 63,423 | 26 (0.0%) | `after the record's own date`: 22; `system default date 1970-01-01`: 4 |
| sex | 63,691 | 62,984 | 707 (1.1%) | `u`: 707 |
| phone | 56,006 | 55,510 | 496 (0.9%) | `9 digits`: 496 |
| street | 62,860 | 62,213 | 647 (1.0%) | `unknown`: 647 |
| city | 62,213 | 62,213 | 0 (0.0%) | - |
| state | 62,213 | 62,213 | 0 (0.0%) | - |
| postal | 62,213 | 62,067 | 146 (0.2%) | `4 digits`: 139; `one repeated digit (4)`: 7 |
| member_suffix | 46,611 | 46,611 | 0 (0.0%) | - |

Sex values in the file: {'m': 31705, 'f': 31279, 'u': 707}. Distinct states after cleaning: 87 (most common {'mo': 1560, 'fl': 1493, 'mi': 1279, 'mt': 1155, 'ne': 1119, 'mp': 976}).

## CLINIC (51,012 rows)

Duplicate record keys: 0. Rows with the wrong number of columns: 0. Rows with a value padded by spaces: 0. Date of birth present in the file but not parsed by the adapter: 0.

| field | present | kept | dropped | why (cause: count) |
|---|---|---|---|---|
| given | 51,012 | 51,006 | 6 (0.0%) | `x`: 6 |
| family | 51,012 | 51,012 | 0 (0.0%) | - |
| middle | 14,142 | 14,128 | 14 (0.1%) | `x`: 14 |
| dob | 50,315 | 50,298 | 17 (0.0%) | `after the record's own date`: 17 |
| sex | 50,444 | 50,444 | 0 (0.0%) | - |
| phone | 43,295 | 41,620 | 1,675 (3.9%) | `one repeated digit (0)`: 1,164; `9 digits`: 511 |
| street | 48,861 | 48,861 | 0 (0.0%) | - |
| city | 48,743 | 48,743 | 0 (0.0%) | - |
| state | 48,743 | 48,743 | 0 (0.0%) | - |
| postal | 48,743 | 48,741 | 2 (0.0%) | `one repeated digit (4)`: 2 |
| member_suffix | 37,205 | 37,205 | 0 (0.0%) | - |

Sex values in the file: {'male': 25401, 'female': 25043}. Distinct states after cleaning: 87 (most common {'mo': 1247, 'fl': 1145, 'mt': 956, 'mi': 899, 'ne': 810, 'manipur': 790}).

## PHARM (50,971 rows)

Duplicate record keys: 0. Rows with the wrong number of columns: 0. Rows with a value padded by spaces: 43. Date of birth present in the file but not parsed by the adapter: 0.

| field | present | kept | dropped | why (cause: count) |
|---|---|---|---|---|
| given | 50,971 | 50,958 | 13 (0.0%) | `x`: 13 |
| family | 50,971 | 50,971 | 0 (0.0%) | - |
| dob | 49,075 | 47,794 | 1,281 (2.6%) | `system default date 1900-01-01`: 1,266; `after the record's own date`: 15 |
| sex | 50,397 | 50,397 | 0 (0.0%) | - |
| phone | 45,929 | 45,528 | 401 (0.9%) | `9 digits`: 401 |
| street | 48,643 | 48,643 | 0 (0.0%) | - |
| city | 48,643 | 48,643 | 0 (0.0%) | - |
| state | 48,643 | 48,643 | 0 (0.0%) | - |
| postal | 48,643 | 48,532 | 111 (0.2%) | `4 digits`: 109; `one repeated digit (4)`: 2 |
| member_prefix | 37,104 | 37,104 | 0 (0.0%) | - |

Sex values in the file: {'m': 25231, 'f': 25166}. Distinct states after cleaning: 87 (most common {'fl': 1193, 'mo': 1133, 'mt': 945, 'mi': 938, 'ne': 937, 'ri': 858}).

## CLAIMS (34,326 rows)

Duplicate record keys: 0. Rows with the wrong number of columns: 0. Rows with a value padded by spaces: 0. Date of birth present in the file but not parsed by the adapter: 0.

| field | present | kept | dropped | why (cause: count) |
|---|---|---|---|---|
| given | 34,326 | 34,326 | 0 (0.0%) | - |
| family | 34,326 | 34,326 | 0 (0.0%) | - |
| dob | 33,904 | 33,892 | 12 (0.0%) | `after the record's own date`: 12 |
| sex | 33,944 | 33,944 | 0 (0.0%) | - |
| phone | 26,595 | 26,394 | 201 (0.8%) | `9 digits`: 201 |
| state | 29,913 | 29,913 | 0 (0.0%) | - |
| postal | 29,913 | 29,855 | 58 (0.2%) | `4 digits`: 54; `one repeated digit (4)`: 4 |
| member_prefix | 26,225 | 26,225 | 0 (0.0%) | - |

Sex values in the file: {'m': 17113, 'f': 16831}. Distinct states after cleaning: 87 (most common {'mo': 819, 'fl': 687, 'mt': 586, 'mi': 562, 'ne': 558, 'mp': 524}).

## Idempotence: cleaning a cleaned value must change nothing

| cleaner | values checked | violations |
|---|---|---|
| name | 399,975 | 0 |
| street | 159,717 | 0 |
| city | 159,599 | 0 |
| phone | 169,052 | 0 |
| postal | 189,195 | 0 |
| sex | 197,769 | 0 |
| member | 147,145 | 0 |
