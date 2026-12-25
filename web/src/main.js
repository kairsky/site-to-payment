// Показ «Один день стройки школы»: собирает мир, листы и ход.
import { makeWorld } from './world.js';
import { State } from './state.js';
import { Pins } from './pins.js';
import { Papers } from './papers.js';
import { Deck } from './deck.js';
import { api, connect } from './api.js';
import { h } from './dom.js';
import { atlas } from './data/pics.js';
import start from './scenes/start.js';
import voice from './scenes/voice.js';
import papersScene from './scenes/papers.js';
import boss from './scenes/boss.js';
import proof from './scenes/proof.js';
import money from './scenes/money.js';
import how from './scenes/how.js';
import end from './scenes/end.js';
import own from '../personal/index.js'; // свои листы и заметки докладчика, папки может не быть

const test = new URLSearchParams(location.search).get('test');
const app = document.getElementById('app');
const canvas = h('canvas', { 'aria-hidden': 'true' });
const view = h('div.view', null, canvas);
app.append(view);

const world = makeWorld(canvas, { quality: test ? 'fixed' : 'auto' });
const { stage } = world;
if (test) {
  stage.paused = true;
  stage.still = true;
  document.documentElement.classList.add('still');
}
const state = new State(world);
const ctx = {
  world,
  state,
  test,
  pins: new Pins(stage, app),
  papers: new Papers(stage, state.day.atlas, state.day.docs.length, atlas),
};
ctx.reset = () => state.reset();

// под непрозрачным листом сцену не рисуем: ноутбук не греется, вентилятор молчит
let nap = 0;
ctx.backdrop = (on) => {
  clearTimeout(nap);
  view.classList.toggle('under', !on);
  if (test) return;
  if (on) stage.paused = false;
  else
    nap = setTimeout(() => {
      stage.paused = true;
    }, 900);
};

const deck = new Deck(ctx, [start, voice, papersScene, boss, proof, money, how, ...(own.scenes ?? []), end], app);

// достроенную школу возвращаем к началу дня, если после финала снова открыли стройку
ctx.before = (scene) => {
  if (world.dirty && !scene.sheet && !['plan', 'end'].includes(scene.id)) world.renew();
};

/** Для снимков и проверок: перейти к шагу и перемотать анимацию. */
window.__go = async (id, b = 0, sec = 5) => {
  deck.go(deck.at(id, b), { again: true });
  for (let i = 0; i < 14; i += 1) {
    for (let k = 0; k < (sec / 14) * 30; k += 1) stage.step(1 / 30);
    await new Promise((r) => {
      setTimeout(r, 0);
    });
  }
  stage.render();
  return deck.now.key;
};
window.__deck = deck;
window.__ctx = ctx;
window.__api = api;

Promise.all([document.fonts.ready, connect()]).then(() => {
  const m = location.hash.slice(1).match(/^([a-z]+)\.(\d+)$/);
  const at = m ? deck.at(m[1], +m[2]) : -1;
  deck.go(at > 0 ? at : 0);
  app.classList.add('ready');
  window.__ready = true;
});
