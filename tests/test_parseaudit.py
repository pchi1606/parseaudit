"""Tests for parseaudit rules, validation, and the command line."""
import sys,unittest,json,tempfile,os
sys.path.insert(0,"src")
from parseaudit import audit,predictions,load_jsonl,ValidationError
from parseaudit.cli import main
CHOICE=[{"id":"q1","model":"m1","generation":"The answer is B","gold":"No","choices":["Yes","No"]},
{"id":"q1","model":"m2","generation":"Yes","gold":"No","choices":["Yes","No"]}]
class T(unittest.TestCase):
 """Test group T."""
 def test_choice(self):
  """Check test choice."""
  d=audit(CHOICE).to_dict();self.assertEqual(d["mode"],"choice")
  self.assertEqual(d["models"][0]["per_rule"][1]["correct"],1)
  self.assertIn("Related work: Cao, Gang and Veluri",audit(CHOICE).to_markdown())
 def test_numeric_traps(self):
  """Check test numeric traps."""
  cases=[("1,000.5","1000.5"),(".5","0.5"),("5.","5"),("1,00",None),("1.2.3",None),("1e1000000",None),("café5",None),("$5",None)]
  for gen,exp in cases:
   p=predictions([{"id":"1","model":"m","generation":gen,"gold":0}],rules=["numeric_strict"])[0]
   self.assertEqual(p["prediction"],exp,gen)
  for rule in ["numeric_first","numeric_last"]:
   for gen in ["about 1,00 units","about 1,2,3 units","about 1,0000 units"]:
    p=predictions([{"id":"1","model":"m","generation":gen,"gold":0}],rules=[rule])[0]
    self.assertEqual(p["prediction"],None,(rule,gen))
  for gen in ["1,2,3","1,0000"]:
   p=predictions([{"id":"1","model":"m","generation":gen,"gold":0}],rules=["numeric_strict"])[0]
   self.assertEqual(p["prediction"],None,gen)
  p=predictions([{"id":"1","model":"m","generation":"3-5","gold":3}],rules=["numeric_first","numeric_last"])
  self.assertEqual([x["prediction"] for x in p],["3","5"])
 def test_validation(self):
  """Check test validation."""
  with self.assertRaises(ValidationError): audit([])
  with self.assertRaises(ValidationError): audit([{"id":"1","model":"m","generation":"x","gold":True}])
  with self.assertRaises(ValidationError): audit(CHOICE,rules=["bogus"])
 def test_cli(self):
  """Check test cli."""
  with tempfile.TemporaryDirectory() as td:
   inp=os.path.join(td,"in.jsonl");out=os.path.join(td,"out.json")
   with open(inp,"w") as fh: fh.write("\n".join(json.dumps(r) for r in CHOICE))
   self.assertEqual(main([inp,"--out",out]),0)
   self.assertEqual(main([inp,"--out",inp]),2)
 def test_forced_whitespace(self):
  """Check test forced whitespace."""
  p=predictions([{"id":"1","model":"m","generation":"   ","gold":"Yes","choices":["Yes","No"]}],rules=["letter_or_snap","fallback_default_first"])
  self.assertEqual([x["prediction"] for x in p],[None,None])
