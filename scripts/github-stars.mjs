import { readFile, writeFile } from 'node:fs/promises';

// Keep the last successful count for offline builds and API rate limits.
const file = 'data/github_stars.json';
const stars = JSON.parse(await readFile(file, 'utf8'));
for (const repo of Object.keys(stars)) {
  try {
    const response = await fetch('https://api.github.com/repos/' + repo, { signal: AbortSignal.timeout(8000) });
    if (!response.ok) throw Error('GitHub returned ' + response.status);
    const { stargazers_count } = await response.json();
    if (!Number.isInteger(stargazers_count)) throw Error('No star count returned');
    stars[repo] = stargazers_count;
    console.log(repo, stargazers_count);
  } catch (error) {
    console.warn(repo, error.message, 'Keeping saved count.');
  }
}
await writeFile(file, JSON.stringify(stars, null, 2) + '\n');
