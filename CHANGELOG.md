# Changelog

## 0.1.0 (unreleased)

Markdown reports put a blank line after each table; stdout
writes UTF-8 bytes so non-ASCII model names cannot crash on
an ASCII stream. R named choices score like unnamed choices.
Version claims corrected to R 4.3.3 / stringi 1.8.3 /
ICU 74.2 for this build.

The R edition pins the decimal mark in numeric conversion,
so `options(OutDec = ",")` cannot corrupt numeric gold or
tolerance; regression tested in R.

The R edition now converts numeric gold and tolerance with
the shortest round trip decimal form matching Python for
ordinary magnitudes (extreme values can differ in form), its
string exponent limit actually fires, and pipe rejection is
tested in R for both id and model. This build's R checks ran
on R 4.3.3 (stringi 1.8.3, ICU 74.2); earlier text naming
other versions was stale. The Python `--out` path no longer fails
silently where `os.fchmod` is unavailable (Windows before
Python 3.13): the mode step is skipped there and write
errors are reported on stderr with exit code 1.

JSON Lines input splits records at a newline only, so a Unicode
line boundary inside a generation stays data. Report rates and
margins round to six decimal places from the exact fraction,
ties to even. The command line report file carries the mode of
the file it replaces, or a normal new file mode, and report
number formatting never rewrites text inside a string value.
The shipped R golden corpus test now fails if the golden file
is missing instead of skipping.


Caps: 50,000 records, 5,000 characters per generation,
20,000,000 generation characters in total, and 1,000 models,
the same in the Python and R editions.

