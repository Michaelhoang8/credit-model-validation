# Credit Model Validation

Before anyone trusts a model with money, someone has to check it. This project does that twice: for a model that guesses who’ll miss a credit card payment, and for the money insurers set aside for claims.

<p align="center"><img src="crystal/film.webp" alt="Five fortune teller cards, each a real customer. Two are picked, the cards are turned, and a checklist is raced against a crystal ball" width="100%"></p>

**Download the repo and open [`crystal/index.html`](crystal/index.html) in a browser.** Nothing to install.

| Try this | What it does |
| --- | --- |
| **Two of these five won’t pay** | Five real customers. Pick the two you’d phone, then see how a checklist and a full model did on the same five. |
| **The checklist nearly ties** | With 500 calls to make, the model finds 354 of the people who won’t pay. Four plain questions find 348. Calling whoever owes the most finds 97, worse than picking names out of a hat. |
| **Write your own checklist** | Give each answer some points, tune it on 18,126 practice customers, then try it on people it’s never met. Download it as a spreadsheet. |

There’s more in here: [a full check of the model](#inside-the-crystal-ball) and [insurance claims](#insurance-claims-is-enough-money-set-aside).

<details>
<summary>How it works, and its limits</summary>

- [`crystal/measure.py`](crystal/measure.py) works out the checklist’s points from the practice customers only, then scores it and the model on 4,430 customers neither had seen.
- Past about 750 calls the model pulls ahead: 566 against 537 at 1,000 calls. So it depends on how many calls you can make, and on whether you have to explain yourself.
- `python -m crystal.measure` works it all out again and `node crystal/build.mjs` packs the page. The page redoes the race in JavaScript, and a test checks it matches Python.
- It’s one bank in Taiwan in 2005. Don’t use these points on anyone today.
</details>

## Inside the crystal ball

<p align="center"><img src="docs/review.webp" alt="A chart of what the model said against what happened, close to the line where the two agree" width="100%"></p>

The model gets a proper going over:

- **Is 30% really 30%?** Close. When it said about 25 in 100 would miss a payment, 28 did. When it said about 35, it was 44, so it runs a bit low in the middle.
- **No peeking.** 817 customers have the same history as someone else. Twins stay on the same side of the test, so the model can’t have seen the answers.
- **Who it gets wrong.** The same results, split by age, sex and how late people were.
- **When it breaks.** Damaged files, two people swapping models at once, blanks in the form. It refuses to guess, and it can go back to an older model.
- **When customers change.** An alarm for when new customers stop looking like the ones it learned from.

It needs Python 3.13.

```sh
pip install -r requirements.txt
python -m model_lab serve --port 8791
```

Then open http://127.0.0.1:8791.

<details>
<summary>How it is checked, and its limits</summary>

- The [model card](docs/model-card.md) has the scores, what the model is for, and what to watch out for.
- `python scripts/verify_rebuild.py` trains both models again from the original file and compares all 8,860 predictions.
- `python -m model_lab validate-service` starts the service, sends it bad requests and damages a file on purpose.
- The choice between two models was [written down](reports/selection-decision.json) before the final exam was opened.
- Built with scikit-learn. Models are saved with skops, which can’t run hidden code when a file is opened.
</details>

## Insurance claims: is enough money set aside?

<p align="center"><img src="docs/reserves.webp" alt="Windows in a building light up as the years pass and real claim costs replace the guesses" width="100%"></p>

A car crash in 2007 can still be costing its insurer money in 2016. Every year the insurer has to guess the final bill and keep that money ready. Too little and it can go broke; too much and prices go up.

This part makes that guess for **287 insurer books as they stood at the end of 2007**, using only what was known then, and compares it with the real cost ten years on.

| On the 2000s, which played no part in choosing the method | What insurers set aside | This model |
| --- | ---: | ---: |
| Typical miss, as a share of premiums | 2.8% | **2.0%** |
| Total set aside, against what was needed | 107% | **98%** |
| Closer to the real cost | 40% of the time | **60%** |

| When a range says "80% sure" | How often it was right |
| --- | ---: |
| Textbook formula (Mack, 1993) | 61% |
| **Widened using the 1990s** | **80%** |

**What to keep in mind.** Insurers did better for workers' compensation. Holding extra is often deliberate, so 107% is caution, not failure. "Needed" is the insurer's own count ten years in, including what it still expected to pay. Only insurers that sold a line in all ten years are included.

How it works: age-to-age growth of reported claims (the chain ladder), mixed with the whole market's pattern when an insurer is small (credibility), and steadied with premiums while a year is young (Bornhuetter-Ferguson, applied twice). [Methods](reserving/methods.py) · [The two-decade test](reserving/backtest.py) · [The recorded choice](reports/reserving/choice.json) · [Test results](reports/reserving/test.json) · [Data source](data/reserves/source.json)

```sh
python -m reserving choose   # 1988-1997 only; writes the choice down
python -m reserving test     # applies it unchanged to 1998-2007
python -m reserving page     # rebuilds the browser page's data
python -m unittest tests.test_reserving
```

The tests reproduce the published answers for the standard textbook example and blank out the future to prove no method can peek at it. To see the page, start the server below and open `/reserves/`.

## Where the data comes from

**Credit cards:** Yeh, I. (2009). Default of Credit Card Clients. UCI Machine Learning Repository. [doi.org/10.24432/C55S3H](https://doi.org/10.24432/C55S3H), [CC BY 4.0](DATA-LICENSE.md).

**Insurance claims:** compiled from insurers’ yearly statements by Glenn Meyers and Peng Shi for the [Casualty Actuarial Society](https://www.casact.org/publications-research/research/research-resources/loss-reserving-data-pulled-naic-schedule-p). [The exact copies used](data/reserves/source.json).

Code is [MIT](LICENSE). Fonts: Berkshire Swash, Philosopher, Big Shoulders and Instrument Sans, SIL Open Font License. This is for learning. It isn’t a tool for lending or for setting reserves.