class TStandalone(unittest.TestCase):
 """Standalone letter examples stated in the README."""
 def test_standalone_letter_examples(self):
  """Check the nine stated standalone letter examples."""
  cases=[("A.","letter_first","Yes",["Yes","No"]),
   ("A-B","letter_first","Yes",["Yes","No"]),
   ("A-B","letter_last","No",["Yes","No"]),
   ("I'm","letter_first","c9",[f"c{i}" for i in range(1,10)]),
   ("\u00c9","letter_first",None,["Yes","No"]),
   ("\u00c9A","letter_first","Yes",["Yes","No"]),
   ("a","letter_first",None,["Yes","No"]),
   ("E\u0301","letter_first","c5",["c1","c2","c3","c4","c5"]),
   ("A1","letter_first",None,["Yes","No"]),
   ("_A","letter_first",None,["Yes","No"])]
  for gen,rule,exp,choices in cases:
   p=predictions([{"id":"1","model":"m","generation":gen,
    "gold":choices[0],"choices":choices}],rules=[rule])[0]
   self.assertEqual(p["prediction"],exp,(gen,rule))
  p=predictions([{"id":"1","model":"m","generation":"I think B",
   "gold":"Yes","choices":["Yes","No"]}],rules=["letter_or_snap"])[0]
  self.assertEqual((p["prediction"],p["forced"]),("Yes",True))
  d=audit([{"id":"1","model":"m","generation":"New York","gold":"New York",
   "choices":["York","New York"]}]).to_dict()
  self.assertEqual(d["models"][0]["ambiguity_count"],0)
  d=audit([{"id":"1","model":"m","generation":"New York","gold":"New York",
   "choices":["New","New York"]}]).to_dict()
  self.assertEqual(d["models"][0]["ambiguity_count"],0)
  d=audit([{"id":"1","model":"m","generation":"a b c","gold":"a b",
   "choices":["a b","b c","x"]}]).to_dict()
  self.assertEqual(d["models"][0]["ambiguity_count"],1)
  for gen in ["\u00e9yes","yes\u00e9"]:
   p=predictions([{"id":"1","model":"m","generation":gen,
    "gold":"Yes","choices":["Yes","No"]}],rules=["first_by_position"])[0]
   self.assertEqual(p["prediction"],None,gen)
  p=predictions([{"id":"1","model":"m","generation":"test","gold":"testb",
   "choices":["testa","testb"]}],rules=["letter_or_snap"])[0]
  self.assertEqual((p["prediction"],p["forced"]),("testb",True))
class T2(unittest.TestCase):
 """Test group T2."""
 def test_golden_mutation_property(self):
  """Golden scores by hand, gold mutation flips them, deterministic."""
  d=audit(CHOICE).to_dict()
  # m1 generation "The answer is B", gold No: letter_first and
  # exact_text differ (letter B is No, whole text is not No).
  per={r["rule"]:r["correct"] for r in d["models"][0]["per_rule"]}
  self.assertEqual(per["letter_first"],1);self.assertEqual(per["exact_text"],0)
  self.assertEqual(d["models"][0]["intervals"]["headline"],"core")
  mutated=[dict(r,gold="Yes") for r in CHOICE]
  per2={r["rule"]:r["correct"] for r in audit(mutated).to_dict()["models"][0]["per_rule"]}
  self.assertEqual(per2["letter_first"],0)
  self.assertEqual(audit(CHOICE).to_dict(),audit(CHOICE).to_dict())
  with self.assertRaises(ValidationError): audit(CHOICE,rules=[[]])

