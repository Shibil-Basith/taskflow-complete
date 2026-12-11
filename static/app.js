'use strict';
const $ = (selector) => document.querySelector(selector);
let tasks = [];
let filter = 'all';
let editingId = null;
let deletingId = null;
let toastTimer;
let refreshing = false;
const pending = new Set();

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: { 'Content-Type': 'application/json', ...options.headers },
    signal: AbortSignal.timeout(15000),
  });
  if (response.status === 204) return null;
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || 'Something went wrong. Please try again.');
  return body;
}

function message(error) {
  if (error.name === 'TimeoutError') return 'The request took too long. Refresh to check your tasks before trying again.';
  if (error instanceof TypeError) return 'Cannot reach TaskFlow. Check your connection and refresh.';
  return error.message;
}

function showToast(text) {
  $('#toast').textContent = text;
  $('#toast').hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { $('#toast').hidden = true; }, 3000);
}

function setError(text = '') {
  $('#error-banner').textContent = text;
  $('#error-banner').hidden = !text;
}

function iconButton(label, symbol, action) {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'icon-button';
  button.setAttribute('aria-label', label);
  button.title = label;
  button.textContent = symbol;
  button.addEventListener('click', action);
  return button;
}

function render() {
  const completed = tasks.filter((task) => task.completed).length;
  $('#total-count').textContent = tasks.length;
  $('#nav-count').textContent = tasks.length;
  $('#all-badge').textContent = tasks.length;
  $('#active-count').textContent = tasks.length - completed;
  $('#done-count').textContent = completed;
  const percent = tasks.length ? Math.round(completed / tasks.length * 100) : 0;
  $('#progress-fill').style.width = `${percent}%`;
  $('.progress-track').setAttribute('aria-valuenow', percent);
  $('#progress-percent').textContent = `${percent}%`;
  $('#progress-heading').textContent = tasks.length && completed === tasks.length ? 'All done. Take a breath.' : "You've got this.";
  $('#progress-description').textContent = `${completed} of ${tasks.length} tasks completed. Every step counts.`;
  const query = $('#search').value.trim().toLowerCase();
  const visible = tasks.filter((task) => (filter === 'all' || (filter === 'completed') === task.completed) && task.title.toLowerCase().includes(query));
  $('#task-list').replaceChildren();
  for (const task of visible) {
    const row = document.createElement('li');
    row.className = `task-row${task.completed ? ' is-done' : ''}`;
    const check = document.createElement('input');
    check.type = 'checkbox';
    check.checked = task.completed;
    check.disabled = pending.has(task.id);
    check.className = 'task-check';
    check.setAttribute('aria-label', `Mark ${task.title} as ${task.completed ? 'in progress' : 'completed'}`);
    check.addEventListener('change', () => toggleTask(task, check));
    const info = document.createElement('div');
    info.className = 'task-info';
    const title = document.createElement('span');
    title.className = 'task-title';
    // Never parse user input as HTML.
    title.textContent = task.title;
    const date = document.createElement('small');
    date.textContent = `Added ${new Date(task.created_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })}`;
    info.append(title, date);
    const badge = document.createElement('span');
    badge.className = `task-badge ${task.completed ? 'done-badge' : 'active-badge'}`;
    badge.textContent = task.completed ? 'Completed' : 'In progress';
    const actions = document.createElement('div');
    actions.className = 'task-actions';
    actions.append(iconButton(`Edit ${task.title}`, '✎', () => openEdit(task)), iconButton(`Delete ${task.title}`, '×', () => openDelete(task)));
    for (const button of actions.children) button.disabled = pending.has(task.id);
    row.append(check, info, badge, actions);
    $('#task-list').append(row);
  }
  $('#shown-count').textContent = `${visible.length} ${visible.length === 1 ? 'task' : 'tasks'} shown`;
  $('#empty-state').hidden = visible.length > 0;
  $('#empty-title').textContent = tasks.length ? 'A little breathing room' : 'Your next idea starts here';
  $('#empty-description').textContent = tasks.length ? 'No tasks match this view. Try another filter or search.' : 'Add your first task above. Small steps add up.';
}

