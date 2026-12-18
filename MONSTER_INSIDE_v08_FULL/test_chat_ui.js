// Node-only UI state / request tests; fake DOM + fake responses. Not browser E2E.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const src=fs.readFileSync(require('node:path').join(__dirname,'index.html'),'utf8');
const marker='// v0.8 獨立 AI 對話頁';
const code=src.slice(src.indexOf(marker),src.lastIndexOf('\nrender();'));
assert(code.startsWith(marker));
class Element {
 constructor(root,tag='div'){this.root=root||this;this.tag=tag;this.ids={};this.checks=[];this.dataset={};this.value='';this.checked=false;this.disabled=false;this.textContent='';this.classList={toggle(){}};}
 set innerHTML(html){
  this.html=html;
  if(this.root===this)this.ids={};
  for(const hit of html.matchAll(/<([a-z-]+)[^>]*\bid="([^"]+)"[^>]*>/gi)){
   const el=new Element(this.root,hit[1]);el.checked=/\bchecked\b/.test(hit[0]);
   this.root.ids[hit[2]]=el;
  }
  if(html.includes('chat-memory')){
   this.root.checks=[...html.matchAll(/class="chat-memory" value="([^"]+)"([^>]*)>/g)].map(m=>Object.assign(new Element(this.root,'input'),{value:m[1],checked:/checked/.test(m[2])}));
  }
 }
 get innerHTML(){return this.html||''}
 querySelector(s){return this.root.ids[s.slice(1)]||null}
 querySelectorAll(s){return s==='.chat-memory:checked'?this.root.checks.filter(e=>e.checked):[]}
 focus(){}
}
let pending, payloads=[], mode='ok', notes=[], persisted=0, confirmYes=true;
const rec={id:'r1',name:'手帳一',source:'測試手帳',createdAt:'2026-01-01',type:'stress',before:[3,4,5],methods:[]};
const rec2={id:'r2',name:'手帳二',source:'未授權',createdAt:'2026-01-02',type:'sad',before:[5,5,5],methods:[]};
const context={
 console,AbortController,document:{createElement:()=>new Element()},
 STATE:{view:'home',records:[rec,rec2],draft:{source:''},activeId:'r1'},
 DEF:{stress:{label:'壓力'},sad:{label:'難過'},anxiety:{label:'焦慮'}},
 safe:x=>String(x??''),monsterSVG:()=>'<svg></svg>',shortDate:x=>x,
 getRecord:()=>rec,render:()=>{},closeDetail:()=>{},route:v=>{context.STATE.view=v},
 aiNotes:()=>notes,aiSaveNotes:n=>{notes=n;return true},identity:()=> 'id',persist:()=>{persisted++;return true},
 confirm:()=>confirmYes,
 fetch:async(path,opt)=>{
  const request=JSON.parse(opt.body);payloads.push({path,request,code:opt.headers['X-Demo-Code']});
  if(mode==='pending')return new Promise((resolve,reject)=>{pending={resolve,reject};opt.signal.addEventListener('abort',()=>reject(new Error('aborted')),{once:true})});
  if(mode==='error')return{ok:false,json:async()=>({error:'測試錯誤'})};
  return{ok:true,json:async()=>({result:path.endsWith('/summary')?{event:'虛構事件',feelings:['生氣']}:mode==='safety'?{reply:'請尋求真人支持',status:'safety'}:{reply:'測試回應',status:'ok',plan:{mode:'LISTEN'},retrieved:[{id:'CS01',title:'傾聽'}],memory_used:request.records},tech:{model:'mock-only'}})};
 }
};
vm.createContext(context);
vm.runInContext(code+'\nglobalThis.test={CHAT,cq,chatOpen,chatEntry,chatSend,chatSummarize,chatClear,chatRefreshContext,chatButtons}',context);
const {CHAT,cq,chatOpen,chatSend,chatSummarize,chatClear,chatButtons}=context.test;
let passed=0;
function check(name,fn){fn();passed++;console.log('PASS',name)}
function authorize(){cq('chatCode').value='test-only';cq('chatConsent').checked=true;cq('chatConsent').onchange()}
(async()=>{
 chatOpen();
 check('independent chat page; initial consent required',()=>{assert.equal(context.STATE.view,'chat');assert(cq('chatSend').disabled);assert(!CHAT.history.length)});
 cq('chatText').value='第一句';await chatSend();
 check('no API request without consent',()=>assert.equal(payloads.length,0));
 authorize();await chatSend();
 check('first chat request excludes prior records by default',()=>{assert.equal(payloads[0].request.allow_memory,false);assert.equal(payloads[0].request.records.length,0);assert.equal(CHAT.history.length,2)});
 const originalPage=CHAT.page;context.STATE.view='journal';chatOpen();
 check('navigation reuses same session and transcript',()=>{assert.equal(CHAT.page,originalPage);assert.equal(CHAT.history.length,2)});
 CHAT.page.checks.find(x=>x.value==='r1').checked=true;cq('chatText').value='下一句';cq('chatMode').value='EXPLORE';await chatSend();
 check('authorized record and previous history only',()=>{const p=payloads.at(-1).request;assert.equal(p.mode,'EXPLORE');assert.equal(p.history.length,2);assert.equal(p.records.length,1);assert(p.records[0].summary.includes('測試手帳'));assert(!JSON.stringify(p.records).includes('未授權'))});
 CHAT.page.checks.forEach(x=>x.checked=false);cq('chatText').value='取消授權後';await chatSend();
 check('revoking selected records affects next request',()=>assert.equal(payloads.at(-1).request.records.length,0));
 await chatSummarize();
 check('summary generation does not save automatically',()=>assert.equal(notes.length,0));
 cq('chatSummaryText').value='使用者確認文字';cq('chatSaveSummary').onclick();
 check('only confirmed edited summary saved',()=>{assert.equal(notes[0].text,'使用者確認文字');assert(cq('chatSaveSummary').disabled)});
 cq('chatStop').onclick();
 check('manual end disables further chat, allows summary',()=>{assert(cq('chatSend').disabled);assert(!cq('chatSummary').disabled)});
 chatClear({context:{event:'現有紀錄'},recordId:'r1',origin:'care'});authorize();cq('chatText').value='直接聊';await chatSend();
 check('current emotion context included with consent',()=>assert.equal(payloads.at(-1).request.context.event,'現有紀錄'));
 cq('chatUseContext').checked=false;cq('chatText').value='不要帶入';await chatSend();
 check('current context can be deselected',()=>assert.equal(Object.keys(payloads.at(-1).request.context).length,0));
 await chatSummarize();cq('chatSummaryText').value='怪獸摘要';cq('chatSaveSummary').onclick();
 check('summary is linked to current monster by confirmation',()=>{assert.equal(rec.aiSummary,'怪獸摘要');assert.equal(persisted,1)});
 mode='error';cq('chatText').value='失敗案例';const before=CHAT.history.length;await chatSend();
 check('failed request preserves draft and adds no false response',()=>{assert.equal(CHAT.history.length,before);assert.equal(cq('chatText').value,'失敗案例');assert.match(cq('chatStatus').textContent,/測試錯誤/)});
 mode='pending';cq('chatText').value='等待回應';const promise=chatSend();cq('chatConsent').checked=false;cq('chatConsent').onchange();await promise;
 check('revoking all consent aborts pending work and clears session',()=>{assert.equal(CHAT.history.length,0);assert(!CHAT.busy);assert(!cq('chatConsent').checked);assert.equal(cq('chatCode').value,'');assert.equal(notes.length,1)});
 mode='safety';authorize();cq('chatText').value='虛構安全案例';await chatSend();
 check('safety response disables chat and summary',()=>{assert(CHAT.safety);assert(cq('chatSend').disabled);assert(cq('chatSummary').disabled)});
 check('no automatic persistence of transcript',()=>assert.equal(notes.length,1));
 console.log(passed+' state / request checks passed; fake DOM, no actual Groq calls.');
})().catch(e=>{console.error(e);process.exitCode=1});
