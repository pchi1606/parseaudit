"""Core rescoring logic for parseaudit.

Saved generations are rescored under stated extraction rules.
No model calls are made. Mention is not answer: ambiguity counts
mentions, while scores count extracted answers only.
"""
import copy, difflib, hashlib, json, math, re, unicodedata
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
from fractions import Fraction

CHOICE_CORE=["exact_text","letter_first","letter_last","first_by_position","card_order","letter_or_snap"]
STRESS=["fallback_default_first","fallback_default_last","fallback_random_seeded"]
NUMERIC=["numeric_strict","numeric_first","numeric_last"]
DEFS={
"exact_text":"Normalized generation equals normalized choice, style variant",
"letter_first":"First standalone uppercase letter decides, style variant",
"letter_last":"Last standalone uppercase letter decides, style variant",
"first_by_position":"Earliest kept mention decides, style variant",
"card_order":"First choice in supplied order with a kept mention decides, style variant",
"letter_or_snap":"Letter decides else closest text match forced by highest difflib Gestalt ratio of whole generation as supplied against each choice as supplied, no normalization, no cutoff, autojunk included, ties lexicographically largest choice, style variant",
"fallback_default_first":"Earliest kept mention decides, else first choice forced on a nonblank generation",
"fallback_default_last":"Earliest kept mention decides, else last choice forced on a nonblank generation",
"fallback_random_seeded":"Earliest kept mention decides, else seeded choice forced on a nonblank generation",
"numeric_strict":"Whole trimmed generation is one numeric token",
"numeric_first":"First numeric token decides",
"numeric_last":"Last numeric token decides"}
CLASSES={r:"core" for r in CHOICE_CORE}
CLASSES.update({r:"stress" for r in STRESS})
CLASSES.update({r:"numeric-core" for r in NUMERIC})
REGEX=r"(?<!\w|[.,])[+-]?(?:[0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]+)?|[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?(?!\w|\.[0-9]|,[0-9])"
TOKEN=re.compile(REGEX)
CREDIT="Related work: Cao, Gang and Veluri (2026) show a score can depend on the extraction rule and report ambiguity and coverage with an interval; Rao and Callison-Burch (2026) show protocol and abstention choices can move agreement, with exclusion leaving an interval. This package reports its own stated rule interval, not either paper method."
WARNINGS={
"choice_order_assumption":"Choice order is taken as supplied and letter rules depend on it.",
"mention_not_answer":"Ambiguity counts mentions, not answers.",
"descriptive_ranks":"Ranks and reversals are descriptive only.",
"subset_rule_set":"Headline interval uses the stated subset, not the core set.",
"seed_dependent_rules":"A stated rule depends on the seed."}

class ValidationError(ValueError):
    """Input that does not match the stated record shape or limits."""

    def __init__(self,index,field,message):
        """Store the record index, field name, and plain message."""
        super().__init__(message);self.index=index;self.field=field;self.message=message

def _norm(s):
    """Return text in normalized form for exact and mention checks."""
    return " ".join(unicodedata.normalize("NFC",s).casefold().split())
def _surrogate(s):
    """Return True when text holds a lone surrogate code point."""
    return any(0xD800<=ord(c)<=0xDFFF for c in s)
def _dec(v):
    """Parse a stated numeric value, or raise ValueError."""
    if isinstance(v,bool): raise ValueError
    if isinstance(v,int):
        if abs(v)>10**18: raise ValueError
        return Decimal(v)
    if isinstance(v,float):
        if not math.isfinite(v) or abs(v)>1e18: raise ValueError
        return Decimal(str(v))
    if isinstance(v,str):
        s=v
        if s!=s.strip(): raise ValueError
        if len(s)>64 or not re.fullmatch(r"[+-]?(?:[0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]+)?|[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?",s): raise ValueError
        m=re.search(r"[eE]([+-]?[0-9]+)$",s)
        if m and abs(int(m.group(1)))>999: raise ValueError
        return Decimal(s.replace(",",""))
    raise ValueError
def _tol_str(d):
    """Format a Decimal value in the stable report form."""
    with localcontext() as c:
        c.prec=4096;c.Emax=999999;c.Emin=-999999
        if d==0: return "0"
        n=d.normalize()
    adj=n.adjusted()
    if -6<=adj<=20:
        s=format(n,"f")
        return s.rstrip("0").rstrip(".") if "." in s else s
    s=format(n,"e")
    mant,exp=s.split("e");mant=mant.rstrip("0").rstrip(".")
    e=int(exp);return f"{mant}e{'+' if e>=0 else '-'}{abs(e)}"

