# parseaudit

parseaudit rescores saved model generations under several stated
extraction rules and reports how the score moves across those rules.
It makes no model calls.

## What it does

An extraction rule is the stated method that turns a generation into
an answer. One rule takes the first standalone answer letter. A
standalone letter here is one uppercase letter from A to Z that is
not next to an ASCII letter, an ASCII digit, or an underscore, so
the article A and the pronoun I count as letters, and lowercase
letters do not. A non ASCII letter does not count and does not
block an adjacent A to Z letter. Examples of the standalone
letters present: `A.` contains A, `A-B` contains A and B so
`letter_first` takes A and `letter_last` takes B, `I'm` contains
I, precomposed `É` contains none, precomposed `ÉA` contains A,
and `a` contains none. The decomposed form of that letter,
written as E plus a combining acute accent, contains E, because
the E itself is a standalone A to Z letter. `A1` and `_A` contain
no standalone letter, because a digit or an underscore next to A
blocks it. These nine examples are exercised by
`test_standalone_letter_examples` in
the Python tests, which ship in the source distribution only and
not in the wheel, and by the R test named "standalone letter
examples stated in the README" in the shipped R tests. Under `letter_first` and `letter_last`, a standalone letter
beyond the choice list extracts no answer and counts as an
abstention; for Yes/No, `I think B` gives no answer under
`letter_first` because I comes first and is beyond the two
choices, and the later B is not used. Under `letter_or_snap` the
same text also ignores the later B: the first standalone letter
is beyond the choices, so the rule forces the closest choice
text match instead. That match has Gestalt ratio zero against
both Yes and No, since the generation as supplied shares no
character with either choice as supplied, so the tie break to
the lexicographically largest choice gives Yes, flagged
forced. Yes is not closer in meaning; it wins the zero
similarity tie.
Another rule takes the first choice text mentioned. A mention is
a choice text found in the generation after both are put in
Unicode NFC form, case folded, and whitespace runs collapsed to
one space with the ends trimmed, where the characters next to
the match do not block it under the boundary rule below; so `say yes!`
mentions Yes, while `yesterday` and `yes_no` do not. The
characters next to a mention are checked in Unicode: a Unicode
letter or number or an underscore next to the match blocks it,
so a generation with an accented e directly before or after
`yes` does not mention Yes. That Unicode boundary is wider
than the standalone letter boundary above, where only an ASCII
letter, an ASCII digit, or an underscore blocks, and a non
ASCII letter or number does not block. A raw mention is a
mention before one filter. Raw mentions are ordered by start
position, longer first at the same start, and scanned in that
order: a raw mention is kept unless it lies strictly inside a
mention already kept earlier in the scan, and a dropped
mention never causes a later mention to be dropped. Strictly
inside means the kept mention starts at or before it and ends
at or after it, with at least one of those two strict, so
sharing one end still counts. For choices York and New York,
the generation `New York` keeps only New York, because York
starts later and ends at the same place. At the same start
the longer mention is scanned first, so with choices New and
New York on `New York`, New lies strictly inside New York
and is dropped. Mentions that overlap with neither strictly
inside the other are both kept, as `a b` and `b c` are on
`a b c`. Kept mentions are the mentions that survive that
scan. `first_by_position`, `card_order`, the fallback rules
mention step, and the ambiguity count use kept mentions only;
a dropped raw mention never decides them. `exact_text`
compares the whole normalized generation, the letter rules
use standalone letters, `letter_or_snap` uses a standalone
letter or the snap match, and the numeric rules use numeric
tokens; none of those uses raw or kept mentions. `exact_text`
uses the same normalization on the whole generation and the
choice, so ` YES ` matches Yes and `yes.` does not. Score is the share of records
whose extracted answer equals gold, or in numeric mode falls
within the stated absolute tolerance of gold, compared in exact
decimal arithmetic in both editions, so a prediction of 0.9
against gold 1.1 at tolerance 0.2 counts correct. Numeric gold
may be a number or a single numeric token string such as
`1,000`. Coverage is the
share of records where a rule extracts any answer, including
forced answers. Ambiguity is counted per model: in choice mode a record counts
when its kept mentions name at least two distinct choices, and in
numeric mode when it holds at least two distinct numeric token
values; the ambiguity rate is that count divided by the number of
records for the model. Ambiguity counts mentions, not answers.

