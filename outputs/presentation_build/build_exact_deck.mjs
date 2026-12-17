import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {Presentation, PresentationFile} from 'file:///C:/Users/Yaras/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs';

const ROOT='D:/HACK/college/RM-IPR/Finance-Intelligent-Analyst';
const BUILD=path.join(ROOT,'outputs/presentation_build');
const OUT=path.join(ROOT,'outputs/presentation');
const SKILL='C:/Users/Yaras/.codex/plugins/cache/openai-primary-runtime/presentations/26.1015.12040/skills/presentations';
const PY='C:/Users/Yaras/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe';
await fs.mkdir(path.join(BUILD,'previews'),{recursive:true});
await fs.mkdir(OUT,{recursive:true});
const manuscript=await fs.readFile('C:/Users/Yaras/.codex/attachments/ff506b8a-e4a2-4305-bcbc-17361307adc5/Pasted text.txt','utf8');
const previous=await fs.readFile(path.join(ROOT,'outputs/research_presentation_content.md'),'utf8');
const p=Presentation.create({slideSize:{width:1600,height:900}});
const C={navy:'#141414',teal:'#A63C17',text:'#171717',muted:'#505050',light:'#F6F3EF',white:'#FFFFFF',line:'#DCDCDC'};
const FONT='Times New Roman';
process.env.RUNTIME_NODE_MODULES='C:/Users/Yaras/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules';
process.env.RUNTIME_NODE='C:/Users/Yaras/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe';
const records=[];
async function suppliedImage(s,name,x,y,w,h,alt){
 const bytes=await fs.readFile('C:/Users/Yaras/AppData/Local/Temp/codex-clipboard-'+name+'.png');
 s.images.add({blob:bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength),contentType:'image/png',alt,fit:'contain',position:{left:x,top:y,width:w,height:h}});
}

