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
const manuscript=await fs.readFile('C:/Users/Yaras/.codex/attachments/fcf023d2-7dee-4a34-a0f0-293fffc4d339/Pasted text.txt','utf8');
const previous=await fs.readFile(path.join(ROOT,'outputs/research_presentation_content.md'),'utf8');
const p=Presentation.create({slideSize:{width:1600,height:900}});
const C={navy:'#14263E',teal:'#087F8C',text:'#203247',muted:'#56677A',light:'#EDF6F7',white:'#FFFFFF',line:'#DCE5EC'};
const FONT='Arial';
const records=[];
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
function link(s,a,b,from='right',to='left',dashed=false){return s.shapes.connect(a,b,{kind:'elbow',fromSide:from,toSide:to,line:{fill:C.teal,width:2.5,style:dashed?'dashed':'solid'},head:{type:'triangle',width:'med',length:'med'}});}
function notes(n){return previous.split(new RegExp(`## Slide ${n} \\u2014 `))[1]?.split(/\n## /)[0]||'';}

// 01. Manuscript identity, no invented affiliation or author role.
{
 const s=p.slides.add();s.background.fill=C.navy;
 text(s,'Finance Intelligent Analyst',80,100,1430,110,72,C.white,true);
 text(s,'An Evidence-Grounded Multimodal Hybrid RAG\nFramework for Financial Document Analysis',84,240,1420,180,45,C.white);
 text(s,'Shashank S · Asra Khanum S · G B Soumya\nKeerthi Yarashi · Prathiksha I S',85,540,1420,105,31,'#A9E1E4');
 text(s,'CSE (IoT and Cybersecurity including Blockchain Technology)\nDayananda Sagar College of Engineering, Bengaluru, India',85,710,1420,95,25,C.white);
 s.speakerNotes.text='Title and author information supplied by the user. Names retain manuscript order. Do not infer faculty/student roles. Manuscript contact details:\n'+manuscript.split('Abstract')[0];
 records.push({slide:1,title:'Title',notes:'Manuscript title and author details'});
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
 lines(s,['Represent extracted content as evidence with document and page provenance.','Combine semantic, lexical and optional graph retrieval with bounded context reconstruction.','Bind supported financial calculations to original source values.','Validate financial answers and apply bounded evidence recovery.','Record evaluation, latency, token usage and API cost for each response.'],{gap:108,size:31});
}
// 06–07. Exactly the five requested papers, split for readable native tables.
{
 const s=base('Literature survey: retrieval and verification',refs.slice(0,3).map(r=>r.join('\n')).join('\n\n')+'\nUser supplied literature table. Scope boundaries are our interpretation, not reproduced comparative failures.','Limitations and design boundaries addressed. No reproduced full-system superiority is claimed.');
 table(s,[['Paper / year','What the paper built','Limitation or design boundary','Our response'],
 ['HiREC, 2025','Hierarchical retrieval, evidence filtering and complementary queries.','Reported numerical-generation failure despite sufficient retrieved evidence.','Experimental source-cell binding and exact arithmetic preserve operands. One documented example corrected; broader effectiveness unproven.'],
 ['FinSage, 2025','Multimodal financial processing, hybrid retrieval and specialized reranking.','Retrieval contribution does not establish our financial memory-admission contract.','Check metric, period, value, currency, scale and evidence before storage. Additional capability; no superiority established.'],
 ['CRAG, 2024','Retrieval-quality assessment and corrective retrieval.','Passage relevance does not itself certify every financial claim.','Explicit numerical and metric–period checks for supported financial patterns.']],[205,360,400,495],{h:565,size:25});
}
{
 const s=base('Literature survey: reflection and memory',refs.slice(3).map(r=>r.join('\n')).join('\n\n')+'\nThe supplied Zep boundary is updated to reflect implemented read-time filtering. Transactional and graph-wide invalidation remain unestablished.','Programmatic checks complement these approaches. They do not establish better performance.');
 table(s,[['Paper / year','What the paper built','Limitation or design boundary','Our response'],
 ['Self-RAG, ICLR 2024','Retrieval, generation and self-critique using trained reflection tokens.','Reflection-token behavior requires specialized model training.','Programmatic financial checks around an existing generator avoid reflection-token training.'],
 ['Zep, 2025','Temporal graph memory, historical relationships and fact invalidation.','Temporal-memory performance does not establish our financial-specific admission rules.','Verify current sources and fact binding before admission. Supported reads also recheck sources; general lifecycle safety remains unproven.']],[220,355,390,495],{h:510,size:27});
}
{
 const s=base('Research gap',notes(6));
 text(s,'Retrieval relevance, answer correctness and permission to store a financial fact are separate decisions.',80,180,1400,150,43,C.navy,true);
 lines(s,['A retrieved report can contain a value for the wrong period or financial basis.','A plausible calculation can use rounded or transcribed operands.','Previously supported evidence can change after memory admission.','Our work connects explicit checks across these decision boundaries.'],{y:385,gap:92,size:31});
}
// 09. Editable native architecture.
{
 const s=base('Methodology: system architecture',notes(7)+'\nArchitecture source: user manuscript, implementation modules in finance-rag. Optional paths and chart/image capabilities are not separately established by the presented evaluation.','Architecture supports optional paths. Latest evaluation disables CE, memory reuse and answer-cache reuse.');
 const a=box(s,'PDF / image\ndocuments',80,195,270,105),b=box(s,'Extraction and\nevidence objects',460,195,300,105),c=box(s,'PostgreSQL\nsystem of record',890,195,300,105);
 link(s,a,b);link(s,b,c);
 const d=box(s,'pgvector + BM25\nOptional Neo4j',890,380,300,110),e=box(s,'Query analysis and\nhybrid retrieval',460,380,300,110),f=box(s,'React / FastAPI\nUser question',80,380,270,110);
 link(s,c,d,'bottom','top');link(s,f,e);link(s,d,e,'left','right');
 const g=box(s,'Context selection\nand expansion',460,585,300,110),h=box(s,'Calculator / tools\nGrounded LLM / VLM',890,585,300,110),i=box(s,'Validation and\ncited response',1260,585,260,110);
 link(s,e,g,'bottom','top');link(s,g,h);link(s,h,i);
 text(s,'LangGraph coordinates routing, bounded recovery and response state.',80,735,1420,45,26,C.muted);
}
// 10.
{
 const s=base('Methodology: document ingestion', 'Based on manuscript sections III.B and III.C. Document hierarchy and evidence metadata support contextual reconstruction. The presented benchmark does not isolate OCR or chart-understanding accuracy.','Proposed multimodal architecture. Current result tables do not establish a separate chart or image QA score.');
 const labels=['File-type routing\nPDF and images','Parsing / OCR /\nvision where needed','Text, tables\nand visual evidence','Atomic objects\nwith provenance'];
 const ns=labels.map((a,i)=>box(s,a,75+i*390,220,285,125,{size:27}));ns.slice(1).forEach((n,i)=>link(s,ns[i],n));
 text(s,'Evidence metadata',80,435,600,55,34,C.navy,true);
 text(s,'Workspace and company scope\nDocument, page and section\nElement type and evidence identifier\nOriginal content and source hash',80,510,680,205,31);
 text(s,'Storage and reconstruction',850,435,680,55,34,C.navy,true);
 text(s,'Parent / child chunk relationships\nSection and neighbor expansion\nStructured financial facts\nSemantic, lexical and graph indexes',850,510,680,205,31);
}
// 11.
{
 const s=base('Methodology: hybrid retrieval workflow','Manuscript sections III.D and IV.C. Cross-encoder is optional and disabled in the latest evaluated configuration. Required exact-table tools have separate source access.','RRF = Reciprocal Rank Fusion. MMR = Maximal Marginal Relevance. CE remains optional.');
 const a=box(s,'Query analysis\nCompany and period',75,200,300,105),b=box(s,'Dense + BM25\nOptional graph',480,200,300,105),c=box(s,'Rank fusion\nand diversification',900,200,300,105);link(s,a,b);link(s,b,c);
 const d=box(s,'Optional CE\nreranking',900,435,300,105),e=box(s,'Parent / neighbor\ncontext expansion',480,435,300,105),f=box(s,'Bounded context\nand source citations',75,435,300,105);link(s,c,d,'bottom','top');link(s,d,e,'left','right');link(s,e,f,'left','right');
 text(s,'Dense search captures meaning. BM25 preserves exact terms. Optional graph navigation adds linked evidence.',80,635,1400,100,32);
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
 const s=base('Validation, memory and cache',notes(11)+'\nImplementation: validator.py, company_memory.py, semantic_cache.py. No production-memory writes or memory reuse in main benchmark. No prompt-cache savings established.','Implemented checks cover supported patterns. Broad claim correctness and transactional memory safety remain unproven.');
 lines(s,['Financial validation checks value, unit, percentage direction and metric–period association.','Bounded evidence recovery adds missing evidence before regeneration or abstention.','Memory admission independently checks financial facts against current sources.','Supported memory reads rehydrate evidence and withhold stale or unverified records.','Version-aware answer caching checks scope and sources before reuse.'],{gap:108,size:30});
}
{
 const s=base('Novelty and implemented contributions',notes(12),'Proposed project contributions. Hybrid retrieval, graph databases, arithmetic and caching are established techniques.');
 lines(s,['Unified evidence representation connects financial content to source locations.','Source-cell receipts connect supported calculations to exact original operands.','Financial verification applies at generation, storage and supported read boundaries.','Bounded recovery and deterministic tool routing reduce unnecessary model work.','Recorded traces expose citations, answer origin, tokens, costs and timing.'],{gap:108,size:31});
}
{
 const s=base('Experimental setup',notes(13),'Development benchmark, not held-out multi-company evaluation. Two scorer/reference issues require review.');
 table(s,[['Setting','Latest evaluated configuration'],['Corpus','13 supplied financial documents, 782 indexed chunks'],['Questions','20 total: 17 labelled answerable and 3 labelled unanswerable'],['Generator','Groq: qwen/qwen3.8-27b, temperature 0'],['Workflow','Source verification, supported statement tools and bounded recovery'],['Cross-encoder','Disabled'],['Reuse regime','Cold: no memory reuse or answer-cache reuse'],['Usage / scoring','20/20 complete usage ledgers; provisional automated scorer']],[375,1085],{h:565,size:29});
}
// 17. User-provided answer table: all columns, all six rows.
{
 const s=base('Results: answer evaluation',notes(14)+'\nValues copied from the user-provided answer evaluation screenshot. Latency and token/cost values are means per response. Latest raw run: eval_artifacts/raw/latest_optimized_retest/20261020T132341Z. Historical CE has corpus/trace inconsistency.','Provisional automated scores. Historical CE has corpus inconsistency. Historical missing usage stays Not logged. Elapsed time includes quota waits.');
 table(s,[['Configuration','Correct','False\nabstentions','Coverage','Precision','Elapsed\nlatency (s)','Mean input /\noutput tokens','Mean API\ncost (USD)'],
 ['V0 · 13 documents','3','13','23.5%','75.0%','50.51','Not logged /\nNot logged','Not logged'],
 ['V1 · Hybrid + CE (historical)','4','11','35.3%','66.7%','18.97','Not logged /\nNot logged','Not logged'],
 ['V1 · Hybrid, no CE','4','12','29.4%','80.0%','20.03','Not logged /\nNot logged','Not logged'],
 ['V1 · Hybrid + Graph, before fixes','3','13','23.5%','75.0%','19.91','Not logged /\nNot logged','Not logged'],
 ['V1-R · Hybrid + Graph, no CE','10','5','70.6%','83.3%','26.76','Not logged /\nNot logged','Not logged'],
 ['Latest V1 · source verification + recovery','16','0','100.0%','94.1%','44.49','2959 / 167','0.003033']],[390,90,135,125,120,150,245,205],{x:70,y:185,h:540,size:23,highlightLast:true});
}
// 18. User-provided retrieval table.
{
 const s=base('Results: retrieval evaluation',notes(15)+'\nValues copied from the supplied relaxed source-matching screenshot. Earlier rows preserve the supplied snapshot; Latest computed from completed run. Source-match metrics exclude statement-tool table reads.','Recall@K retains the dashboard label for any-matching-source success rates. Historical snapshot; latest measured. CE row provisional. Retrieval timing boundaries may differ.');
 table(s,[['Configuration','Recall@1','Recall@5','Recall@10','Recall@20','MRR','Mean retrieval\nlatency (ms)'],
 ['V0 · 13 docs','0.0%','58.8%','82.4%','94.1%','0.252','65.99'],
 ['Earlier V1 · hybrid + CE*','29.4%','76.5%','94.1%','100%','0.519','2142.92'],
 ['V1 · hybrid, CE removed','52.9%','82.4%','88.2%','94.1%','0.639','2082.16'],
 ['V1 · hybrid + graph, before fixes','47.1%','94.1%','100%','100%','0.674','2840.08'],
 ['V1-R · hybrid + graph, no CE','58.8%','88.2%','100%','100%','0.713','2859.79'],
 ['Latest V1 · source verification + recovery','58.8%','100.0%','100.0%','100.0%','0.747','754.29']],[470,145,145,150,150,125,275],{h:540,size:25,highlightLast:true});
}
{
 const s=base('Discussion of the presented results',notes(14)+notes(15),'Historical stages are development history, not a fully controlled component ablation.');
 lines(s,['Latest V1 attempts all 17 labelled answerable questions and receives credit for 16.','Coverage measures attempted answers. Precision measures correctness among attempts.','Retrieval success at top K does not establish complete required-fact coverage.','The latest answer improvements include deterministic statement tools and validation changes.','Elapsed latency includes provider quota waiting, so provider conditions affect comparisons.'],{gap:105,size:31});
}
{
 const s=base('Limitations and future scope',notes(19));
 text(s,'Current limits',80,180,660,55,36,C.navy,true);
 text(s,'Small single-company development benchmark\n\nProvisional source annotations and scoring\n\nBounded table and financial-fact patterns\n\nChart / image QA not separately established',80,265,650,420,30);
 text(s,'Next evaluation',850,180,660,55,36,C.navy,true);
 text(s,'Human-reviewed multi-company questions\n\nMatched component ablations\n\nCitation and required-fact evaluation\n\nComplex charts, restatements and source updates',850,265,650,420,30);
 text(s,'Q12 percentage normalization and Q16 answerability require consistent review and rescoring across configurations.',80,740,1420,60,24,C.muted);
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
 const s=p.slides.add();s.background.fill=C.navy;
 text(s,'Thank you',85,220,1400,130,88,C.white,true);
 text(s,'Questions and discussion',90,400,1400,75,42,'#A9E1E4');
 text(s,'Finance Intelligent Analyst\nDayananda Sagar College of Engineering, Bengaluru',90,650,1380,110,30,C.white);
 s.speakerNotes.text='Demonstration: open http://127.0.0.1:8877/workspace and inspect the recorded latest run. Explain that this shows saved evaluation traces, not a new live run. Distinguish source-match retrieval scores from fact recall, and answer coverage from accuracy.';
 records.push({slide:23,title:'Thank you'});
}

await fs.writeFile(path.join(BUILD,'slide_content.json'),JSON.stringify(records,null,2));
await fs.writeFile(path.join(ROOT,'outputs/presentation/README.md'),'# Finance Intelligent Analyst presentation\n\n23-slide editable PowerPoint based on the supplied manuscript, author details and five-paper literature table. Only the two supplied result tables are included. Methodology includes current implemented source-cell verification, bounded recovery, memory checks and version-aware caching. Optional architecture capabilities are distinguished from measured evidence. Speaker notes contain sources and measurement definitions.\n\nBuild source: ../presentation_build/build_deck.mjs\n');
const draft=path.join(BUILD,'candidate.pptx');
await (await PresentationFile.exportPptx(p)).save(draft);
console.log('Draft exported: '+draft);
for(let i=0;i<p.slides.items.length;i++){
 const png=await p.export({slide:p.slides.items[i],format:'png',scale:0.8});
 await fs.writeFile(path.join(BUILD,'previews',`slide-${String(i+1).padStart(2,'0')}.png`),new Uint8Array(await png.arrayBuffer()));
 console.log('Rendered slide '+(i+1));
}
const {finalizePresentation}=await import(pathToFileURL(path.join(SKILL,'container_tools/artifact_tool_utils.mjs')).href);
const result=await finalizePresentation({workspaceDir:ROOT,candidatePath:draft,finalPath:path.join(OUT,'Finance_Intelligent_Analyst_Research.pptx'),pythonExecutable:PY,integrityValidatorPath:path.join(SKILL,'container_tools/inspect_presentation_package_integrity.py'),layoutValidatorPath:path.join(SKILL,'container_tools/inspect_presentation_layout_geometry.py'),layoutArgs:['--expected-slide-size-emu','15240000,8572500','--validate-bullet-geometry','--validate-heading-fit',...([6,7,16,17,18].flatMap(n=>['--require-native-table-slide',String(n)]))],requiredNativeTableOwnerSlides:[6,7,16,17,18],fontPolicy:{basis:'design',families:[FONT]},verifyArtifactToolImport:true,receiptPath:path.join(BUILD,'validation.json')});
console.log(JSON.stringify(result,null,2));
