from pathlib import Path

root=Path(__file__).resolve().parents[2]
src=Path(__file__).with_name('build_deck.mjs').read_text(encoding='utf-8')
src=src.replace("const FONT='Arial';", "const FONT='Times New Roman';")
src=src.replace("const C={navy:'#14263E',teal:'#087F8C',text:'#203247',muted:'#56677A',light:'#EDF6F7',white:'#FFFFFF',line:'#DCE5EC'};", "const C={navy:'#141414',teal:'#A63C17',text:'#171717',muted:'#505050',light:'#F6F3EF',white:'#FFFFFF',line:'#DCDCDC'};")
src=src.replace("const records=[];", """process.env.RUNTIME_NODE_MODULES='C:/Users/Yaras/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules';
process.env.RUNTIME_NODE='C:/Users/Yaras/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe';
const records=[];
async function suppliedImage(s,name,x,y,w,h,alt){
 const bytes=await fs.readFile('C:/Users/Yaras/AppData/Local/Temp/codex-clipboard-'+name+'.png');
 s.images.add({blob:bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength),contentType:'image/png',alt,fit:'contain',position:{left:x,top:y,width:w,height:h}});
}
""")

def between(start,end,new):
 global src
 a=src.index(start);b=src.index(end,a)
 src=src[:a]+new+'\n'+src[b:]

