// public/yoiyami/index.html を、ダブルクリックで開ける1ファイルのHTMLにして ../play/Yoiyami.html へ書き出す。
// 絵（img/）・効果音（se/）・曲（bgm/）・文字（font/）は data URL にしてHTMLの中に埋め込む。
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const source = join(root, 'public', 'yoiyami');
const out = join(root, '..', 'play');
const types = { png: 'image/png', jpg: 'image/jpeg', wav: 'audio/wav', mp3: 'audio/mpeg', woff: 'font/woff' };

const html = readFileSync(join(source, 'index.html'), 'utf8').replace(/(?:img|se|bgm|font)\/[\w/-]+\.(png|jpg|wav|mp3|woff)/g, (file, extension) =>
  `data:${types[extension]};base64,${readFileSync(join(source, file)).toString('base64')}`);
if (/['"`(](?:img|se|bgm|font)\//.test(html)) throw new Error('埋め込めなかった素材の参照が残っています');

mkdirSync(out, { recursive: true });
writeFileSync(join(out, 'Yoiyami.html'), html);
console.log('play/Yoiyami.html');
