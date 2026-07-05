(function(){
  const tbody = document.getElementById('medicinesTbody');
  const search = document.getElementById('manageSearch');

  const modal = document.getElementById('medicineModal');
  const closeModalBtn = document.getElementById('closeModal');
  const cancelModalBtn = document.getElementById('cancelModal');
  const modalTitle = document.getElementById('modalTitle');
  const errorEl = document.getElementById('modalError');

  const form = document.getElementById('medicineForm');
  const idEl = document.getElementById('medicineId');
  const nameEl = document.getElementById('medicineName');
  const catEl = document.getElementById('medicineCategory');

  const openAddModalBtn = document.getElementById('openAddModal');

  const importBtn = document.getElementById('importBtn');
  const importFile = document.getElementById('importFile');
  const importForm = document.getElementById('importForm');

  function toast(msg, kind){
    const t=document.getElementById('toast');
    if(!t) return;
    t.textContent=msg;
    t.className='toast '+(kind||'info');
    t.style.display='block';
    setTimeout(()=>t.style.display='none', 2500);
  }

  function openModal(mode){
    errorEl.style.display='none';
    errorEl.textContent='';
    if(mode==='add'){
      modalTitle.textContent='Add Medicine';
      idEl.value='';
      nameEl.value='';
      catEl.value='Admissible';
    }
    modal.classList.add('show');
    modal.setAttribute('aria-hidden','false');
    nameEl.focus();
  }

  function closeModal(){
    modal.classList.remove('show');
    modal.setAttribute('aria-hidden','true');
  }

  closeModalBtn.addEventListener('click', closeModal);
  cancelModalBtn.addEventListener('click', closeModal);
  modal.addEventListener('click', (e)=>{ if(e.target===modal) closeModal(); });

  openAddModalBtn.addEventListener('click', ()=>openModal('add'));

  async function apiList(q){
    const url=window.CHSS_MANAGE_LIST_ENDPOINT + (q? ('?q='+encodeURIComponent(q)):'');
    const resp=await fetch(url);
    if(!resp.ok) throw new Error('Failed to load list');
    return resp.json();
  }

  function badgeClass(category){
    return category==='Admissible' ? 'badge-green' : 'badge-red';
  }

  function renderRows(items){
    tbody.innerHTML='';
    if(!items || items.length===0){
      const tr=document.createElement('tr');
      tr.innerHTML='<td colspan="3" class="empty">No medicines found.</td>';
      tbody.appendChild(tr);
      return;
    }

    items.forEach((m)=>{
      const tr=document.createElement('tr');

      const catBadge = '<span class="badge '+badgeClass(m.category)+'">'+(m.category==='Admissible'?'✅ Admissible':'❌ Inadmissible')+'</span>';
      tr.innerHTML = `
        <td style="font-weight:900">${m.medicine_name}</td>
        <td>${catBadge}</td>
        <td>
          <div style="display:flex;gap:10px;flex-wrap:wrap">
            <button class="btn" data-action="edit" data-id="${m.medicine_id}">Edit</button>
            <button class="btn" style="border-color:rgba(220,38,38,.35);color:#b91c1c" data-action="delete" data-id="${m.medicine_id}">Delete</button>
          </div>
        </td>
      `;

      tbody.appendChild(tr);
    });
  }

  async function refresh(){
    const q = (search.value||'').trim();
    tbody.innerHTML='Loading...';
    try{
      const items=await apiList(q);
      renderRows(items);
    }catch(e){
      tbody.innerHTML='Failed to load.';
    }
  }

  search.addEventListener('input', ()=>{
    window.clearTimeout(window.__manageTimer);
    window.__manageTimer=setTimeout(refresh, 150);
  });

  tbody.addEventListener('click', async (e)=>{
    const btn = e.target.closest('button');
    if(!btn) return;
    const action=btn.dataset.action;
    const id=btn.dataset.id;
    if(!id) return;

    if(action==='edit'){
      const items=await apiList('');
      const m=items.find(x=>String(x.medicine_id)===String(id));
      if(!m) return;
      modalTitle.textContent='Edit Medicine';
      idEl.value=String(m.medicine_id);
      nameEl.value=m.medicine_name;
      catEl.value=m.category;
      errorEl.style.display='none';
      modal.classList.add('show');
      modal.setAttribute('aria-hidden','false');
    }

    if(action==='delete'){
      const ok=confirm('Delete this medicine?');
      if(!ok) return;
      const resp=await fetch(window.CHSS_MANAGE_DELETE_ENDPOINT, {
        method:'POST',
        headers:{'Content-Type':'application/json'},
        body: JSON.stringify({ medicine_id: id })
      });
      const data=await resp.json().catch(()=>({}));
      if(resp.ok){
        toast('Medicine deleted.', 'success');
        refresh();
      }else{
        toast(data.error || 'Delete failed', 'error');
      }
    }
  });

  form.addEventListener('submit', async (e)=>{
    e.preventDefault();
    errorEl.style.display='none';

    const payload={
      medicine_id: idEl.value ? Number(idEl.value) : null,
      medicine_name: nameEl.value,
      category: catEl.value
    };

    const resp=await fetch(window.CHSS_MANAGE_SAVE_ENDPOINT, {
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify(payload)
    });

    const data=await resp.json().catch(()=>({}));
    if(resp.ok){
      toast(data.message || 'Saved successfully', 'success');
      closeModal();
      refresh();
    }else{
      errorEl.textContent=data.error || 'Save failed';
      errorEl.style.display='block';
    }
  });

  importBtn.addEventListener('click', ()=> importFile.click());

  importFile.addEventListener('change', ()=>{
    if(!importFile.files || importFile.files.length===0) return;
    importForm.submit();
  });

  // Intercept import form to show loading and toasts
  importForm.addEventListener('submit', async (e)=>{
    // allow normal submit; but we want JSON/feedback -> submit via fetch instead
    e.preventDefault();

    const file = importFile.files[0];
    if(!file){ toast('Please select an .xlsx file.', 'error'); return; }

    toast('Importing... please wait', 'info');
    const fd=new FormData();
    fd.append('file', file);

    const resp=await fetch('/api/import', { method:'POST', body:fd });
    const data=await resp.json().catch(()=>({}));
    if(resp.ok){
      toast(data.message || 'Import completed', 'success');
      importFile.value='';
      refresh();
    }else{
      toast(data.error || 'Import failed', 'error');
    }
  });

  refresh();
})();

