#!/usr/bin/env node
/**
 * ResumeScope AI - reproducible GLB copy + Draco compression pipeline.
 *
 * Rules enforced here:
 *   1. frontend/assets/original/resume-card.glb is IMMUTABLE. It is only ever
 *      read (and hash-checked); it is never passed to any transform or written.
 *   2. An explicit copy is made at frontend/.cache/resume-card-copy.glb.
 *   3. @gltf-transform/cli compresses ONLY that copy with KHR_draco_mesh_compression
 *      into frontend/public/models/resume-card.glb.
 *   4. Offline Draco decoder files are copied from three into frontend/public/draco/.
 *   5. The original SHA-256 is verified before and after the entire run.
 *
 * Usage:  npm install && npm run compress   (inside frontend/scripts)
 *      or node frontend/scripts/compress-glb.mjs
 */

import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const SCRIPTS_DIR = path.dirname(fileURLToPath(import.meta.url));
const FRONTEND = path.resolve(SCRIPTS_DIR, '..');

const ORIGINAL = path.join(FRONTEND, 'assets', 'original', 'resume-card.glb');
const HASH_FILE = path.join(FRONTEND, 'assets', 'original', 'SHA256SUMS.txt');
const COPY = path.join(FRONTEND, '.cache', 'resume-card-copy.glb');
const OUTPUT = path.join(FRONTEND, 'public', 'models', 'resume-card.glb');
const DRACO_DEST = path.join(FRONTEND, 'public', 'draco');
const DRACO_SRC = path.join(
  SCRIPTS_DIR,
  'node_modules',
  'three',
  'examples',
  'jsm',
  'libs',
  'draco',
  'gltf',
);

function sha256(file) {
  return createHash('sha256').update(fs.readFileSync(file)).digest('hex');
}

function readRecordedHash() {
  const lines = fs.readFileSync(HASH_FILE, 'utf8').split(/\r?\n/);
  for (const line of lines) {
    const match = line.match(/^([0-9a-f]{64})\s+(?:\*\s+)?(.+)$/i);
    if (match && path.basename(match[2].trim()) === path.basename(ORIGINAL)) {
      return match[1].toLowerCase();
    }
  }
  throw new Error(`No SHA-256 entry for resume-card.glb in ${HASH_FILE}`);
}

function parseGlbJson(file) {
  const buf = fs.readFileSync(file);
  const magic = buf.toString('ascii', 0, 4);
  const version = buf.readUInt32LE(4);
  const length = buf.readUInt32LE(8);
  if (magic !== 'glTF' || version !== 2 || length !== buf.length) {
    throw new Error(
      `Invalid GLB header in ${file}: magic=${magic}, version=${version}, length=${length}, fileSize=${buf.length}`,
    );
  }
  const jsonLength = buf.readUInt32LE(12);
  const jsonType = buf.toString('ascii', 16, 20);
  if (jsonType !== 'JSON') throw new Error(`Missing JSON chunk in ${file}`);
  const json = JSON.parse(buf.toString('utf8', 20, 20 + jsonLength));
  return { magic, version, length, json };
}

function findTransformCli() {
  const pkgPath = path.join(
    SCRIPTS_DIR,
    'node_modules',
    '@gltf-transform',
    'cli',
    'package.json',
  );
  if (fs.existsSync(pkgPath)) {
    const pkg = JSON.parse(fs.readFileSync(pkgPath, 'utf8'));
    const bin = typeof pkg.bin === 'string' ? pkg.bin : pkg.bin?.['gltf-transform'];
    if (bin) {
      const entry = path.resolve(path.dirname(pkgPath), bin);
      if (fs.existsSync(entry)) return { command: process.execPath, args: [entry] };
    }
  }
  return { command: 'npx', args: ['--yes', '@gltf-transform/cli'] };
}

function runTransform(args) {
  const cli = findTransformCli();
  const result = spawnSync(cli.command, [...cli.args, ...args], {
    cwd: SCRIPTS_DIR,
    stdio: 'inherit',
    shell: process.platform === 'win32' && cli.command === 'npx',
  });
  if (result.error) throw result.error;
  if (result.status !== 0) {
    throw new Error(`gltf-transform failed with exit code ${result.status}`);
  }
}

