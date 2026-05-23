// OnGreen — app.js (Phase 2 + Monthly Calendar UI)
const API = '/api';

const state = {
    today: localISO(),
    selectedDate: localISO(),
    calYear: new Date().getFullYear(),
    calMonth: new Date().getMonth(), // 0-indexed
    tasks: [],
    logs: {},
    streak: 0,
    shields: 0,
    insightsOpen: false
};

// ─── Helpers ────────────────────────────────────────────────
function localISO(d = new Date()) {
    const off = d.getTimezoneOffset();
    return new Date(d.getTime() - off * 60000).toISOString().slice(0, 10);
}

function humanDate(iso) {
    const [y, m, day] = iso.split('-').map(Number);
    return new Date(y, m - 1, day).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
}

// ─── Boot ────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
    // Apply saved theme on boot
    const savedDark = localStorage.getItem('theme') !== 'light';
    applyTheme(savedDark);
    bindUI();
    // Fire reset check once in background (catches up past days, awards shields)
    runInitialReset();
    // Immediately load data & render — does NOT wait for AI coach
    refresh();
});

// ─── Theme ──────────────────────────────────────────────────
function applyTheme(dark) {
    if (dark) {
        document.documentElement.classList.add('dark');
        document.body.classList.remove('light-theme');
    } else {
        document.documentElement.classList.remove('dark');
        document.body.classList.add('light-theme');
    }
    localStorage.setItem('theme', dark ? 'dark' : 'light');
}

// ─── UI Bindings ─────────────────────────────────────────────
function bindUI() {
    const themeBtn = document.getElementById('theme-toggle');
    if (themeBtn) {
        themeBtn.onclick = () =>
            applyTheme(!document.documentElement.classList.contains('dark'));
    }

    // Calendar nav
    const prevBtn = document.getElementById('prev-month-btn');
    const nextBtn = document.getElementById('next-month-btn');
    if (prevBtn) {
        prevBtn.onclick = () => {
            state.calMonth--; if (state.calMonth < 0) { state.calMonth = 11; state.calYear--; }
            buildCalendar();
        };
    }
    if (nextBtn) {
        nextBtn.onclick = () => {
            state.calMonth++; if (state.calMonth > 11) { state.calMonth = 0; state.calYear++; }
            buildCalendar();
        };
    }

    // Insights toggle
    const insightsBtn = document.getElementById('insights-toggle');
    if (insightsBtn) {
        insightsBtn.onclick = () => {
            state.insightsOpen = !state.insightsOpen;
            const content = document.getElementById('insights-content');
            const chevron = document.getElementById('insights-chevron');
            if (content) content.classList.toggle('hidden', !state.insightsOpen);
            if (chevron) chevron.classList.toggle('rotate-180', state.insightsOpen);
            if (state.insightsOpen) loadAnalytics();
        };
    }

    // Task form
    const taskForm = document.getElementById('add-task-form');
    const formDate = document.getElementById('form-date');
    if (taskForm) taskForm.onsubmit = submitTask;
    if (formDate) formDate.value = state.today;

    // Smart Priority Predictor: Debounced check on title input
    const formTitle = document.getElementById('form-title');
    if (formTitle) {
        let predictorDebounce;
        formTitle.oninput = (e) => {
            clearTimeout(predictorDebounce);
            const title = e.target.value.trim();
            if (title.length < 3) {
                const tip = document.getElementById('priority-predictor-tip');
                if (tip) tip.classList.add('hidden');
                return;
            }
            
            predictorDebounce = setTimeout(async () => {
                try {
                    const r = await fetch(`${API}/ai/predict-priority?title=${encodeURIComponent(title)}`);
                    if (r.ok) {
                        const data = await r.json();
                        const tipEl = document.getElementById('priority-predictor-tip');
                        const textEl = document.getElementById('priority-predictor-text');
                        
                        if (data.suggest_bump) {
                            if (textEl) textEl.textContent = data.message;
                            if (tipEl) tipEl.classList.remove('hidden');
                            lucide.createIcons();
                        } else {
                            if (tipEl) tipEl.classList.add('hidden');
                        }
                    }
                } catch (e) {
                    console.error(e);
                }
            }, 450);
        };
    }
}