between('// 01.', '// 02.', """// 01. Exact supplied institutional cover, unchanged.
{
 const s=p.slides.add();s.background.fill=C.white;
 await suppliedImage(s,'c3be52e2-dfa4-45bf-8c86-0c31c123fe48',0,0,1600,900,'Exact user-supplied title slide');
 s.speakerNotes.text='User-supplied cover preserved as an image, including institutional branding, subject, code and presenter names. Full manuscript title: Finance Intelligent Analyst: An Evidence-Grounded Multimodal Hybrid RAG Framework for Financial Document Analysis. This cover lists presenters, while the manuscript author list also includes Shashank S.';
 records.push({slide:1,title:'Title: supplied cover'});
}
""")
between('// 06–07.', "{\n const s=base('Research gap'", """// 06. Exact supplied five-paper literature survey.
{
 const s=base('Literature survey',refs.map(r=>r.join('\\n')).join('\\n\\n')+'\\nThe supplied literature image is preserved unchanged. It contains clipped right-edge text and historical statements. Current supported memory-read checks exist, but broad reuse safety remains unestablished. Full-system superiority over published systems is not claimed.');
 await suppliedImage(s,'413b0727-f7a2-402e-b614-5abd9e53b90b',70,135,1460,728,'Exact supplied literature survey: HiREC, FinSage, CRAG, Self-RAG and Zep');
}
// 07. Manuscript evidence organization.
{
 const s=base('Evidence organization and knowledge storage','Manuscript sections III.B and III.C. These describe the complete system architecture; the development evaluation does not independently establish every modality or reconstruction component.');
 lines(s,['A common evidence object links text, tables, charts, facts and calculations to source locations.','Parent / child chunks support precise retrieval and contextual reconstruction.','Superchunk, section and neighboring evidence preserve surrounding context.','Structured financial facts retain company, metric, period, value, unit and evidence identifiers.','PostgreSQL stores evidence and records; pgvector, BM25 and Neo4j provide retrieval and navigation.'],{gap:108,size:31});
}
""")
between('// 09.', '// 10.', """// 09. Exact architecture diagram supplied by the user.
{
 const s=base('Methodology: overall system architecture','Exact supplied architecture image, unchanged. Includes semantic cache, conversation memory, pgvector, BM25, Neo4j, RRF, MMR, cross-encoder reranker, parent/child + superchunk expansion, financial reasoning, LLM/VLM reasoning, validator and targeted recovery. Architecture is complete; experimental activations differ. Cross-encoder and memory/cache reuse are disabled in the latest main benchmark.');
 await suppliedImage(s,'812d314c-3696-439c-8c40-8c2903ec9a13',350,140,900,715,'Exact supplied full architecture diagram');
}
""")
src=src.replace("Optional Neo4j", "Neo4j graph retrieval")
src=src.replace("Optional graph", "Graph retrieval")
src=src.replace("Optional CE\\nreranking", "Cross-encoder\\nreranking")
src=src.replace("'RRF = Reciprocal Rank Fusion. MMR = Maximal Marginal Relevance. CE remains optional.'", "'Full architecture. RRF = Reciprocal Rank Fusion. MMR = Maximal Marginal Relevance. CE is disabled in the latest benchmark.'")
src=src.replace("'Dense search captures meaning. BM25 preserves exact terms. Optional graph navigation adds linked evidence.'", "'Dense search captures meaning. BM25 preserves exact terms. Neo4j navigation adds linked evidence.'")
start="{\n const s=base('Validation, memory and cache'"
end="{\n const s=base('Novelty and implemented contributions'"
between(start,end,"""{
 const s=base('Validation, memory and caching',notes(11)+'\\nImplementation: validator.py, company_memory.py, conversation_memory.py, semantic_cache.py. Main evaluation disables reuse. Provider prompt-cache experiment did not confirm cached-token savings.','The main benchmark disables memory and answer-cache reuse. Provider prompt-cache savings remain unconfirmed.');
 lines(s,['Validation checks financial values, units, periods and source support, with bounded correction.','Conversation memory retains interaction context for follow-up questions and query rewriting.','Persistent company memory stores eligible financial facts with source provenance.','Memory admission and supported reads verify facts against current source evidence.','Version-aware semantic answer caching checks workspace, company, context and source consistency.','Provider prompt caching was tested separately; cached-token savings remain unconfirmed.'],{gap:94,size:30});
}
""")
between('// 17.', '// 18.', """// 17. Exact supplied answer evaluation, unchanged.
{
 const s=base('Results: answer evaluation',notes(14)+'\\nExact user-supplied screenshot. Latest: 16 correct answerable questions, 0 false abstentions, coverage 100%, precision 94.1%, elapsed mean 44.49 seconds, mean input/output tokens 2959/167, mean API cost USD 0.003033. Historical CE corpus/trace consistency is unverified.','Provisional automated scores. Historical CE has corpus inconsistency. Missing historical usage stays Not logged.');
 await suppliedImage(s,'8075380b-1249-42b8-b87f-024b9d80aedc',45,190,1510,515,'Exact supplied answer evaluation table');
}
""")
between('// 18.', "{\n const s=base('Discussion of the presented results'", """// 18. Exact supplied retrieval evaluation, unchanged.
{
 const s=base('Results: retrieval evaluation',notes(15)+'\\nExact user-supplied screenshot. Historical rows preserve the supplied snapshot. Latest measured relaxed source match: 58.8%, 100%, 100%, 100%, MRR 0.747, mean retrieval 754.29 ms. Tool table reads are outside these ranked-candidate scores.','Recall@K retains the screenshot definition: source-match success rate. Historical CE is provisional; timing boundaries may differ.');
 await suppliedImage(s,'005185b6-8c81-44cd-97c9-574641eb12d9',55,150,1490,650,'Exact supplied retrieval evaluation table');
}
""")
src=src.replace("const s=p.slides.add();s.background.fill=C.navy;", "const s=p.slides.add();s.background.fill=C.white;")
src=src.replace("88,C.white,true", "88,C.navy,true").replace("42,'#A9E1E4'", "42,C.teal").replace("30,C.white);", "30,C.navy);")
src=src.replace("'README.md'),'# Finance Intelligent Analyst presentation", "'README.md'),'# Finance Intelligent Analyst presentation")
src=src.replace("23-slide editable PowerPoint based on the supplied manuscript, author details and five-paper literature table. Only the two supplied result tables are included.","23-slide PowerPoint based on the supplied manuscript. The supplied cover, architecture diagram, literature survey and two result tables are embedded unchanged. Other slide text and process diagrams are editable.")
src=src.replace("Finance_Intelligent_Analyst_Research.pptx", "Finance_Intelligent_Analyst_Final.pptx")
src=src.replace("[6,7,16,17,18]", "[16]")
src=src.replace("validation.json", "validation_exact.json")
Path(__file__).with_name('build_exact_deck.mjs').write_text(src,encoding='utf-8')
print('Prepared manuscript-aligned deck using five original images.')