First version. Rescores saved generations under twelve stated
extraction rules and reports score, coverage, forced counts,
ambiguity, interval, and ranking movement. No model calls.
Ambiguity counts, per model, records whose kept mentions name at
least two distinct choices, or in numeric mode records holding
at least two distinct numeric token values. A raw mention is a
mention before one filter: raw mentions are ordered by start
position, longer first at the same start, and scanned in that
order, and a raw mention is kept unless it lies strictly
inside a mention already kept earlier in the scan; a dropped
mention never causes a later mention to be dropped. Strictly
inside means the kept mention starts at or before it and ends
at or after it, with at least one of those two strict, so
York on `New York` is dropped for sharing the end, and New
at the same start as New York is dropped as the shorter
mention. Overlap with neither strictly inside the other
keeps both. `first_by_position`, `card_order`, the fallback
rules mention step, and ambiguity use kept mentions only;
`exact_text`, the letter rules, `letter_or_snap`, and the
numeric rules use no raw or kept mentions. Mention and
numeric token boundaries are Unicode letter or number or
underscore, while the standalone letter boundary is ASCII
letter, ASCII digit, or underscore only. The report top level `interval_credit` field holds the
related work credit text, not a numeric credit. Medmarks is
shorthand for the named public prediction set, and a Medmarks row
is one record run under one rule. The `letter_or_snap` closest
match is the highest Python `difflib` Gestalt ratio of the whole
generation as supplied against each choice text as supplied,
with no normalization, no cutoff, autojunk behavior included,
and ties to the lexicographically largest choice. On
`I think B` with Yes/No the ratio is zero against both
choices, so Yes wins that zero similarity tie, flagged
forced. Comma forms such as `1,00`, `1,2,3`, and `1,0000`
are no numeric token at all, and no part of any of them is
extracted; commas need one to three digits before the first
comma and exactly three digits in each later group. report.to_dict() gives a plain Python
dict, not JSON text; `json.dumps` on that dict gives JSON.
Mention is not answer. The R edition of the same name and
version implements eleven rules. Rules version 1, reported
as `rules_version` 1, names this exact set of twelve Python
and eleven R rule definitions; a changed rule definition gets
a new rules version. The stress and combined intervals have
no R counterpart: in the R edition those entries are `NULL`
because the seeded stress rule is absent there. Agreement between the editions
was checked on the eleven shared rules on the corpora stated here;
agreement outside those corpora is not claimed. Agreement was also
checked on a shared golden corpus of 36 rule cases and a seeded
differential corpus of 2,720 rule cases. Counts are rule cases,
one generation run under one rule, not records. The golden
expected values were specified by hand in a maintainer script
that is not shipped; the Python edition was checked against
them there, and the shipped R test checks the same values from
the shipped golden file. The eight shared choice rules were run in
each edition on the same set of 597 ids for each of two models
(gemma-3-4b-it and medgemma-4b-it), 1,194 records in all, kept
from 600 ids common to both models at rollout 0 (the generation index recorded as 0 in that set) after dropping
3 ids that failed checks on matching choices and gold across
models, distinct choices with gold among them, and generation
length from 1 to 5,000 characters, from a
named public prediction set at pinned Hugging Face
revision 79297ec06c756c64475b31139a1d16abb4823b4c. Python and R agreed on prediction and forced flag for
all 9,552 rows from the eight shared choice rules. A separate
recount in the Python edition from the per record predictions matched the audit
counts exactly; that recount checks aggregation only and does
not show the extracted answers were right. Agreement outside
that set is not claimed. No evidence claim is made for other
numbers of choices. These checks are maintainer run. The kept record set
and the filter script are not shipped in either edition, and the
differential corpus is not shipped either, so an outside reader
cannot rerun them from the packages alone.
Numeric rules have a Python only planted check, plus golden
and differential agreement evidence (240 differential cases
per numeric rule), and no Medmarks rows. The planted check is
not a Python and R agreement check. The planted corpus and the
script that makes it are not shipped in either edition. The README table gives corpus counts by rule across the
golden, differential, and Medmarks corpora. A standalone letter is
an uppercase A to Z letter not next to an ASCII letter, an ASCII
digit, or an underscore; a non ASCII letter neither counts nor
blocks an adjacent A to Z letter. Examples of the standalone
letters present: `A.` contains A, `A-B` contains A and B so
`letter_first` takes A and `letter_last` takes B, `I'm` contains
I, the precomposed letter E with an acute accent contains none,
that precomposed letter followed by A contains A, and `a`
contains none; the decomposed form, E plus a combining acute
accent, contains E; `A1` and `_A` contain no standalone letter,
because a digit or an underscore next to A blocks it. These
nine examples are exercised
by `test_standalone_letter_examples` in the Python tests, which
ship in the source distribution only and not in the wheel, and by
the R test named "standalone letter examples stated in the README"
in the shipped R tests. The seeded fallback uses SHA256
of the seed and record id, not the Python hash function, so
PYTHONHASHSEED and the process do not change it; this was
checked with PYTHONHASHSEED set to 0 and to 12345, giving
identical forced choices on a 40 record check; that check
covered the seeded fallback forced choice only. It picks the same forced
choice for the same record id in every model, so forced
answers for one id are not independent across models.
Related work: Cao, Gang and Veluri (2026,
doi:10.48550/arXiv.2610.33604) on extraction rule dependence, and
Rao and Callison-Burch (2026, doi:10.48550/arXiv.2606.00093) on
protocol and abstention choices. This package reports its own
stated rule interval, not either paper method. This release
declares a Python floor of 3.10 with no upper cap, so pip
will install it on Python 3.13 and later and refuse Python
3.9 and earlier; it was tested only on Python 3.12.3, and
Python 3.10, 3.11, 3.13, and later were not tested here. The
R edition DESCRIPTION requires R 4.3.0 or later and was
checked for this build on R 4.3.3; no other R version is
claimed for this build.
The fallback rules take the earliest kept mention when one
exists and force only on a nonblank generation with no kept
mention: first choice, last choice, or the seeded choice in
Python; a blank generation abstains under every fallback rule
and under `letter_or_snap`. Mention boundaries are checked in
normalized text and block only for a Unicode letter or number
category or an underscore; numeric token boundaries, sign
attachment, decimal point and comma edge forms, and skipped
long or large exponent tokens are stated in the README. The
Python assertions for them ship in the source distribution
only, not in the wheel; the R assertions ship in the R source
tarball tests. The tolerance comparison is exact decimal
arithmetic in both editions (0.9 against gold 1.1 at tolerance
0.2 counts correct), numeric gold may be a token string such
as `1,000` in both editions, and id and model reject the same
characters in both editions: the pipe character `|` and
control characters, including the C1 range.
The release workflow builds and tests in a job with read only
contents permission and publishes from a separate job holding
only the identity token permission. The build backend is
setuptools>=77, not an exact pin. Install from source until PyPI accepts
the package, when `pip install parseaudit` will work; the R
edition is likewise from source until CRAN accepts it.