An interval is the range from the lowest to the highest score across
a stated rule set. Its endpoint rules are the rules giving those
lowest and highest scores. The headline interval is the core
interval by default: the six core choice rules in choice mode, or
the three numeric rules in numeric mode. When the stress rules are
also stated, stress and combined intervals are reported as well;
combined means core plus stress. Any other stated set is reported
as the subset headline interval. A forcing rule assigns an answer even
when no answer is stated, for example by closest text match. Forced
answers are counted and flagged. The stress and combined
intervals have no R counterpart: in the R edition those entries
are `NULL` because the seeded stress rule is absent there.

Input records carry id, model, generation, and gold, plus ordered
choices for choice questions. The report holds score by rule, coverage, forced counts,
ambiguity, interval, and ranking movement, and can be read as a
dict or rendered as Markdown; the command line writes JSON or
Markdown. Its top level `interval_credit` field holds the related
work credit text stated below; it is a text credit for the
interval idea, not a numeric credit added to any score.

This is deterministic rescoring of saved text. This release was
checked on Python 3.12.3 on x86_64 Linux; other setups were not
checked here. The seeded fallback uses SHA256 of the seed and
record id, not the Python hash function, so PYTHONHASHSEED and the
process do not change its forced choice; this was checked with
PYTHONHASHSEED set to 0 and to 12345, giving identical forced
choices on a 40 record check. That check covered the seeded
fallback forced choice only; it was not a check of the other
rules under a changed PYTHONHASHSEED. It makes no empirical
claim about which rule is correct. Related work: Cao, Gang and
Veluri (2026, doi:10.48550/arXiv.2610.33604) show a score can depend
on the extraction rule and report ambiguity and coverage with an
interval. Rao and Callison-Burch (2026,
doi:10.48550/arXiv.2606.00093) show protocol and abstention choices
can move agreement, with exclusion leaving an interval. This
package reports its own stated rule interval, not either paper
method.

## Main features

Python: twelve stated rules. R: eleven stated rules.
Choice and numeric modes, JSON and Markdown
reports, command line and Python API, no model calls. The twelve
Python rules are the six core choice rules exact_text, letter_first,
letter_last, first_by_position, card_order, and letter_or_snap; the
three stress rules fallback_default_first, fallback_default_last,
and fallback_random_seeded; and the three numeric rules
numeric_strict, numeric_first, and numeric_last. Rules
version 1, reported as `rules_version` 1, names this exact set
of twelve Python and eleven R rule definitions; a changed rule
definition gets a new rules version.

Rule meanings: `first_by_position` takes the choice with the
earliest kept mention in the generation. `card_order` takes the
first choice in supplied choice order that has a kept mention
anywhere. `fallback_default_first` and `fallback_default_last` first take
the earliest kept mention, exactly as `first_by_position` does,
and that answer is not forced. When a nonblank generation has
no kept mention, `fallback_default_first` forces the first
choice in the supplied choice order and
`fallback_default_last` forces the last choice; the forced
flag is true. `fallback_random_seeded` also takes the earliest
kept mention when one exists; with no kept mention in a
nonblank generation it forces one choice picked by SHA256 of
the seed and record id modulo the number of choices, flagged
forced, so the same seed and id pick the same choice for every
model. A blank generation, empty or whitespace only, abstains
under every fallback rule and under `letter_or_snap`: no
prediction and forced false. Forcing never overrides a kept
mention. `letter_or_snap`
takes the first standalone letter when one is in range, and
otherwise forces the closest choice text match; a later letter
in range is not used when the first standalone letter is beyond
the choices, so `I think B` on Yes/No forces Yes, flagged
forced, by the zero similarity tie break stated above.
Closest means the highest Python `difflib` Gestalt ratio
of the whole generation as supplied against each choice text as
supplied, with no normalization and no cutoff, including the
`difflib` autojunk behavior; ties go to the lexicographically
largest choice. `numeric_strict` requires the whole trimmed generation
to be one numeric token. `numeric_first` takes the first numeric
token and `numeric_last` takes the last numeric token. A numeric
token is an optional sign, then ASCII digits with an optional
decimal part, or a decimal point followed by ASCII digits,
then an optional exponent; commas are allowed only as
thousands separators, with one to three digits before the
first comma and exactly three digits in each later group, so
`1,000.5` is one token. The forms `1,00`, `1,2,3`, and
`1,0000` are no token at all: each comma form is rejected
whole, and no part of it is extracted by any numeric rule.
A token next to a Unicode letter or number or an underscore
does not count, so an accented letter directly before or
after a digit blocks the token, unlike the ASCII only
standalone letter boundary;
and tokens over 64 characters or with an exponent beyond 999 in
absolute value are skipped. `numeric_strict` also accepts a
whole number followed by one full stop, so `5.` gives 5.
Mention boundaries are checked in the normalized text, after
NFC, case folding, whitespace collapse, and trimming. A
neighboring character blocks a mention only when its Unicode
general category is a letter category or a number category,
or it is an underscore. Combining marks, punctuation, and
symbols do not block by themselves, although NFC can compose
a mark into the preceding character before the check, so a
superscript two next to `yes` blocks the mention and an
undertie next to `yes` does not. Numeric tokens are found in
the generation as supplied, not in normalized text. A token
does not count when the character before it, before its sign
when it is signed, is a Unicode letter, a Unicode number, an
underscore, a full stop, or a comma; or when the character
after it is a Unicode letter, a Unicode number, an
underscore, or a full stop or comma followed by an ASCII
digit. A sign is part of a token only when directly attached
to the digits or decimal point, so `1-2` holds the two
unsigned tokens 1 and 2, `1 -2` holds 1 and -2, and `++5`
holds the token +5. `.5` is a token. `5.` holds the token 5
under `numeric_first` and `numeric_last`, and
`numeric_strict` accepts the whole generation `5.` as 5;
`5..` still holds the token 5 under the first and last rules
and gives no answer under `numeric_strict`. `1.2.3` and
`1,000.5.6` hold no token, `1e` and `1e+` hold no token, and
`5.e2` holds only the token 5. `5, 6` holds two tokens and
`5 ,6` holds only the token 5. A token over 64 characters or
with an exponent beyond 999 in absolute value is skipped
whole; later valid tokens still count under `numeric_first`
and `numeric_last`, while `numeric_strict` gives no answer
for such a whole generation.

