import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

const rootDir = process.cwd();
const apiDir = path.join(rootDir, 'services', 'api');
const webDir = path.join(rootDir, 'apps', 'web');
const apiOnly = process.argv.includes('--api-only');

const isWin = process.platform === 'win32';
const uvicornBin = isWin
  ? path.join(apiDir, '.venv', 'Scripts', 'uvicorn.exe')
  : path.join(apiDir, '.venv', 'bin', 'uvicorn');

const hasEnvFile =
  fs.existsSync(path.join(apiDir, '.env')) || fs.existsSync(path.join(rootDir, '.env'));

const apiEnv = {
  ...process.env,
  ...(hasEnvFile
    ? {}
    : {
        APP_ENV: 'development',
        USE_IN_MEMORY_BROKER: 'true',
        DATABASE_URL: 'sqlite+aiosqlite:///./nyx.db',
        SYNC_DATABASE_URL: 'sqlite:///./nyx.db',
      }),
};

// Always sync root .env into services/api/.env when root .env exists
if (fs.existsSync(path.join(rootDir, '.env'))) {
  fs.copyFileSync(path.join(rootDir, '.env'), path.join(apiDir, '.env'));
}

const children = [];

function launch(name, command, args, cwd, env = process.env) {
  const child = spawn(command, args, {
    cwd,
    env,
    stdio: 'inherit',
    shell: isWin && command === 'npm',
  });
  child.on('exit', (code) => {
    if (code !== null && code !== 0) {
      console.error(`[${name}] exited with code ${code}`);
    }
  });
  children.push(child);
  return child;
}

console.log('Starting Nyx Backend API on http://localhost:8000 ...');
launch('api', uvicornBin, ['app.main:app', '--reload', '--port', '8000'], apiDir, apiEnv);

if (!apiOnly) {
  console.log('Starting Nyx Frontend Web on http://localhost:3000 ...');
  launch('web', 'npm', ['run', 'dev'], webDir);
}

function shutdown() {
  for (const child of children) {
    if (!child.killed) {
      child.kill();
    }
  }
  process.exit(0);
}

process.on('SIGINT', shutdown);
process.on('SIGTERM', shutdown);