class T3(unittest.TestCase):
 """Test group T3."""
 def rec(self,gen,choices=("Yes","No"),gold="Yes"):
  """Check rec."""
  return [{"id":"1","model":"m","generation":gen,"gold":gold,"choices":list(choices)}]
 def pred(self,gen,rule,**kw):
  """Check pred."""
  return predictions(self.rec(gen,**kw),rules=[rule])[0]["prediction"]
 def test_rule_cases(self):
  """Check test rule cases."""
  cases=[
   ("exact_text"," yes ","Yes"),("exact_text","Yes.",None),("exact_text","Yes No",None),
   ("letter_first","A","Yes"),("letter_first","B then A","No"),("letter_first","C",None),
   ("letter_last","A then B","No"),("letter_last","b",None),("letter_last","A", "Yes"),
   ("first_by_position","No, not Yes","No"),("first_by_position","Yes or No","Yes"),
   ("first_by_position","maybe",None),("first_by_position","no-op","No"),
   ("card_order","No, not Yes","Yes"),("card_order","only No","No"),("card_order","maybe",None),
   ("letter_or_snap","B","No"),("letter_or_snap","   ",None),
   ("fallback_default_first","maybe","Yes"),("fallback_default_last","maybe","No"),
   ("fallback_default_first","No","No"),("fallback_default_last","Yes","Yes")]
  for rule,gen,exp in cases:
   self.assertEqual(self.pred(gen,rule),exp,(rule,gen))
 def test_numeric_rule_cases(self):
  """Check test numeric rule cases."""
  for rule,gen,exp in [("numeric_strict","5","5"),("numeric_strict","5 and 6",None),
   ("numeric_first","a 5 b 6","5"),("numeric_last","a 5 b 6","6"),
   ("numeric_first","none",None),("numeric_last","1_000",None)]:
   p=predictions([{"id":"1","model":"m","generation":gen,"gold":0}],rules=[rule])[0]
   self.assertEqual(p["prediction"],exp,(rule,gen))
 def test_validation_hardening(self):
  """Check test validation hardening."""
  with self.assertRaises(ValidationError):
   audit([{"id":"1","model":"m","generation":"5","gold":" 5 "}])
  with self.assertRaises(ValidationError): audit(CHOICE,tolerance=1e30)
  with self.assertRaises(ValidationError): audit(CHOICE,tolerance=" 1 ")
 def test_occurrence_blowup_shape(self):
  """Check test occurrence blowup shape."""
  import time
  choices=[" ".join(["a"]*i) for i in range(1,27)]
  rec=[{"id":"1","model":"m","generation":"a "*2500,"gold":choices[0],"choices":choices}]
  t=time.time();d=audit(rec).to_dict();self.assertLess(time.time()-t,5)
  self.assertEqual(d["models"][0]["n"],1)
  # Every shorter mention lies strictly inside the longest kept
  # mention, so ambiguity is 0 and the longest choice decides.
  self.assertEqual(d["models"][0]["ambiguity_count"],0)
  p=predictions(rec,rules=["first_by_position"])[0]
  self.assertEqual(p["prediction"],choices[-1])
 def test_cli_hardening(self):
  """Check test cli hardening."""
  with tempfile.TemporaryDirectory() as td:
   inp=os.path.join(td,"in.jsonl")
   with open(inp,"w") as fh: fh.write("\n".join(json.dumps(r) for r in CHOICE))
   self.assertEqual(main([inp,"--tolerance","1_000"]),2)
   self.assertEqual(main([inp,"--seed","1_0"]),2)
   self.assertEqual(main([inp,"--out",os.path.join(td,"missing","out.json")]),1)
   self.assertEqual(main([td]),1)
   out=os.path.join(td,"out.json");self.assertEqual(main([inp,"--out",out]),0)
   with open(out) as fh: self.assertIn('"score":1.000000',fh.read())

class T4(unittest.TestCase):
 """Test group T4."""
 def test_seed_length_and_controls(self):
  """Check test seed length and controls."""
  with tempfile.TemporaryDirectory() as td:
   inp=os.path.join(td,"in.jsonl")
   with open(inp,"w") as fh: fh.write("\n".join(json.dumps(r) for r in CHOICE))
   self.assertEqual(main([inp,"--seed","9"*5000]),2)
  bad=[dict(CHOICE[0],id="q\x7f1"),CHOICE[1]]
  with self.assertRaises(ValidationError): audit(bad)
 def test_endpoint_stated_order(self):
  """Check test endpoint stated order."""
  rev=list(reversed(["exact_text","letter_first","letter_last","first_by_position","card_order","letter_or_snap"]))
  d=audit(CHOICE,rules=rev).to_dict()
  iv=d["models"][0]["intervals"]["core"]
  self.assertEqual(iv["rule_set"],rev)
  self.assertEqual(iv["low_rules"],[r for r in rev if r in iv["low_rules"]])

class T5(unittest.TestCase):
 """Test group T5."""
 def test_to_dict_is_copy(self):
  """Check test to dict is copy."""
  r=audit(CHOICE);d=r.to_dict();d["mode"]="mutated";d["models"][0]["n"]=999
  self.assertEqual(r.to_dict()["mode"],"choice")
  self.assertNotEqual(r.to_dict()["models"][0]["n"],999)
  self.assertIn("Mode: choice",r.to_markdown())

