import { describe, expect, it } from 'vitest';
import cases from '../../../../pipeline/tests/normalize_cases.json';
import { parse } from './normalize';

describe('parse matches the Python pipeline', () => {
	for (const [raw, expected, initial] of cases as [string, string | null, string | null][]) {
		it(JSON.stringify(raw), () => {
			if (expected === null) {
				expect(() => parse(raw)).toThrow();
			} else {
				expect(parse(raw)).toMatchObject({ key: expected, skippedInitial: initial });
			}
		});
	}
});
