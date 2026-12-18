// ------------------------------------------------------------------
// app.js - helpers shared by every logged-in page
//   BB.esc(text)          safe text for HTML (stops XSS)
//   BB.api(route, opts)   call api.php (PHP bridge -> Python service)
//   BB.post(url, data)    POST form data with the CSRF token
//   BB.waterAnim(card)    droplets + sprout animation
//   BB.toast(message)     small pop-up message
//   BB.calendar(el, opts) month calendar (used on dashboard + calendar page)
// ------------------------------------------------------------------
const BB = {
    csrf() {
        const m = document.querySelector('meta[name="csrf"]');
        return m ? m.content : '';
    },

    // escape &, <, >, " and ' so user text can never become HTML
    esc(text) {
        return String(text ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    },

    // GET/POST to api.php?r=<route>; always resolves to {ok, status, data}
    async api(route, { method = 'GET', params = {}, json = null, form = null } = {}) {
        const url = new URL('/api/' + route, location.origin);
        Object.entries(params).forEach(([k, v]) => url.searchParams.set(k, v));
        const opts = { method, credentials: 'same-origin', headers: { 'X-CSRF': BB.csrf() } };
        if (json !== null) {
            opts.headers['Content-Type'] = 'application/json';
            opts.body = JSON.stringify(json);
        } else if (form) {
            opts.body = form;
        }
        try {
            const res = await fetch(url, opts);
            let data = {};
            try { data = await res.json(); } catch (e) { data = { error: 'Bad reply from the server' }; }
            return { ok: res.ok, status: res.status, data };
        } catch (e) {
            return { ok: false, status: 0, data: { error: 'offline', message: 'Could not reach the server.' } };
        }
    },

    async post(url, data = {}) {
        const body = new FormData();
        Object.entries(data).forEach(([k, v]) => body.append(k, v));
        body.append('csrf', BB.csrf());
        const res = await fetch(url, { method: 'POST', body, credentials: 'same-origin' });
        let json = {};
        try { json = await res.json(); } catch (e) {}
        return { ok: res.ok, data: json };
    },

    toast(message) {
        const t = document.createElement('div');
        t.className = 'toast-bb';
        t.textContent = message;
        document.body.appendChild(t);
        setTimeout(() => t.remove(), 3200);
    },

    waterAnim(card) {
        if (!card) return;
        card.classList.add('watering');
        for (let i = 0; i < 6; i++) {
            const d = document.createElement('i');
            d.className = 'fas fa-tint drop';
            d.style.left = (10 + Math.random() * 80) + '%';
            d.style.animationDelay = (i * 0.08) + 's';
            card.appendChild(d);
        }
        const s = document.createElement('span');
        s.className = 'sprout';
        s.textContent = '🌱';
        card.appendChild(s);
    },

    // ---------------- calendar ----------------
    // opts: { big: bool, detailEl: element }
    calendar(root, opts = {}) {
        const state = { year: new Date().getFullYear(), month: new Date().getMonth() + 1, data: null, selected: null };
        const pad = n => String(n).padStart(2, '0');
        const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
        const DOW = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

        async function load() {
            root.innerHTML = '<div class="text-muted">Loading calendar...</div>';
            const r = await BB.api('calendar', { params: { month: state.year + '-' + pad(state.month) } });
            if (!r.ok) {
                root.innerHTML = '<div class="text-warning">' + BB.esc(r.data.message || r.data.error || 'Calendar not available') + '</div>';
                return;
            }
            state.data = r.data;
            draw();
        }

        function draw() {
            const first = new Date(state.year, state.month - 1, 1);
            const lead = (first.getDay() + 6) % 7;                    // Monday = 0
            const total = new Date(state.year, state.month, 0).getDate();
            const todayIso = state.data.today;
            let cells = DOW.map(d => '<div class="cal-dow">' + d + '</div>').join('');
            for (let i = 0; i < lead; i++) cells += '<div class="cal-day blank"></div>';
            for (let d = 1; d <= total; d++) {
                const iso = state.year + '-' + pad(state.month) + '-' + pad(d);
                const info = state.data.days[iso] || { done: [], due: [] };
                const dots = (info.done.length ? '<span class="cal-dot done"></span>' : '') + (info.due.length ? '<span class="cal-dot due"></span>' : '');
                cells += '<div class="cal-day ' + (iso === todayIso ? 'today ' : '') + (iso === state.selected ? 'selected' : '') +
                    '" data-date="' + iso + '">' + d + '<div class="cal-dots">' + dots + '</div></div>';
            }
            root.innerHTML =
                '<div class="cal-head"><button class="cal-btn" data-nav="-1" aria-label="Previous month">&lsaquo;</button>' +
                '<div class="cal-title">' + MONTHS[state.month - 1] + ' ' + state.year + '</div>' +
                '<button class="cal-btn" data-nav="1" aria-label="Next month">&rsaquo;</button></div>' +
                '<div class="cal-grid">' + cells + '</div>' +
                '<div class="cal-legend"><span class="cal-dot due"></span>due <span class="cal-dot done"></span>done ' +
                '<button class="cal-btn ms-2" data-nav="0">Today</button></div>';
            showDetail();
        }

        function showDetail() {
            const el = opts.detailEl;
            if (!el) return;
            if (!state.selected) { el.innerHTML = '<span class="text-muted">Click a day to see its tasks.</span>'; return; }
            const info = state.data.days[state.selected] || { done: [], due: [] };
            const nice = new Date(state.selected + 'T00:00:00').toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'long' });
            let html = '<strong>' + BB.esc(nice) + '</strong>';
            if (!info.done.length && !info.due.length) html += '<div class="text-muted">Nothing scheduled.</div>';
            info.due.forEach(t => html += '<div class="item"><i class="fas fa-circle-dot" style="color:var(--info)"></i> ' + BB.esc(t.text) + '</div>');
            info.done.forEach(t => html += '<div class="item"><i class="fas fa-circle-check" style="color:#43a047"></i> ' + BB.esc(t.text) + ' <span class="text-muted">(done)</span></div>');
            el.innerHTML = html;
        }

        root.addEventListener('click', e => {
            const nav = e.target.closest('[data-nav]');
            if (nav) {
                const step = parseInt(nav.dataset.nav, 10);
                if (step === 0) { const n = new Date(); state.year = n.getFullYear(); state.month = n.getMonth() + 1; }
                else { state.month += step; if (state.month < 1) { state.month = 12; state.year--; } if (state.month > 12) { state.month = 1; state.year++; } }
                state.selected = null;
                load();
                return;
            }
            const day = e.target.closest('.cal-day[data-date]');
            if (day) { state.selected = day.dataset.date; draw(); }
        });

        state.selected = new Date().toISOString().slice(0, 10);
        load();
        return { reload: load };
    },
};

// ---------------- dark / light mode button ----------------
(function () {
    const btn = document.getElementById('themeToggle');
    if (!btn) return;
    function paint() {
        const dark = document.documentElement.getAttribute('data-theme') === 'dark';
        btn.querySelector('i').className = 'fas ' + (dark ? 'fa-sun' : 'fa-moon');
        btn.querySelector('span').textContent = dark ? 'Light mode' : 'Dark mode';
    }
    btn.addEventListener('click', () => {
        const next = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
        document.documentElement.setAttribute('data-theme', next);
        document.documentElement.setAttribute('data-bs-theme', next);
        try { localStorage.setItem('bb-theme', next); } catch (e) {}
        paint();
        document.dispatchEvent(new CustomEvent('bb-theme', { detail: next }));
    });
    paint();
})();
