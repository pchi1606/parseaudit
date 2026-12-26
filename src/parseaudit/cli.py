"""Command line entry point for parseaudit."""
import argparse,json,os,sys,tempfile
from .core import audit,load_jsonl,ValidationError
def main(argv=None):
    """Run the command line tool and return an exit code.

    Reads JSON Lines records and writes a JSON or Markdown report.
    Returns 0 on success, 2 for input that does not validate, and
    1 for a file problem. The output path must differ from input.
    """
    p=argparse.ArgumentParser(prog="parseaudit")
    p.add_argument("input");p.add_argument("--rules");p.add_argument("--seed",default="0")
    p.add_argument("--tolerance",default="0");p.add_argument("--format",choices=["json","md"],default="json")
    p.add_argument("--out")
    a=p.parse_args(argv)
    try:
        if a.out and os.path.abspath(a.out)==os.path.abspath(a.input):
            raise ValidationError(None,"output","output equals input")
        if a.out and os.path.exists(a.out) and os.path.exists(a.input) and os.path.samefile(a.out,a.input):
            raise ValidationError(None,"output","output equals input")
        rules=None
        if a.rules is not None:
            rules=a.rules.split(",")
            if any(not r for r in rules): raise ValidationError(None,"rules","empty rule")
        tol=a.tolerance
        if not __import__("re").fullmatch(r"[+-]?(?:[0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]+)?|[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?",tol):
            raise ValidationError(None,"tolerance","invalid tolerance")
        if not __import__("re").fullmatch(r"-?[0-9]{1,19}",str(a.seed)): raise ValidationError(None,"seed","invalid seed")
        report=audit(load_jsonl(a.input),rules=rules,seed=int(a.seed),tolerance=tol)
        text=(json.dumps(report.to_dict(),ensure_ascii=False,separators=(",",":"))+"\n") if a.format=="json" else report.to_markdown()
        if a.format=="json":
            # Print report rates with six decimal places in JSON text.
            import re
            text=re.sub(r'(?<=[{,])("(?:score|coverage|no_prediction_rate|score_on_covered|ambiguity_rate|low|high|width|minimum_margin)":)(-?[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?)',lambda m:m.group(1)+f"{float(m.group(2)):.6f}",text)
            text=re.sub(r'(?<=[{,])"margins":\[([^\]]*)\]',lambda m:'"margins":['+",".join(f"{float(x):.6f}" for x in m.group(1).split(",") if x)+"]",text)
    except ValidationError as e:
        print(str(e),file=sys.stderr);return 2
    except OSError as e:
        print(str(e),file=sys.stderr);return 1
    if not a.out:
        try:
            buf=getattr(sys.stdout,"buffer",None)
            if buf is not None:
                buf.write(text.encode("utf-8"));buf.flush()
            else:
                sys.stdout.write(text);sys.stdout.flush()
        except (OSError,ValueError) as e:
            print(f"error writing output: {e}",file=sys.stderr);return 1
        return 0
    d=os.path.dirname(os.path.abspath(a.out));tmp=None
    try:
        fd,tmp=tempfile.mkstemp(dir=d,prefix=".parseaudit-",suffix=".tmp")
        # mkstemp creates mode 0600; the report should carry the
        # mode of the file it replaces, or a normal new file mode.
        try: mode=os.stat(a.out).st_mode&0o777
        except OSError:
            umask=os.umask(0);os.umask(umask);mode=0o666&~umask
        fchmod=getattr(os,"fchmod",None)  # absent on Windows <3.13
        if fchmod is not None:
            try:
                fchmod(fd,mode)
            except Exception:
                os.close(fd)
                raise
        with os.fdopen(fd,"w",encoding="utf-8") as fh:
            fh.write(text);fh.flush();os.fsync(fh.fileno())
        os.replace(tmp,a.out)
    except Exception as e:
        if tmp:
            try: os.unlink(tmp)
            except OSError: pass
        print(f"error writing output: {e}",file=sys.stderr)
        return 1
    return 0
if __name__=="__main__": raise SystemExit(main())