async function loadTasks() {
  if (refreshing) return;
  refreshing = true;
  $('#refresh').disabled = true;
  setError();
  try {
    tasks = await api('/tasks');
    $('#connection-status').textContent = 'Workspace connected';
    $('#connection-status').classList.add('connected');
    render();
  } catch (error) {
    setError(message(error));
    $('#connection-status').textContent = 'Connection unavailable';
    $('#connection-status').classList.remove('connected');
  } finally {
    $('#loading').hidden = true;
    $('#refresh').disabled = false;
    refreshing = false;
  }
}

$('#add-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const title = $('#new-task').value.trim();
  if (!title) { $('#new-task').focus(); return; }
  $('#add-button').disabled = true;
  setError();
  try {
    const task = await api('/tasks', { method: 'POST', body: JSON.stringify({ title }) });
    tasks.unshift(task);
    $('#new-task').value = '';
    render();
    showToast('Task added. A good place to start.');
    $('#new-task').focus();
  } catch (error) { setError(message(error)); }
  finally { $('#add-button').disabled = false; }
});

async function toggleTask(task, check) {
  pending.add(task.id);
  check.disabled = true;
  setError();
  try {
    const updated = await api(`/tasks/${task.id}`, { method: 'PATCH', body: JSON.stringify({ completed: !task.completed }) });
    tasks = tasks.map((item) => item.id === task.id ? updated : item);
    showToast(updated.completed ? 'One more step forward. Task completed!' : 'Task moved to in progress.');
  } catch (error) { setError(message(error)); }
  finally { pending.delete(task.id); render(); }
}

function openEdit(task) {
  editingId = task.id;
  $('#edit-title').value = task.title;
  $('#edit-error').textContent = '';
  $('#edit-dialog').showModal();
  $('#edit-title').focus();
}
for (const selector of ['#close-edit', '#cancel-edit']) $(selector).addEventListener('click', () => $('#edit-dialog').close());
$('#edit-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const title = $('#edit-title').value.trim();
  if (!title) { $('#edit-error').textContent = 'Please enter a task title.'; return; }
  $('#save-edit').disabled = true;
  try {
    const updated = await api(`/tasks/${editingId}`, { method: 'PATCH', body: JSON.stringify({ title }) });
    tasks = tasks.map((task) => task.id === updated.id ? updated : task);
    render();
    $('#edit-dialog').close();
    showToast('Task updated.');
  } catch (error) { $('#edit-error').textContent = message(error); }
  finally { $('#save-edit').disabled = false; }
});

function openDelete(task) {
  deletingId = task.id;
  $('#delete-title').textContent = task.title;
  $('#delete-error').textContent = '';
  $('#delete-dialog').showModal();
}
$('#cancel-delete').addEventListener('click', () => $('#delete-dialog').close());
$('#delete-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  $('#confirm-delete').disabled = true;
  try {
    await api(`/tasks/${deletingId}`, { method: 'DELETE' });
    tasks = tasks.filter((task) => task.id !== deletingId);
    render();
    $('#delete-dialog').close();
    showToast('Task deleted.');
  } catch (error) { $('#delete-error').textContent = message(error); }
  finally { $('#confirm-delete').disabled = false; }
});

document.querySelectorAll('[data-filter]').forEach((button) => button.addEventListener('click', () => {
  filter = button.dataset.filter;
  document.querySelectorAll('[data-filter]').forEach((tab) => {
    tab.classList.toggle('selected', tab === button);
    tab.setAttribute('aria-pressed', String(tab === button));
  });
  render();
}));
$('#search').addEventListener('input', render);
$('#refresh').addEventListener('click', loadTasks);
$('#today').textContent = new Date().toLocaleDateString(undefined, { weekday: 'short', month: 'short', day: 'numeric' });
loadTasks();