// ─── One-time Reset on Boot ──────────────────────────────────
// Catches up past days, clones daily tasks, awards shields.
// Runs fire-and-forget so it never delays the initial render.
async function runInitialReset() {
    try {
        const r = await fetch(`${API}/logs/trigger-reset`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ client_today: state.today })
        });
        if (r.ok) {
            const data = await r.json();
            if (data.shields_earned && data.shields_earned > 0) {
                const shieldModal = document.getElementById('shield-earned-modal');
                if (shieldModal) {
                    showShieldModal(data.current_streak);
                } else {
                    const toastEl = document.getElementById('toast-container');
                    if (toastEl) {
                        showToast('🛡️', 'Shield Earned!',
                            `You hit a ${data.current_streak}-day streak — a Streak Shield has been awarded!`,
                            'amber');
                    }
                }
            }
        }
    } catch(e) { console.error('[Reset]', e); }
}

// ─── Main Refresh ────────────────────────────────────────────
async function refresh() {
    // Fetch core data in parallel — no AI calls, no reset trigger
    await Promise.all([fetchTasks(), fetchLogs(), fetchProfile()]);
    buildCalendar();
    renderChecklists();
    updateHeaderUI();
    // Fire coach in background ONLY on pages that have the coach widget
    if (document.getElementById('coach-text')) {
        fetchCoachMessage();
    }
    if (state.insightsOpen) loadAnalytics();
}

async function fetchTasks() {
    const r = await fetch(`${API}/tasks?task_date=${state.selectedDate}`);
    if (r.ok) state.tasks = await r.json();
}
async function fetchLogs() {
    const r = await fetch(`${API}/logs`);
    if (r.ok) { state.logs = {}; (await r.json()).forEach(l => state.logs[l.date] = l); }
}
async function fetchProfile() {
    const r = await fetch(`${API}/profile`);
    if (r.ok) {
        const p = await r.json();
        state.shields = p.streak_shields;
        const latest = Object.values(state.logs).sort((a,b) => b.date.localeCompare(a.date))[0];
        state.streak = latest ? latest.current_streak : 0;
    }
}

function updateHeaderUI() {
    const streakEl = document.getElementById('streak-counter');
    const shieldEl = document.getElementById('shield-count');
    const dateEl   = document.getElementById('current-date-display');
    if (streakEl) streakEl.textContent = `${state.streak} Day${state.streak === 1 ? '' : 's'}`;
    if (shieldEl) shieldEl.textContent = `${state.shields} Remaining`;
    if (dateEl)   dateEl.textContent = humanDate(state.today);
}

// ─── Monthly Calendar ────────────────────────────────────────
function buildCalendar() {
    const grid = document.getElementById('monthly-calendar-grid');
    const label = document.getElementById('calendar-month-label');
    if (!grid || !label) return; // Guard: calendar not on this page
    grid.innerHTML = '';

    const y = state.calYear, m = state.calMonth;
    label.textContent = new Date(y, m, 1).toLocaleString('default', { month: 'long', year: 'numeric' });

    // First day of month (Mon=0 … Sun=6)
    const firstDow = ((new Date(y, m, 1).getDay() + 6) % 7);
    const daysInMonth = new Date(y, m + 1, 0).getDate();

    // Pad before
    for (let i = 0; i < firstDow; i++) {
        const el = document.createElement('div');
        el.className = 'cal-day cal-day-pad';
        grid.appendChild(el);
    }

    for (let day = 1; day <= daysInMonth; day++) {
        const iso = `${y}-${String(m + 1).padStart(2,'0')}-${String(day).padStart(2,'0')}`;
        const log = state.logs[iso];
        const isFuture = iso > state.today;
        const isToday  = iso === state.today;

        const el = document.createElement('div');
        el.className = 'cal-day';

        if (isFuture) {
            el.classList.add('cal-day-future');
        } else {
            const st = log ? log.status : 'empty';
            if      (st === 'Green')  el.classList.add('cal-day-green');
            else if (st === 'Red')    el.classList.add('cal-day-red');
            else if (st === 'Yellow') el.classList.add('cal-day-yellow');
            else                      el.classList.add('cal-day-empty');
            if (isToday) el.classList.add('cal-day-today');

            const tip = st === 'Green'  ? '100% Completed'
                      : st === 'Red'    ? 'Missed Tasks'
                      : st === 'Yellow' ? 'Shield Used'
                      : 'Neutral / No Tasks';
            el.setAttribute('data-tooltip', `${humanDate(iso)} — ${tip}`);
            el.onclick = () => openInspect(iso, st, log ? log.current_streak : 0);
        }

        if (!isFuture) {
            el.classList.add('hover:scale-105', 'transition-transform', 'duration-200', 'cursor-pointer');
            if (!el.onclick) {
                el.onclick = () => openInspect(iso, 'empty', 0);
            }
        }

        el.innerHTML = `<span class="text-sm font-bold leading-none">${day}</span>`;
        grid.appendChild(el);
    }
}

