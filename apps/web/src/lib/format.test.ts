import { expect, it } from 'vitest';
import { sig } from './format';

it.each([
	[7.4, '7'],
	[99.6, '100'],
	[131, '130'],
	[2_684_219, '2,700,000'],
	[659_501, '660,000']
])('sig(%s) = %s', (x, out) => expect(sig(x)).toBe(out));