Example: one record is id q1, model m1, generation "The answer is
B", gold "No", choices ["Yes", "No"]. Under letter_first the answer
is B, the second choice, correct. Under exact_text no answer is
extracted, because the generation is not exactly a choice after the
normalization stated above.

## Installation

Once PyPI accepts this package, install with
`pip install parseaudit`. Until then, install from source with
`pip install .` in the package directory. The R edition is
likewise available from source until CRAN accepts it, when
`install.packages("parseaudit")` will work.
The declared Python floor is 3.10 with no upper cap, so pip
will install it on Python 3.13 and later and will refuse
Python 3.9 and earlier. This release was tested only on
Python 3.12.3; Python 3.10, 3.11, 3.13, and later were not
tested here, and text handling under a different Python or
Unicode version may differ. The Python 3.12 classifier names
the tested version, not the install range. The R edition of
the same name and version implements eleven of the twelve
rules; its DESCRIPTION requires R 4.3.0 or later and it was
checked for this build on R 4.3.3; no other R version is
claimed for this build. Agreement between the editions was
checked on the eleven shared rules on the corpora stated below;
agreement outside those corpora is not claimed.

## Usage

```python
from parseaudit import audit, predictions
report = audit(records)
print(report.to_dict())
```

Calling audit(records) returns a report. report.to_dict() gives a
plain Python dict, a deep copy of the report data, with score by
rule, coverage, forced counts, and the interval with its endpoint
rules; it is not JSON text. Passing that dict to `json.dumps`
gives JSON text, and the command line `--format json` writes JSON. The command line reads JSON Lines, one record
object per line, and writes JSON or Markdown:

```bash
parseaudit records.jsonl --format md --out report.md
```

Flags: `--rules` takes comma separated rule names, `--seed` takes
an integer and defaults to 0, `--tolerance` takes a numeric value
and defaults to 0; it is an absolute tolerance used in numeric
mode only, where a prediction counts correct when it falls within
that distance of gold, `--format` takes `json` or `md` and defaults to
`json`, and `--out` takes an output path. Without `--out`, the
report is written to standard output.

For per record rows, use predictions(records): it returns one dict
per record and rule, with exactly the keys id, model, rule,
prediction, and forced, in that order. Prediction is the choice
label as supplied, an exact decimal string in numeric mode, or
None when the rule extracted no answer; forced is a bool.

The optional demo extra installs Streamlit. From a source checkout,
run `pip install ".[demo]"` and then
`streamlit run demo/streamlit_app.py`. The demo runs the local
package only and makes no model calls. Streamlit itself may
collect usage telemetry under its own settings, which this package
does not control.

## Limits

