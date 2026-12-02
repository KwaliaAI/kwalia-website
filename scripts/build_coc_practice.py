#!/usr/bin/env python3
"""Rebuild B1's printed practice documents without adding fictional content.
Run with the existing WeasyPrint Python. The scan PDFs contain only B1's
printed sender/date/subject records, not invented full letter bodies.
"""
import csv, hashlib, html, io, json, re, zipfile
from pathlib import Path
import markdown
from weasyprint import HTML
ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / 'content/claude-on-claude/practice.md'
OUT = ROOT / 'assets/claude-on-claude/practice'
CSS = '''@page{size:A4;margin:22mm}body{font-family:DejaVu Sans;font-size:11pt;line-height:1.45;color:#151515}h1{font-size:16pt}table{border-collapse:collapse;width:100%;font-size:10pt}th,td{border-bottom:1px solid #ccc;padding:6px;text-align:left}blockquote{margin:0}section+section{break-before:page}p{orphans:3;widows:3}'''
def pdf(path, body):
    from weasyprint import CSS as Style
    HTML(string='<html lang="en"><meta charset="utf-8"><body>'+body+'</body></html>').write_pdf(path,stylesheets=[Style(string=CSS)])
def table(text):
    lines=[s for s in text.splitlines() if s.startswith('|')]
    return [[v.strip().replace('**','') for v in s.strip('|').split('|')] for s in lines if not re.fullmatch(r'[| :\-]+',s)]
def xlsx(path, rows):
    # Minimal standard OOXML workbook, using exact printed labels and numeric GBP values.
    ns='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    sheet=[]
    for i,row in enumerate(rows,1):
        cells=[]
        for j,value in enumerate(row):
            ref=chr(65+j)+str(i)
            if value.startswith('£'):
                cells.append(f'<c r="{ref}"><v>{value[1:].replace(",","")}</v></c>')
            else:cells.append(f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{html.escape(value)}</t></is></c>')
        sheet.append(f'<row r="{i}">'+''.join(cells)+'</row>')
    files={
      '[Content_Types].xml':'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>',
      '_rels/.rels':'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>',
      'xl/workbook.xml':f'<workbook xmlns="{ns}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Practice" sheetId="1" r:id="rId1"/></sheets></workbook>',
      'xl/_rels/workbook.xml.rels':'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>',
      'xl/worksheets/sheet1.xml':f'<worksheet xmlns="{ns}"><sheetData>'+''.join(sheet)+'</sheetData></worksheet>'}
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        for name,value in files.items():z.writestr(name,value)
def build():
    source=SOURCE.read_text();OUT.mkdir(parents=True,exist_ok=True)
    entries=[]
    for name,body in re.findall(r'^#### `([^`]+)`[^\n]*\n(.*?)(?=^#### |^### |\Z)',source,re.M|re.S):
        path=OUT/name
        if name.endswith('.pdf'):
            quoted='\n'.join(re.sub(r'^> ?', '',l) for l in body.splitlines() if l.startswith('>'))
            if name=='Larkspur_terms.pdf':
                intro,rest=quoted.split('*Page 1 of 8*',1)
                pages=re.split(r'\*Page \d of 8\*',rest)
                rendered=''.join('<section>'+markdown.markdown((intro if i==0 else '')+part,extensions=['tables'])+'</section>' for i,part in enumerate(pages))
            else: rendered=markdown.markdown(quoted,extensions=['tables'])
            pdf(path,rendered)
        elif name.endswith('.txt'):path.write_text(re.search(r'```\n(.*?)\n```',body,re.S)[1]+'\n')
        elif name.endswith('.xlsx'):xlsx(path,table(body))
        elif name.endswith('.csv'):
            with path.open('w',newline='') as f:csv.writer(f).writerows(table(body))
        else:raise ValueError(name)
        entries.append(name)
    for name,body in re.findall(r'^`(Email_tone_[^`]+)`\n\n```\n(.*?)\n```',source,re.M|re.S):
        (OUT/name).write_text(body+'\n');entries.append(name)
    scans=source.split('#### Folder `Mum_letters_COPY`',1)[1].split('#### ',1)[0]
    directory=OUT/'Mum_letters_COPY';directory.mkdir(exist_ok=True)
    for row in table(scans)[1:]:
        name,sender,date,subject=row
        pdf(directory/name,'<h1>'+html.escape(sender)+'</h1><p>'+html.escape(date)+'</p><p>'+html.escape(subject)+'</p>')
        entries.append('Mum_letters_COPY/'+name)
    note=('Claude on Claude — B1 practice pack\n\nEvery name, address, number and company is invented, as in the book.\n'
          'These files reproduce only the documents, excerpts and tables printed in B1.\n'
          'Willow_Court_tenancy.pdf contains the printed first page and charges only.\n'
          'Mum_letters_COPY contains the printed sender, date and subject for each letter;\n'
          'B1 does not print full letter bodies. None have been invented for this download.\n'
          'Care_summary_CHECK_ME.txt retains the planted error used in chapter 6.\n'
          'Spreadsheet amounts are numeric GBP; dates retain the printed labels (2026).\n'
          'Marsh invoice payment terms: 30 days; all amounts include VAT.\n')
    (OUT/'README.txt').write_text(note);entries.append('README.txt')
    records=[{'file':name,'sha256':hashlib.sha256((OUT/name).read_bytes()).hexdigest()} for name in entries]
    (ROOT/'content/claude-on-claude/practice-manifest.json').write_text(json.dumps({'source_sha256':hashlib.sha256(source.encode()).hexdigest(),'files':records},indent=2)+'\n')
    with zipfile.ZipFile(OUT.parent/'practice-pack.zip','w',zipfile.ZIP_DEFLATED) as z:
        for name in entries:z.write(OUT/name,name)
    links=''.join(f'<li><a download href="/assets/claude-on-claude/practice/{html.escape(name)}">{html.escape(name)}</a></li>' for name in entries if name!='README.txt')
    section=('<section id="practice"><h2>B1. The practice pack</h2><p>Every name, address, number and company here is invented. Practise on these first.</p>'
       '<p><a download href="/assets/claude-on-claude/practice-pack.zip">Download all practice files (.zip)</a> · '
       '<a download href="/assets/claude-on-claude/practice/README.txt">Read the pack notes (.txt)</a></p>'
       '<p>The files reproduce the documents, excerpts and tables printed in B1. The 20 letter files contain the printed sender, date and subject; full letter bodies are not printed in the book. The tenancy is the printed extract. The care summary keeps its planted error for chapter 6.</p><ul>'+links+'</ul></section>')
    (ROOT/'content/claude-on-claude/practice-links.html').write_text(section+'\n')
    print(f'{len(entries)-1} practice files plus README; ZIP built')
if __name__=='__main__':build()
