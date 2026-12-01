/** Round to two significant figures: precision stays in the data, display stays honest. */
export function round2(x: number): number {
	if (x < 100) return Math.round(x);
	const step = 10 ** (Math.floor(Math.log10(x)) - 1);
	return Math.round(x / step) * step;
}

export const sig = (x: number) => round2(x).toLocaleString('en-US');
