// Связь с сервером на этом же ноутбуке: живой голос и вопросы. Нет сервера: играем запись и берём готовые ответы.
import tape from './data/tape.json';
import day from './data/day.json';
import bank from './data/ask.json';
import tapeRu from '../assets/tape-ru.mp3';
import tapeKk from '../assets/tape-kk.mp3';

const SOUND = { ru: tapeRu, kk: tapeKk };
const HOST = location.host; // пусто, если показ открыт просто как файл: тогда всё идёт без сервера
export const api = { voice: false, server: false, mic: null };

/** Есть ли рядом сервер и слышит ли он. */
export async function connect() {
  if (!HOST) return api;
  try {
    const r = await fetch(`http://${HOST}/api/health`, { signal: AbortSignal.timeout(1500) });
    const x = await r.json();
    if (!api.server) stay();
    api.server = true;
    api.voice = !!x.voice;
  } catch {
    api.server = false;
  }
  return api;
}

/** Пока страница открыта, держим связь: по ней start.py понимает, что показ ещё идёт. */
function stay() {
  new WebSocket(`ws://${HOST}/api/here`).onclose = () => {
    setTimeout(stay, 1500);
  };
}

const WORKLET = `class Ear extends AudioWorkletProcessor{constructor(){super();this.b=new Int16Array(1600);this.n=0}
process(i){const x=i[0][0];if(x)for(let k=0;k<x.length;k++){this.b[this.n++]=Math.max(-1,Math.min(1,x[k]))*32767;if(this.n===1600){this.port.postMessage(this.b.slice(0));this.n=0}}return true}}registerProcessor('ear',Ear)`;

/** Живой микрофон. on(text, report, final, {note, doubt}) вызывается на каждое уточнение, level(0…1) на каждую порцию звука. */
export async function listen(on, level = () => {}, { ask: question = false } = {}) {
  const ac = new AudioContext({ sampleRate: 16000 }); // сначала готовим приёмник, потом открываем микрофон: первый звук не теряется
  await ac.audioWorklet.addModule(URL.createObjectURL(new Blob([WORKLET], { type: 'text/javascript' })));
  let media;
  try {
    media = await navigator.mediaDevices.getUserMedia({
      audio: { channelCount: 1, echoCancellation: false, noiseSuppression: true, autoGainControl: true },
    });
  } catch (e) {
    ac.close().catch(() => {});
    throw e;
  }
  const ws = new WebSocket(`ws://${HOST}/api/voice${question ? '?ask=1' : ''}`);
  ws.binaryType = 'arraybuffer';
  const wait = [];
  let ended = false;
  let hears;
  const sound = new Promise((r) => {
    hears = r;
  }); // пришла первая порция звука: до неё первые слова терялись бы
  const node = new AudioWorkletNode(ac, 'ear');
  ac.createMediaStreamSource(media).connect(node);
  node.port.onmessage = ({ data }) => {
    let top = 0;
    for (let i = 0; i < data.length; i += 8) top = Math.max(top, Math.abs(data[i]));
    level(Math.min(1, top / 9000));
    hears();
    if (ws.readyState === 1) ws.send(data.buffer);
    else wait.push(data.buffer);
  };
  const off = () => {
    node.port.onmessage = null;
    media.getTracks().forEach((x) => x.stop());
    ac.close().catch(() => {});
  };
  return new Promise((ok, no) => {
    const live = {
      stop() {
        if (ended) return;
        ended = true;
        off();
        if (ws.readyState === 1) ws.send('stop');
        else ws.close();
      },
      cancel() {
        ended = true;
        off();
        ws.onmessage = null;
        ws.close();
      },
    };
    ws.onopen = async () => {
      for (const b of wait.splice(0)) ws.send(b);
      await Promise.race([
        sound,
        new Promise((r) => {
          setTimeout(r, 2500);
        }),
      ]);
      ok(live);
    };
    ws.onmessage = (m) => {
      const x = JSON.parse(m.data);
      if (x.error) {
        live.cancel();
        no(new Error(x.error));
        return;
      }
      on(x.text, x.report, !!x.final, x);
    };
    ws.onerror = () => {
      off();
      no(new Error('Сервер голоса не отвечает'));
    };
  });
}

/** Запись: звук и слова в том темпе, в каком их услышала программа. */
export function playTape(lang, on, { silent = false } = {}) {
  const t = tape[lang];
  const a = silent ? null : new Audio(SOUND[lang]);
  let k = 0;
  let off = false;
  const t0 = performance.now();
  const end = t.steps[t.steps.length - 1].t + 0.35;
  const run = () => {
    if (off) return;
    const now = a && !a.paused && a.currentTime ? a.currentTime : (performance.now() - t0) / 1000;
    while (k < t.steps.length - 1 && t.steps[k].t <= now) {
      on(t.steps[k].text, t.steps[k].report, false);
      k += 1;
    }
    if (now >= end || (a && a.ended)) {
      const x = t.steps[t.steps.length - 1];
      off = true;
      on(x.text, x.report, true);
      return;
    }
    requestAnimationFrame(run);
  };
  if (a) a.play().catch(() => {});
  requestAnimationFrame(run);
  return {
    stop() {
      off = true;
      a?.pause();
    },
    cancel() {
      off = true;
      a?.pause();
    },
  };
}

