import data from "@/data/site.json";

/** Every number the page shows comes from here (generated from results/ by virallens.serving.web_data). */
export const site = data;

/** True while site.json holds placeholder values (before the real results exist). */
export const PLACEHOLDER: boolean = Boolean((data as { placeholder?: boolean }).placeholder);

/** For SVG text, where a React tag can't be used. */
export const ph = (text: string | number) => (PLACEHOLDER ? `${text} (placeholder)` : `${text}`);