Mention is not answer. Choice order must match prompt letter order.
Medmarks below is shorthand for the public prediction set named
in this section, and a Medmarks row is one record run under one
rule. The eight shared choice rules are exact_text, letter_first,
letter_last, first_by_position, card_order, letter_or_snap,
fallback_default_first, and fallback_default_last. They were run
in each edition on the
same set: 597 ids for each of two models (gemma-3-4b-it and
medgemma-4b-it), 1,194 records in all, with three choices for
200 ids and four choices for 397 ids, from the public prediction
set `Neurips-2026-MLIntern-Repro/neurips26-medmarks-predictions`
at Hugging Face revision 79297ec06c756c64475b31139a1d16abb4823b4c, the pinned
revision used for the check.
The set was kept from the 600 ids common to both models at
rollout 0 (the generation index recorded as 0 in that set), dropping 3 ids that failed checks on matching choices
and gold across models, distinct choices with gold among them,
and generation length from 1 to 5,000 characters. The kept
record set used for the check has sha256
1a21141b0b7a6de5542f8f6c674fd3611cd494db03251660c661c18a633ab22a.
Python and R agreed on prediction and forced flag for all 9,552
rows from the eight shared choice rules (1,194 records times
eight rules). A separate recount in the Python edition from the per record
`predictions()` rows matched the audit counts exactly; that
recount checks aggregation only, because it uses the same
extraction code, and it was not a check that the extracted
answers were right. Agreement outside that set is not claimed.
No evidence claim is made for other numbers of choices. These checks are maintainer run. The kept record set
and the filter script are not shipped in either edition, and the
differential corpus is not shipped either, so an outside reader
cannot rerun them from the packages alone.
Agreement was also checked on a shared golden corpus of 36 rule
cases, 6 of them letter_or_snap, and on a seeded differential
corpus of 2,720 rule cases including 40 long generations run under both
`letter_or_snap` and `first_by_position`, which is why each of
those two rules has 280 differential cases in the table below,
with exact
prediction and forced flag agreement on those corpora. The R
edition ships the golden corpus; this edition was checked against
it in house and does not ship it. Numeric rules have a
Python only planted check, plus golden and differential
agreement evidence (240 differential cases per numeric rule),
and no Medmarks rows. The planted check is not a Python and R
agreement check. The planted corpus and the script that makes it are not shipped
in either edition, so that check cannot be rerun from the
packages alone. 
Corpus counts by rule are below. Counts in the table are rule cases,
one generation run under one rule, not records.
Golden cases check the expected prediction and forced flag. The
golden expected values were specified by hand in a maintainer
script that is not shipped; the Python edition was checked
against them there, and the shipped R test checks the same
values from the shipped golden file.
Differential and Medmarks cases check Python and R agreement on
prediction and forced flag, with Python as the differential
oracle, so they do not by themselves prove the extracted answer
is right.

| Rule | Golden cases | Differential cases | Medmarks rows |
|---|---:|---:|---:|
| exact_text | 3 | 240 | 1,194 |
| letter_first | 3 | 240 | 1,194 |
| letter_last | 2 | 240 | 1,194 |
| first_by_position | 5 | 280 | 1,194 |
| card_order | 2 | 240 | 1,194 |
| letter_or_snap | 6 | 280 | 1,194 |
| fallback_default_first | 2 | 240 | 1,194 |
| fallback_default_last | 1 | 240 | 1,194 |
| fallback_random_seeded | 0 | 0 | 0 |
| numeric_strict | 7 | 240 | 0 |
| numeric_first | 3 | 240 | 0 |
| numeric_last | 2 | 240 | 0 |

The totals are 36 golden rule cases, 2,720 differential rule
cases, and
9,552 Medmarks rows. The seeded rule is absent from those three
corpora because the R edition does not implement it. Its evidence
is a maintainer run planted corpus of 2,400 choice records, where
its prediction was checked to be one of the choices, its forced
flag was checked, and repeat runs with the same seed gave the same
report. The planted corpus also has 400 numeric records. The
fallback_random_seeded rule
picks the
same forced choice for the same record id in every model, so forced
answers for one id are not independent across models.

Score uses all records as the denominator, so an abstention counts
as not correct. Coverage is the share of records with any extracted
answer, including forced answers, and coverage can differ by rule.
Read each score with its coverage and forced count; the interval
is not an equal coverage comparison across rules.

Caps: 50,000 records, 5,000 characters per generation,
20,000,000 generation characters in total, 1,000 models. Very wide model sets take longer because rank and reversal
detail grows with model pairs.

## Links

Source: https://github.com/pchi1606/parseaudit
Issues: https://github.com/pchi1606/parseaudit/issues

## License

Released under the MIT license; see the LICENSE file.