/** Чем кончается запись: текст и разбор. */
playTape.last = (lang) => tape[lang].steps[tape[lang].steps.length - 1];

const EMPTY =
  /^(а|и|ну|так|вот|же|бы|ли|мне|нам|нас|у|с|со|в|во|на|по|за|о|про|к|это|там|тут|пожалуйста|скажи|покажи|подскажи|сейчас|сегодня|бүгін|нашей?|наш|какой-то)$/;
const words = (t) =>
  t
    .toLowerCase()
    .replace(/ё/g, 'е')
    .match(/[\p{L}]+|\d+/gu) || [];
const stems = (t) => [
  ...new Set(
    words(t)
      .filter((w) => !EMPTY.test(w))
      .map((w) => w.slice(0, w.length > 6 ? 5 : 4)),
  ),
];
// о чём вопрос: место, работа, материал, поставщик. Не совпало: это другой вопрос, даже если остальные слова те же
const THINGS = [
  /клад(к|оч)|қалау|\bстен|қабырға/,
  /бетон/,
  /арматур/,
  /газоблок/,
  /клей|клея/,
  /окн|окон|терезе/,
  /кровл|крыш|шатыр/,
  /штукатур|сылақ/,
  /стяжк/,
  /фасад/,
  /перекрыт/,
  /колонн/,
  /школ|мектеп/,
  /бизнес|башн|\bбц\b/,
  /спортзал/,
  /блок\w*\s*а(?!\p{L})/u,
  /блок\w*\s*б(?!\p{L})/u,
  /блок\w*\s*в(?!\p{L})/u,
  /плюс/,
  /линия 12|бетон линия/,
  /металл/,
  /профи/,
  /блок завод/,
  /окна линия/,
  /отделк/,
  /кран/,
  /насос/,
  /фасад север/,
];
const things = (t) => THINGS.map((rx) => (rx.test(t) ? 1 : 0)).join('');
let known = null; // вопросы-примеры, разложенные на слова, и редкость каждого слова

/** Без сервера: документ по номеру или самый похожий вопрос из примеров. Похожего нет, значит, ответа нет. */
export function nearest(text) {
  const low = text.toLowerCase().replace(/ё/g, 'е');
  if (!known) {
    const seen = new Map();
    const q = bank.q.map(([t, a]) => {
      const s = stems(t);
      for (const w of s) seen.set(w, (seen.get(w) || 0) + 1);
      return { t: t.replace(/ё/g, 'е'), s, a, about: things(t.toLowerCase()) };
    });
    known = { q, rare: (w) => Math.log(1 + bank.q.length / (seen.get(w) || 0.3)) };
  }
  const doc =
    low.match(/(акт|счет|накладн)\p{L}*\s+(?:номер\s+|№\s*)?(\d+)/u) ||
    low.match(/(\d+)(?:-?\p{L}{1,3})?\s+(акт|счет|накладн)/u)?.map((x, i, m) => m[[0, 2, 1][i]]);
  if (doc) {
    const hit = known.q.find((x) => x.t === `${doc[1] === 'накладн' ? 'накладная' : doc[1]} ${doc[2]}`);
    if (hit) return bank.a[hit.a];
  }
  const mine = stems(text);
  const about = things(low);
  const weight = (list) => list.reduce((s, w) => s + known.rare(w), 0);
  const whole = weight(mine);
  let best = null;
  let score = 0;
  for (const { s, a, about: its } of known.q) {
    const same = weight(s.filter((w) => mine.includes(w)));
    const v = (same / (whole + weight(s) - same)) * (its === about ? 1 : 0.55);
    if (v > score) {
      score = v;
      best = a;
    }
  }
  if (score > 0.3) return bank.a[best];
  // похожего нет, но названо, о чём речь: рассказываем об этом в целом
  const general =
    about.includes('1') && known.q.filter((x) => x.about === about).sort((x, y) => x.s.length - y.s.length)[0];
  return general && score > 0.27 ? bank.a[general.a] : null;
}

/** Вопрос директора. Сервер считает заново по живым данным и помнит прошлый вопрос, без него берём готовый ответ на самый похожий. */
export async function ask(text, main, before) {
  if (api.server) {
    try {
      const r = await fetch(`http://${HOST}/api/ask`, {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ text, main, before }),
        signal: AbortSignal.timeout(20000),
      });
      if (r.ok) {
        const a = await r.json();
        return a.intent ? a : null;
      }
    } catch {
      /* сервер не ответил: берём готовый ответ */
    }
  }
  return day.answers.find((x) => x.q === text) || nearest(text);
}
