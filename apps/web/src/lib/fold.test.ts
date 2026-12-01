import { describe, expect, it } from 'vitest';
import cases from '../../../../pipeline/tests/fold_cases.json';
import parity from '../../../../pipeline/tests/fold_parity.json';
import { fold } from './fold';

describe('fold matches the Python pipeline', () => {
	for (const [raw, expected] of cases as [string, string][]) {
		it(raw, () => expect(fold(raw)).toBe(expected));
	}
	it('agrees on 3,000 real roll spellings', () => {
		const wrong = (parity as [string, string][]).filter(([k, f]) => fold(k) !== f);
		expect(wrong).toEqual([]);
	});
});