const refs=[
 ['HiREC, 2025','Choe, Kim and Jung. Hierarchical Retrieval with Evidence Curation for Open-Domain Financial Question Answering on Standardized Documents. Findings of ACL.','https://arxiv.org/abs/2505.20368'],
 ['FinSage, 2025','Wang et al. FinSage: A Multi-aspect RAG System for Financial Filings Question Answering.','https://arxiv.org/abs/2504.14493'],
 ['CRAG, 2024','Yan et al. Corrective Retrieval Augmented Generation.','https://arxiv.org/abs/2401.15884'],
 ['Self-RAG, ICLR 2024','Asai et al. Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection. Preprint 2023.','https://arxiv.org/abs/2310.11511'],
 ['Zep, 2025','Rasmussen et al. Zep: A Temporal Knowledge Graph Architecture for Agent Memory.','https://arxiv.org/abs/2501.13956']
];
function text(s,t,x,y,w,h,size=32,color=C.text,bold=false,align='left'){
 const sh=s.shapes.add({geometry:'textbox',position:{left:x,top:y,width:w,height:h},fill:'none',line:{fill:'none',width:0}});
 sh.text=t;sh.text.style={fontFamily:FONT,typeface:FONT,fontSize:size,color,bold,alignment:align,verticalAlignment:'top',autoFit:'none',wrap:'square',insets:0};return sh;
}
function base(title,notes='',foot=''){
 const s=p.slides.add();s.background.fill=C.white;
 text(s,title,70,55,1460,90,48,C.navy,true);
 if(foot)text(s,foot,70,790,1410,70,20,C.muted);
 text(s,String(p.slides.items.length).padStart(2,'0'),1480,843,55,30,18,C.muted,false,'right');
 s.speakerNotes.text=notes;
 records.push({slide:p.slides.items.length,title,notes,foot});return s;
}
function lines(s,items,{x=80,y=185,w=1420,gap=116,size=33}={}){
 items.forEach((a,i)=>{text(s,String(i+1).padStart(2,'0'),x,y+i*gap,55,48,25,C.teal,true);text(s,a,x+78,y+i*gap-3,w-78,gap-14,size);});
}
function table(s,values,widths,{x=70,y=175,h=520,size=24,highlightLast=false}={}){
 const t=s.tables.add({rows:values.length,columns:values[0].length,left:x,top:y,width:widths.reduce((a,b)=>a+b,0),height:h,columnWidths:widths,values});
 t.borders.assign({fill:C.line,width:1,style:'solid'});
 for(let r=0;r<values.length;r++)for(let c=0;c<values[0].length;c++){
  const cell=t.getCell(r,c);cell.fill=r===0?C.navy:(highlightLast&&r===values.length-1?C.light:C.white);
  cell.text.style={fontFamily:FONT,typeface:FONT,fontSize:size,color:r===0?C.white:C.text,bold:r===0||(highlightLast&&r===values.length-1),alignment:c===0?'left':'left',verticalAlignment:'middle',insets:{left:13,right:10,top:10,bottom:8}};
 }
 return t;
}
function box(s,label,x,y,w=260,h=100,{fill=C.light,size=27,geometry='rect'}={}){
 const sh=s.shapes.add({geometry,position:{left:x,top:y,width:w,height:h},fill,line:{fill:C.teal,width:1.5}});
 sh.text=label;sh.text.style={fontFamily:FONT,typeface:FONT,fontSize:size,color:C.navy,bold:false,alignment:'center',verticalAlignment:'middle',autoFit:'none',wrap:'square',insets:12};return sh;
}
function link(s,a,b,from='right',to='left',dashed=false){return s.shapes.connect(a,b,{kind:'elbow',fromSide:from,toSide:to,line:{fill:C.teal,width:2.5,style:dashed?'dashed':'solid'},tail:{type:'triangle',width:'med',length:'med'}});}
function notes(n){return previous.split(new RegExp(`## Slide ${n} \\u2014 `))[1]?.split(/\n## /)[0]||'';}

// 01. Exact supplied institutional cover, unchanged.
{
 const s=p.slides.add();s.background.fill=C.white;
 await suppliedImage(s,'c3be52e2-dfa4-45bf-8c86-0c31c123fe48',0,0,1600,900,'Exact user-supplied title slide');
 s.speakerNotes.text='User-supplied cover preserved as an image, including institutional branding, subject, code and presenter names. Full manuscript title: Finance Intelligent Analyst: An Evidence-Grounded Multimodal Hybrid RAG Framework for Financial Document Analysis. This cover lists presenters, while the manuscript author list also includes Shashank S.';
 records.push({slide:1,title:'Title: supplied cover'});
}

// 02.
{
 const s=base('Abstract',notes(2),'Development prototype. Automated scores and source annotations remain provisional.');
 lines(s,[
 'Financial evidence spans narrative text, tables and visual elements, with repeated values across reporting periods.',
 'Finance Intelligent Analyst combines structured evidence, hybrid retrieval and query-aware reasoning.',
 'Source-bound calculations, financial validation and bounded recovery support traceable answers.',
 'The latest run scores 16 of 17 answerable questions correct, with 100% coverage and 94.1% precision.'
 ],{gap:138,size:33});
}
{
 const s=base('Introduction',notes(3));
 lines(s,['Annual reports and earnings documents distribute relevant evidence across pages and formats.','Semantic similarity alone can confuse adjacent quarters, annual totals and reporting bases.','Financial questions often require exact amounts, comparisons and explicit calculations.','The application separates evidence retrieval, numerical reasoning and answer verification.'],{gap:132});
}
{
 const s=base('Problem statement',notes(4));
 text(s,'How can a financial RAG system produce traceable answers while controlling numerical errors and unsupported evidence reuse?',80,180,1390,165,42,C.navy,true);
 lines(s,['Incomplete or incorrectly scoped evidence can cause an incorrect answer or unnecessary refusal.','LLM arithmetic can alter source precision, units or fiscal associations.','Citations and stored facts require checks against their supporting source contents.'],{y:410,gap:105,size:31});
}
{
 const s=base('Research objectives',notes(4));
 lines(s,['Represent extracted content as evidence with document and page provenance.','Combine semantic, lexical and graph retrieval with bounded context reconstruction.','Bind supported financial calculations to original source values.','Validate financial answers and apply bounded evidence recovery.','Record evaluation, latency, token usage and API cost for each response.'],{gap:108,size:31});
}
// 06. Exact supplied five-paper literature survey.
{
 const s=base('Literature survey',refs.map(r=>r.join('\n')).join('\n\n')+'\nThe supplied literature image is preserved unchanged. It contains clipped right-edge text and historical statements. Current supported memory-read checks exist, but broad reuse safety remains unestablished. Full-system superiority over published systems is not claimed.');
 await suppliedImage(s,'413b0727-f7a2-402e-b614-5abd9e53b90b',70,135,1460,728,'Exact supplied literature survey: HiREC, FinSage, CRAG, Self-RAG and Zep');
}
// 07. Manuscript evidence organization.
{
 const s=base('Evidence organization and knowledge storage','Manuscript sections III.B and III.C. These describe the complete system architecture; the development evaluation does not independently establish every modality or reconstruction component.');
 lines(s,['A common evidence object links text, tables, charts, facts and calculations to source locations.','Parent / child chunks support precise retrieval and contextual reconstruction.','Superchunk, section and neighboring evidence preserve surrounding context.','Structured financial facts retain company, metric, period, value, unit and evidence identifiers.','PostgreSQL stores evidence and records; pgvector, BM25 and Neo4j provide retrieval and navigation.'],{gap:108,size:31});
}

{
 const s=base('Research gap',notes(6));
 text(s,'Retrieval relevance, answer correctness and permission to store a financial fact are separate decisions.',80,180,1400,150,43,C.navy,true);
 lines(s,['A retrieved report can contain a value for the wrong period or financial basis.','A plausible calculation can use rounded or transcribed operands.','Previously supported evidence can change after memory admission.','Our work connects explicit checks across these decision boundaries.'],{y:385,gap:92,size:31});
}
// 09. Exact architecture diagram supplied by the user.
{
 const s=base('Methodology: overall system architecture','Exact supplied architecture image, unchanged. Includes semantic cache, conversation memory, pgvector, BM25, Neo4j, RRF, MMR, cross-encoder reranker, parent/child + superchunk expansion, financial reasoning, LLM/VLM reasoning, validator and targeted recovery. Architecture is complete; experimental activations differ. Cross-encoder and memory/cache reuse are disabled in the latest main benchmark.');
 await suppliedImage(s,'812d314c-3696-439c-8c40-8c2903ec9a13',350,140,900,715,'Exact supplied full architecture diagram');
}

// 10.
{
 const s=base('Methodology: document ingestion', 'Based on manuscript sections III.B and III.C. Document hierarchy and evidence metadata support contextual reconstruction. The presented benchmark does not isolate OCR or chart-understanding accuracy.');
 const labels=['File-type routing\nPDF and images','Parsing / OCR /\nvision where needed','Text, tables\nand visual evidence','Atomic objects\nwith provenance'];
 const ns=labels.map((a,i)=>box(s,a,75+i*390,220,285,125,{size:27}));ns.slice(1).forEach((n,i)=>link(s,ns[i],n));
 text(s,'Evidence metadata',80,435,600,55,34,C.navy,true);
 text(s,'Workspace and company scope\nDocument, page and section\nElement type and evidence identifier\nOriginal content and source hash',80,510,680,205,31);
 text(s,'Storage and reconstruction',850,435,680,55,34,C.navy,true);
 text(s,'Parent / child chunk relationships\nSection and neighbor expansion\nStructured financial facts\nSemantic, lexical and graph indexes',850,510,680,205,31);
}
// 11.
{
 const s=base('Methodology: hybrid retrieval workflow','Manuscript sections III.D and IV.C. Cross-encoder is optional and disabled in the latest evaluated configuration. Required exact-table tools have separate source access.','Full architecture. RRF = Reciprocal Rank Fusion. MMR = Maximal Marginal Relevance. CE is disabled in the latest benchmark.');
 const a=box(s,'Query analysis\nCompany and period',75,200,300,105),b=box(s,'Dense + BM25\nGraph retrieval',480,200,300,105),c=box(s,'Rank fusion\nand diversification',900,200,300,105);link(s,a,b);link(s,b,c);
 const d=box(s,'Cross-encoder\nreranking',900,435,300,105),e=box(s,'Parent / neighbor\ncontext expansion',480,435,300,105),f=box(s,'Bounded context\nand source citations',75,435,300,105);link(s,c,d,'bottom','top');link(s,d,e,'left','right');link(s,e,f,'left','right');
 text(s,'Dense search captures meaning. BM25 preserves exact terms. Graph retrieval navigation adds linked evidence.',80,635,1400,100,32);
}
// 12.
{
 const s=base('Methodology: query flowchart',notes(9),'Failed statement-receipt verification abstains. Other failures use the configured bounded recovery path.');
 const a=box(s,'Question +\nscope check',75,185,285,90),b=box(s,'Checked cache\nmatch?',470,185,280,95,{geometry:'diamond',size:24}),c=box(s,'Return cached\nanswer',970,185,330,95);link(s,a,b);link(s,b,c);text(s,'Yes',805,205,100,35,23,C.teal,true);
 const d=box(s,'Retrieve and\nselect evidence',470,350,280,90);link(s,b,d,'bottom','top');text(s,'No',775,298,100,35,23,C.teal,true);
 const e=box(s,'Supported tool or\ngrounded generation',470,500,280,95),f=box(s,'Financial\nvalidation',940,500,280,95,{geometry:'diamond',size:24});link(s,d,e,'bottom','top');link(s,e,f);
 const g=box(s,'Cited answer +\npersistence gate',1270,500,250,95,{size:24});link(s,f,g);text(s,'Pass',1227,462,90,35,22,C.teal,true);
 const h=box(s,'Bounded recovery\nor abstention',940,675,280,90,{size:25});link(s,f,h,'bottom','top');text(s,'Fail',1240,627,90,35,22,C.teal,true);
 text(s,'Cold evaluation bypasses cache reuse.',75,670,350,90,26,C.muted);
}
{
 const s=base('Financial reasoning and exact arithmetic',notes(10)+'\nImplementation: finance-rag/verification/statement_reader.py; operand_binding.py; financial_calculation.py. Tool scope is bounded.','Statement tools inspect original tables separately from the LLM context budget. Unsupported patterns fall back or abstain.');
 lines(s,['Resolve the requested metric, fiscal period and explicit unit caption.','Distinguish three-month quarterly columns from twelve-month annual columns.','Preserve original cell values and compute with Decimal arithmetic.','Retain exact operands, evidence identifiers and hashes for re-verification.'],{gap:112,size:32});
 text(s,'Operating margin (%) = operating income ÷ total revenue × 100',80,675,1400,65,35,C.teal,true);
}
{
 const s=base('Validation, memory and caching',notes(11)+'\nImplementation: validator.py, company_memory.py, conversation_memory.py, semantic_cache.py. Main evaluation disables reuse. Provider prompt-cache experiment did not confirm cached-token savings.','The main benchmark disables memory and answer-cache reuse. Provider prompt-cache savings remain unconfirmed.');
 lines(s,['Validation checks financial values, units, periods and source support, with bounded correction.','Conversation memory retains interaction context for follow-up questions and query rewriting.','Persistent company memory stores eligible financial facts with source provenance.','Memory admission and supported reads verify facts against current source evidence.','Version-aware semantic answer caching verifies source consistency and avoids generation calls on valid hits.','Provider prompt caching explores repeated-prefix reuse, evaluated separately from answer caching.'],{gap:94,size:30});
}

{
 const s=base('Novelty and implemented contributions',notes(12));
 lines(s,['Unified evidence representation connects financial content to source locations.','Source-cell receipts connect supported calculations to exact original operands.','Financial verification applies at generation, storage and supported read boundaries.','Bounded recovery and deterministic tool routing reduce unnecessary model work.','Recorded traces expose citations, answer origin, tokens, costs and timing.'],{gap:108,size:31});
}
{
 const s=base('Implementation and application workflow','Based on manuscript sections III.F and IV. Complete manuscript text is retained in this slide\'s notes for reference.\n\n'+manuscript);
 lines(s,['React provides document upload, financial chat and supporting-source views.','FastAPI exposes backend services, while LangGraph coordinates the full query workflow.','PostgreSQL stores documents, evidence, financial facts, conversations and calculations.','Duplicate and document-version checks support ingestion and evidence consistency.','Shared workflows return answers, citations and per-response usage and timing receipts.'],{gap:108,size:31});
}
{
 const s=base('Experimental setup',notes(13),'20 development questions. Cross-encoder and memory/cache reuse are disabled in the latest benchmark.');
 table(s,[['Setting','Latest evaluated configuration'],['Corpus','13 supplied financial documents, 782 indexed chunks'],['Questions','20 total: 17 labelled answerable and 3 labelled unanswerable'],['Generator','Groq: qwen/qwen3.8-27b, temperature 0'],['Workflow','Source verification, supported statement tools and bounded recovery'],['Cross-encoder','Disabled'],['Reuse regime','Cold: no memory reuse or answer-cache reuse'],['Usage / scoring','20/20 complete usage ledgers; provisional automated scorer']],[375,1085],{h:565,size:29});
}
// 17. Exact supplied answer evaluation, unchanged.
{
 const s=base('Results: answer evaluation',notes(14)+'\nExact user-supplied screenshot. Latest: 16 correct answerable questions, 0 false abstentions, coverage 100%, precision 94.1%, elapsed mean 44.49 seconds, mean input/output tokens 2959/167, mean API cost USD 0.003033. Historical CE corpus/trace consistency is unverified.','Provisional automated scores. Historical CE has corpus inconsistency. Missing historical usage stays Not logged.');
 await suppliedImage(s,'8075380b-1249-42b8-b87f-024b9d80aedc',45,190,1510,515,'Exact supplied answer evaluation table');
}

// 18. Exact supplied retrieval evaluation, unchanged.
{
 const s=base('Results: retrieval evaluation',notes(15)+'\nExact user-supplied screenshot. Historical rows preserve the supplied snapshot. Latest measured relaxed source match: 58.8%, 100%, 100%, 100%, MRR 0.747, mean retrieval 754.29 ms. Tool table reads are outside these ranked-candidate scores.','Recall@K retains the screenshot definition: source-match success rate. Historical CE is provisional; timing boundaries may differ.');
 await suppliedImage(s,'005185b6-8c81-44cd-97c9-574641eb12d9',55,150,1490,650,'Exact supplied retrieval evaluation table');
}

{
 const s=base('Discussion of the presented results',notes(14)+notes(15),'Historical stages are development history, not a fully controlled component ablation.');
 lines(s,['Latest V1 attempts all 17 labelled answerable questions and receives credit for 16.','Coverage measures attempted answers. Precision measures correctness among attempts.','Retrieval success at top K does not establish complete required-fact coverage.','The latest answer improvements include deterministic statement tools and validation changes.','Elapsed latency includes provider quota waiting, so provider conditions affect comparisons.'],{gap:105,size:31});
}
{
 const s=base('Future scope',notes(19));
 lines(s,['Extend document understanding to additional chart structures and complex financial tables.','Expand the financial-fact schema across companies, industries and reporting periods.','Develop stronger graph navigation for multi-hop financial questions.','Extend fine-grained claim and citation verification with human-reviewed references.','Evaluate continuously updated documents, persistent memory and caching at larger scale.'],{gap:108,size:31});
}
{
 const s=base('Conclusion',notes(20));
 lines(s,['Finance Intelligent Analyst separates retrieval, evidence-based reasoning and verification.','The implemented workflow preserves supported source values and fiscal associations.','The latest development evaluation reports 16/17 correct answerable responses with zero false abstentions.','The contribution is an auditable financial verification workflow, ready for broader controlled evaluation.'],{gap:140,size:34});
}
{
 const s=base('References',refs.map(r=>r.join('\n')).join('\n\n')+'\nManuscript and attached result screenshots supplied by the user. Local run: eval_artifacts/raw/latest_optimized_retest/20261020T132341Z.');
 refs.forEach((r,i)=>{text(s,`${i+1}. ${r[0]}`,80,175+i*112,360,45,29,C.teal,true);text(s,r[1],450,175+i*112,1050,63,25);const sh=text(s,r[2],450,239+i*112,1050,28,20,C.muted);sh.text.get(r[2]).link={uri:r[2],isExternal:true};});
}
{
 const s=p.slides.add();s.background.fill=C.white;
 text(s,'Thank you',85,220,1400,130,88,C.navy,true);
 text(s,'Questions and discussion',90,400,1400,75,42,C.teal);
 text(s,'Finance Intelligent Analyst\nDayananda Sagar College of Engineering, Bengaluru',90,650,1380,110,30,C.navy);
 s.speakerNotes.text='Demonstration: open http://127.0.0.1:8877/workspace and inspect the recorded latest run. Explain that this shows saved evaluation traces, not a new live run. Distinguish source-match retrieval scores from fact recall, and answer coverage from accuracy.';
 records.push({slide:p.slides.items.length,title:'Thank you'});
}

await fs.writeFile(path.join(BUILD,'slide_content.json'),JSON.stringify(records,null,2));
await fs.writeFile(path.join(ROOT,'outputs/presentation/README.md'),'# Finance Intelligent Analyst presentation\n\n24-slide PowerPoint based on the supplied manuscript. The supplied cover, architecture diagram, literature survey and two result tables are embedded unchanged. Other slide text and process diagrams are editable. All manuscript system components are retained, with source-cell verification, bounded recovery, conversation and company memory checks and version-aware caching. Speaker notes contain sources and measurement definitions. The complete supplied manuscript is preserved in the implementation slide notes. Provider prompt-cache savings are not established by these result tables.\n\nBuild source: ../presentation_build/build_exact_deck.mjs\n');
const draft=path.join(BUILD,'candidate.pptx');
await (await PresentationFile.exportPptx(p)).save(draft);
console.log('Draft exported: '+draft);
for(let i=0;i<p.slides.items.length;i++){
 const png=await p.export({slide:p.slides.items[i],format:'png',scale:0.8});
 await fs.writeFile(path.join(BUILD,'previews',`slide-${String(i+1).padStart(2,'0')}.png`),new Uint8Array(await png.arrayBuffer()));
 console.log('Rendered slide '+(i+1));
}
const {finalizePresentation}=await import(pathToFileURL(path.join(SKILL,'container_tools/artifact_tool_utils.mjs')).href);
const result=await finalizePresentation({workspaceDir:ROOT,candidatePath:draft,finalPath:path.join(OUT,'Finance_Intelligent_Analyst_Final.pptx'),pythonExecutable:PY,integrityValidatorPath:path.join(SKILL,'container_tools/inspect_presentation_package_integrity.py'),layoutValidatorPath:path.join(SKILL,'container_tools/inspect_presentation_layout_geometry.py'),layoutArgs:['--expected-slide-size-emu','15240000,8572500','--validate-bullet-geometry','--validate-heading-fit',...([17].flatMap(n=>['--require-native-table-slide',String(n)]))],requiredNativeTableOwnerSlides:[17],fontPolicy:{basis:'design',families:[FONT]},verifyArtifactToolImport:true,receiptPath:path.join(BUILD,'validation_exact.json')});
console.log(JSON.stringify(result,null,2));
