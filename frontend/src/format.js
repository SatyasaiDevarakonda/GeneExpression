// The paper marks significance with asterisks. On screen they look like broken formatting, so show the p-value they
// stand for. This only changes what is displayed; the stored study data keeps the paper's notation.
export const P_VALUE = { '*': 'p<0.05', '**': 'p<0.01', '***': 'p<0.001', '****': 'p<0.0001' }

export function plainSignificance(text) {
  return String(text ?? '')
    // figure legends, "** p < 0.01": the p-value is already written, so drop the stars
    .replace(/\*{1,4} ?(?=p ?< ?0\.\d)/g, '')
    // "(***)", "(0.54, ***)", "(***, down)"
    .replace(/(?<=\(|,\s)\*{1,4}(?=\)|,)/g, s => P_VALUE[s])
    // a table cell that holds only the stars
    .replace(/(?<=\|[ \t]*)\*{1,4}(?=[ \t]*\|)/g, s => P_VALUE[s])
    // "1.75 ***" at the end of a cell, clause or line (closing bold never has a space before it)
    .replace(/(\d) (\*{1,4})(?=[ \t]*(?:\||;|\)|$))/gm, (_, d, s) => `${d} ${P_VALUE[s]}`)
}
