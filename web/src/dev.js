import { makeWorld } from './world.js';
const c = document.getElementById('c');
const w = makeWorld(c, { quality: 'fixed' });
w.stage.paused = true;
w.stage.still = true;
window.w = w;
window.__ready = true;
