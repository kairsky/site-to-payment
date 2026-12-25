// Шрифты показа строками base64: одни и те же для страницы и для PDF. Нужны кириллица, казахские буквы и знак тенге.
import { readFileSync } from 'node:fs';

const face = (dir, name, subsets) => {
  const root = `node_modules/@fontsource-variable/${dir}`;
  const css = readFileSync(`${root}/index.css`, 'utf8');
  return subsets
    .map((x) => {
      const file = `${dir}-${x}-wght-normal.woff2`;
      const range = css.match(new RegExp(`${file.replace(/\./g, '\\.')}[\\s\\S]*?unicode-range:\\s*([^;]+);`))?.[1];
      if (!range) throw new Error(`нет набора ${x} в шрифте ${dir}`);
      return `@font-face{font-family:"${name}";font-weight:100 900;font-display:block;src:url(data:font/woff2;base64,${readFileSync(`${root}/files/${file}`).toString('base64')}) format("woff2");unicode-range:${range}}`;
    })
    .join('\n');
};
const SETS = ['cyrillic', 'cyrillic-ext', 'latin', 'latin-ext'];
export const fonts = [face('geologica', 'Head', SETS), face('golos-text', 'Text', SETS)].join('\n');
