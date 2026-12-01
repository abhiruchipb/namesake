// Sounds-alike key for Indian first names. Port of pipeline/namesake/fold.py: keep them in step
// (both run pipeline/tests/fold_cases.json).

const ALIASES = new Set(
	'mo moo md mohd mohammad mohammed mohamed mohamad muhammed muhamed muhamad mohmad mohmmad'.split(' ')
);
const tr = (s: string, from: string, to: string) => s.replace(new RegExp(`[${from}]`, 'g'), (c) => to[from.indexOf(c)]);

/** k: a lowercase a-z key from normalize.ts. */
export function fold(k: string): string {
	if (ALIASES.has(k)) k = 'muhammad';
	k = k.replaceAll('iad', 'ind'); // roll artefact: balaviadar = Balwinder
	k = k.replace(/([bcdgjkpst])h+/g, '$1'); // drop aspiration: sh->s, th->t
	k = tr(k, 'wzqxf', 'vjkkp');
	k = k.replace(/[ao]u/g, 'o'); // Gaurav/Gourav
	k = k.replace(/(?<=[^aeiou])er$/, 'ar'); // Balwinder/balaviadar
	k = tr(k, 'oe', 'ui'); // Pooja/Puja, Sunil/Suneel
	k = k.replace(/(.)\1+/g, '$1');
	k = k.replace(/(?<=[^aiu])y$/, 'i'); // Chaudhary/Choudharee
	k = k.replace(/n(?=[^aiuy])/g, 'm'); // anusvara: Sanjay/samjay
	// inherent vowel between consonants (Paramjit/paramajeeth), kept between twins (imam)
	k = k.replace(/([^aiu])a(?=([^aiu]))/g, (_, b: string, a: string) => (b === a ? b + 'a' : b));
	k = k.replace(/(?<=.)[ah]$/, ''); // Rekha/rekhaa, Ramesh/ramesa
	return k.replace(/(.)\1+/g, '$1');
}
