# Dataset attribution and licence

Yeh, I. (2009). **Default of Credit Card Clients** [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C55S3H.

The official [UCI catalogue](https://archive.ics.uci.edu/dataset/350/default+of+credit+card+clients) distributes this dataset under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). See the [legal code](https://creativecommons.org/licenses/by/4.0/legalcode).

The original ZIP/XLS are preserved unchanged in `data/raw`. Derived split manifests, separate audit attributes, predictions and aggregate reports were created for this project. Changes include feature exclusion, deterministic group splitting, model fitting and aggregation; the controlled credit-limit fixture is explicitly labeled. No endorsement by the creator or UCI is implied.

The repository's MIT code licence does not replace the dataset's CC BY 4.0 licence or attribution obligations.

## Insurance claims

The loss reserving data in `data/reserves` was compiled by Glenn Meyers and Peng Shi for the [Casualty Actuarial Society](https://www.casact.org/publications-research/research/research-resources/loss-reserving-data-pulled-naic-schedule-p) from annual statements filed with US regulators. [source.json](data/reserves/source.json) records the copies used. Columns were renamed and two files joined; no values were changed. No endorsement is implied.
