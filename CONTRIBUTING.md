# Contributing

Thanks for your interest in improving rips-948-validator. Small, focused changes are the easiest to review and merge.

## Requirements

- Python 3.10 or newer (CI uses 3.12)
- Bash

## Setup

```bash
git clone https://github.com/mateopinto56-go/rips-948-validator.git
cd rips-948-validator
```

## Running the tests

```bash
bash tests/run.sh
```

The same command runs in CI on every pull request.

## Changing a rule

Every rule in `rules/*.json` must cite the page of the official technical document it comes from (see `fuente_campos` in the file; `fuente` names the document and its version). Do not add a rule you cannot source. When the Ministry publishes a new annex version, add a new file in `rules/` instead of editing the old one, and add a test.

## Data

Only synthetic data. Never put real patient, invoice or provider data in examples, tests or issues.

## Pull requests

Keep one change per pull request, include a test, and make sure `bash tests/run.sh` passes.