class T6(unittest.TestCase):
 """Fallback, boundary, and numeric edge cases stated in the README."""
 def pred(self,gen,rule,choices=("Yes","No")):
  """Return one prediction row for a choice generation."""
  return predictions([{"id":"1","model":"m","generation":gen,
   "gold":choices[0],"choices":list(choices)}],rules=[rule])[0]
 def num(self,gen,rule):
  """Return one prediction row for a numeric generation."""
  return predictions([{"id":"1","model":"m","generation":gen,
   "gold":0}],rules=[rule])[0]
 def test_fallback_definition(self):
  """Check mention step, forced defaults, seeded rule, and blank."""
  self.assertEqual(self.pred("No","fallback_default_first"),
   {"id":"1","model":"m","rule":"fallback_default_first",
    "prediction":"No","forced":False})
  self.assertEqual(self.pred("Yes No","fallback_default_last")["prediction"],"Yes")
  p=self.pred("maybe","fallback_default_first")
  self.assertEqual((p["prediction"],p["forced"]),("Yes",True))
  p=self.pred("maybe","fallback_default_last")
  self.assertEqual((p["prediction"],p["forced"]),("No",True))
  p=self.pred("No","fallback_random_seeded")
  self.assertEqual((p["prediction"],p["forced"]),("No",False))
  for rule in ["fallback_default_first","fallback_default_last",
               "fallback_random_seeded","letter_or_snap"]:
   p=self.pred("   ",rule)
   self.assertEqual((p["prediction"],p["forced"]),(None,False),rule)
 def test_boundary_definition(self):
  """Check Unicode mention boundary and ASCII letter boundary."""
  self.assertIsNone(self.pred("yes\u00b2","first_by_position")["prediction"])
  self.assertEqual(self.pred("yes\u203f","first_by_position")["prediction"],"Yes")
  self.assertEqual(self.pred("\u0301yes","first_by_position")["prediction"],"Yes")
  self.assertEqual(self.pred("\u0661A","letter_first")["prediction"],"Yes")
  self.assertEqual(self.pred("A\u0661","letter_first")["prediction"],"Yes")
 def test_numeric_edge_definition(self):
  """Check sign, decimal point, comma, and skipped token edges."""
  cases=[("1-2","numeric_first","1"),("1-2","numeric_last","2"),
   ("1 -2","numeric_last","-2"),("++5","numeric_first","5"),
   (".5","numeric_first","0.5"),("5.","numeric_first","5"),
   ("5..","numeric_first","5"),("5..","numeric_strict",None),
   ("1.2.3","numeric_first",None),("1,000.5.6","numeric_first",None),
   ("1e","numeric_first",None),("1e+","numeric_first",None),
   ("5.e2","numeric_first","5"),("5.e2","numeric_strict",None),
   ("5, 6","numeric_last","6"),("5 ,6","numeric_last","5"),
   ("1e1000 and 7","numeric_first","7"),
   ("1e1000","numeric_strict",None)]
  for gen,rule,exp in cases:
   self.assertEqual(self.num(gen,rule)["prediction"],exp,(gen,rule))
  long_token="9"*65+" and 7"
  self.assertEqual(self.num(long_token,"numeric_first")["prediction"],"7")

class T7(unittest.TestCase):
 """Record set caps, tolerance parity, and CLI number form."""
 def test_total_generation_char_cap(self):
  """Exactly 20,000,000 characters passes; one more fails."""
  recs=[{"id":str(i),"model":"m","generation":"x"*5000,"gold":"Yes",
   "choices":["Yes","No"]} for i in range(4000)]
  d=audit(recs,rules=["exact_text"]).to_dict()
  self.assertEqual(d["models"][0]["n"],4000)
  recs.append({"id":"4000","model":"m","generation":"x","gold":"Yes",
   "choices":["Yes","No"]})
  with self.assertRaises(Exception) as cm:
   audit(recs,rules=["exact_text"])
  self.assertIn("too many characters",str(cm.exception))
 def test_numeric_tolerance_exact_decimal_and_gold_forms(self):
  """0.9 vs gold 1.1 at tolerance 0.2 is correct; gold 1,000 valid."""
  rec=[{"id":"1","model":"m","generation":"0.9","gold":1.1}]
  d=audit(rec,tolerance=0.2).to_dict()
  self.assertEqual(d["models"][0]["per_rule"][0]["correct"],1)
  rec=[{"id":"1","model":"m","generation":"1000","gold":"1,000"}]
  d=audit(rec).to_dict()
  self.assertEqual(d["models"][0]["per_rule"][0]["correct"],1)
  for bad_id in ["q\x1f1","q\x7f1","q\u00851","q|1"]:  # pipe rejected too, as CHANGELOG/NEWS now state
   with self.assertRaises(ValidationError):
    audit([{"id":bad_id,"model":"m","generation":"Yes","gold":"Yes",
     "choices":["Yes","No"]}])
  with self.assertRaises(ValidationError):
   audit([{"id":"1","model":"m|1","generation":"Yes","gold":"Yes",
    "choices":["Yes","No"]}])
 def test_cli_tiny_rate_six_decimals(self):
  """A 0.00002 score prints 0.000020, not corrupted exponent form."""
  with tempfile.TemporaryDirectory() as td:
   inp=os.path.join(td,"in.jsonl");out=os.path.join(td,"out.json")
   with open(inp,"w") as fh:
    for i in range(50000):
     fh.write(json.dumps({"id":str(i),"model":"m","generation":"Yes",
      "gold":"Yes" if i==0 else "No","choices":["Yes","No"]})+"\n")
   self.assertEqual(main([inp,"--rules","exact_text","--out",out]),0)
   with open(out) as fh: text=fh.read()
   self.assertIn('"score":0.000020',text)
   self.assertEqual(json.loads(text)["models"][0]["per_rule"][0]["correct"],1)