def _validate(records,rules,seed,tolerance):
    """Check records, rules, seed, and tolerance against the caps.

    Caps are 50,000 records, 5,000 characters per generation,
    20,000,000 generation characters in total, and 1,000 models.
    Returns mode, rule list, tolerance, and models.
    """
    if not isinstance(records,(list,tuple)) or not records:
        raise ValidationError(None,"records","records must hold at least one record")
    if len(records)>50000: raise ValidationError(None,"records","too many records")
    first=None
    for r in records:
        if isinstance(r,dict): first=r;break
    if first is None: raise ValidationError(0,"records","record must be object")
    mode="choice" if "choices" in first else "numeric"
    total=0
    for i,r in enumerate(records):
        if not isinstance(r,dict): raise ValidationError(i,"records","record must be object")
        if ("choices" in r)!=(mode=="choice"): raise ValidationError(i,"mode","mixed mode")
        expected={"id","model","generation","gold"}|({"choices"} if mode=="choice" else set())
        if set(r)!=expected: raise ValidationError(i,"records","field set mismatch")
        for f in ("id","model"):
            v=r[f]
            if not isinstance(v,str) or not v.strip() or _surrogate(v) or any(ord(c)<32 or 127<=ord(c)<=159 or c=="|" for c in v):
                raise ValidationError(i,f,"invalid string")
        g=r["generation"]
        if not isinstance(g,str) or len(g)>5000 or _surrogate(g): raise ValidationError(i,"generation","invalid generation")
        total+=len(g)
        if mode=="choice":
            ch=r["choices"]
            if not isinstance(ch,(list,tuple)) or not (2<=len(ch)<=26): raise ValidationError(i,"choices","invalid choices")
            norms=[]
            for c in ch:
                if not isinstance(c,str) or len(c)>200 or _surrogate(c) or not _norm(c): raise ValidationError(i,"choices","invalid choice")
                norms.append(_norm(c))
            if len(set(norms))!=len(norms): raise ValidationError(i,"choices","duplicate choice")
            if r["gold"] not in list(ch): raise ValidationError(i,"gold","gold not a choice")
        else:
            try:_dec(r["gold"])
            except Exception: raise ValidationError(i,"gold","invalid gold")
    if total>20000000: raise ValidationError(None,"generation","too many characters")
    models=sorted({r["model"] for r in records})
    if len(models)>1000: raise ValidationError(None,"model","too many models")
    seen=set()
    for i,r in enumerate(records):
        k=(r["model"],r["id"])
        if k in seen: raise ValidationError(i,"id","duplicate model id")
        seen.add(k)
    byid={}
    for i,r in enumerate(records):
        if r["id"] in byid:
            j=byid[r["id"]];o=records[j]
            same=(o["gold"]==r["gold"] if mode=="choice" else _dec(o["gold"])==_dec(r["gold"]))
            if mode=="choice" and list(o["choices"])!=list(r["choices"]): same=False
            if not same: raise ValidationError(i,"gold","same id inconsistent")
        else: byid[r["id"]]=i
    idsets={m:{r["id"] for r in records if r["model"]==m} for m in models}
    allids=set().union(*idsets.values())
    for m in models:
        if idsets[m]!=allids:
            idx=next(i for i,r in enumerate(records) if r["model"]==m)
            raise ValidationError(idx,"id","id set mismatch")
    if rules is None:
        rules=list(CHOICE_CORE if mode=="choice" else NUMERIC)
    if not isinstance(rules,(list,tuple)) or not rules: raise ValidationError(None,"rules","invalid rules")
    rules=list(rules)
    if any(not isinstance(r,str) for r in rules): raise ValidationError(None,"rules","invalid rule")
    if len(set(rules))!=len(rules): raise ValidationError(None,"rules","duplicate rule")
    allowed=CHOICE_CORE+STRESS if mode=="choice" else NUMERIC
    for r in rules:
        if not isinstance(r,str) or r not in DEFS: raise ValidationError(None,"rules","unknown rule")
        if r not in allowed: raise ValidationError(None,"rules","wrong mode rule")
    if isinstance(seed,bool) or not isinstance(seed,int) or not (-2**63<=seed<2**63):
        raise ValidationError(None,"seed","invalid seed")
    try: tol=_dec(tolerance)
    except Exception: raise ValidationError(None,"tolerance","invalid tolerance")
    if tol<0: raise ValidationError(None,"tolerance","negative tolerance")
    return mode,rules,tol,models

