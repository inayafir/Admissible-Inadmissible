(function () {
  "use strict";

  var isAdmin = window.USER_ROLE === "admin";

  // ── DOM refs ──────────────────────────────────────────────────
  var searchInput  = document.getElementById("searchInput");
  var searchBtn    = document.getElementById("searchBtn");
  var searchResults= document.getElementById("searchResults");

  var addName     = document.getElementById("addName");
  var addCategory = document.getElementById("addCategory");
  var addBtn      = document.getElementById("addBtn");

  var importBtn  = document.getElementById("importBtn");
  var importFile = document.getElementById("importFile");

  var listFilter    = document.getElementById("listFilter");
  var medicineList  = document.getElementById("medicineList");

  var statTotal = document.getElementById("statTotal");
  var statAdm   = document.getElementById("statAdm");
  var statInadm = document.getElementById("statInadm");

  var toastEl = document.getElementById("toast");

  // User management (admin only)
  var newUsername = document.getElementById("newUsername");
  var newPassword = document.getElementById("newPassword");
  var newRole     = document.getElementById("newRole");
  var addUserBtn  = document.getElementById("addUserBtn");
  var userList    = document.getElementById("userList");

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

  function escHTML(s) {
    var div = document.createElement("div");
    div.appendChild(document.createTextNode(s));
    return div.innerHTML;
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
        badgeHTML(m.category);
      if (isAdmin) {
        html += '<div class="sr-actions">' +
          '<button class="btn btn-sm btn-yellow" data-action="toggle" data-id="' + m.id + '" title="Change status">Swap</button>' +
          '<button class="btn btn-sm btn-red" data-action="delete" data-id="' + m.id + '" title="Delete">Delete</button>' +
        '</div>';
      }
      html += '</div>';
    }
    searchResults.innerHTML = html;
    searchResults.hidden = false;
  }

  searchResults.addEventListener("click", function (e) {
    if (!isAdmin) return;
    var btn = e.target.closest("button");
    if (!btn) return;
    var action = btn.getAttribute("data-action");
    var id = btn.getAttribute("data-id");
    if (action === "toggle") toggleMedicine(id);
    if (action === "delete") deleteMedicine(id);
  });

  // ── Add (admin only) ──────────────────────────────────────────
  if (isAdmin && addBtn) {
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
  }

  // ── Delete (admin only) ───────────────────────────────────────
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

  // ── Toggle (admin only) ───────────────────────────────────────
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

  // ── Import (admin only) ───────────────────────────────────────
  if (isAdmin && importBtn) {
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
  }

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
        medBadgeHTML(m.category);
      if (isAdmin) {
        html += '<div class="med-actions">' +
          '<button class="btn btn-sm btn-yellow" data-action="toggle" data-id="' + m.id + '" title="Change status">Swap</button>' +
          '<button class="btn btn-sm btn-red" data-action="delete" data-id="' + m.id + '" title="Delete">Delete</button>' +
        '</div>';
      }
      html += '</div>';
    }
    medicineList.innerHTML = html;
  }

  medicineList.addEventListener("click", function (e) {
    if (!isAdmin) return;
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

  // ── User Management (admin only) ──────────────────────────────
  if (isAdmin && addUserBtn) {
    addUserBtn.addEventListener("click", function () {
      var username = newUsername.value.trim();
      var password = newPassword.value;
      var role = newRole.value;

      if (!username) {
        toast("Please enter a username.", "err");
        return;
      }
      if (!password || password.length < 4) {
        toast("Password must be at least 4 characters.", "err");
        return;
      }

      addUserBtn.disabled = true;
      fetch("/api/users/add", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username: username, password: password, role: role })
      })
        .then(function (r) { return r.json(); })
        .then(function (data) {
          addUserBtn.disabled = false;
          if (data.error) {
            toast(data.error, "err");
          } else {
            toast(data.message, "ok");
            newUsername.value = "";
            newPassword.value = "";
            loadUsers();
          }
        })
        .catch(function () {
          addUserBtn.disabled = false;
          toast("Failed to add user.", "err");
        });
    });
  }

  function loadUsers() {
    if (!userList) return;
    fetch("/api/users")
      .then(function (r) { return r.json(); })
      .then(function (items) {
        renderUsers(items);
      })
      .catch(function () {
        userList.innerHTML = '<div class="list-empty">Failed to load users.</div>';
      });
  }

  function renderUsers(items) {
    if (!items || items.length === 0) {
      userList.innerHTML = '<div class="list-empty">No users found.</div>';
      return;
    }
    var html = "";
    for (var i = 0; i < items.length; i++) {
      var u = items[i];
      var roleBadge = u.role === "admin"
        ? '<span class="med-badge" style="background:#dbeafe;color:#1a2744">Admin</span>'
        : '<span class="med-badge" style="background:#f1f5f9;color:#475569">User</span>';

      html += '<div class="med-row">' +
        '<span class="med-name">' + escHTML(u.username) + '</span>' +
        roleBadge +
        '<div class="med-actions">' +
          '<button class="btn btn-sm btn-yellow" data-action="changepw" data-id="' + u.id + '" data-name="' + escHTML(u.username) + '">Change Password</button>' +
          '<button class="btn btn-sm btn-red" data-action="deleteuser" data-id="' + u.id + '" data-name="' + escHTML(u.username) + '">Delete</button>' +
        '</div>' +
      '</div>';
    }
    userList.innerHTML = html;
  }

  if (userList) {
    userList.addEventListener("click", function (e) {
      var btn = e.target.closest("button");
      if (!btn) return;
      var action = btn.getAttribute("data-action");
      var id = btn.getAttribute("data-id");
      var name = btn.getAttribute("data-name");

      if (action === "deleteuser") {
        if (!confirm('Delete user "' + name + '"?')) return;
        fetch("/api/users/delete", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ id: Number(id) })
        })
          .then(function (r) { return r.json(); })
          .then(function (data) {
            if (data.error) toast(data.error, "err");
            else { toast(data.message, "ok"); loadUsers(); }
          })
          .catch(function () { toast("Delete failed.", "err"); });
      }

      if (action === "changepw") {
        var pw = prompt('Enter new password for "' + name + '":');
        if (!pw || pw.length < 4) {
          if (pw !== null) toast("Password must be at least 4 characters.", "err");
          return;
        }
        fetch("/api/users/change-password", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ id: Number(id), password: pw })
        })
          .then(function (r) { return r.json(); })
          .then(function (data) {
            if (data.error) toast(data.error, "err");
            else toast(data.message, "ok");
          })
          .catch(function () { toast("Password change failed.", "err"); });
      }
    });
  }

  // ── Init ──────────────────────────────────────────────────────
  loadStats();
  loadList();
  if (isAdmin) loadUsers();
})();
