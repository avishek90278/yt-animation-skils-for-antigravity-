import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const srcManifest = path.resolve(__dirname, '../../templates/explanation-video/manifest.json');
const dstManifest = path.resolve(__dirname, '../src/data/manifest.json');

fs.mkdirSync(path.dirname(dstManifest), {recursive: true});
const raw = fs.readFileSync(srcManifest, 'utf-8');
const parsed = JSON.parse(raw);

if (parsed.upload_mode !== 'manual_download_only') {
  throw new Error(`BLOCKED: expected upload_mode='manual_download_only', got ${parsed.upload_mode}`);
}

fs.writeFileSync(dstManifest, raw, 'utf-8');
console.log(
  `Synced manifest: ${parsed.project_id} (${parsed.scenes.length} scenes, ` +
    `${parsed.scenes[parsed.scenes.length - 1].end_frame} frames @ ${parsed.fps}fps)`
);