class T8(unittest.TestCase):
 """JSON Lines boundaries, output file mode, and exact rounding."""
 def test_jsonl_unicode_line_boundary_inside_string(self):
  """U+2028 inside a generation is data, not a record break."""
  with tempfile.TemporaryDirectory() as td:
   inp=os.path.join(td,"in.jsonl")
   rec=dict(CHOICE[0],generation="Yes\u2028No")
   with open(inp,"wb") as fh:
    fh.write((json.dumps(rec,ensure_ascii=False)+"\r\n").encode("utf-8"))
    fh.write((json.dumps(CHOICE[1])+"\n").encode("utf-8"))
   rows=load_jsonl(inp)
   self.assertEqual(len(rows),2)
   self.assertEqual(rows[0]["generation"],"Yes\u2028No")
 def test_cli_output_mode_and_string_keys_untouched(self):
  """New file gets normal mode; replaced file keeps its exact mode.

  A model name holding score text is data. Modes asserted exactly:
  0o600 (mkstemp default) must fail the new-file case under a
  known umask, and replacement must preserve 0o640 exactly.
  """
  with tempfile.TemporaryDirectory() as td:
   inp=os.path.join(td,"in.jsonl");out=os.path.join(td,"out.json")
   recs=[dict(r,id="q"+str(i),model='m","score":9.5') for i,r in enumerate(CHOICE)]
   with open(inp,"w") as fh: fh.write("\n".join(json.dumps(r) for r in recs))
   old_umask=os.umask(0o022)
   try:
    self.assertEqual(main([inp,"--out",out]),0)
    self.assertEqual(os.stat(out).st_mode&0o777,0o644)
    os.chmod(out,0o640)
    self.assertEqual(main([inp,"--out",out]),0)
    self.assertEqual(os.stat(out).st_mode&0o777,0o640)
   finally: os.umask(old_umask)
   with open(out) as fh: text=fh.read()
   self.assertIn('score\\":9.5',text)
   self.assertEqual(json.loads(text)["models"][0]["model"],'m","score":9.5')
 def test_r6_exact_half_even(self):
  """Rates round from the exact fraction, ties to even."""
  from fractions import Fraction
  from parseaudit.core import _r6
  self.assertEqual(_r6(Fraction(1,16000)),0.000062)
  self.assertEqual(_r6(Fraction(3,16000)),0.000188)
  self.assertEqual(_r6(Fraction(-1,10**9)),0.0)
class TCliOutErrors(unittest.TestCase):
 """--out without os.fchmod (Windows <3.13) and error reporting."""
 def test_out_without_fchmod_and_error_message(self):
  """Missing fchmod still writes; write failure reports on stderr."""
  import io,contextlib
  with tempfile.TemporaryDirectory() as td:
   inp=os.path.join(td,"in.jsonl");out=os.path.join(td,"out.json")
   with open(inp,"w") as fh: fh.write("\n".join(json.dumps(r) for r in CHOICE))
   saved=getattr(os,"fchmod",None)
   if saved is not None: del os.fchmod
   try:
    self.assertEqual(main([inp,"--out",out]),0)
   finally:
    if saved is not None: os.fchmod=saved
   self.assertTrue(os.path.exists(out))
   err=io.StringIO()
   with contextlib.redirect_stderr(err):
    rc=main([inp,"--out",os.path.join(td,"no-such-dir","out.json")])
   self.assertEqual(rc,1)
   self.assertIn("error writing output",err.getvalue())

if __name__=="__main__":unittest.main()
