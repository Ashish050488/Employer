// FILE: src/lib/display-name.ts
// Tidies employer and role strings for display.
//
// Listings are taken verbatim from each company's applicant tracking system,
// which is what makes the index trustworthy and also what makes the raw text
// unpresentable. Real examples from the live index:
//
//   "0617 Bristol-Myers Squibb Business Services India Private Limited"
//   "1401 Genpact India Pvt. Ltd."
//   "APTIV INDIA PRIVATE LIMITED"
//   "SW SYSTEMS ENGINEER 10139 - Layer2"
//   "Executive Associate -"
//
// Those are internal cost-centre codes, legal suffixes, requisition numbers
// and shouting — none of it information a job seeker wants.
//
// DISPLAY ONLY. The stored value is never rewritten: it is what the employer
// published, it is what search and dedupe match on, and guessing at it in the
// database would corrupt the index. This runs at render time.

/** Legal-entity tails. Longest first, so "Pvt. Ltd." wins over "Ltd". */
const SUFFIXES = [
  'private limited', 'pvt limited', 'pvt. limited', 'pvt. ltd.', 'pvt ltd', 'p. ltd.',
  'pvt.', 'pvt',
  'limited liability partnership', 'llp', 'limited', 'ltd.', 'ltd',
  'incorporated', 'inc.', 'inc', 'corporation', 'corp.', 'corp',
  'gmbh', 'b.v.', 'n.v.', 's.a.', 'plc', 'llc', 'co.', 'ag', 'sa',
  // A bare "Company" tail adds nothing: "Avanade India Pvt Limited Company".
  'company',
];

/** Words that stay capitalised when a SHOUTED name is recased. */
const KEEP_UPPER = new Set(['IT', 'HR', 'AI', 'ML', 'BPO', 'KPO', 'IBM', 'TCS', 'HCL', 'SAP', 'AWS', 'EY', 'PwC', 'KPMG', 'NTT', 'LG', 'HP', 'GE', '3M']);

function titleCaseWord(word: string): string {
  const bare = word.replace(/[^A-Za-z0-9]/g, '');
  if (KEEP_UPPER.has(bare.toUpperCase())) return bare.toUpperCase();
  // Keep anything with a digit intact (L&T, 3M, H1B).
  if (/\d/.test(word) && word.length <= 4) return word;
  return word.charAt(0).toUpperCase() + word.slice(1).toLowerCase();
}

/** Recases only the words that are shouting, so "SW SYSTEMS ENGINEER - Layer2"
 *  loses the shout without touching "Layer2". Acronyms under four letters
 *  (SW, QA, UX) are left alone — they are not shouting, they are initialisms. */
function recase(text: string): string {
  const words = text.split(/\s+/);
  const shouted = words.filter(w => w.length >= 4 && w === w.toUpperCase() && /[A-Z]{4,}/.test(w));
  if (shouted.length < 2) return text;
  return words.map(w => (w.length >= 4 && w === w.toUpperCase() && /[A-Z]{4,}/.test(w) ? titleCaseWord(w) : w)).join(' ');
}

export function companyDisplayName(raw: string | null | undefined): string {
  if (!raw) return '';
  let name = raw.trim();

  // Leading cost-centre / entity codes: "0617 Bristol-Myers…", "1401 Genpact…".
  // Four or more digits only — a leading "3M" or "7Eleven" must survive.
  name = name.replace(/^\d{3,}\s+/, '');

  // Trailing legal suffixes, possibly stacked ("… India Private Limited").
  let trimmed = true;
  while (trimmed) {
    trimmed = false;
    const lower = name.toLowerCase().replace(/[.,]+$/, '');
    for (const suffix of SUFFIXES) {
      if (lower.endsWith(' ' + suffix)) {
        name = name.slice(0, name.toLowerCase().lastIndexOf(suffix)).replace(/[\s,.-]+$/, '');
        trimmed = true;
        break;
      }
    }
  }

  // SHOUTED names become Title Case. Mixed-case names are left exactly as the
  // company writes them — "eBay", "iQor" and "LinkedIn" are not mistakes.
  if (name === name.toUpperCase() && /[A-Z]{4,}/.test(name)) {
    name = name.split(/\s+/).map(titleCaseWord).join(' ');
  } else if (name === name.toLowerCase() && /[a-z]/.test(name)) {
    // All lower case is scraped casing rather than a styled wordmark
    // ("hp", "yipitdatajobs"), so give each word a capital.
    // titleCaseWord, not a bare first-letter capital: "hp" must come back
    // as HP, not Hp.
    name = name.split(/\s+/).map(titleCaseWord).join(' ');
  }

  return name.replace(/\s{2,}/g, ' ').trim() || raw.trim();
}

export function roleDisplayTitle(raw: string | null | undefined): string {
  if (!raw) return '';
  let title = raw.trim();

  // Requisition numbers, but ONLY where the shape says so. An earlier version
  // stripped every run of four or more digits and turned "FuSa SW Product
  // Owner_ISO 26262" into "…Owner ISO" — the standard's number IS the role.
  // So: bracketed ids, #-prefixed, JR/REQ-prefixed, or a bare run trailing at
  // the very end. A bare number in the middle is left alone.
  title = title.replace(/\s*[([]\s*(?:JR|REQ|RQ|ID)?[-_#\s]*\d{4,}\s*[)\]]/gi, ' ');
  title = title.replace(/(?:JR|REQ|RQ)[-_#\s]?\d{3,}/gi, ' ');
  title = title.replace(/\s#\d{3,}/g, ' ');
  // (No bare-trailing-number rule: "…Owner_ISO 26262" ends in five digits
  //  that name the standard the job is about.)

  // Underscores used as separators.
  title = title.replace(/_/g, ' ');

  // Any separator left dangling at either end: "Executive Associate -".
  title = title.replace(/\s*[-–—|/,:]+\s*$/, '');
  title = title.replace(/^\s*[-–—|/,:]+\s*/, '');
  // An empty bracket pair left behind by the strip above.
  title = title.replace(/\s*[([]\s*[)\]]/g, '');

  return recase(title).replace(/\s{2,}/g, ' ').trim() || raw.trim();
}
