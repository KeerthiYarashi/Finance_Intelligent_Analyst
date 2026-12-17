"""Build the completed component-study manuscript as an editable Word document."""
from pathlib import Path
import re
from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT=Path(__file__).resolve().parents[1]
source=ROOT/'docs/financial_memory_manuscript.md'
target=ROOT/'outputs/research_paper/Financial_Memory_Admission_Manuscript.docx'
target.parent.mkdir(parents=True,exist_ok=True)
doc=Document()
section=doc.sections[0]
section.page_width=Cm(21);section.page_height=Cm(29.7)
section.top_margin=Cm(2.2);section.bottom_margin=Cm(2.2)
section.left_margin=Cm(2.3);section.right_margin=Cm(2.3)
normal=doc.styles['Normal'];normal.font.name='Times New Roman';normal.font.size=Pt(11)
normal.paragraph_format.space_after=Pt(6)
normal.paragraph_format.line_spacing=1.08
for name,size in [('Title',19),('Heading 1',13),('Heading 2',11.5)]:
    style=doc.styles[name];style.font.name='Times New Roman';style.font.size=Pt(size)
    style.font.color.rgb=RGBColor.from_string('183C4B')
    style.paragraph_format.keep_with_next=True
doc.core_properties.title='Source-Bound Verification for Financial RAG Answers and Memory Admission'
doc.core_properties.subject='Source-grounded component study of financial fact admission'
doc.core_properties.author=''
footer=section.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
footer.add_run('Page ').font.size=Pt(9)
field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');footer._p.append(field)


def text_runs(paragraph,text):
    # Inline code is rendered as a readable path/name rather than markdown markup.
    for n,part in enumerate(re.split(r'(`[^`]+`)',text)):
        run=paragraph.add_run(part[1:-1] if part.startswith('`') else part)
        if part.startswith('`'):
            run.font.name='Consolas';run.font.size=Pt(8.5)


lines=source.read_text(encoding='utf-8').splitlines();i=0
while i<len(lines):
    line=lines[i].strip()
    if not line:
        i+=1;continue
    if line.startswith('|'):
        rows=[]
        while i<len(lines) and lines[i].strip().startswith('|'):
            cells=[c.strip() for c in lines[i].strip().strip('|').split('|')]
            if not all(re.fullmatch(r':?-+:?',c or '') for c in cells):
                rows.append(cells)
            i+=1
        table=doc.add_table(rows=1,cols=len(rows[0]));table.style='Light Shading Accent 1'
        for col,value in enumerate(rows[0]):table.rows[0].cells[col].text=value
        repeat=OxmlElement('w:tblHeader');table.rows[0]._tr.get_or_add_trPr().append(repeat)
        for values in rows[1:]:
            for cell,value in zip(table.add_row().cells,values):cell.text=value
        for row in table.rows:
            no_split=OxmlElement('w:cantSplit');row._tr.get_or_add_trPr().append(no_split)
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    paragraph.paragraph_format.space_after=Pt(4)
                    for run in paragraph.runs:
                        run.font.name='Times New Roman';run.font.size=Pt(9)
        doc.add_paragraph()
        continue
    if line.startswith('# '):
        paragraph=doc.add_paragraph(line[2:],'Title');paragraph.alignment=WD_ALIGN_PARAGRAPH.CENTER
    elif line.startswith('## '):doc.add_heading(line[3:],level=1)
    elif line.startswith('### '):doc.add_heading(line[4:],level=2)
    elif re.match(r'^\d+\. ',line):text_runs(doc.add_paragraph(style='List Number'),re.sub(r'^\d+\. ','',line))
    else:
        paragraph=doc.add_paragraph();text_runs(paragraph,line)
        if line.startswith('Keywords:'):
            for run in paragraph.runs:run.italic=True;run.font.size=Pt(10)
    i+=1
doc.save(target)
check=Document(target)
assert len(check.tables)==5,len(check.tables)
assert any('74 admission attempts' in p.text for p in check.paragraphs)
assert any('0/143' in c.text for table in check.tables for row in table.rows for c in row.cells)
print(target)
print('Verified Word document:',len(check.paragraphs),'paragraphs,',len(check.tables),'tables')
