let extractedTasks = [];

// grab all the DOM elements we need
const extractBtn = document.getElementById("extractBtn");
const extractStatus = document.getElementById("extractStatus");
const notesInput = document.getElementById("notesInput");
const previewSection = document.getElementById("previewSection");
const previewList = document.getElementById("previewList");
const addAllBtn = document.getElementById("addAllBtn");
const taskTableBody = document.getElementById("taskTableBody");
const emptyState = document.getElementById("emptyState");
const filterOwner = document.getElementById("filterOwner");
const filterStatus = document.getElementById("filterStatus");
const filterPriority = document.getElementById("filterPriority");
const refreshBtn = document.getElementById("refreshBtn");
const exportBtn = document.getElementById("exportBtn");

// wire up event listeners
extractBtn.addEventListener("click", extractTasks);
addAllBtn.addEventListener("click", addAllExtracted);
refreshBtn.addEventListener("click", loadTasks);
exportBtn.addEventListener("click", function() {
  window.location.href = "/api/tasks/export";
});
[filterOwner, filterStatus, filterPriority].forEach(function(el) {
  el.addEventListener("change", loadTasks);
});


async function extractTasks() {
  var text = notesInput.value.trim();
  if (!text) return;

  extractBtn.disabled = true;
  extractStatus.textContent = "Extracting tasks...";

  try {
    var res = await fetch("/api/extract", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({text: text}),
    });
    var data = await res.json();

    if (!res.ok) {
      extractStatus.textContent = data.error || "Something went wrong.";
      extractBtn.disabled = false;
      return;
    }

    extractedTasks = data.tasks || [];
    renderPreview();
    extractStatus.textContent = "Found " + extractedTasks.length + " task(s).";
  } catch (err) {
    extractStatus.textContent = "Network error: " + err.message;
  } finally {
    extractBtn.disabled = false;
  }
}


function renderPreview() {
  previewList.innerHTML = "";

  if (extractedTasks.length === 0) {
    previewSection.style.display = "none";
    return;
  }
  previewSection.style.display = "block";

  extractedTasks.forEach(function(task, idx) {
    var div = document.createElement("div");
    div.className = "preview-item";
    div.innerHTML =
      '<input type="text" value="' + esc(task.description) + '" data-field="description" data-idx="' + idx + '">' +
      '<input type="text" placeholder="Owner" value="' + esc(task.owner || "") + '" data-field="owner" data-idx="' + idx + '">' +
      '<input type="date" value="' + (task.due_date || "") + '" data-field="due_date" data-idx="' + idx + '">' +
      '<select data-field="priority" data-idx="' + idx + '">' +
        '<option value="high"' + (task.priority === "high" ? " selected" : "") + '>High</option>' +
        '<option value="medium"' + (task.priority === "medium" ? " selected" : "") + '>Medium</option>' +
        '<option value="low"' + (task.priority === "low" ? " selected" : "") + '>Low</option>' +
      '</select>';
    previewList.appendChild(div);
  });

  // listen for edits in the preview
  previewList.querySelectorAll("input, select").forEach(function(el) {
    el.addEventListener("change", function(e) {
      var i = e.target.dataset.idx;
      var field = e.target.dataset.field;
      extractedTasks[i][field] = e.target.value;
    });
  });
}


async function addAllExtracted() {
  if (extractedTasks.length === 0) return;

  await fetch("/api/tasks", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({tasks: extractedTasks}),
  });

  extractedTasks = [];
  previewSection.style.display = "none";
  notesInput.value = "";
  extractStatus.textContent = "Tasks added to the list below.";
  loadTasks();
}


async function loadTasks() {
  var params = new URLSearchParams();
  if (filterOwner.value) params.set("owner", filterOwner.value);
  if (filterStatus.value) params.set("status", filterStatus.value);
  if (filterPriority.value) params.set("priority", filterPriority.value);

  var res = await fetch("/api/tasks?" + params.toString());
  var tasks = await res.json();
  renderTaskTable(tasks);

  // also refresh the owner filter dropdown
  var allRes = await fetch("/api/tasks");
  var allTasks = await allRes.json();
  refreshOwnerFilter(allTasks);
}


function renderTaskTable(tasks) {
  taskTableBody.innerHTML = "";
  emptyState.style.display = tasks.length === 0 ? "block" : "none";

  tasks.forEach(function(task) {
    var tr = document.createElement("tr");
    tr.innerHTML =
      '<td><input type="text" value="' + esc(task.description) + '" data-field="description" data-id="' + task.id + '"></td>' +
      '<td><input type="text" value="' + esc(task.owner || "") + '" data-field="owner" data-id="' + task.id + '"></td>' +
      '<td><input type="date" value="' + (task.due_date || "") + '" data-field="due_date" data-id="' + task.id + '"></td>' +
      '<td><select data-field="priority" data-id="' + task.id + '">' +
        '<option value="high"' + (task.priority === "high" ? " selected" : "") + '>High</option>' +
        '<option value="medium"' + (task.priority === "medium" ? " selected" : "") + '>Medium</option>' +
        '<option value="low"' + (task.priority === "low" ? " selected" : "") + '>Low</option>' +
      '</select></td>' +
      '<td><select data-field="status" data-id="' + task.id + '">' +
        '<option value="todo"' + (task.status === "todo" ? " selected" : "") + '>To Do</option>' +
        '<option value="in_progress"' + (task.status === "in_progress" ? " selected" : "") + '>In Progress</option>' +
        '<option value="done"' + (task.status === "done" ? " selected" : "") + '>Done</option>' +
      '</select></td>' +
      '<td><button class="danger" data-id="' + task.id + '">Delete</button></td>';
    taskTableBody.appendChild(tr);
  });

  // inline editing - save on change
  taskTableBody.querySelectorAll("input, select").forEach(function(el) {
    el.addEventListener("change", async function(e) {
      var id = e.target.dataset.id;
      var field = e.target.dataset.field;
      await fetch("/api/tasks/" + id, {
        method: "PUT",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({[field]: e.target.value}),
      });
    });
  });

  // delete buttons
  taskTableBody.querySelectorAll("button.danger").forEach(function(btn) {
    btn.addEventListener("click", async function(e) {
      var id = e.target.dataset.id;
      await fetch("/api/tasks/" + id, {method: "DELETE"});
      loadTasks();
    });
  });
}


function refreshOwnerFilter(tasks) {
  var current = filterOwner.value;
  var owners = [];
  tasks.forEach(function(t) {
    if (t.owner && owners.indexOf(t.owner) === -1) {
      owners.push(t.owner);
    }
  });
  filterOwner.innerHTML = '<option value="">All Owners</option>';
  owners.forEach(function(name) {
    filterOwner.innerHTML += '<option value="' + esc(name) + '">' + name + '</option>';
  });
  filterOwner.value = current;
}


function esc(str) {
  return (str || "").replace(/"/g, "&quot;");
}

// load tasks on page load
loadTasks();