def _occurrences(gen,choices):
    """Return kept choice mention spans in normalized generation text.

    Raw mentions are ordered by start, longer first at the same
    start, and scanned in that order. A raw mention is kept
    unless it lies strictly inside a mention already kept
    earlier in the scan, where strictly inside allows one
    shared end. A dropped mention drops nothing later.
    """
    ng=_norm(gen); spans=[]
    for ci,c in enumerate(choices):
        nc=_norm(c);start=0
        while True:
            j=ng.find(nc,start)
            if j<0: break
            e=j+len(nc)
            left=ng[j-1] if j else " ";right=ng[e] if e<len(ng) else " "
            if not (left.isalnum() or left=="_") and not (right.isalnum() or right=="_"):
                spans.append((j,e,ci))
            start=j+1
    spans.sort(key=lambda x:(x[0],-(x[1]-x[0])))
    kept=[];max_end=-1;max_end_start=None
    for s in spans:
        # Sweep: every kept span starts at or before s[0], so s is
        # strictly contained iff the largest kept end reaches past
        # s[1], or reaches s[1] from an earlier start.
        if max_end>s[1] or (max_end==s[1] and max_end_start is not None and max_end_start<s[0]):
            continue
        kept.append(s)
        if s[1]>max_end:
            max_end=s[1];max_end_start=s[0]
    return kept

def _letters(gen):
    """Return standalone uppercase letters with their positions."""
    return [(m.start(),m.group(1)) for m in re.finditer(r"(?<![A-Za-z0-9_])([A-Z])(?![A-Za-z0-9_])",gen)]

def _tokens(gen):
    """Return numeric tokens found in a generation, in order."""
    out=[]
    for m in TOKEN.finditer(gen):
        s=m.group(0)
        if len(s)>64: continue
        em=re.search(r"[eE]([+-]?[0-9]+)$",s)
        if em and abs(int(em.group(1)))>999: continue
        out.append(Decimal(s.replace(",","")))
    return out

