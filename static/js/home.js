(function(){
  const input = document.getElementById('searchInput');
  const dropdown = document.getElementById('autocomplete');
  let activeIndex = -1;

  function showToast(msg, kind){
    const t=document.getElementById('toast');
    if(!t) return;
    t.textContent=msg;
    t.className='toast '+(kind||'info');
    t.style.display='block';
    setTimeout(()=>{t.style.display='none';}, 2500);
  }

  async function fetchAutocomplete(q){
    const resp = await fetch(window.CHSS_AUTOCOMPLETE_ENDPOINT + '?q=' + encodeURIComponent(q));
    if(!resp.ok) throw new Error('Autocomplete failed');
    return resp.json();
  }

  function render(items){
    dropdown.innerHTML='';
    if(!items || items.length===0){
      dropdown.hidden=true;
      activeIndex=-1;
      return;
    }

    dropdown.hidden=false;
    items.forEach((it, idx)=>{
      const row=document.createElement('div');
      row.className='autocomplete-item';
      row.setAttribute('role','option');
      row.dataset.index=String(idx);

      const left=document.createElement('div');
      left.className='autocomplete-name';
      left.textContent=it.medicine_name;

      const badge=document.createElement('span');
      badge.className='autocomplete-cat badge ' + (it.category==='Admissible' ? 'badge-green' : 'badge-red');
      badge.textContent = (it.category==='Admissible' ? '✅ Admissible' : '❌ Inadmissible');

      row.appendChild(left);
      row.appendChild(badge);

      row.addEventListener('mousedown', (e)=>{
        e.preventDefault();
        input.value=it.medicine_name;
        dropdown.hidden=true;
      });

      row.addEventListener('mouseenter', ()=>{ activeIndex=idx; highlight(); });
      dropdown.appendChild(row);
    });
  }

  function highlight(){
    const rows=[...dropdown.children];
    rows.forEach(r=>r.style.background='');
    if(activeIndex>=0 && rows[activeIndex]) rows[activeIndex].style.background='#f1f5f9';
  }

  let lastReqId=0;
  input.addEventListener('input', async ()=>{
    const q=input.value;
    if(q.trim().length===0){ dropdown.hidden=true; return; }

    const reqId=++lastReqId;
    try{
      const items=await fetchAutocomplete(q);
      if(reqId!==lastReqId) return;
      render(items);
    }catch(err){
      dropdown.hidden=true;
    }
  });

  document.addEventListener('click', (e)=>{
    if(!dropdown.contains(e.target) && e.target!==input) dropdown.hidden=true;
  });

  input.addEventListener('keydown', (e)=>{
    const rows=[...dropdown.children];
    if(dropdown.hidden || rows.length===0) return;

    if(e.key==='ArrowDown'){
      e.preventDefault();
      activeIndex=Math.min(rows.length-1, activeIndex+1);
      highlight();
    } else if(e.key==='ArrowUp'){
      e.preventDefault();
      activeIndex=Math.max(0, activeIndex-1);
      highlight();
    } else if(e.key==='Enter'){
      if(activeIndex>=0 && rows[activeIndex]){
        e.preventDefault();
        rows[activeIndex].dispatchEvent(new Event('mousedown'));
        document.getElementById('searchForm').submit();
      }
    }
  });

  async function loadStats(){
    const resp=await fetch(window.CHSS_STATS_ENDPOINT);
    if(!resp.ok) return;
    const s=await resp.json();
    const set=(id,val)=>{const el=document.getElementById(id); if(el) el.textContent=String(val);};
    set('statTotal', s.total);
    set('statAdmissible', s.admissible);
    set('statInadmissible', s.inadmissible);
  }

  loadStats();
})();