// ─── Checklists Render ───────────────────────────────────────
function renderChecklists() {
    const daily    = document.getElementById('daily-checklist-container');
    const oneoff   = document.getElementById('oneoff-checklist-container');
    const timeline = document.getElementById('timeline-list-container');
    if (!daily || !oneoff || !timeline) return; // Guard: checklist containers missing on this page
    daily.innerHTML = oneoff.innerHTML = timeline.innerHTML = '';

    const empty = msg => `<div class="text-sm text-slate-500 italic text-center py-8">${msg}</div>`;

    const dt = state.tasks.filter(t => t.task_type === 'Daily');
    const ot = state.tasks.filter(t => t.task_type === 'One-Off');
    const tt = state.tasks.filter(t => t.task_type === 'Timeline');

    if (!dt.length) daily.innerHTML = empty('No habits scheduled today.');
    else dt.forEach(t => daily.appendChild(makeTaskCard(t)));

    if (!ot.length) oneoff.innerHTML = empty('No one-off tasks scheduled today.');
    else ot.forEach(t => oneoff.appendChild(makeTaskCard(t)));

    if (!tt.length) timeline.innerHTML = empty('No active projects.');
    else tt.forEach(t => timeline.appendChild(makeTimelineCard(t)));

    lucide.createIcons();
}

function priorityBadge(p) {
    const map = { Low:'badge-low', Med:'badge-med', High:'badge-high', Urgent:'badge-urgent' };
    return `<span class="badge ${map[p]||'badge-med'}">${p}</span>`;
}

function makeTaskCard(task) {
    const el = document.createElement('div');
    el.className = 'task-card cursor-pointer transition-all duration-200';
    const done = task.completed_status;
    
    el.onclick = (e) => {
        if(e.target.closest('input') || e.target.closest('button') || e.target.closest('a')) return;
        const hub = el.querySelector('.ai-resource-hub');
        if(hub) hub.classList.toggle('hidden');
    };
    
    el.innerHTML = `
        <div class="flex items-center justify-between w-full">
            <div class="flex items-center gap-3 flex-grow pr-3">
                <input type="checkbox" ${done?'checked':''} onchange="toggleTask(${task.id},this.checked)"
                    class="w-5 h-5 rounded-md border-2 border-slate-600 text-emerald-500 bg-transparent focus:ring-emerald-500/20 focus:ring-offset-0 cursor-pointer flex-shrink-0 accent-emerald-500">
                <div>
                    <p class="task-title text-sm font-semibold ${done?'line-through':''}"
                       style="color: inherit;">${task.title}</p>
                    ${task.note?`<p class="task-note text-xs mt-0.5" style="opacity:0.65;">${task.note}</p>`:''}
                </div>
            </div>
            <div class="flex items-center gap-2 flex-shrink-0">
                ${priorityBadge(task.priority)}
                <button onclick="deleteTask(${task.id})" class="p-1.5 rounded-lg text-slate-600 hover:text-rose-400 hover:bg-rose-500/10 transition-colors cursor-pointer z-10 relative">
                    <i data-lucide="trash-2" class="w-3.5 h-3.5"></i>
                </button>
            </div>
        </div>
        
        <div class="ai-resource-hub hidden mt-3 pt-3 border-t border-slate-800/50">
            <p class="text-xs font-bold text-indigo-400 mb-2 flex items-center gap-1.5">
                <i data-lucide="search" class="w-3.5 h-3.5"></i> AI Resource Hub
            </p>
            <ul class="text-xs text-slate-600 dark:text-slate-400 space-y-1.5 mb-3 list-disc list-inside">
                <li><a href="#" class="hover:text-indigo-600 dark:hover:text-indigo-300 transition-colors">How to start with ${task.title}</a></li>
                <li><a href="#" class="hover:text-indigo-600 dark:hover:text-indigo-300 transition-colors">Best practices for this habit</a></li>
                <li><a href="#" class="hover:text-indigo-600 dark:hover:text-indigo-300 transition-colors">Common mistakes to avoid</a></li>
            </ul>
            <div class="bg-indigo-50 dark:bg-indigo-500/10 border border-indigo-200 dark:border-indigo-500/20 rounded-lg p-2.5">
                <p class="text-[10px] font-bold text-indigo-600 dark:text-indigo-300 uppercase tracking-wide mb-1 flex items-center gap-1"><i data-lucide="sparkles" class="w-3 h-3"></i> AI Pro Tip</p>
                <p class="text-xs text-slate-700 dark:text-slate-300 italic">"Consistency is key! Break this down into smaller 5-minute chunks if you feel overwhelmed."</p>
            </div>
        </div>`;
    return el;
}

