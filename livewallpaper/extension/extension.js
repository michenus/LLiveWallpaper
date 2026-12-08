const Clutter = imports.gi.Clutter;
const GLib = imports.gi.GLib;

const TITLE = 'llivewallpaper';

let timerId = 0;
let createdId = 0;
let sourceId = 0;
let placedSig = '';
let clips = [];

function init() {}

function enable() {
    removeNamed(global.background_actor, 'llive-probe');
    createdId = global.display.connect('window-created', function () {
        GLib.idle_add(GLib.PRIORITY_DEFAULT_IDLE, function () {
            tryAttach();
            return GLib.SOURCE_REMOVE;
        });
    });
    timerId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 400, function () {
        tryAttach();
        return GLib.SOURCE_CONTINUE;
    });
    tryAttach();
}

function disable() {
    if (createdId) {
        global.display.disconnect(createdId);
        createdId = 0;
    }
    if (timerId) {
        GLib.source_remove(timerId);
        timerId = 0;
    }
    clearClips(true);
}

function removeNamed(actor, name) {
    if (!actor || !actor.get_children)
        return;
    let kids = actor.get_children();
    for (let i = 0; i < kids.length; i++) {
        if (kids[i].name === name)
            kids[i].destroy();
    }
}

function monitors() {
    let out = [];
    let n = global.display.get_n_monitors();
    for (let i = 0; i < n; i++) {
        let r = global.display.get_monitor_geometry(i);
        out.push({x: r.x, y: r.y, w: r.width, h: r.height});
    }
    return out;
}

function findActor() {
    let actors = global.get_window_actors();
    for (let i = 0; i < actors.length; i++) {
        let actor = actors[i];
        let meta = actor.meta_window;
        if (!meta)
            continue;
        let title = '';
        let wmClass = '';
        try { title = meta.get_title() || ''; } catch (e) {}
        try { wmClass = meta.get_wm_class() || ''; } catch (e) {}
        if (title === TITLE || wmClass === TITLE)
            return actor;
    }
    return null;
}

function actorSize(actor) {
    let w = actor.width;
    let h = actor.height;
    if (w > 1 && h > 1)
        return [w, h];
    try {
        let r = actor.meta_window.get_frame_rect();
        return [r.width, r.height];
    } catch (e) {
        return [0, 0];
    }
}

function signature(actor) {
    let size = actorSize(actor);
    let parts = [sourceId, size[0], size[1]];
    let mons = monitors();
    for (let i = 0; i < mons.length; i++) {
        let m = mons[i];
        parts.push(m.x, m.y, m.w, m.h);
    }
    let bg = global.background_actor;
    parts.push(bg ? 1 : 0);
    return parts.join(',');
}

function clipsAlive() {
    if (!clips.length || !global.background_actor)
        return false;
    for (let i = 0; i < clips.length; i++) {
        if (clips[i].get_parent() !== global.background_actor)
            return false;
    }
    return true;
}

function clearClips(restoreOpacity) {
    for (let i = 0; i < clips.length; i++) {
        let clip = clips[i];
        try {
            if (clip.get_parent())
                clip.get_parent().remove_child(clip);
            clip.destroy();
        } catch (e) {}
    }
    clips = [];
    if (restoreOpacity && sourceId) {
        let actor = findActor();
        if (actor) {
            try { actor.opacity = 255; } catch (e) {}
        }
    }
    sourceId = 0;
    placedSig = '';
}

function shield(actor) {
    try { actor.opacity = 0; } catch (e) {}
    try { actor.reactive = false; } catch (e) {}
    try { actor.remove_clip(); } catch (e) {}
    try {
        actor.set_offscreen_redirect(Clutter.OffscreenRedirect.ALWAYS);
    } catch (e) {}
}

function tryAttach() {
    try {
        attach();
    } catch (e) {
        global.logError('llivewallpaper: ' + e);
    }
}

function attach() {
    let bg = global.background_actor;
    let actor = findActor();
    if (!bg || !actor || !actor.mapped) {
        if (clips.length)
            clearClips(false);
        return;
    }

    shield(actor);

    let id = 0;
    try { id = actor.meta_window.get_id(); } catch (e) { return; }
    sourceId = id;
    let sig = signature(actor);
    if (sig === placedSig && clipsAlive())
        return;

    clearClips(false);
    sourceId = id;

    let size = actorSize(actor);
    let srcW = size[0];
    let srcH = size[1];
    if (srcW < 2 || srcH < 2)
        return;

    try { actor.opacity = 0; } catch (e) {}
    try { actor.reactive = false; } catch (e) {}

    let mons = monitors();
    for (let i = 0; i < mons.length; i++) {
        let m = mons[i];
        if (m.w < 2 || m.h < 2)
            continue;
        let scale = Math.max(m.w / srcW, m.h / srcH);
        let cw = Math.ceil(srcW * scale);
        let ch = Math.ceil(srcH * scale);
        let clip = new Clutter.Actor({
            name: 'llivewallpaper-clip',
            x: m.x,
            y: m.y,
            width: m.w,
            height: m.h,
            clip_to_allocation: true,
            reactive: false
        });
        let clone = new Clutter.Clone({
            name: 'llivewallpaper-clone',
            source: actor,
            width: cw,
            height: ch,
            x: Math.round((m.w - cw) / 2),
            y: Math.round((m.h - ch) / 2),
            reactive: false
        });
        clip.add_child(clone);
        bg.add_child(clip);
        clips.push(clip);
    }
    placedSig = signature(actor);
    global.log('llivewallpaper: wallpaper layer, monitors: ' + clips.length);
}
