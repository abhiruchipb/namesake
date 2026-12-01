// Port of pipeline/namesake/normalize.py. Both run pipeline/tests/normalize_cases.json.
const MAX_LEN = 100;
// Latin letters NFKD does not decompose; ß because toLowerCase (unlike Python's casefold) keeps it.
const TRANSLIT: Record<string, string> = {
	ø: 'o', æ: 'ae', œ: 'oe', ł: 'l', đ: 'd', ð: 'd', þ: 'th', ı: 'i', ß: 'ss'
};
const TITLES = new Set('mr mrs ms mx miss dr prof smt'.split(' '));
const SOFT_TITLES = new Set('shri sri kumari kum km sir'.split(' '));
const SUFFIXES = new Set('jr sr ii iii iv phd md esq'.split(' '));

export type FirstName = { key: string; display: string; skippedInitial: string | null };

export function key(token: string): string {
	const lowered = [...token.toLowerCase()].map((c) => TRANSLIT[c] ?? c).join('');
	return lowered.normalize('NFKD').replace(/[^a-z]/g, '');
}

const tokens = (part: string) =>
	part.split(/[\s.]+/u).filter((t) => key(t) && !SUFFIXES.has(key(t)));

export function parse(raw: string): FirstName {
	const text = [...raw.normalize('NFKC')].slice(0, MAX_LEN).join('');
	const parts = text.split(',').map(tokens).filter((p) => p.length);
	let toks = parts.length === 2 ? [...parts[1], ...parts[0]] : parts.flat();

	while (
		toks.length > 1 &&
		(TITLES.has(key(toks[0])) || (SOFT_TITLES.has(key(toks[0])) && toks.length > 2))
	) {
		toks = toks.slice(1);
	}
	const initial = toks.length && key(toks[0]).length === 1 ? toks[0].toUpperCase() : null;
	toks = toks.filter((t) => key(t).length > 1);
	if (!toks.length) {
		throw new Error('Type a full first name in Latin script. Initials alone don’t count.');
	}
	return { key: key(toks[0]), display: toks[0], skippedInitial: initial };
}