function makeTimelineCard(task) {
    const el = document.createElement('div');
    el.className = 'timeline-card space-y-3';

    const total = task.milestones?.length || 0;
    const done  = task.milestones?.filter(m => m.is_completed).length || 0;
    let pct = 0;
    if (total > 0) {
        pct = Math.round(done / total * 100);
    } else if (task.start_date && task.end_date) {
        const s = new Date(task.start_date), e = new Date(task.end_date), t = new Date();
        t.setHours(0,0,0,0);
        pct = Math.min(100, Math.max(0, Math.round((t-s)/(e-s)*100)));
    }

    const expanded = localStorage.getItem(`exp-${task.id}`) === '1';
    el.innerHTML = `
        <div class="flex items-start justify-between gap-2">
            <div>
                <p class="text-sm font-bold text-slate-800 dark:text-slate-200">${task.title}</p>
                <p class="text-xs text-slate-600 dark:text-slate-500 mt-0.5">${humanDate(task.start_date)} → ${humanDate(task.end_date)}</p>
                ${task.note?`<p class="text-xs text-slate-600 dark:text-slate-500 mt-1">${task.note}</p>`:''}
            </div>
            <button onclick="deleteTask(${task.id})" class="p-1 rounded text-slate-400 dark:text-slate-600 hover:text-rose-400 hover:bg-rose-500/10 transition-colors cursor-pointer flex-shrink-0">
                <i data-lucide="trash-2" class="w-3.5 h-3.5"></i>
            </button>
        </div>
        <div>
            <div class="flex justify-between text-xs font-semibold mb-1.5">
                <span class="text-slate-600 dark:text-slate-500">${total>0?`Milestones (${done}/${total})`:'Time elapsed'}</span>
                <span class="text-emerald-500 dark:text-emerald-400">${pct}%</span>
            </div>
            <div class="w-full bg-slate-200 dark:bg-slate-800 h-2 rounded-full overflow-hidden">
                <div class="bg-gradient-to-r from-emerald-500 to-teal-400 h-full rounded-full transition-all duration-500" style="width:${pct}%"></div>
            </div>
        </div>
        <div class="border-t border-slate-200 dark:border-slate-800/50 pt-2.5">
            <div class="flex items-center justify-between text-xs font-bold text-slate-600 dark:text-slate-500 mb-2">
                <button onclick="toggleExp(${task.id})" class="flex items-center gap-1 hover:text-slate-800 dark:hover:text-slate-300 cursor-pointer transition-colors">
                    <span>SUB-TASKS</span>
                    <i data-lucide="chevron-down" class="w-3.5 h-3.5 transition-transform duration-200 ${expanded?'rotate-180':''}"></i>
                </button>
                <button onclick="aiMilestones(${task.id})" class="px-2 py-0.5 bg-indigo-50 dark:bg-indigo-500/10 hover:bg-indigo-100 dark:hover:bg-indigo-500/20 text-indigo-600 dark:text-indigo-400 border border-indigo-200 dark:border-indigo-500/25 hover:border-indigo-300 dark:hover:border-indigo-500/40 rounded-md cursor-pointer text-[10px] font-extrabold flex items-center gap-1 transition-all" id="ai-btn-${task.id}">
                    <i data-lucide="sparkles" class="w-2.5 h-2.5 animate-pulse"></i> AI SPLIT
                </button>
            </div>
            <div class="${expanded?'':'hidden'} mt-2.5 space-y-2" id="ms-box-${task.id}">
                <div class="space-y-1.5 max-h-40 overflow-y-auto scrollbar-custom" id="ms-list-${task.id}"></div>
                <div class="flex gap-2 pt-2 border-t border-slate-200 dark:border-slate-800/40">
                    <input id="ms-input-${task.id}" type="text" placeholder="Add milestone…"
                        class="flex-grow text-xs form-input py-1.5"
                        onkeydown="if(event.key==='Enter')addMs(${task.id})">
                    <button onclick="addMs(${task.id})" class="px-2 py-1 bg-emerald-500 hover:bg-emerald-600 text-white rounded-lg cursor-pointer">
                        <i data-lucide="plus" class="w-3.5 h-3.5"></i>
                    </button>
                </div>
            </div>
        </div>`;

    // Populate milestone list
    const list = el.querySelector(`#ms-list-${task.id}`);
    if (task.milestones?.length) {
        task.milestones.forEach(m => {
            const mi = document.createElement('div');
            mi.className = 'flex items-center justify-between gap-2 text-xs';
            mi.innerHTML = `
                <div class="flex items-center gap-2 flex-grow">
                    <input type="checkbox" ${m.is_completed?'checked':''} onchange="toggleMs(${task.id},${m.id},this.checked)"
                        class="w-3.5 h-3.5 rounded border-2 border-slate-400 dark:border-slate-600 accent-emerald-500 cursor-pointer flex-shrink-0">
                    <span class="${m.is_completed?'line-through text-slate-400 dark:text-slate-600':'text-slate-700 dark:text-slate-300'} font-medium">${m.title}</span>
                </div>
                <button onclick="deleteMs(${task.id},${m.id})" class="text-slate-400 dark:text-slate-600 hover:text-rose-400 cursor-pointer p-0.5">
                    <i data-lucide="x" class="w-3 h-3"></i>
                </button>`;
            list.appendChild(mi);
        });
    } else {
        list.innerHTML = `<p class="text-[10px] text-slate-500 dark:text-slate-600 italic text-center py-1">No milestones yet.</p>`;
    }
    return el;
}

