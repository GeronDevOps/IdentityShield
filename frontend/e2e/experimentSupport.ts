import { createHash } from 'node:crypto'
import { readFile, writeFile } from 'node:fs/promises'
import { join, resolve } from 'node:path'
import { performance } from 'node:perf_hooks'

export const portal = 'http://localhost:8080'
export const neutral = 'http://127.0.0.1:8081'
export const origin = { Origin: portal }
export const output = process.env.IDENTITYSHIELD_PHASE6_OUTPUT

type Arm = 'A' | 'B'
export type Route = 'riesgo' | 'legitimo'
export interface Protocol {
  protocol: 'phase6-v1'
  E2: { order: Arm[]; pairs_per_block: number; routes: Route[] }
  E3: { password_order: ('AB' | 'BA')[]; passkey_rounds: number }
  latency: { warmup: 5; samples: 100; target_p95_ms: 500 }
}

export const clock = () => ({ utc: new Date().toISOString(), monotonic: performance.now() })
export function observed(start: ReturnType<typeof clock>) {
  return { started_at: start.utc, finished_at: new Date().toISOString(), duration_ms: performance.now() - start.monotonic }
}

const hash = (value: Buffer | string) => createHash('sha256').update(value).digest('hex')

export async function protocol() {
  const source = await readFile(resolve('../lab/scenarios/phase6.json'))
  return { config: JSON.parse(source.toString('utf8')) as Protocol, sha256: hash(source) }
}

export async function record(experiment: 'E2' | 'E3', config: Awaited<ReturnType<typeof protocol>>, browser: string,
                             started: string, rows: object[]) {
  if (!output) throw new Error('Configura la salida del experimento local.')
  const componentPaths = experiment === 'E2'
    ? ['../extension/manifest.json', '../extension/service-worker.js', '../extension/protection.js', '../extension/rules/lab.js',
       '../lab/neutral-site/server.py']
    : ['../backend/app/auth/passkeys.py', '../backend/app/auth/lab_accounts.py', '../backend/app/api/iam_routes.py',
       '../backend/app/auth/sessions.py', 'src/api/portal.ts']
  const components = await Promise.all(componentPaths.map(async path => hash(await readFile(resolve(path)))))
  const version = process.env.IDENTITYSHIELD_PHASE6_POSTGRES ?? 'unknown'
  await writeFile(join(output, `${experiment}.json`), JSON.stringify({
    protocol: config.config.protocol, experiment, dataset_kind: 'lab',
    dataset_hash: hash(JSON.stringify(config.config[experiment])),
    configuration_hash: hash(JSON.stringify({ configuration: config.sha256, components, browser, version })),
    versions: { browser, postgres: version, node: process.versions.node },
    started_at: started, finished_at: new Date().toISOString(), rows,
  }, null, 2) + '\n', { flag: 'wx' })
}

export async function attachment(filename: string, value: object) {
  if (!output) throw new Error('Configura la salida del experimento local.')
  await writeFile(join(output, filename), JSON.stringify(value, null, 2) + '\n', { flag: 'wx' })
}

export function capture(filename: string): string {
  if (!output) throw new Error('Configura la salida del experimento local.')
  return join(output, filename)
}
