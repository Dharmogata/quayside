# quayside

A working pilot for a marine equipment business: it reads spare-part emails in English and Korean and turns them into complete handovers for the supply chain. It also shows managers what the AI is worth and which idea to try next. Python standard library only.

**The problem.** A customer writes "need UV lamps in Busan". Sales forwards it, the factory asks which vessel, sales asks the customer, and days pass. Most of those handovers happen because something was missing in the first email.

## What happens to an email

| Decision | When | What the person gets |
| --- | --- | --- |
| **Ready** | Vessel, parts, quantities, port and date are all clear, and the parts fit that vessel | A finished handover to approve |
| **Ask** | Something is missing or unclear | A drafted reply, in the customer's language, listing exactly what is needed |
| **Person** | Safety, complaints, cancellations, conflicts, or anything not understood | The email with the reason |

Nothing is sent or ordered without approval. Checks include the IMO number's own check digit, whether each part fits equipment on that vessel, and dates such as 03/02/2027, which it asks about instead of guessing.

## The lesson that shaped it

I scored the tool three times, each time on emails written after the rules were frozen, and scored once.

| Test | Correct | Wrongly passed on as ready |
| --- | --- | --- |
| 24 new emails, first version | 13 | **4** |
| 30 new emails, first version's approach | 19 | **10** |
| 30 new emails, final version | 25 | **0** |

![Decision matrices for the 30 final emails: with the rule, 0 wrongly passed on; with it switched off, 10 emails that needed a person are passed on as ready orders](docs/figures/decisions.svg)

The first version found the right part, vessel and date in "please **hold** these 6 lamps until further notice", and passed it on as an order. So the final version follows one rule: **if there is a word it does not understand, a person reads the email.** (The second row is the final version with that rule switched off.)

That safety has a price. Of 8 emails that were complete, it passed on 3 and sent 5 to a person, because of words like "Sirs" or "collect". Those words are listed with each decision, so the people using it can see what to teach it next.

Publishing this repository turned up one more hole of the same kind. Korean particles such as 이 and 가 were accepted as the start of any word, so 이상 ("something is wrong") or 가짜 ("fake") counted as understood, and a complete Korean order ending in "이상합니다." was passed on as ready. The word lists now match particles whole, a test covers both words, and none of the numbers above changed.

## For managers

`quayside report` writes one page with three things:

- **Value:** hours saved, with every assumption visible and adjustable. Emails that go to a person count as zero.
- **Ideas:** each AI idea is sorted into build now, use the global solution, escalate to corporate, legal first, park or stop. EU AI Act dates include the July 2026 changes (Regulation (EU) 2026/1744). It prepares a talk with legal and is not legal advice.
- **Adoption:** which teams need help and which should be given room. Shown by team only, and hidden for teams under five people.

![Hours saved per month against the assumed minutes per email by hand: 34 hours at the default of 12 minutes, against 51 if every email were decided as labelled](docs/figures/value.svg)

The hours depend on an assumption more than on the tool: from 5 to 63 hours a month as the minutes per email by hand go from 4 to 20. The gap to the orange line is the cost of sending complete orders to a person.

![Adoption by team in the example usage data: service sales uses it, supply chain tried it and stopped, factory planning barely started, the regional office is hidden](docs/figures/adoption.svg)

The figures are drawn from the example data by `python examples/make_figures.py`, and CI fails if they no longer match.

## Use it

```bash
pip install -e ".[dev]"
quayside process examples/emails_final.json                  # what happens to each email
quayside process examples/emails_final.json --format teams   # Adaptive Cards for Microsoft Teams
quayside evaluate examples/emails_final.json                 # score against the labels
quayside ideas examples/ideas.json
quayside report                                              # writes report.html
```

`--model` lets a language model (any OpenAI-compatible endpoint) fill in missing details. Its answer is used only if the same words are in the email.

## Limits

- I wrote and labelled all test emails myself. Real customer emails will be messier, so the next step is a trial on a few hundred real ones with a person checking each result.
- No results with a real language model yet: that part is tested against a stand-in server.
- The Teams cards have not been tested in a live Teams tenant.
- The hours saved depend on assumed handling times, not measured ones.
- The company, vessels, parts and people are fictional.

MIT licence.