function toggleExp(id) {
    const was = localStorage.getItem(`exp-${id}`) === '1';
    const now = !was;
    localStorage.setItem(`exp-${id}`, now ? '1' : '0');
    // Instant local DOM toggle — zero network calls needed
    const box = document.getElementById(`ms-box-${id}`);
    if (box) box.classList.toggle('hidden', !now);
    const btn = document.querySelector(`[onclick="toggleExp(${id})"]`);
    if (btn) {
        const chevron = btn.querySelector('[data-lucide="chevron-down"]');
        if (chevron) chevron.classList.toggle('rotate-180', now);
    }
}

// ─── Task / Milestone API Actions ────────────────────────────
async function toggleTask(id, checked) {
    const r = await fetch(`${API}/tasks/${id}`, {
        method:'PATCH', headers:{'Content-Type':'application/json'},
        body: JSON.stringify({completed_status: checked})
    });
    if (!r.ok) return;
    // Parallel fetch — no AI call, no reset trigger
    await Promise.all([fetchTasks(), fetchLogs(), fetchProfile()]);
    renderChecklists();
    buildCalendar();
    updateHeaderUI();
    const activeNow = state.tasks.filter(t => t.task_type==='Daily' || t.task_type==='One-Off');
    if (activeNow.length && activeNow.every(t => t.completed_status)) triggerConfetti();
    if (state.insightsOpen) loadAnalytics();
}

async function toggleMs(taskId, msId, checked) {
    await fetch(`${API}/milestones/${msId}`, {
        method:'PATCH', headers:{'Content-Type':'application/json'},
        body: JSON.stringify({is_completed: checked})
    });
    // Milestones don't affect logs or shields — only re-fetch tasks
    await fetchTasks();
    renderChecklists();
}

async function addMs(taskId) {
    const input = document.getElementById(`ms-input-${taskId}`);
    const title = input.value.trim();
    if (!title) return;
    await fetch(`${API}/tasks/${taskId}/milestones`, {
        method:'POST', headers:{'Content-Type':'application/json'},
        body: JSON.stringify({title})
    });
    input.value = '';
    // Milestones don't affect logs or shields — only re-fetch tasks
    await fetchTasks();
    renderChecklists();
}

async function deleteMs(taskId, msId) {
    await fetch(`${API}/milestones/${msId}`, {method:'DELETE'});
    // Milestones don't affect logs or shields — only re-fetch tasks
    await fetchTasks();
    renderChecklists();
}

