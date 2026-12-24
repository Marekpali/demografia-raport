import { execFileSync } from 'node:child_process';
import { writeFileSync } from 'node:fs';
import { join } from 'node:path';

const branch = process.env.UPDATE_BRANCH ?? '';
const approved = process.env.APPROVED_SHA ?? '';
const reviewPath = 'monitor/report-update-review.json';
const pages = [
  'docs/pl/index.html', 'docs/pl/raport.html', 'docs/pl/synteza.html',
  'docs/pl/streszczenie.html', 'docs/pl/dane.html', 'docs/pl/atlas.html',
  'docs/en/index.html', 'docs/en/report.html', 'docs/en/overview.html',
  'docs/en/summary.html', 'docs/en/figures.html', 'docs/en/atlas.html',
];
const sections = ['Ustalenia i trendy', 'Hipotezy', 'Ograniczenia', 'Propozycje dla Polski'];

function git(...args) {
  return execFileSync('git', args, { encoding: 'utf8' });
}

function requireCondition(condition, message) {
  if (!condition) throw new Error(message);
}

function hasText(value) {
  return typeof value === 'string' && value.trim().length > 0 && value.trim() !== 'UZUPEŁNIJ';
}

function sourceIsHttps(value) {
  try {
    const url = new URL(value);
    return url.protocol === 'https:' && !url.username && !url.password;
  } catch {
    return false;
  }
}

function markdown(value) {
  return String(value).replace(/[<>\[\]@]/gu, char => '&#' + char.charCodeAt(0) + ';')
    .replaceAll('|', '\\|').replace(/\s+/gu, ' ').trim();
}

function checkReview(entry, changed, label) {
  requireCondition(entry && hasText(entry.reason), 'Brak uzasadnienia: ' + label);
  const expected = changed ? 'updated' : 'no-impact';
  requireCondition(entry.status === expected, 'Status niezgodny z plikami w gałęzi: ' + label);
  return '| ' + markdown(label) + ' | ' + (changed ? 'Zaktualizowano' : 'Bez wpływu') +
    ' | ' + markdown(entry.reason) + ' |';
}

requireCondition(/^data-update\/[a-z0-9][a-z0-9-]{0,62}$/u.test(branch), 'Nieprawidłowa nazwa gałęzi.');
requireCondition(/^[a-f0-9]{40}$/u.test(approved), 'Podaj pełny SHA zatwierdzonego commitu.');
const base = git('rev-parse', 'refs/remotes/origin/main').trim();
const head = git('rev-parse', 'refs/remotes/origin/' + branch).trim();
requireCondition(head === approved && head !== base, 'Gałąź nie wskazuje zatwierdzonego pakietu.');
requireCondition(git('merge-base', base, head).trim() === base, 'Pakiet wymaga ponownego przygotowania na bieżącym main.');

const changed = new Set(git('diff', '--name-only', '--no-renames', '-z', base, head).split('\0').filter(Boolean));
// Każda nowa wersja zmienia też stronę startową, README i pliki wyglądu.
const shared = /^(README\.md|docs\/index\.html|docs\/assets\/[^/]+\.(?:css|js))$/u;
const assets = /^(docs\/figures\/[^/]+\.(?:png|svg|webp|jpg)|docs\/pobierz\/[^/]+\.pdf)$/iu;
for (const path of changed) {
  requireCondition(pages.includes(path) || assets.test(path) || shared.test(path) || path === reviewPath || path === 'monitor/baseline.json',
    'Plik poza zakresem aktualizacji: ' + path);
}
requireCondition(changed.has(reviewPath) && [...changed].some(path => pages.includes(path)),
  'Pakiet musi zawierać ocenę i co najmniej jedną zmienioną stronę.');
requireCondition(!git('diff', '--name-only', '--diff-filter=D', '--no-renames', base, head).trim(),
  'Pakiet usuwa pliki. Rozpatrz zmianę w odrębnym PR.');

const review = JSON.parse(git('show', head + ':' + reviewPath).replace(/^\uFEFF/u, ''));
requireCondition(Array.isArray(review.sources) && review.sources.length > 0,
  'Dodaj co najmniej jedno źródło zatwierdzonych danych.');
const sourceRows = review.sources.map(item => {
  requireCondition(item && [item.metric, item.value, item.period, item.publisher, item.reference].every(hasText)
    && sourceIsHttps(item.url), 'Niekompletny zapis źródłowy.');
  return '| ' + [item.metric, item.value, item.period, item.publisher, item.reference, item.url]
    .map(markdown).join(' | ') + ' |';
});
const coverage = pages.map(page => checkReview(review.pages?.[page], changed.has(page), page));
for (const [label, prefix] of [['Wykresy Atlasu', 'docs/figures/'], ['PDF-y PL i EN', 'docs/pobierz/']]) {
  const files = [...changed].filter(path => path.startsWith(prefix));
  coverage.push(checkReview(review.assets?.[prefix], files.length > 0, label));
  if (files.length) coverage.push(...files.map(path => '| ' + markdown(path) + ' | Zaktualizowano |  |'));
}

const impact = sections.flatMap(label => {
  const entry = review.conclusions?.[label];
  requireCondition(entry && hasText(entry.reason) && ['changed', 'unchanged'].includes(entry.status),
    'Brak oceny: ' + label);
  if (entry.status === 'unchanged') return ['- **' + label + '** — ' + markdown(entry.reason)];
  requireCondition(hasText(entry.before) && hasText(entry.after) && entry.before.trim() !== entry.after.trim(),
    'Wpisz stare i nowe brzmienie: ' + label);
  return ['- **' + label + '** — ' + markdown(entry.reason),
    '  - Było: ' + markdown(entry.before), '  - Propozycja: ' + markdown(entry.after)];
});
const output = [
  '## Zatwierdzone dane', '', 'Commit pakietu: ' + head, '',
  '| Wskaźnik | Wartość i jednostka | Okres | Instytucja | Tablica / filtr | URL |',
  '|---|---|---|---|---|---|', ...sourceRows, '',
  '## Zakres zmian i kontroli', '', '| Materiał | Status | Uzasadnienie |', '|---|---|---|', ...coverage, '',
  '## Wpływ na wnioski', '', ...impact, '',
  'Roboczy PR do decyzji właściciela raportu.',
];
writeFileSync(join(process.env.RUNNER_TEMP, 'report-update-pr.md'), output.join('\n') + '\n');
