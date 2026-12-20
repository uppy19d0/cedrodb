(function(){
  const $=s=>document.querySelector(s);
  function addStart(){
    if(!$('.metric-grid')||$('.start-guide'))return;
    $('.metric-grid').insertAdjacentHTML('afterend','<section class="start-guide panel"><div><p class="eyebrow">START HERE</p><h3>Three ways to use CedroDB</h3><p class="muted">The dashboard is a visual layer over the same database used by the CLI.</p></div><div class="start-steps"><button data-start="collections"><b>01</b><span><strong>Explore data</strong><small>Open collections and inspect JSON</small></span>→</button><button data-start="query"><b>02</b><span><strong>Run a query</strong><small>Choose an operation and see JSON</small></span>→</button><button data-start="rag"><b>03</b><span><strong>Retrieve RAG evidence</strong><small>Search sources before your LLM</small></span>→</button></div></section>');document.querySelectorAll('[data-start]').forEach(b=>b.onclick=()=>{state.view=b.dataset.start;document.querySelectorAll('.nav-item').forEach(x=>x.classList.toggle('active',x.dataset.view===state.view));render()})
  }
  function guide(){
    const editor=$('.query-editor');if(!editor||$('#queryGuide'))return;
    editor.insertAdjacentHTML('beforeend','<div id="queryGuide" class="query-guide"><p class="eyebrow">QUERY SYNTAX</p><h4>Start with an example</h4><p>Each button fills the form. You can then change the collection, key or search text.</p><div class="query-examples"><button data-example="stats">Database summary</button><button data-example="find">List documents</button><button data-example="get">Get one document</button><button data-example="search">Search text</button></div><details><summary>What does each operation return?</summary><ul><li><b>stats</b> returns counts and log size.</li><li><b>find</b> returns ordered JSON documents.</li><li><b>get</b> returns one document by key.</li><li><b>search</b> returns ranked hits with scores.</li></ul></details><pre id="requestPreview"></pre></div>');
    const set=(op)=>{const collection=state.collections[0]?.collection||'';$('#qOp').value=op;$('#qCollection').value=collection;$('#qText').value=op==='search'?'refund policy':'';$('#qKey').value=op==='get'?'refund-policy':'';$('#qOp').dispatchEvent(new Event('change'));preview()};
    document.querySelectorAll('[data-example]').forEach(b=>b.onclick=()=>set(b.dataset.example));['qOp','qCollection','qText','qKey','qLimit'].forEach(id=>$(('#'+id))?.addEventListener('input',preview));preview()
  }
  function preview(){if(!$('#requestPreview'))return;const p={operation:$('#qOp')?.value||'stats',collection:$('#qCollection')?.value||'',text:$('#qText')?.value||'',key:$('#qKey')?.value||'',limit:Number($('#qLimit')?.value||20)};$('#requestPreview').textContent='POST /api/query\n'+JSON.stringify(p,null,2)}
  const observer=new MutationObserver(()=>{addStart();guide()});observer.observe(document.body,{childList:true,subtree:true});
})();