async function deleteTask(id) {
    if (!confirm('Delete this task?')) return;
    await fetch(`${API}/tasks/${id}`, {method:'DELETE'});
    // Parallel fetch — no AI call, no reset trigger
    await Promise.all([fetchTasks(), fetchLogs(), fetchProfile()]);
    renderChecklists();
    buildCalendar();
    updateHeaderUI();
    if (state.insightsOpen) loadAnalytics();
}

async function submitTask(e) {
    e.preventDefault();
    const type = document.getElementById('form-task-type').value;
    const payload = {
        task_type: type,
        title: document.getElementById('form-title').value.trim(),
        note:  document.getElementById('form-note').value.trim() || null,
        priority: document.getElementById('form-priority').value,
        date: type === 'Timeline'
            ? (document.getElementById('form-start-date').value || state.today)
            : (document.getElementById('form-date').value || state.today),
        start_date: type === 'Timeline' ? document.getElementById('form-start-date').value : null,
        end_date:   type === 'Timeline' ? document.getElementById('form-end-date').value   : null,
    };
    const r = await fetch(`${API}/tasks`, {
        method:'POST', headers:{'Content-Type':'application/json'},
        body: JSON.stringify(payload)
    });
    if (r.ok) {
        closeModal('add-task-modal');
        // Parallel fetch — no AI call, no reset trigger
        await Promise.all([fetchTasks(), fetchLogs(), fetchProfile()]);
        renderChecklists();
        buildCalendar();
        updateHeaderUI();
        if (state.insightsOpen) loadAnalytics();
    }
}

// ─── Analytics ───────────────────────────────────────────────
async function loadAnalytics() {
    const r = await fetch(`${API}/analytics`);
    if (!r.ok) return;
    const d = await r.json();

    // Priority bars
    const pc = document.getElementById('analytics-priority-container');
    if (!pc) return; // Guard: analytics not present on this page
    pc.innerHTML = '';
    const pClr = {Low:'bg-blue-500',Med:'bg-emerald-500',High:'bg-orange-500',Urgent:'bg-rose-500'};
    const pLbl = {Low:'Low',Med:'Medium',High:'High',Urgent:'Urgent'};
    Object.entries(d.priority_rates).forEach(([k,v]) => {
        const pct = Math.round(v*100);
        pc.insertAdjacentHTML('beforeend',`
            <div class="space-y-1.5">
                <div class="flex justify-between text-xs font-semibold">
                    <span class="text-slate-400">${pLbl[k]}</span>
                    <span class="text-slate-300">${pct}%</span>
                </div>
                <div class="w-full bg-slate-800 h-2 rounded-full overflow-hidden">
                    <div class="${pClr[k]||'bg-slate-500'} h-full rounded-full transition-all duration-500" style="width:${pct}%"></div>
                </div>
            </div>`);
    });

    // Weekday bars
    const wc = document.getElementById('analytics-weekday-container');
    wc.innerHTML = '';
    Object.entries(d.weekly_activity).forEach(([day,rate]) => {
        const pct = Math.round(rate*100);
        wc.insertAdjacentHTML('beforeend',`
            <div class="flex items-center gap-3 text-xs">
                <span class="w-8 font-bold text-slate-400">${day.slice(0,3)}</span>
                <div class="flex-grow bg-slate-800 h-3 rounded-md overflow-hidden relative">
                    <div class="absolute inset-y-0 left-0 bg-indigo-500/30 transition-all duration-500" style="width:${pct}%"></div>
                    <span class="absolute inset-0 flex items-center px-2 text-[10px] font-bold text-slate-300">${pct}%</span>
                </div>
            </div>`);
    });

    // Log counts
    const lc = document.getElementById('analytics-log-counts-container');
    lc.innerHTML = '';
    [
        {label:'Green Days',  val:d.log_counts.Green,  cls:'text-emerald-400 bg-emerald-500/10 border-emerald-500/20'},
        {label:'Red Days',    val:d.log_counts.Red,    cls:'text-rose-400 bg-rose-500/10 border-rose-500/20'},
        {label:'Shielded',    val:d.log_counts.Yellow, cls:'text-amber-400 bg-amber-500/10 border-amber-500/20'},
        {label:'Gray Days',   val:d.log_counts.Gray,   cls:'text-slate-400 bg-slate-500/10 border-slate-500/20'},
    ].forEach(({label,val,cls}) => {
        lc.insertAdjacentHTML('beforeend',`
            <div class="p-3 rounded-xl border flex flex-col items-center ${cls}">
                <span class="text-xs font-semibold opacity-80">${label}</span>
                <span class="text-2xl font-black mt-1">${val}</span>
            </div>`);
    });
}

