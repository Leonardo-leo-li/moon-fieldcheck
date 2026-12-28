// Read only the event stream from stdin. The renderer accepts a fixed vocabulary.
'use strict';
const fs=require('node:fs'),path=require('node:path');
const {TextDecoder}=require('node:util');
const names={
 ADDED:'新版新增引文域',REMOVED:'新版缺少原引文域',ITEMS_CHANGED:'引文中的条目有变化',ID_CHANGED:'疑似引文标识变化',
 INVALID_JSON:'无法解析输入',INVALID_EVENT:'事件格式不符',ORPHAN_INSTR:'域外指令',ORPHAN_SEPARATE:'缺少域起点',ORPHAN_END:'孤立的域终点',
 DUPLICATE_SEPARATE:'重复的域分隔符',INSTR_AFTER_SEPARATE:'结果区出现域指令',UNCLOSED_FIELD:'域缺少结束标记',
 BAD_CITATION_JSON:'引文数据无法解析',MISSING_CITATION_ID:'缺少引文标识',UNSTABLE_CITATION_ID:'引文标识不稳定',
 DUPLICATE_CITATION_ID:'引文标识重复',INVALID_CITATION_ITEMS:'条目列表无效',MISSING_ITEM_ID:'缺少条目标识'
};
const count=x=>Number.isSafeInteger(x)&&x>=0?x:0;
const loc=x=>count(x)?'第 '+x+' 段':'—';
function fixedName(code){return Object.hasOwn(names,code)?names[code]:'待复核的域异常'}
function section(r,label,isNote=false){
 const place=(p,n)=>isNote&&count(n)?label+' '+count(n)+' · '+loc(p):loc(p);
 const items=r.changes.map(c=>[fixedName(c.code),place(c.before,c.before_note),place(c.after,c.after_note),({ADDED:'核实是否有意新增',REMOVED:'检查是否删除或解除链接',ITEMS_CHANGED:'对照原稿核对所引文献',ID_CHANGED:'核对合稿是否重建了域'})[c.code]||'对照原稿']);
 for(const x of r.issues)items.push([fixedName(x.code),x.side==='before'?place(x.paragraph,x.note):'—',x.side==='after'?place(x.paragraph,x.note):'—',count(x.field)?'核对本区第 '+count(x.field)+' 个域'+(count(x.related)?'，关联域 '+count(x.related):''):'核对所在段落的域标记']);
 const metrics=[['引文域','citations'],['书目域','bibliographies'],['可比引文','stable'],['普通域','other']];
 const row=values=>'<tr>'+values.map(v=>'<td>'+v+'</td>').join('')+'</tr>';
 const flagged=r.issues.length>0;
 const summary=isNote?' · '+count(r.before_notes)+' → '+count(r.after_notes)+' 条':'';
 const title='<h2>'+label+summary+'</h2>';
 if(isNote&&!r.before_notes&&!r.after_notes)return title+'<p>两份文档的正文中均没有此类有效注释锚点。</p>';
 return title+
 '<p>记录到 '+items.length+' 项待核对结果，其中 '+r.changes.length+' 项引文变化、'+r.issues.length+' 项结构或标识提示。'+count(r.unchanged)+' 条可比引文的条目标识保持一致。</p>'+
 '<article>'+metrics.map(([label,k])=>'<div>'+label+' · 原稿 → 新版<b>'+count(r.before[k])+' → '+count(r.after[k])+'</b></div>').join('')+'</article>'+
 (flagged?'<aside>本区有异常，只对照两侧可识别的共同标识，暂停报告本区的新增、缺失与标识变化。请先复核结构。</aside>':'')+
 (!r.before.citations||!r.after.citations?'<aside>本区至少一侧没有检测到可识别的引文域。纯文本引文或已解除链接的内容可能无法定位。</aside>':'')+
 '<section><table><thead><tr><th>提示</th><th>原稿</th><th>新版</th><th>复核方法</th></tr></thead><tbody>'+
 (items.map(row).join('')||'<tr><td colspan="4">已解析范围内未报告变化。请另行核对书目和未覆盖的内容。</td></tr>')+'</tbody></table></section>';
}
function moduleVersion(){
 // Limit the header to a numeric release or a SemVer-style pre-release.
 // A standalone renderer without its manifest should still produce a report.
 try{
   const manifest=fs.readFileSync(path.join(__dirname,'../moon.mod'),'utf8');
   const found=/^version[ \t]*=[ \t]*"(\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.+-]+)?)"[ \t]*$/m.exec(manifest);
   if(found)return found[1];
 }catch{}
 return '版本未知';
}
function render(r){
 return '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'+
 '<meta http-equiv="Content-Security-Policy" content="default-src &#39;none&#39;;style-src &#39;unsafe-inline&#39;;base-uri &#39;none&#39;">'+
 '<title>MoonFieldCheck · 引文域复核</title><style>'+
 '*{box-sizing:border-box}body{background:#f4f2ec;margin:0 auto;color:#24394b;max-width:1000px;padding:5vw 22px;font:16px/1.65 system-ui,"Microsoft YaHei",sans-serif}header{display:flex;justify-content:space-between;font-weight:700;border-bottom:1px solid #acb6bd;padding-bottom:12px}header span{color:#596d78;font-size:13px}h1{font-size:clamp(25px,4vw,40px);letter-spacing:-.5px;margin:24px 0 8px}p{margin:6px 0 18px;color:#526273}article{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:1px;background:#d7dce1;border:1px solid #d7dce1;border-radius:12px;overflow:hidden}article div{padding:14px;background:white}b{display:block;font-size:26px;font-variant-numeric:tabular-nums;color:#155e57}section{overflow:auto}table{border-collapse:collapse;width:100%;background:white;white-space:nowrap}td,th{padding:12px;text-align:left;border-bottom:1px solid #d3d9e2}th{background:#203b53;color:white}td:first-child{font-weight:600;color:#93421f}aside{background:#fff1d8;color:#6d410e;padding:12px 20px;margin:14px 0}h2{font-size:20px;margin-top:25px}footer{font-size:14px;color:#576675;margin-top:24px}tr{break-inside:avoid}@media print{body{padding:0;background:white}th{color:#162b35}section{overflow:visible}table{white-space:normal}}</style>'+
 '<header>MoonFieldCheck <span>'+moduleVersion()+'　/　离线对照</span></header><main><h1>两版文档的 Zotero 引文域</h1>'+
 (r.notes?'<p>正文、脚注和尾注分别比较。脚注与尾注按各自在正文中出现的顺序编号，每条注释从第 1 段重新计数。编号可能与 Word 页面显示不同。跨区移动可能表现为缺失和新增，也可能显示为疑似标识变化。有结构异常的区域会暂停对未匹配引文的判断。</p>':'<p>本次只核对正文。脚注和尾注未纳入。</p>')+
 section(r,'正文')+
 (r.notes?section(r.notes.footnotes,'脚注',true)+section(r.notes.endnotes,'尾注',true):'')+
 '<footer>段落从正文第 1 段开始，包含表格内段落，位置可能因增删而移动。缺少域可能是有意删除、取消链接或标识变化。只核对域和条目标识，无法判断引文内容、顺序、页码和格式是否正确。报告保留位置和计数，分享前请复核。</footer></main></html>';
}
function fail(){console.error('Comparison failed. Check document format, input limits, build and output path.');process.exitCode=2}
if(require.main===module){
 const args=process.argv.slice(2);
 try{
   if(args.length!==0&&(args.length!==2||args[0]!=='--html'||!(/\.html?$/i.test(args[1]))))throw Error();
   const {compare,compareNotes}=require(path.join(__dirname,'../_build/js/release/build/preview/preview.js'));
   const chunks=[];let total=0;
   process.stdin.on('data',c=>{if((total+=c.length)>32*1024*1024){process.stdin.destroy();fail();return}chunks.push(c)});
   process.stdin.on('end',()=>{try{
     const input=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(Buffer.concat(chunks)));
     if(!Array.isArray(input.before)||!Array.isArray(input.after))throw Error();
     const out=JSON.parse(compare(JSON.stringify(input.before),JSON.stringify(input.after)));
     if(!out.ok)throw Error();
     if(Object.hasOwn(input,'notes')){
       out.notes={};
       for(const kind of ['footnotes','endnotes']){
         const a=input.notes.before[kind],b=input.notes.after[kind];
         if(!Array.isArray(a)||!Array.isArray(b))throw Error();
         const section=JSON.parse(compareNotes(JSON.stringify(a),JSON.stringify(b)));
         if(!section.ok)throw Error();
         out.notes[kind]=section;
       }
     }
     if(args.length)fs.writeFileSync(args[1],render(out),{encoding:'utf8',flag:'wx',mode:0o600});
     process.stdout.write(JSON.stringify(out)+'\n');
   }catch{fail()}});
 }catch{fail()}
}
module.exports={render};
