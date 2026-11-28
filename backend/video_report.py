import io, zipfile
from xml.sax.saxutils import escape

MIME='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
def make(title, rows, report=None):
 def line(s,heading=False):
  clean=''.join(c for c in str(s) if ord(c)>=32 and ord(c) not in (65534,65535) and not 55296<=ord(c)<=57343)
  return '<w:p><w:pPr><w:bidi/><w:jc w:val="right"/></w:pPr><w:r><w:rPr><w:rtl/>'+('<w:b/><w:bCs/><w:sz w:val="34"/><w:szCs w:val="34"/>' if heading else '')+'</w:rPr><w:t xml:space="preserve">'+escape(clean)+'</w:t></w:r></w:p>'
 items=[line('تقرير الفيديو | المهندس خالد سلمان',True),line(title)]
 if report:
  items += [line('تحليل مبني على الكلام المفرّغ، وليس على المشاهد',True)] + [line(x) for x in report['answer'].splitlines()] + [line('• '+x) for x in report['points']]
  if report['times_ms']:items.append(line('مواضع الاستدلال (ثوانٍ): '+', '.join(str(round(x/1000,1)) for x in report['times_ms'])))
 items.append(line('النص الأصلي والترجمة بالتوقيت',True))
 for r in rows:
  n=max(0,int(r['start_ms']))//1000;items.extend([line(f'{n//60:02}:{n%60:02}',True),line(r['original']),line(r['translation'])])
 result=io.BytesIO()
 with zipfile.ZipFile(result,'w',zipfile.ZIP_DEFLATED) as z:
  z.writestr('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
  z.writestr('_rels/.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
  z.writestr('word/document.xml','<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'+''.join(items)+'<w:sectPr/></w:body></w:document>')
 return result.getvalue()