// ─── Confetti ────────────────────────────────────────────────
function triggerConfetti() {
    confetti({ particleCount:90, spread:65, origin:{y:0.75},
               colors:['#10b981','#34d399','#059669','#a7f3d0'] });
}

// ─── Modals ───────────────────────────────────────────────────
function openModal(id) {
    const m = document.getElementById(id);
    m.classList.remove('hidden');
    setTimeout(() => { m.classList.remove('opacity-0'); m.querySelector('.modal-box').classList.remove('scale-95'); }, 10);
    lucide.createIcons();
}
function closeModal(id) {
    const m = document.getElementById(id);
    m.classList.add('opacity-0');
    m.querySelector('.modal-box').classList.add('scale-95');
    setTimeout(() => m.classList.add('hidden'), 250);
}

function openAddTaskModal(type) {
    document.getElementById('form-task-type').value = type;
    document.getElementById('add-task-form').reset();
    document.getElementById('form-date').value = state.today;
    const df = document.getElementById('date-field-container');
    const tf = document.getElementById('timeline-fields-container');
    const ti = document.getElementById('modal-title-text');
    if (type === 'Timeline') {
        df.classList.add('hidden'); tf.classList.remove('hidden');
        const end = new Date(); end.setDate(end.getDate()+7);
        document.getElementById('form-start-date').value = state.today;
        document.getElementById('form-end-date').value = localISO(end);
        ti.innerHTML = `<i data-lucide="milestone" class="w-5 h-5 text-purple-400"></i> Add Timeline Project`;
    } else {
        df.classList.remove('hidden'); tf.classList.add('hidden');
        ti.innerHTML = type === 'Daily'
            ? `<i data-lucide="repeat" class="w-5 h-5 text-emerald-400"></i> Add Daily Habit`
            : `<i data-lucide="clipboard-check" class="w-5 h-5 text-blue-400"></i> Add One-Off Task`;
    }
    openModal('add-task-modal');
}
function closeAddTaskModal() {
    closeModal('add-task-modal');
    document.getElementById('priority-predictor-tip').classList.add('hidden');
}

async function openInspect(dateStr, status, streak) {
    document.getElementById('inspect-date-title').textContent = humanDate(dateStr);
    const labels = {Green:'OnGreen ✓',Red:'Missed Tasks',Yellow:'Shield Used',empty:'Neutral / No Tasks'};
    document.getElementById('inspect-status-subtitle').textContent =
        `Status: ${labels[status]||'Gray'} · Streak: ${streak} day${streak===1?'':'s'}`;

    const hdr = document.getElementById('inspect-modal-header');
    hdr.className = 'modal-header ';
    if (status==='Green')  hdr.classList.add('bg-emerald-500/10');
    else if (status==='Yellow') hdr.classList.add('bg-amber-500/10');
    else if (status==='Red')    hdr.classList.add('bg-rose-500/10');

    document.getElementById('inspect-completed-container').innerHTML = '';
    document.getElementById('inspect-missed-container').innerHTML = '';

    try {
        const r = await fetch(`${API}/logs/${dateStr}`);
        if (r.ok) {
            const data = await r.json();
            const completed = (data.tasks||[]).filter(t=>t.completed_status);
            const missed    = (data.tasks||[]).filter(t=>!t.completed_status);
            document.getElementById('inspect-completed-count').textContent = completed.length;
            document.getElementById('inspect-missed-count').textContent    = missed.length;

            const renderList = (items, el, cls) => {
                if (!items.length) { el.innerHTML = `<p class="text-xs text-slate-600 italic py-2">None.</p>`; return; }
                items.forEach(t => {
                    el.insertAdjacentHTML('beforeend',`
                        <div class="px-3 py-2.5 rounded-xl border ${cls}">
                            <p class="text-sm font-semibold text-slate-200">${t.title}</p>
                            ${t.note?`<p class="text-xs text-slate-500 mt-0.5">${t.note}</p>`:''}
                        </div>`);
                });
            };
            renderList(completed, document.getElementById('inspect-completed-container'), 'bg-emerald-500/5 border-emerald-500/15');
            renderList(missed,    document.getElementById('inspect-missed-container'),    'bg-rose-500/5 border-rose-500/15');
        }
    } catch(e) { console.error(e); }
    openModal('inspect-day-modal');
}
function closeInspectModal() { closeModal('inspect-day-modal'); }

