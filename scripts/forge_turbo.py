from __future__ import annotations

import html
import json
import os
import time
from collections import deque
from pathlib import Path
from typing import Any

import gradio as gr
from modules import script_callbacks, scripts, shared


EXTENSION_DIR = Path(__file__).resolve().parent.parent
RESTORE_FILE = EXTENSION_DIR / "restore-point.json"
CHRONOS = deque(maxlen=8)
PREFIX = "forge_turbo_"
PROFILES = ("Équilibré", "Générations", "Interface", "Personnalisé")

DEFAULTS = {
    "enabled": False,
    "ui_enabled": False,
    "profile": "Équilibré",
    "light_ui": True,
    "disable_token_counters": False,
    "preview_steps": 4,
    "refresh_ms": 1500,
    "poll_rate": 2,
}

GLOBAL_UI_KEYS = (
    "show_progress_in_title",
    "disable_token_counters",
    "show_progress_grid",
    "live_preview_refresh_period",
    "memmon_poll_rate",
    "multiple_tqdm",
)


def setting(name: str) -> Any:
    """Read an extension setting, including before settings registration."""
    return shared.opts.data.get(PREFIX + name, DEFAULTS[name])


def profile_values(profile: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return per-generation overrides and optional global UI values."""
    if profile not in PROFILES:
        raise ValueError(f"Profil Forge Turbo inconnu : {profile}")

    if profile == "Personnalisé":
        preview_steps = int(setting("preview_steps"))
        refresh_ms = int(setting("refresh_ms"))
        poll_rate = int(setting("poll_rate"))
    else:
        preview_steps = 4
        refresh_ms = 1500
        poll_rate = 2
    disable_counters = bool(setting("disable_token_counters"))

    generation = {
        "show_progress_type": "Approx cheap",
        "show_progress_every_n_steps": preview_steps,
        "live_previews_image_format": "jpeg",
        "live_preview_refresh_period": refresh_ms,
        "memmon_poll_rate": poll_rate,
        "multiple_tqdm": False,
    }
    ui = {
        "show_progress_in_title": False,
        "disable_token_counters": disable_counters,
        "show_progress_grid": False,
        "live_preview_refresh_period": refresh_ms,
        "memmon_poll_rate": poll_rate,
        "multiple_tqdm": False,
    }

    if profile == "Générations":
        generation.update({
            "live_previews_enable": False,
            "show_progress_every_n_steps": -1,
            "show_progress_grid": False,
            "live_preview_refresh_period": max(refresh_ms, 2000),
            "memmon_poll_rate": 0,
        })
        ui.update({
            "live_preview_refresh_period": max(refresh_ms, 2000),
            "memmon_poll_rate": 0,
        })
    elif profile == "Interface":
        generation.update({
            "show_progress_every_n_steps": max(preview_steps, 4),
            "live_preview_refresh_period": max(refresh_ms, 2000),
            "memmon_poll_rate": max(poll_rate, 2),
        })
        ui.update({
            "disable_token_counters": True,
            "live_preview_refresh_period": max(refresh_ms, 2000),
            "memmon_poll_rate": max(poll_rate, 2),
        })

    return generation, ui


def teacache_active() -> bool:
    try:
        from modules import extensions
        return any(
            "blockcache" in extension.canonical_name.lower()
            for extension in extensions.active()
        )
    except Exception:
        return False


def chrono_html() -> str:
    """Render recent generation timings without storing prompts or images."""
    if not CHRONOS:
        return (
            "<div class='forge-turbo-chronos'>"
            "<p><strong>Chronos :</strong> aucune génération mesurée depuis le "
            "démarrage de Forge. Le chrono fonctionne aussi lorsque Turbo est désactivé.</p>"
            "</div>"
        )

    items = []
    for run in reversed(CHRONOS):
        profile = html.escape(str(run["profile"]))
        duration = f"{run['duration']:.2f}".replace(".", ",")
        steps = html.escape(str(run["steps"]))
        resolution = html.escape(str(run["resolution"]))
        seed = html.escape(str(run["seed"]))
        sampler = html.escape(str(run["sampler"]))
        items.append(
            f"<li><strong>{profile}</strong> : {duration} s, {steps} steps, "
            f"{resolution}, seed {seed}, {sampler}</li>"
        )

    return (
        "<div class='forge-turbo-chronos'>"
        "<p><strong>Derniers chronos de calcul</strong> "
        "(huit maximum, plus récent en premier) :</p>"
        f"<ul>{''.join(items)}</ul>"
        "<p>Après une génération, clique sur <strong>Actualiser l’état</strong>. "
        "Compare seulement des lignes avec les mêmes réglages et la même seed. "
        "Le chrono mesure le calcul Forge, hors écriture du fichier image, "
        "et se réinitialise au redémarrage.</p>"
        "</div>"
    )


def status_html(message: str = "") -> str:
    profile = html.escape(str(setting("profile")))
    generation = "active" if setting("enabled") else "inactive"
    ui_enabled = "active" if setting("ui_enabled") else "inactive"
    restore = "oui" if RESTORE_FILE.exists() else "non"
    teacache = "actif" if teacache_active() else "non détecté"
    notice = f"<p><strong>{html.escape(message)}</strong></p>" if message else ""
    return (
        f"{notice}"
        "<div class='forge-turbo-status'>"
        f"<p>Profil : <strong>{profile}</strong></p>"
        f"<ul>"
        f"<li>Optimisations de génération : <strong>{generation}</strong></li>"
        f"<li>Réglages interface globaux : <strong>{ui_enabled}</strong></li>"
        f"<li>Qualité finale : <strong>préservée, aucun paramètre de calcul modifié</strong></li>"
        f"<li>Point de restauration : <strong>{restore}</strong></li>"
        f"<li>TeaCache : <strong>{teacache}</strong> (jamais modifié par Forge Turbo)</li>"
        "</ul></div>"
        f"{chrono_html()}"
    )


def api_config() -> dict[str, Any]:
    """Expose only non-sensitive Forge Turbo flags to the browser."""
    return {
        "enabled": bool(setting("enabled")),
        "ui_enabled": bool(setting("ui_enabled")),
        "light_ui": bool(setting("ui_enabled") and setting("light_ui")),
        "profile": str(setting("profile")),
        "restore_available": RESTORE_FILE.exists(),
        "teacache_active": teacache_active(),
    }


def register_api(_: Any, app: Any) -> None:
    app.add_api_route("/forge-turbo/config", api_config, methods=["GET"])


def read_restore_point() -> dict[str, Any] | None:
    try:
        data = json.loads(RESTORE_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def write_restore_point() -> None:
    """Keep the first pre-Turbo UI state until an explicit restore."""
    if RESTORE_FILE.exists():
        return
    values = {
        key: getattr(shared.opts, key)
        for key in GLOBAL_UI_KEYS
        if key in shared.opts.data_labels
    }
    temporary = RESTORE_FILE.with_name(RESTORE_FILE.name + ".tmp")
    temporary.write_text(
        json.dumps(values, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    os.replace(temporary, RESTORE_FILE)


def apply_global_ui(profile: str) -> None:
    _, values = profile_values(profile)
    for key, value in values.items():
        if key in shared.opts.data_labels:
            shared.opts.set(key, value)


def restore_global_ui() -> bool:
    values = read_restore_point()
    if not values:
        return False
    for key, value in values.items():
        if key in GLOBAL_UI_KEYS and key in shared.opts.data_labels:
            shared.opts.set(key, value)
    return True


def validate_panel_values(
    profile: str,
    preview_steps: int,
    refresh_ms: int,
    poll_rate: int,
) -> tuple[int, int, int]:
    if profile not in PROFILES:
        raise ValueError("Profil inconnu")
    preview_steps = int(preview_steps)
    refresh_ms = int(refresh_ms)
    poll_rate = int(poll_rate)
    if not -1 <= preview_steps <= 16:
        raise ValueError("La fréquence des previews doit être entre -1 et 16")
    if not 500 <= refresh_ms <= 5000:
        raise ValueError("Le rafraîchissement doit être entre 500 et 5000 ms")
    if not 0 <= poll_rate <= 8:
        raise ValueError("Le polling VRAM doit être entre 0 et 8")
    return preview_steps, refresh_ms, poll_rate


def set_panel_settings(
    profile: str,
    generation_enabled: bool,
    ui_enabled: bool,
    light_ui: bool,
    disable_counters: bool,
    preview_steps: int,
    refresh_ms: int,
    poll_rate: int,
) -> None:
    values = {
        "profile": profile,
        "enabled": bool(generation_enabled),
        "ui_enabled": bool(ui_enabled),
        "light_ui": bool(light_ui),
        "disable_token_counters": bool(disable_counters),
        "preview_steps": preview_steps,
        "refresh_ms": refresh_ms,
        "poll_rate": poll_rate,
    }
    for name, value in values.items():
        shared.opts.set(PREFIX + name, value)


def panel_values() -> list[Any]:
    return [
        str(setting("profile")),
        bool(setting("enabled")),
        bool(setting("ui_enabled")),
        bool(setting("light_ui")),
        bool(setting("disable_token_counters")),
        int(setting("preview_steps")),
        int(setting("refresh_ms")),
        int(setting("poll_rate")),
    ]


def apply_panel(
    profile: str,
    generation_enabled: bool,
    ui_enabled: bool,
    light_ui: bool,
    disable_counters: bool,
    preview_steps: int,
    refresh_ms: int,
    poll_rate: int,
) -> str:
    snapshot = dict(shared.opts.data)
    restore_consumed = False
    try:
        preview_steps, refresh_ms, poll_rate = validate_panel_values(
            profile, preview_steps, refresh_ms, poll_rate
        )
        set_panel_settings(
            profile,
            generation_enabled,
            ui_enabled,
            light_ui,
            disable_counters,
            preview_steps,
            refresh_ms,
            poll_rate,
        )
        if ui_enabled:
            write_restore_point()
            apply_global_ui(profile)
            message = f"Profil « {profile} » appliqué."
        else:
            restore_consumed = restore_global_ui()
            message = "Optimisations de génération enregistrées ; interface Turbo désactivée."
        shared.opts.save(shared.config_filename)
    except Exception as exc:
        shared.opts.data = snapshot
        return status_html(f"Erreur : {exc}. Les réglages en mémoire ont été restaurés.")

    warning = ""
    if restore_consumed:
        try:
            RESTORE_FILE.unlink()
        except OSError as exc:
            warning = f" Restauration appliquée, mais suppression du point de restauration impossible : {exc}"
    if restore_consumed:
        message += " Les anciens réglages interface ont été restaurés."
    return status_html(message + warning)


def restore_panel() -> list[Any]:
    snapshot = dict(shared.opts.data)
    restored = False
    try:
        restored = restore_global_ui()
        shared.opts.set(PREFIX + "enabled", False)
        shared.opts.set(PREFIX + "ui_enabled", False)
        shared.opts.save(shared.config_filename)
    except Exception as exc:
        shared.opts.data = snapshot
        return [status_html(f"Erreur pendant la restauration : {exc}"), *panel_values()]

    warning = ""
    if restored:
        try:
            RESTORE_FILE.unlink()
        except OSError as exc:
            warning = f" Le point de restauration n'a pas pu être supprimé : {exc}"
        message = "Forge Turbo est désactivé et les anciens réglages interface sont restaurés."
    else:
        message = "Forge Turbo est désactivé. Aucun point de restauration interface lisible n'a été trouvé."
    return [status_html(message + warning), *panel_values()]


def on_ui_settings() -> None:
    section = ("forge-turbo", "Forge Turbo")
    shared.opts.add_option(
        PREFIX + "enabled",
        shared.OptionInfo(False, "Activer les optimisations pendant les générations", gr.Checkbox, section=section),
    )
    shared.opts.add_option(
        PREFIX + "ui_enabled",
        shared.OptionInfo(False, "Appliquer les réglages interface globalement (depuis le panneau Turbo)", gr.Checkbox, section=section),
    )
    shared.opts.add_option(
        PREFIX + "profile",
        shared.OptionInfo("Équilibré", "Profil de performance", gr.Radio, {"choices": list(PROFILES)}, section=section),
    )
    shared.opts.add_option(
        PREFIX + "light_ui",
        shared.OptionInfo(True, "Interface légère : désactiver animations, transitions et effets de flou", gr.Checkbox, section=section),
    )
    shared.opts.add_option(
        PREFIX + "disable_token_counters",
        shared.OptionInfo(False, "Désactiver les compteurs de tokens dans les profils qui le prévoient", gr.Checkbox, section=section),
    )
    shared.opts.add_option(
        PREFIX + "preview_steps",
        shared.OptionInfo(4, "Fréquence des previews (-1 = seulement à la fin)", gr.Slider, {"minimum": -1, "maximum": 16, "step": 1}, section=section),
    )
    shared.opts.add_option(
        PREFIX + "refresh_ms",
        shared.OptionInfo(1500, "Intervalle de rafraîchissement en millisecondes", gr.Slider, {"minimum": 500, "maximum": 5000, "step": 100}, section=section),
    )
    shared.opts.add_option(
        PREFIX + "poll_rate",
        shared.OptionInfo(2, "Mesures VRAM par seconde (0 = désactivé)", gr.Slider, {"minimum": 0, "maximum": 8, "step": 1}, section=section),
    )


def on_ui_tabs() -> list[tuple[Any, str, str]]:
    with gr.Blocks(analytics_enabled=False) as interface:
        gr.Markdown(
            "# Forge Turbo\n"
            "Accélère les à-côtés des générations et allège le rendu de l’interface. "
            "Ce module ne modifie ni le sampler, ni le CFG, ni les réglages TeaCache. "
            "Les optimisations de génération utilisent les `override_settings` de Forge et "
            "respectent les valeurs déjà présentes dans une génération."
        )
        status = gr.HTML(value=status_html())
        profile = gr.Radio(
            label="Profil",
            choices=list(PROFILES),
            value=str(setting("profile")),
        )
        generation_enabled = gr.Checkbox(
            label="Optimiser les générations (sans réécrire la configuration globale)",
            value=bool(setting("enabled")),
        )
        ui_enabled = gr.Checkbox(
            label="Appliquer aussi les réglages interface globalement",
            value=bool(setting("ui_enabled")),
        )
        with gr.Accordion("Réglages avancés", open=False):
            light_ui = gr.Checkbox(
                label="Interface légère (animations et effets de flou désactivés)",
                value=bool(setting("light_ui")),
            )
            disable_counters = gr.Checkbox(
                label="Désactiver les compteurs de tokens lorsque le profil le prévoit",
                value=bool(setting("disable_token_counters")),
            )
            preview_steps = gr.Slider(
                label="Fréquence des previews (-1 = fin seulement)",
                minimum=-1,
                maximum=16,
                step=1,
                value=int(setting("preview_steps")),
            )
            refresh_ms = gr.Slider(
                label="Rafraîchissement (ms)",
                minimum=500,
                maximum=5000,
                step=100,
                value=int(setting("refresh_ms")),
            )
            poll_rate = gr.Slider(
                label="Mesures VRAM par seconde (0 = désactivé)",
                minimum=0,
                maximum=8,
                step=1,
                value=int(setting("poll_rate")),
            )
        with gr.Row():
            apply_button = gr.Button("Appliquer le profil", variant="primary", elem_id="forge_turbo_apply")
            restore_button = gr.Button("Tout restaurer", elem_id="forge_turbo_restore")
            refresh_button = gr.Button("Actualiser l’état", elem_id="forge_turbo_refresh")
        gr.Markdown(
            "**Profils :** Équilibré réduit les previews et le polling ; Générations coupe "
            "les previews pendant le calcul ; Interface privilégie la réactivité et coupe "
            "les compteurs de tokens ; Personnalisé utilise les curseurs ci-dessus. "
            "Le premier bouton crée un point de restauration. Évite de changer de profil "
            "pendant qu’une génération est en cours."
        )

        inputs = [
            profile,
            generation_enabled,
            ui_enabled,
            light_ui,
            disable_counters,
            preview_steps,
            refresh_ms,
            poll_rate,
        ]
        apply_button.click(
            fn=apply_panel,
            inputs=inputs,
            outputs=[status],
            show_progress=False,
        )
        restore_button.click(
            fn=restore_panel,
            inputs=[],
            outputs=[status, *inputs],
            show_progress=False,
        )
        refresh_button.click(
            fn=lambda: status_html("État actualisé."),
            inputs=[],
            outputs=[status],
            show_progress=False,
        )

    return [(interface, "Turbo", "forge_turbo_tab")]


class ForgeTurboScript(scripts.Script):
    create_group = False

    def title(self) -> str:
        return "Forge Turbo"

    def show(self, is_img2img: bool) -> Any:
        return scripts.AlwaysVisible

    def ui(self, is_img2img: bool) -> list[Any]:
        return []

    def before_process(self, p: Any, *args: Any) -> None:
        self._chrono_started = time.perf_counter()
        self._chrono_profile = "Désactivé"
        try:
            enabled = bool(setting("enabled"))
            profile = str(setting("profile"))
            self._chrono_profile = profile if enabled else "Désactivé"
            if not enabled:
                return
            generation, _ = profile_values(profile)
            for key, value in generation.items():
                p.override_settings.setdefault(key, value)
            p.extra_generation_params["forge_turbo_profile"] = profile
        except Exception as exc:
            # A performance helper must never prevent an image generation.
            print(f"[Forge Turbo] Optimisation ignorée : {exc}")

    def postprocess(self, p: Any, processed: Any, *args: Any) -> None:
        started = getattr(self, "_chrono_started", None)
        if started is None:
            return
        self._chrono_started = None
        try:
            elapsed = max(0.0, time.perf_counter() - started)
            seeds = getattr(processed, "all_seeds", None)
            seed = getattr(p, "seed", "?")
            if isinstance(seeds, (list, tuple)) and seeds:
                seed = seeds[0]
            CHRONOS.append({
                "duration": elapsed,
                "profile": getattr(self, "_chrono_profile", "?"),
                "steps": getattr(p, "steps", "?"),
                "resolution": (
                    f"{getattr(p, 'width', '?')}×{getattr(p, 'height', '?')}"
                ),
                "seed": seed,
                "sampler": getattr(p, "sampler_name", "?"),
            })
        except Exception as exc:
            # Timing is optional and must never break the generation pipeline.
            print(f"[Forge Turbo] Chrono ignoré : {exc}")


script_callbacks.on_ui_settings(on_ui_settings)
script_callbacks.on_ui_tabs(on_ui_tabs)
script_callbacks.on_app_started(register_api)
