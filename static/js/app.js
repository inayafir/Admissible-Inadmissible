(function () {
  "use strict";

  // ── DOM refs ──────────────────────────────────────────────────
  var searchInput  = document.getElementById("searchInput");
  var searchBtn    = document.getElementById("searchBtn");
  var searchResults= document.getElementById("searchResults");

  var addName     = document.getElementById("addName");
  var addCategory = document.getElementById("addCategory");
  var addBtn      = document.getElementById("addBtn");
  var addMsg      = document.getElementById("addMsg");

  var importBtn  = document.getElementById("importBtn");
  var importFile = document.getElementById("importFile");

  var listFilter    = document.getElementById("listFilter");
  var medicineList  = document.getElementById("medicineList");

  var statTotal = document.getElementById("statTotal");
  var statAdm   = document.getElementById("statAdm");
  var statInadm = document.getElementById("statInadm");

  var toastEl = document.getElementById("toast");

  var allMedicines = [];

  // ── Toast ─────────────────────────────────────────────────────
  var toastTimer = null;
  function toast(msg, type) {
    clearTimeout(toastTimer);
    toastEl.textContent = msg;
    toastEl.className = "toast " + (type || "ok");
    toastEl.hidden = false;
    toastTimer = setTimeout(function () { toastEl.hidden = true; }, 3000);
  }

  // ── Helpers ───────────────────────────────────────────────────
  function badgeHTML(cat) {
    if (cat === "Admissible") {
      return '<span class="sr-badge adm">&#10003; Admissible</span>';
    }
    return '<span class="sr-badge inadm">&#10007; Inadmissible</span>';
  }

  function medBadgeHTML(cat) {
    if (cat === "Admissible") {
      return '<span class="med-badge adm">&#10003; Admissible</span>';
    }
    return '<span class="med-badge inadm">&#10007; Inadmissible</span>';
  }

  // ── Stats ─────────────────────────────────────────────────────
  function loadStats() {
    fetch("/api/stats")
      .then(function (r) { return r.json(); })
      .then(function (s) {
        statTotal.textContent = s.total + " Total";
        statAdm.textContent   = s.admissible + " Admissible";
        statInadm.textContent = s.inadmissible + " Inadmissible";
      })
      .catch(function () {});
  }

  // ── Search ────────────────────────────────────────────────────
  var searchTimer = null;
  searchInput.addEventListener("input", function () {
    clearTimeout(searchTimer);
    var q = searchInput.value.trim();
    if (!q) {
      searchResults.hidden = true;
      searchResults.innerHTML = "";
      return;
    }
    searchTimer = setTimeout(function () { doSearch(q); }, 200);
  });

  searchBtn.addEventListener("click", function () {
    doSearch(searchInput.value.trim());
  });

  searchInput.addEventListener("keydown", function (e) {
    if (e.key === "Enter") {
      e.preventDefault();
      doSearch(searchInput.value.trim());
    }
  });

  function doSearch(q) {
    if (!q) return;
    fetch("/api/search?q=" + encodeURIComponent(q))
      .then(function (r) { return r.json(); })
      .then(function (items) {
        renderSearchResults(items);
      })
      .catch(function () {
        searchResults.innerHTML = '<div class="search-empty">Search failed.</div>';
        searchResults.hidden = false;
      });
  }

  function renderSearchResults(items) {
    if (!items || items.length === 0) {
      searchResults.innerHTML = '<div class="search-empty">No medicines found.</div>';
      searchResults.hidden = false;
      return;
    }
    var html = "";
    for (var i = 0; i < items.length; i++) {
      var m = items[i];
      html += '<div class="search-result-item" data-id="' + m.id + '">' +
        '<span class="sr-name">' + escHTML(m.name) + '</span>' +
        badgeHTML(m.category) +
        '<div class="sr-actions">' +
          '<button class="btn btn-sm btn-yellow" data-action="toggle" data-id="' + m.id + '" title="Change status">Swap</button>' +
          '<button class="btn btn-sm btn-red" data-action="delete" data-id="' + m.id + '" title="Delete">Delete</button>' +
        '</div>' +
      '</div>';
    }
    searchResults.innerHTML = html;
    searchResults.hidden = false;
  }

  searchResults.addEventListener("click", function (e) {
    var btn = e.target.closest("button");
    if (!btn) return;
    var action = btn.getAttribute("data-action");
    var id = btn.getAttribute("data-id");
    if (action === "toggle") toggleMedicine(id);
    if (action === "delete") deleteMedicine(id);
  });

  // ── Add ───────────────────────────────────────────────────────
  addBtn.addEventListener("click", function () {
    var name = addName.value.trim();
    var cat  = addCategory.value;
    if (!name) {
      toast("Please enter a medicine name.", "err");
      return;
    }
    addBtn.disabled = true;
    fetch("/api/add", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: name, category: cat })
    })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        addBtn.disabled = false;
        if (data.error) {
          toast(data.error, "err");
        } else {
          toast(data.message, "ok");
          addName.value = "";
          loadStats();
          loadList();
          if (searchInput.value.trim()) doSearch(searchInput.value.trim());
        }
      })
      .catch(function () {
        addBtn.disabled = false;
        toast("Failed to add medicine.", "err");
      });
  });

  addName.addEventListener("keydown", function (e) {
    if (e.key === "Enter") { e.preventDefault(); addBtn.click(); }
  });

  // ── Delete ────────────────────────────────────────────────────
  function deleteMedicine(id) {
    if (!confirm("Delete this medicine?")) return;
    fetch("/api/delete", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: Number(id) })
    })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (data.error) { toast(data.error, "err"); }
        else {
          toast(data.message, "ok");
          loadStats();
          loadList();
          if (searchInput.value.trim()) doSearch(searchInput.value.trim());
        }
      })
      .catch(function () { toast("Delete failed.", "err"); });
  }

  // ── Toggle ────────────────────────────────────────────────────
  function toggleMedicine(id) {
    fetch("/api/toggle", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: Number(id) })
    })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (data.error) { toast(data.error, "err"); }
        else {
          toast(data.message, "ok");
          loadStats();
          loadList();
          if (searchInput.value.trim()) doSearch(searchInput.value.trim());
        }
      })
      .catch(function () { toast("Toggle failed.", "err"); });
  }

  // ── Import ────────────────────────────────────────────────────
  importBtn.addEventListener("click", function () { importFile.click(); });

  importFile.addEventListener("change", function () {
    if (!importFile.files || importFile.files.length === 0) return;
    var file = importFile.files[0];
    var fd = new FormData();
    fd.append("file", file);

    toast("Importing... please wait.", "ok");
    importBtn.disabled = true;

    fetch("/api/import", { method: "POST", body: fd })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        importBtn.disabled = false;
        importFile.value = "";
        if (data.error) {
          toast(data.error, "err");
        } else {
          toast(data.message, "ok");
          loadStats();
          loadList();
        }
      })
      .catch(function () {
        importBtn.disabled = false;
        importFile.value = "";
        toast("Import failed.", "err");
      });
  });

  // ── List ──────────────────────────────────────────────────────
  function loadList() {
    fetch("/api/all")
      .then(function (r) { return r.json(); })
      .then(function (items) {
        allMedicines = items;
        renderList(items);
      })
      .catch(function () {
        medicineList.innerHTML = '<div class="list-empty">Failed to load list.</div>';
      });
  }

  function renderList(items) {
    if (!items || items.length === 0) {
      medicineList.innerHTML = '<div class="list-empty">No medicines in database.</div>';
      return;
    }
    var html = "";
    for (var i = 0; i < items.length; i++) {
      var m = items[i];
      html += '<div class="med-row" data-id="' + m.id + '">' +
        '<span class="med-name">' + escHTML(m.name) + '</span>' +
        medBadgeHTML(m.category) +
        '<div class="med-actions">' +
          '<button class="btn btn-sm btn-yellow" data-action="toggle" data-id="' + m.id + '" title="Change status">Swap</button>' +
          '<button class="btn btn-sm btn-red" data-action="delete" data-id="' + m.id + '" title="Delete">Delete</button>' +
        '</div>' +
      '</div>';
    }
    medicineList.innerHTML = html;
  }

  medicineList.addEventListener("click", function (e) {
    var btn = e.target.closest("button");
    if (!btn) return;
    var action = btn.getAttribute("data-action");
    var id = btn.getAttribute("data-id");
    if (action === "toggle") toggleMedicine(id);
    if (action === "delete") deleteMedicine(id);
  });

  // ── List filter ───────────────────────────────────────────────
  var filterTimer = null;
  listFilter.addEventListener("input", function () {
    clearTimeout(filterTimer);
    filterTimer = setTimeout(function () {
      var q = listFilter.value.trim().toLowerCase();
      if (!q) {
        renderList(allMedicines);
        return;
      }
      var filtered = allMedicines.filter(function (m) {
        return m.name.toLowerCase().indexOf(q) !== -1;
      });
      renderList(filtered);
    }, 200);
  });

  // ── Utilities ─────────────────────────────────────────────────
  function escHTML(s) {
    var div = document.createElement("div");
    div.appendChild(document.createTextNode(s));
    return div.innerHTML;
  }

  // ── Init ──────────────────────────────────────────────────────
  loadStats();
  loadList();
})();