function showToast(icon, title, message, color = 'emerald') {
    const container = document.getElementById('toast-container');
    if (!container) return;

    const toast = document.createElement('div');
    toast.className = `toast border-${color}-500/30`;
    
    toast.innerHTML = `
        <span class="toast-icon">${icon}</span>
        <div class="flex-grow">
            <p class="font-bold text-sm text-slate-200 html-not-dark-text">${title}</p>
            <p class="text-xs text-slate-400 mt-0.5 html-not-dark-sub">${message}</p>
        </div>
    `;
    
    container.appendChild(toast);

    // Auto-remove after 4 seconds
    setTimeout(() => {
        toast.classList.add('toast-exit');
        setTimeout(() => toast.remove(), 300);
    }, 4000);
}

// ─── AI Integrations ─────────────────────────────────────────
async function fetchCoachMessage() {
    const coachText = document.getElementById('coach-text');
    const coachTitle = document.getElementById('coach-title');
    const icon = document.getElementById('coach-refresh-icon');
    
    if (icon) icon.classList.add('animate-spin');
    
    try {
        const r = await fetch(`${API}/ai/coach`);
        if (r.ok) {
            const data = await r.json();
            if (coachText) coachText.textContent = `"${data.message}"`;
            if (coachTitle) {
                if (data.streak > 0) {
                    coachTitle.textContent = `Coach Toast (${data.streak} Day Streak 🔥)`;
                    coachTitle.className = "text-[10px] font-bold text-emerald-400 uppercase tracking-widest mb-1";
                } else {
                    coachTitle.textContent = "Coach Roast 💀";
                    coachTitle.className = "text-[10px] font-bold text-rose-400 uppercase tracking-widest mb-1";
                }
            }
        }
    } catch (e) {
        console.error(e);
    } finally {
        if (icon) {
            setTimeout(() => icon.classList.remove('animate-spin'), 600);
        }
    }
}

async function aiMilestones(taskId) {
    const btn = document.getElementById(`ai-btn-${taskId}`);
    if (!btn) return;
    
    const originalHTML = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = `<i data-lucide="loader" class="w-2.5 h-2.5 animate-spin"></i> SPLITTING…`;
    if (window.lucide) lucide.createIcons();
    
    try {
        const r = await fetch(`${API}/tasks/${taskId}/ai-milestones`, {
            method: 'POST'
        });
        if (r.ok) {
            showToast('✨', 'Milestones Generated!', 'AI created actionable sub-tasks for your timeline.', 'indigo');
            localStorage.setItem(`exp-${taskId}`, '1'); // Auto expand sub-tasks
            // Only re-fetch tasks — AI milestone generation doesn't affect logs/shields
            await fetchTasks();
            renderChecklists();
        } else {
            showToast('⚠️', 'AI Error', 'Failed to generate milestones automatically.', 'rose');
        }
    } catch (e) {
        console.error(e);
        showToast('⚠️', 'Error', 'Failed to connect to AI generator.', 'rose');
    } finally {
        btn.disabled = false;
        btn.innerHTML = originalHTML;
        if (window.lucide) lucide.createIcons();
    }
}

// ─── Shield Modal ────────────────────────────────────────────
function showShieldModal(streak) {
    const modal = document.getElementById('shield-earned-modal');
    if (!modal) return;
    const desc = document.getElementById('shield-modal-desc');
    if (desc) {
        desc.textContent = `Incredible! You maintained a ${streak}-day Green Streak. A Streak Shield has been added to protect your progress.`;
    }
    modal.classList.remove('hidden');
    requestAnimationFrame(() => {
        modal.classList.remove('opacity-0');
        const box = modal.querySelector('.modal-box');
        if (box) box.classList.remove('scale-95');
    });
    if (window.lucide) lucide.createIcons();
}

function closeShieldModal() {
    const modal = document.getElementById('shield-earned-modal');
    if (!modal) return;
    modal.classList.add('opacity-0');
    const box = modal.querySelector('.modal-box');
    if (box) box.classList.add('scale-95');
    setTimeout(() => modal.classList.add('hidden'), 300);
}
