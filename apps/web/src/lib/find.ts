import { lookup, type Country, type Result } from './lookup.ts';
import { parse, type FirstName } from './normalize.ts';

/** Typed text -> parsed first name + result. Throws with a user-facing message. */
export async function find(raw: string, country: Country): Promise<{ name: FirstName; result: Result }> {
	const name = parse(raw);
	return { name, result: await lookup(country, name.key) };
}
