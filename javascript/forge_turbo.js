(() => {
    const CONFIG_URL = '/forge-turbo/config';
    const STYLE_ID = 'forge-turbo-light-style';
    const LIGHT_CSS = `
        :host(.forge-turbo-light) *,
        .forge-turbo-light * {
            animation: none !important;
            transition: none !important;
            scroll-behavior: auto !important;
        }
        :host(.forge-turbo-light) .gradio-container,
        .forge-turbo-light .gradio-container,
        :host(.forge-turbo-light) .tab-nav,
        .forge-turbo-light .tab-nav,
        :host(.forge-turbo-light) .gradio-accordion,
        .forge-turbo-light .gradio-accordion {
            backdrop-filter: none !important;
            -webkit-backdrop-filter: none !important;
        }
    `;

    function ensureStyle(root) {
        let style = root.getElementById ? root.getElementById(STYLE_ID) : null;
        if (!style) {
            style = document.createElement('style');
            style.id = STYLE_ID;
            style.textContent = LIGHT_CSS;
            (root.head || root).appendChild(style);
        }
        return style;
    }

    function applyConfig(config) {
        const root = gradioApp();
        const host = root.host || root.body || root.documentElement;
        const enabled = Boolean(config.light_ui);
        if (host) {
            host.classList.toggle('forge-turbo-light', enabled);
        }
        ensureStyle(root).disabled = !enabled;
    }

    async function refresh() {
        try {
            const response = await fetch(CONFIG_URL + '?_=' + Date.now(), {
                cache: 'no-store',
                headers: { 'Accept': 'application/json' }
            });
            if (!response.ok) return;
            applyConfig(await response.json());
        } catch (error) {
            console.warn('[Forge Turbo] Configuration interface indisponible', error);
        }
    }

    function bindButtons() {
        const root = gradioApp();
        ['forge_turbo_apply', 'forge_turbo_restore', 'forge_turbo_refresh', 'settings_submit'].forEach(id => {
            const element = root.getElementById(id);
            if (!element || element.dataset.forgeTurboBound === 'true') return;
            element.dataset.forgeTurboBound = 'true';
            element.addEventListener('click', () => {
                setTimeout(refresh, 800);
                setTimeout(refresh, 2000);
            });
        });
    }

    onUiLoaded(() => {
        refresh();
        bindButtons();
    });
})();
