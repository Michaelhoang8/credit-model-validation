# Model card: the crystal ball (boosted-v1)

**What it does.** Gives the chance that a credit card customer misses their next month’s payment.

**What it’s for.** Learning how to test a model honestly. **What it’s not for.** Deciding on anyone’s loan, card or limit.

## What it learned from

30,000 customers of one bank in Taiwan, April to September 2005, from I-Cheng Yeh through UCI. It uses 19 facts: the credit limit, six months of bills, six months of payments and how late each payment was. Sex, age, education, marriage and the customer’s ID are never used. Other facts can still hint at them.

## How it was tested

Customers were split into four groups before anything was trained, and people with identical histories stayed together. Practice: 18,126. Adjusting the percentages: 4,463. Choosing between two models: 2,981. The final exam: 4,430, opened once, after the choice was written down.

| Final exam | Score | Likely range |
| --- | ---: | ---: |
| Right order (ROC AUC) | 0.7987 | 0.7838 to 0.8160 |
| Finds late payers (average precision) | 0.5818 | 0.5470 to 0.6191 |
| How far off (Brier score) | 0.1311 | 0.1242 to 0.1372 |
| Sure and wrong (log loss) | 0.4187 | 0.4013 to 0.4345 |

983 of the 4,430 missed the payment, or 22%.

## What to watch out for

- **Adjusting didn’t help.** The step meant to make the percentages truer made them slightly worse. It was planned in advance, so it stayed.
- **The top end is thin.** Only 17 customers were told 80% to 90%, and none more than that.
- **A short checklist gets close.** With 500 phone calls to make, this model finds 354 of the people who won’t pay. Four questions find 348. [See for yourself](../crystal/index.html).
- **It has never been tested on a later year.** One summer in 2005 says little about today, or about anywhere else.
- **It isn’t proven fair.** Results by age and sex are in the review, but no single number settles that.