def _predict(r,rule,seed,spans=None):
    """Apply one stated rule to one record.

    Returns the prediction, a forced flag, and an out of range flag.
    A forced answer is assigned even when no answer is stated.
    """
    gen=r["generation"]
    if not gen.strip(): return None,False,False
    if "choices" in r:
        choices=list(r["choices"])
        if rule=="exact_text":
            ng=_norm(gen)
            for c in choices:
                if ng==_norm(c): return c,False,False
            return None,False,False
        if rule in ("letter_first","letter_last","letter_or_snap"):
            ls=_letters(gen)
            if ls:
                letter=ls[0][1] if rule!="letter_last" else ls[-1][1]
                idx=ord(letter)-65
                if idx<len(choices): return choices[idx],False,False
                if rule!="letter_or_snap": return None,False,True
            if rule=="letter_or_snap":
                m=difflib.get_close_matches(gen,choices,n=1,cutoff=0.0)
                return (m[0] if m else None),True,False
            return None,False,False
        if spans is None: spans=_occurrences(gen,choices)
        if rule=="first_by_position" or rule.startswith("fallback"):
            if spans:
                s=sorted(spans,key=lambda x:(x[0],-(x[1]-x[0]),x[2]))[0]
                return choices[s[2]],False,False
            if rule=="first_by_position": return None,False,False
            if rule=="fallback_default_first": return choices[0],True,False
            if rule=="fallback_default_last": return choices[-1],True,False
            # Seeded fallback: same seed and id give the same choice
            # for every model, so the correlation is stated, not hidden.
            h=hashlib.sha256(json.dumps([seed,r["id"]],ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
            return choices[int(h,16)%len(choices)],True,False
        if rule=="card_order":
            present={s[2] for s in spans}
            for i,c in enumerate(choices):
                if i in present: return c,False,False
            return None,False,False
    else:
        toks=_tokens(gen)
        if rule=="numeric_strict":
            s=gen.strip()
            if len(s)>64: return None,False,False
            cand=s[:-1] if s.endswith(".") and re.fullmatch(r"[+-]?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)",s[:-1]) else s
            try:
                v=_dec(cand)
                if cand!=s or re.fullmatch(r"[+-]?(?:[0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]+)?|[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?",s):
                    return v,False,False
            except Exception: pass
            return None,False,False
        if not toks: return None,False,False
        return (toks[0] if rule=="numeric_first" else toks[-1]),False,False
    return None,False,False

def predictions(records,rules=None,seed=0,tolerance=0):
    """Return one prediction row per record and stated rule.

    Records carry id, model, generation, and gold, plus ordered
    choices for choice questions. Choice order must match prompt
    letter order. The eight shared choice rules were run in each
    edition on the same set of 597 ids for each of two models
    (gemma-3-4b-it and medgemma-4b-it), 1,194 records in all, kept
    from 600 ids common to both models at rollout 0 (the generation index recorded as 0 in that set) after dropping
    3 ids that failed checks on matching choices and gold, distinct
    choices with gold among them, and generation length. The named
    public prediction set at pinned Hugging Face revision
    79297ec06c756c64475b31139a1d16abb4823b4c. Python and
    R agreed on prediction and forced flag for all 9,552 rows from
    the eight shared choice rules. A separate recount in the Python edition from the per
    record predictions matched the audit counts exactly; that
    recount checks aggregation only and does not show the extracted
    answers were right. Agreement outside that set is not claimed.
    No evidence claim is made for other numbers of choices. These
    checks are maintainer run; the kept record set, the filter
    script, and the differential corpus are not shipped.
    Numeric rules have a Python only planted check, plus golden
    and differential agreement evidence (240 differential cases
    per numeric rule), and no rows from that public prediction
    set. The planted check
    is not a Python and R agreement check. The planted corpus and
    the script that makes it are not shipped in either edition.
    Medmarks is shorthand for that public prediction set, and a
    Medmarks row is one record run under one rule. No model calls
    are made.
    """
    mode,rules,tol,models=_validate(records,rules,seed,tolerance)
    out=[]
    for r in sorted(records,key=lambda x:(x["model"],x["id"])):
        spans=_occurrences(r["generation"],list(r["choices"])) if mode=="choice" and r["generation"].strip() else None
        for rule in rules:
            p,forced,oor=_predict(r,rule,seed,spans)
            out.append({"id":r["id"],"model":r["model"],"rule":rule,
                        "prediction":(_tol_str(p) if isinstance(p,Decimal) else p),"forced":forced})
    return out

def _r6(x):
    """Round a report value to six decimal places.

    Fraction inputs round from the exact rational value with
    half even ties, so a rate or margin never depends on the
    binary float nearest to it.
    """
    if isinstance(x,Fraction):
        with localcontext() as c:
            c.prec=50
            q=(Decimal(x.numerator)/Decimal(x.denominator)).quantize(
                Decimal("0.000001"),rounding=ROUND_HALF_EVEN)
        return float(q)+0.0 if q else 0.0
    return round(float(x)+0.0,6)

class Report:
    """An audit report that can be read as a dict or Markdown."""

    def __init__(self,data):
        """Store the report data built by audit."""
        self._data=data
    def to_dict(self):
        """Return a deep copy of the report as a plain dict."""
        return copy.deepcopy(self._data)
    def to_markdown(self):
        """Return the report as Markdown text."""
        d=self._data;lines=["# parseaudit report",f"Mode: {d['mode']}",f"Seed: {d['seed']}",
        f"Tolerance: {d['tolerance']}","Rules: "+", ".join(r["name"] for r in d["rules"])]
        for w in d["warnings"]: lines.append(f"Warning: {w['code']}: {w['message']}")
        for m in d["models"]:
            lines.append(f"## {m['model']}")
            lines.append(f"Ambiguity: {m['ambiguity_count']} of {m['n']}, mentions not answers")
            lines.append("| rule | score | coverage | no prediction | forced |")
            lines.append("|---|---|---|---|---|")
            for pr in m["per_rule"]:
                lines.append(f"| {pr['rule']} | {pr['score']:.6f} | {pr['coverage']:.6f} | {pr['no_prediction_rate']:.6f} | {pr['forced']} |")
            lines.append("")
            iv=m["intervals"][m["intervals"]["headline"]]
            lines.append(f"Interval {m['intervals']['headline']}: {iv['low']:.6f} to {iv['high']:.6f}, endpoints {', '.join(iv['low_rules'])} and {', '.join(iv['high_rules'])}, forced {', '.join(map(str,iv['low_forced']))} and {', '.join(map(str,iv['high_forced']))}")
            lines.append("")
            lines.append(CREDIT)
        mm=d["reversals"]["minimum_margin"]
        lines.append(f"Reversals descriptive: {d['reversals']['distinct_pairs']} pairs, minimum margin {'none' if mm is None else f'{mm:.6f}'}")
        return "\n".join(lines)+"\n"

def audit(records,rules=None,seed=0,tolerance=0):
    """Rescore saved generations under stated extraction rules.

    Score is the share of all records whose extracted answer equals
    gold, so an abstention counts as not correct. Coverage is the
    share where a rule extracts any answer, including forced
    answers, and can differ by rule; the interval is not an equal
    coverage comparison.
    The headline interval is the core interval by default: the
    lowest to highest score across the six core choice rules, or
    the three numeric rules in numeric mode. Stress and combined
    intervals are also reported when their rule sets are stated;
    any other stated set is reported as the subset headline.
    Related work: Cao, Gang and Veluri (2026) on extraction rule
    dependence and Rao and Callison-Burch (2026) on protocol and
    abstention choices. Caps are 50,000
    records, 5,000 characters per generation, 20,000,000
    generation characters in total, and 1,000 models.
    This is deterministic rescoring of saved text. It makes no
    claim about which rule is correct and no demand or uptake
    claim. Ambiguity counts, per model, records whose kept
    mentions name at least two distinct choices, or in numeric
    mode records holding at least two distinct numeric token
    values. Raw mentions are ordered by start, longer first at
    the same start, and scanned in that order; a raw mention
    is kept unless it lies strictly inside a mention already
    kept earlier in the scan, strictly inside allowing one
    shared end, and a dropped mention drops nothing later.
    Kept mentions feed first_by_position, card_order, the
    fallback rules mention step, and ambiguity only. The report top level
    interval_credit field holds the related work credit text, not
    a numeric credit. No model calls are made.
    """
    mode,rules,tol,models=_validate(records,rules,seed,tolerance)
    bymodel={m:[r for r in records if r["model"]==m] for m in models}
    scores={};exact={}
    model_entries=[]
    for m in models:
        recs=bymodel[m];n=len(recs);per=[]
        amb=0;span_cache={}
        for r in recs:
            if mode=="choice":
                sp=_occurrences(r["generation"],list(r["choices"])) if r["generation"].strip() else []
                span_cache[id(r)]=sp
                if len({s[2] for s in sp})>=2: amb+=1
            else:
                if len(set(_tokens(r["generation"])))>=2: amb+=1
        for rule in rules:
            correct=pred=forced=oor=0
            for r in recs:
                p,f,o=_predict(r,rule,seed,span_cache.get(id(r)));forced+=f;oor+=o
                if p is not None:
                    pred+=1
                    if mode=="choice":
                        correct+=p==r["gold"]
                    else:
                        with localcontext() as c:
                            c.prec=4096;c.Emax=999999;c.Emin=-999999
                            correct+=abs(p-_dec(r["gold"]))<=tol
            score=correct/n;scores[(m,rule)]=score;exact[(m,rule)]=Fraction(correct,n)
            per.append({"rule":rule,"correct":correct,"predicted":pred,"abstained":n-pred,
            "forced":forced,"out_of_range":oor,"score":_r6(Fraction(correct,n)),"coverage":_r6(Fraction(pred,n)),
            "no_prediction_rate":_r6(Fraction(n-pred,n)),"score_on_covered":(_r6(Fraction(correct,pred)) if pred else None)})
        def interval(rule_set):
            """Build one interval entry for a stated rule set."""
            if rule_set is None:return None
            ordered=[r for r in rules if r in set(rule_set)]
            vals=[(scores[(m,r)],r,next(x["forced"] for x in per if x["rule"]==r)) for r in ordered]
            low=min(v[0] for v in vals);high=max(v[0] for v in vals)
            return {"low":_r6(min(exact[(m,r)] for r in ordered)),"high":_r6(max(exact[(m,r)] for r in ordered)),"width":_r6(max(exact[(m,r)] for r in ordered)-min(exact[(m,r)] for r in ordered)),
            "low_rules":[r for v,r,f in vals if v==low],"high_rules":[r for v,r,f in vals if v==high],
            "low_forced":[f for v,r,f in vals if v==low],"high_forced":[f for v,r,f in vals if v==high],
            "rule_set":ordered}
        core=CHOICE_CORE if mode=="choice" else NUMERIC
        stress=STRESS if mode=="choice" else []
        allr=core+stress
        entries={"core":interval(core) if set(core)<=set(rules) else None,
        "stress":interval(stress) if stress and set(stress)<=set(rules) else None,
        "combined":interval(allr) if set(allr)<=set(rules) and set(allr)!=set(core) else None,
        "subset":None}
        if set(rules)==set(core): headline="core"
        elif stress and set(rules)==set(stress): headline="stress"
        elif set(rules)==set(allr): headline="combined"
        else:
            headline="subset";entries["subset"]=interval(rules)
        intervals={"headline":headline,**entries}
        model_entries.append({"model":m,"n":n,"ambiguity_count":amb,"ambiguity_rate":_r6(Fraction(amb,n)),
        "per_rule":per,"intervals":intervals,"ranks":{}})
    for entry in model_entries:
        ranks={}
        for rule in rules:
            vals=sorted((scores[(o,rule)] for o in models),reverse=True)
            ranks[rule]=1+sum(1 for v in vals if v>scores[(entry["model"],rule)])
        entry["ranks"]={"best":min(ranks.values()),"worst":max(ranks.values()),"per_rule":ranks}
    pairs=[];distinct=set();margins=[]
    for i,a in enumerate(models):
        for b in models[i+1:]:
            for x in range(len(rules)):
                for y in range(x+1,len(rules)):
                    r1,r2=rules[x],rules[y]
                    d1=scores[(a,r1)]-scores[(b,r1)];d2=scores[(a,r2)]-scores[(b,r2)]
                    if (d1>0 and d2<0) or (d1<0 and d2>0):
                        pairs.append({"models":[a,b],"rules":[r1,r2],"margins":[_r6(exact[(a,r1)]-exact[(b,r1)]),_r6(exact[(a,r2)]-exact[(b,r2)])]})
                        distinct.add((a,b));margins.append(min(abs(exact[(a,r1)]-exact[(b,r1)]),abs(exact[(a,r2)]-exact[(b,r2)])))
    warn=[]
    if mode=="choice": warn.append("choice_order_assumption")
    warn.append("mention_not_answer")
    if len(models)>=2: warn.append("descriptive_ranks")
    if model_entries and model_entries[0]["intervals"]["headline"]=="subset": warn.append("subset_rule_set")
    if "fallback_random_seeded" in rules: warn.append("seed_dependent_rules")
    # Hash the canonical input and rule set so a report can be
    # matched to the exact records and rules that produced it.
    canon=json.dumps(records,sort_keys=True,ensure_ascii=False,separators=(",",":"),default=list)
    triples=[[r,CLASSES[r],DEFS[r]] for r in rules]
    data={"schema_version":1,"package_version":"0.1.0","rules_version":1,"mode":mode,"seed":seed,
    "tolerance":_tol_str(tol),"input_sha256":hashlib.sha256(canon.encode()).hexdigest(),
    "rule_set_sha256":hashlib.sha256(json.dumps(triples,ensure_ascii=False,separators=(",",":")).encode()).hexdigest(),
    "grammar_sha256":hashlib.sha256(REGEX.encode()).hexdigest(),"interval_credit":CREDIT,
    "rules":[{"name":r,"class":CLASSES[r],"definition":DEFS[r]} for r in rules],"warnings":[{"code":w,"message":WARNINGS[w]} for w in warn],
    "models":model_entries,
    "reversals":{"distinct_pairs":len(distinct),"minimum_margin":(_r6(min(margins)) if margins else None),
    "detail_count":len(pairs),"denominator":(len(models)*(len(models)-1)//2)*(len(rules)*(len(rules)-1)//2),
    "pairs":pairs}}
    return Report(data)

def load_jsonl(path):
    """Load records from a JSON Lines file, one object per line."""
    out=[]
    with open(path,"rb") as fh: raw=fh.read()
    try: text=raw.decode("utf-8")
    except UnicodeDecodeError: raise ValidationError(None,"input","non utf8")
    # JSON Lines records end at a newline only; other Unicode
    # line boundaries can sit inside a JSON string value.
    for i,line in enumerate(text.split("\n")):
        line=line[:-1] if line.endswith("\r") else line
        if not line.strip(): continue
        def no_dup(pairs):
            """Build an object, raising on a repeated key."""
            d={}
            for k,v in pairs:
                if k in d: raise ValueError("duplicate key")
                d[k]=v
            return d
        try: obj=json.loads(line,object_pairs_hook=no_dup)
        except Exception: raise ValidationError(i,"input","malformed json")
        if not isinstance(obj,dict): raise ValidationError(i,"input","not object")
        out.append(obj)
    return out
