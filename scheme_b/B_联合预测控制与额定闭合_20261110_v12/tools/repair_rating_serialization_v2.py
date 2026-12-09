from common import *
text=(ROOT/'tools/assemble_conditional_rating_certificate.py').read_text(encoding='utf-8');anchor='sources=[ROOT/';assert anchor in text;text=text.replace(anchor,'checks={key:bool(value) for key,value in checks.items()}\n'+anchor,1)
(ROOT/'tools/assemble_conditional_rating_certificate_v2.py').write_text(text,encoding='utf-8')
write(ROOT/'reports/rating_serialization_fix.json',dict(utc=utc(),original_attempt='PreservedJSONserializationfailure beforewritingcertificate',repair='ConvertNumPybooleancheckstoPythonbool; all equations,numericoutputsandcriteriaunchanged'))
