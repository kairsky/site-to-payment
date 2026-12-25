// Весь мир показа в одном объекте: сцена, здания, площадка и модель стройки.
import { Stage } from './stage/stage.js';
import { School } from './stage/school.js';
import { Site } from './stage/site.js';
import { SiteModel } from './model.js';
import spec from './data/object.json';

export function makeWorld(canvas, opt) {
  const stage = new Stage(canvas, opt);
  const models = Object.fromEntries(spec.objects.map((o) => [o.id, new SiteModel(o)]));
  const of = (b) => (b === 'башня' ? models.tower : models.school);
  const both = { plan: (b, f, k) => of(b).plan(b, f, k), done: (b, f, k) => of(b).done(b, f, k) };
  const world = { stage, models, both, dirty: false };
  let mine = null; // что поставили здания: чтобы снести и построить заново

  const build = () => {
    const kids = new Set(stage.scene.children);
    const movers = new Set(stage.movers);
    world.school = new School(stage);
    world.site = new Site(stage, world.school);
    mine = {
      kids: stage.scene.children.filter((x) => !kids.has(x)),
      movers: stage.movers.filter((x) => !movers.has(x)),
    };
    world.school.set(both);
    world.dirty = false;
  };
  /** После финала стройку можно вернуть: старые здания убираем, ставим новые. */
  world.renew = () => {
    if (!world.dirty) return;
    stage.scene.remove(...mine.kids);
    for (const o of mine.kids)
      o.traverse((x) => {
        x.geometry?.dispose();
        for (const m of [x.material].flat()) m?.dispose?.();
      });
    stage.movers = stage.movers.filter((x) => !mine.movers.includes(x));
    stage.tweens = [];
    stage.U.uDone.value = 0;
    build();
  };
  build();
  return world;
}