function main() {
  if (!fs.existsSync(ORIGINAL)) throw new Error(`Missing original GLB: ${ORIGINAL}`);
  if (!fs.existsSync(HASH_FILE)) throw new Error(`Missing hash manifest: ${HASH_FILE}`);

  const expectedHash = readRecordedHash();
  const hashBefore = sha256(ORIGINAL);
  if (hashBefore !== expectedHash) {
    throw new Error(
      `Original hash mismatch before run!\n  expected: ${expectedHash}\n  actual:   ${hashBefore}`,
    );
  }
  console.log(`Original verified (SHA-256): ${hashBefore}`);

  // 1. EXPLICIT COPY - the only input to the compression tool.
  fs.mkdirSync(path.dirname(COPY), { recursive: true });
  fs.copyFileSync(ORIGINAL, COPY);
  const copyHash = sha256(COPY);
  if (copyHash !== hashBefore) throw new Error('Copy differs from original');
  console.log(`Copied to: ${COPY} (${fs.statSync(COPY).size.toLocaleString()} bytes)`);

  // 2. COMPRESS THE COPY with @gltf-transform/cli (Draco / KHR_draco_mesh_compression).
  fs.mkdirSync(path.dirname(OUTPUT), { recursive: true });
  const tempOutput = path.join(FRONTEND, '.cache', 'resume-card-draco.glb');
  runTransform([
    'draco',
    COPY,
    tempOutput,
    '--method',
    'edgebreaker',
    '--quantize-position',
    '14',
    '--quantize-normal',
    '10',
    '--quantize-texcoord',
    '12',
  ]);
  fs.copyFileSync(tempOutput, OUTPUT);

  // 3. VERIFY COMPRESSED GLB INTEGRITY + EXTENSION.
  const compressed = parseGlbJson(OUTPUT);
  const extensions = compressed.json.extensionsRequired || [];
  const usedExtensions = compressed.json.extensionsUsed || [];
  const hasDraco =
    extensions.includes('KHR_draco_mesh_compression') ||
    usedExtensions.includes('KHR_draco_mesh_compression');
  const hasMeshopt =
    extensions.includes('EXT_meshopt_compression') ||
    usedExtensions.includes('EXT_meshopt_compression');
  if (!hasDraco && !hasMeshopt) {
    throw new Error('Compressed GLB is missing a Draco/Meshopt compression extension');
  }
  console.log(
    `Compression extension: ${hasDraco ? 'KHR_draco_mesh_compression' : 'EXT_meshopt_compression'}`,
  );

  // 4. COPY OFFLINE DRACO DECODERS from three/examples/jsm/libs/draco/gltf/.
  if (hasDraco) {
    if (!fs.existsSync(DRACO_SRC)) {
      throw new Error(`Draco decoder source not found: ${DRACO_SRC}`);
    }
    fs.mkdirSync(DRACO_DEST, { recursive: true });
    const files = fs.readdirSync(DRACO_SRC).filter((f) => fs.statSync(path.join(DRACO_SRC, f)).isFile());
    for (const file of files) {
      fs.copyFileSync(path.join(DRACO_SRC, file), path.join(DRACO_DEST, file));
    }
    console.log(`Draco decoders copied to ${DRACO_DEST}: ${files.join(', ')}`);
  }

  // 5. FINAL ORIGINAL HASH CHECK + SIZE REPORT.
  const hashAfter = sha256(ORIGINAL);
  if (hashAfter !== expectedHash || hashAfter !== hashBefore) {
    throw new Error('Original GLB was modified during compression!');
  }

  const originalSize = fs.statSync(ORIGINAL).size;
  const outputSize = fs.statSync(OUTPUT).size;
  const saved = originalSize - outputSize;
  const pct = saved > 0 ? ((saved / originalSize) * 100).toFixed(1) : '0.0';
  const ratio = (originalSize / outputSize).toFixed(2);

  console.log('\n--- Compression report ---');
  console.log(`Original (immutable): ${originalSize.toLocaleString()} bytes`);
  console.log(`Compressed output:    ${outputSize.toLocaleString()} bytes`);
  console.log(`Savings:              ${saved.toLocaleString()} bytes (${pct}%), ${ratio}x smaller`);
  console.log(`Original SHA-256 unchanged: YES (${hashAfter})`);
}

main();
